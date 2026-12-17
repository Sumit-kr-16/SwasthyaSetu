"""Interactive Multimodal Chat VLM for OPQRST symptom narrowing.

Strictly decoupled from triage classification and medication recommendations.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import httpx

from app.config import get_settings
from app.schemas import AgeGroup, ClinicalIntakePayload, SupportedLanguage
from app.services.nlp_gateway import _gemini_lang_label
from app.services.triage_engine import RED_FLAG_KEYWORDS

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "opqrst_system.txt"


@dataclass
class ChatSessionState:
    """In-memory OPQRST intake state for a single user session."""

    session_id: str
    language: SupportedLanguage = SupportedLanguage.EN
    image_uri: Optional[str] = None
    turn_count: int = 0
    messages: list[dict[str, str]] = field(default_factory=list)
    collected_symptoms: list[str] = field(default_factory=list)
    pain_scale: Optional[int] = None
    duration_hours: Optional[float] = None
    age_group: AgeGroup = AgeGroup.ADULT
    allergies: list[str] = field(default_factory=list)
    pregnant_or_nursing: bool = False
    red_flags: list[str] = field(default_factory=list)
    completed: bool = False


def _extract_pain_scale(text: str) -> Optional[int]:
    match = re.search(r"\b(10|[1-9])\s*(?:/\s*10|out of 10)?\b", text.lower())
    if match and any(
        hint in text.lower()
        for hint in ("pain", "discomfort", "hurt", "scale", "/10", "out of 10", "severity")
    ):
        return int(match.group(1))
    # Standalone number reply like "3" or "7" on turn 2+
    stripped = text.strip()
    if stripped.isdigit() and 1 <= int(stripped) <= 10:
        return int(stripped)
    return None


def _extract_duration_hours(text: str) -> Optional[float]:
    lower = text.lower()
    hour_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hour|hours|hr|hrs)\b", lower)
    if hour_match:
        return float(hour_match.group(1))
    day_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:day|days)\b", lower)
    if day_match:
        return float(day_match.group(1)) * 24.0
    min_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:minute|minutes|min|mins)\b", lower)
    if min_match:
        return round(float(min_match.group(1)) / 60.0, 2)
    return None


def _extract_age_group(text: str) -> Optional[AgeGroup]:
    lower = text.lower()
    if any(term in lower for term in ("infant", "baby", "toddler", "child", "kid")):
        return AgeGroup.INFANT_CHILD
    if any(term in lower for term in ("elderly", "senior", "older adult", "grandparent")):
        return AgeGroup.ELDERLY
    if "adult" in lower:
        return AgeGroup.ADULT
    return None


def _extract_allergies(text: str) -> list[str]:
    lower = text.lower()
    if "no allergy" in lower or "no allergies" in lower:
        return []
    match = re.search(r"allerg(?:y|ic|ies)\s*(?:to|:)?\s*([a-z0-9,\s-]+)", lower)
    if match:
        raw = match.group(1)
        return [item.strip() for item in raw.split(",") if item.strip() and item.strip() != "none"]
    return []


def _extract_red_flags(text: str) -> list[str]:
    lower = text.lower()
    return [kw for kw in RED_FLAG_KEYWORDS if kw in lower]


class ChatVLMService:
    """Manages 2-4 turn OPQRST intake and emits ClinicalIntakePayload on completion."""

    def __init__(self) -> None:
        self.system_prompt = (
            PROMPT_PATH.read_text(encoding="utf-8")
            if PROMPT_PATH.exists()
            else "Conduct a concise 2-4 turn OPQRST clinical intake."
        )

    def _update_state_from_text(self, state: ChatSessionState, text: str) -> None:
        state.collected_symptoms.append(text.strip())
        if (pain := _extract_pain_scale(text)) is not None:
            state.pain_scale = pain
        if (dur := _extract_duration_hours(text)) is not None:
            state.duration_hours = dur
        if (age := _extract_age_group(text)) is not None:
            state.age_group = age
        if allergies := _extract_allergies(text):
            state.allergies.extend(a for a in allergies if a not in state.allergies)
        if any(term in text.lower() for term in ("pregnant", "nursing", "breastfeeding")):
            if "not pregnant" not in text.lower():
                state.pregnant_or_nursing = True
        for flag in _extract_red_flags(text):
            if flag not in state.red_flags:
                state.red_flags.append(flag)

    def _build_handoff_payload(self, state: ChatSessionState) -> ClinicalIntakePayload:
        return ClinicalIntakePayload(
            session_id=state.session_id,
            image_uri=state.image_uri,
            normalized_symptoms=state.collected_symptoms,
            suspected_causes=[],
            pain_scale=state.pain_scale if state.pain_scale is not None else 4,
            duration_hours=state.duration_hours if state.duration_hours is not None else 6.0,
            age_group=state.age_group,
            allergies=state.allergies,
            pregnant_or_nursing=state.pregnant_or_nursing,
            red_flag_symptoms_reported=state.red_flags,
            language=state.language,
        )

    async def _call_gemini_json(
        self,
        state: ChatSessionState,
    ) -> Optional[dict]:
        settings = get_settings()
        if settings.offline_mode or not settings.gemini_api_key:
            return None

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        history_text = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in state.messages
        )
        target_label = _gemini_lang_label(state.language)
        prompt = (
            f"{self.system_prompt}\n\n"
            f"Target User Language: {target_label} (code: {state.language.value})\n"
            f"Current Turn: {state.turn_count}/4\n"
            f"Conversation:\n{history_text}\n\n"
            "Respond with a JSON object containing keys: "
            "assistant_message (string), intake_complete (boolean), "
            "and optional handoff_payload (object matching ClinicalIntakePayload). "
            f"IMPORTANT: Write 'assistant_message' directly in {target_label} by meaning, "
            "using natural, everyday clinical wording in that language (never literal "
            "word-for-word transliteration). Keep all 'handoff_payload' field values "
            "(normalized_symptoms, suspected_causes, red_flag_symptoms_reported) in English."
        )
        parts: list[dict] = [{"text": prompt}]
        if state.image_uri and Path(state.image_uri).is_file():
            img_path = Path(state.image_uri)
            mime_type, _ = mimetypes.guess_type(str(img_path))
            parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type or "image/jpeg",
                        "data": base64.b64encode(img_path.read_bytes()).decode("ascii"),
                    }
                }
            )

        body = {
            "contents": [{"parts": parts}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(url, json=body)
                resp.raise_for_status()
                data = resp.json()
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(raw_text)
        except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError):
            return None

    async def process_turn(
        self,
        state: ChatSessionState,
        user_message: str,
        image_uri: Optional[str] = None,
    ) -> tuple[str, bool, Optional[ClinicalIntakePayload]]:
        """Process one user turn and return (assistant_message, intake_complete, handoff)."""
        if image_uri:
            state.image_uri = image_uri
        state.turn_count = min(state.turn_count + 1, 4)
        state.messages.append({"role": "user", "content": user_message})
        self._update_state_from_text(state, user_message)

        # Immediate handoff if red-flag symptoms are already reported
        if state.red_flags:
            state.completed = True
            handoff = self._build_handoff_payload(state)
            reply = (
                "Thank you for sharing those details. Because urgent warning signs were "
                "reported, I am routing this immediately to our clinical triage engine."
            )
            state.messages.append({"role": "assistant", "content": reply})
            return reply, True, handoff

        gemini_data = await self._call_gemini_json(state)
        if gemini_data and isinstance(gemini_data.get("assistant_message"), str):
            reply = gemini_data["assistant_message"]
            complete = bool(gemini_data.get("intake_complete", False)) or state.turn_count >= 4
            if complete:
                raw_handoff = gemini_data.get("handoff_payload")
                if isinstance(raw_handoff, dict):
                    raw_handoff.setdefault("language", state.language.value)
                    handoff = ClinicalIntakePayload(**raw_handoff)
                else:
                    handoff = self._build_handoff_payload(state)
                state.completed = True
                state.messages.append({"role": "assistant", "content": reply})
                return reply, True, handoff
            state.messages.append({"role": "assistant", "content": reply})
            return reply, False, None

        # Deterministic offline OPQRST progression
        has_core_fields = (
            state.pain_scale is not None and state.duration_hours is not None
        )
        if state.turn_count >= 3 and has_core_fields or state.turn_count >= 4:
            state.completed = True
            handoff = self._build_handoff_payload(state)
            reply = (
                "Thank you. I have enough context to run your clinical triage assessment "
                "and prepare safe first-aid guidance."
            )
            state.messages.append({"role": "assistant", "content": reply})
            return reply, True, handoff

        if state.turn_count == 1:
            reply = (
                "I have noted your symptoms. To help narrow this down: "
                "1) How long ago did this start (in hours or days)? "
                "2) On a scale of 1 to 10, how severe is the pain or discomfort?"
            )
        else:
            reply = (
                "Got it. Before I run the triage check, could you confirm the patient's "
                "age group (infant/child, adult, or elderly), any known allergies, and "
                "whether the patient is pregnant or nursing?"
            )
        state.messages.append({"role": "assistant", "content": reply})
        return reply, False, None
