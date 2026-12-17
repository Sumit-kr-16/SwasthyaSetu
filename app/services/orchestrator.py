"""Deterministic session store and end-to-end clinical pipeline orchestrator."""

from __future__ import annotations

import uuid
from typing import Optional

from app.schemas import (
    ChatTurnResponse,
    ClinicalIntakePayload,
    FinalReport,
    SupportedLanguage,
    TriageResult,
    VisionScoreResult,
)
from app.services.chat_vlm import ChatSessionState, ChatVLMService
from app.services.nlp_gateway import NLPGateway
from app.services.rag_engine import RAGEngine
from app.services.triage_engine import assess_case

_ENGLISH_FALLBACK_PREFIXES = (
    "Thank you for sharing those details.",
    "Thank you. I have enough context",
    "I have noted your symptoms.",
    "Got it. Before I run the triage check",
)


def _needs_chat_translation(text: str, lang: SupportedLanguage) -> bool:
    """Return True when a chat reply still needs translation into target lang."""
    if lang == SupportedLanguage.EN or not text.strip():
        return False
    if text.startswith(_ENGLISH_FALLBACK_PREFIXES):
        return True
    if lang != SupportedLanguage.HINGLISH and all(ord(ch) < 128 for ch in text):
        return True
    return False


class SwasthyaSetuOrchestrator:
    """Coordinates NLP Gateway, Chat VLM, Vision Scorer, Triage Engine, and RAG Engine."""

    def __init__(self) -> None:
        self.sessions: dict[str, ChatSessionState] = {}
        self.nlp = NLPGateway()
        self.vlm = ChatVLMService()
        self.rag = RAGEngine()

    def start_session(
        self,
        language: SupportedLanguage = SupportedLanguage.EN,
    ) -> ChatSessionState:
        """Create and store a fresh intake session."""
        session_id = str(uuid.uuid4())
        state = ChatSessionState(session_id=session_id, language=language)
        self.sessions[session_id] = state
        return state

    def get_or_create_session(
        self,
        session_id: str,
        language: SupportedLanguage = SupportedLanguage.EN,
    ) -> ChatSessionState:
        """Retrieve an existing session or initialize one with the given ID."""
        if session_id not in self.sessions:
            self.sessions[session_id] = ChatSessionState(
                session_id=session_id,
                language=language,
            )
        else:
            self.sessions[session_id].language = language
        return self.sessions[session_id]

    async def assess_intake(
        self,
        intake: ClinicalIntakePayload,
    ) -> tuple[VisionScoreResult, TriageResult, FinalReport]:
        """Run isolated vision + triage + triage-gated RAG + localization."""
        vision, triage = await assess_case(intake)
        english_report = self.rag.generate_report(intake=intake, triage=triage)
        localized_report = await self.nlp.localize_report(
            report=english_report,
            target_lang=intake.language,
        )
        return vision, triage, localized_report

    async def handle_chat_turn(
        self,
        session_id: str,
        message: str,
        language: SupportedLanguage = SupportedLanguage.EN,
        image_uri: Optional[str] = None,
    ) -> ChatTurnResponse:
        """Process a single multilingual OPQRST turn and run triage once complete."""
        state = self.get_or_create_session(session_id=session_id, language=language)
        english_msg = await self.nlp.translate_to_english(message, source_lang=language)

        reply_raw, complete, handoff = await self.vlm.process_turn(
            state=state,
            user_message=english_msg,
            image_uri=image_uri,
        )
        if _needs_chat_translation(reply_raw, language):
            reply_localized = await self.nlp.translate_from_english(
                reply_raw, target_lang=language
            )
        else:
            reply_localized = reply_raw

        triage_result: Optional[TriageResult] = None
        final_report: Optional[FinalReport] = None
        if complete and handoff is not None:
            _, triage_result, final_report = await self.assess_intake(handoff)

        return ChatTurnResponse(
            session_id=session_id,
            turn_number=state.turn_count,
            assistant_message=reply_localized,
            intake_complete=complete,
            handoff_payload=handoff,
            triage_result=triage_result,
            final_report=final_report,
        )


orchestrator = SwasthyaSetuOrchestrator()
