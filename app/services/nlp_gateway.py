"""Multilingual NLP Gateway for ASR, NMT, glossary preservation, and TTS."""

from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
from typing import Optional

import httpx

from app.config import get_settings
from app.schemas import FinalReport, SupportedLanguage
from app.services.medical_glossary import preserve_medical_terms

SARVAM_LANGUAGE_CODES: dict[SupportedLanguage, str] = {
    SupportedLanguage.EN: "en-IN",
    SupportedLanguage.HI: "hi-IN",
    SupportedLanguage.HINGLISH: "hi-IN",
    SupportedLanguage.KN: "kn-IN",
    SupportedLanguage.TA: "ta-IN",
    SupportedLanguage.TE: "te-IN",
    SupportedLanguage.MR: "mr-IN",
    SupportedLanguage.BN: "bn-IN",
    SupportedLanguage.GU: "gu-IN",
    SupportedLanguage.ML: "ml-IN",
}


_GEMINI_LANGUAGE_NAMES: dict[SupportedLanguage, str] = {
    SupportedLanguage.EN: "English",
    SupportedLanguage.HI: "Hindi (Devanagari script)",
    SupportedLanguage.HINGLISH: "natural Hinglish (conversational Hindi written in Roman/English script)",
    SupportedLanguage.KN: "Kannada",
    SupportedLanguage.TA: "Tamil",
    SupportedLanguage.TE: "Telugu",
    SupportedLanguage.MR: "Marathi (Devanagari script)",
    SupportedLanguage.BN: "Bengali",
    SupportedLanguage.GU: "Gujarati",
    SupportedLanguage.ML: "Malayalam",
}


def _gemini_lang_label(lang: SupportedLanguage) -> str:
    return _GEMINI_LANGUAGE_NAMES.get(lang, lang.value)


class NLPGateway:
    """Handles Speech-to-Text, Translation (to/from English), and optional TTS."""

    def __init__(self) -> None:
        self._http_client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(timeout=25.0)
        return self._http_client

    async def _gemini_generate(
        self,
        parts: list[dict],
        json_mode: bool = False,
    ) -> Optional[str]:
        """Call Gemini API for lightweight audio transcription or translation."""
        settings = get_settings()
        if settings.offline_mode or not settings.gemini_api_key:
            return None
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
        )
        body: dict = {"contents": [{"parts": parts}]}
        if json_mode:
            body["generationConfig"] = {"responseMimeType": "application/json"}
        for attempt in range(2):
            try:
                client = self._get_client()
                resp = await client.post(url, json=body)
                resp.raise_for_status()
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
            except (httpx.HTTPError, KeyError, IndexError):
                if attempt == 0:
                    await asyncio.sleep(0.3)
                    continue
                return None
        return None

    async def translate_to_english(
        self,
        text: str,
        source_lang: SupportedLanguage,
    ) -> str:
        """Translate regional text to normalized English with glossary preservation."""
        glossary_normalized = preserve_medical_terms(text)
        if source_lang == SupportedLanguage.EN:
            return glossary_normalized

        settings = get_settings()
        if settings.offline_mode:
            return glossary_normalized

        if settings.sarvam_api_key:
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        "https://api.sarvam.ai/translate",
                        headers={"api-subscription-key": settings.sarvam_api_key},
                        json={
                            "input": glossary_normalized,
                            "source_language_code": SARVAM_LANGUAGE_CODES[source_lang],
                            "target_language_code": "en-IN",
                            "model": "mayura:v1",
                        },
                    )
                    resp.raise_for_status()
                    translated = resp.json().get("translated_text")
                    if translated:
                        return preserve_medical_terms(translated)
            except httpx.HTTPError:
                pass

        if settings.gemini_api_key:
            translated = await self._gemini_generate(
                [
                    {
                        "text": (
                            f"Translate the following {_gemini_lang_label(source_lang)} medical symptom text "
                            "to clear, accurate English. Output ONLY the translated text:\n\n"
                            f"{glossary_normalized}"
                        )
                    }
                ]
            )
            if translated:
                return preserve_medical_terms(translated)

        return glossary_normalized

    async def translate_from_english(
        self,
        text: str,
        target_lang: SupportedLanguage,
    ) -> str:
        """Translate English clinical guidance back to the user's preferred language."""
        if target_lang == SupportedLanguage.EN or not text.strip():
            return text

        settings = get_settings()
        if settings.offline_mode:
            return text

        if settings.sarvam_api_key:
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(
                        "https://api.sarvam.ai/translate",
                        headers={"api-subscription-key": settings.sarvam_api_key},
                        json={
                            "input": text,
                            "source_language_code": "en-IN",
                            "target_language_code": SARVAM_LANGUAGE_CODES[target_lang],
                            "model": "mayura:v1",
                        },
                    )
                    resp.raise_for_status()
                    translated = resp.json().get("translated_text")
                    if translated:
                        return translated
            except httpx.HTTPError:
                pass

        if settings.gemini_api_key:
            translated = await self._gemini_generate(
                [
                    {
                        "text": (
                            f"Translate the following English medical first-aid guidance into "
                            f"{_gemini_lang_label(target_lang)} by meaning, using natural, "
                            f"everyday clinical terms in that language (never literal word-for-word "
                            f"transliteration). Output ONLY the translated text:\n\n{text}"
                        )
                    }
                ]
            )
            if translated:
                return translated

        return text

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language: SupportedLanguage,
    ) -> str:
        """Transcribe uploaded audio via Sarvam Saarika API or Gemini multimodal audio."""
        settings = get_settings()
        if settings.offline_mode:
            return "[Offline ASR] Audio received; please review or type symptom details."

        if settings.local_gpu_mode:
            try:
                from app.services.local_model_manager import (
                    get_gpu_lock,
                    run_whisper_local,
                )

                whisper_lang = "hi" if language == SupportedLanguage.HINGLISH else language.value
                async with get_gpu_lock():
                    transcript = await asyncio.to_thread(
                        run_whisper_local,
                        audio_bytes,
                        filename,
                        whisper_lang,
                        settings.whisper_model_size,
                        settings.local_models_dir,
                    )
                if transcript:
                    return transcript
            except Exception:
                pass

        if settings.sarvam_api_key:
            try:
                async with httpx.AsyncClient(timeout=25.0) as client:
                    files = {"file": (filename, audio_bytes, "audio/wav")}
                    data = {
                        "model": "saarika:v2",
                        "language_code": SARVAM_LANGUAGE_CODES[language],
                    }
                    resp = await client.post(
                        "https://api.sarvam.ai/speech-to-text",
                        headers={"api-subscription-key": settings.sarvam_api_key},
                        data=data,
                        files=files,
                    )
                    resp.raise_for_status()
                    return resp.json().get("transcript", "").strip()
            except httpx.HTTPError:
                pass

        if settings.gemini_api_key:
            mime_type, _ = mimetypes.guess_type(filename)
            audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
            transcript = await self._gemini_generate(
                [
                    {
                        "text": (
                            f"Transcribe this spoken audio accurately in {language.value} "
                            "(or English if spoken in English). Return ONLY the transcript text."
                        )
                    },
                    {
                        "inline_data": {
                            "mime_type": mime_type or "audio/webm",
                            "data": audio_b64,
                        }
                    },
                ]
            )
            if transcript:
                return transcript

        return "[ASR unavailable] Please enter your symptom description in text."

    async def synthesize_speech(
        self,
        text: str,
        language: SupportedLanguage,
    ) -> Optional[str]:
        """Optional TTS via Sarvam Bulbul returning base64 WAV audio."""
        settings = get_settings()
        if settings.offline_mode or not settings.sarvam_api_key or not text.strip():
            return None

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    headers={"api-subscription-key": settings.sarvam_api_key},
                    json={
                        "inputs": [text[:500]],
                        "target_language_code": SARVAM_LANGUAGE_CODES[language],
                        "model": "bulbul:v1",
                    },
                )
                resp.raise_for_status()
                audios = resp.json().get("audios") or []
                return audios[0] if audios else None
        except (httpx.HTTPError, IndexError):
            return None

    async def localize_report(
        self,
        report: FinalReport,
        target_lang: SupportedLanguage,
    ) -> FinalReport:
        """Back-translate FinalReport user-facing fields in a single fast batch."""
        if target_lang == SupportedLanguage.EN:
            return report

        localized = report.model_copy(deep=True)
        flat_texts: list[str] = [
            report.summary,
            *report.immediate_actions,
            *report.escalation_triggers,
            report.disclaimer,
        ]
        for otc in report.otc_suggestions:
            flat_texts.extend(
                [otc.use_case, otc.guidance, otc.contraindication_notes]
            )

        translated = await self.translate_batch(flat_texts, target_lang)
        if len(translated) != len(flat_texts):
            localized.language = target_lang
            return localized

        idx = 0
        localized.summary = translated[idx]
        idx += 1

        n_act = len(report.immediate_actions)
        localized.immediate_actions = translated[idx : idx + n_act]
        idx += n_act

        n_esc = len(report.escalation_triggers)
        localized.escalation_triggers = translated[idx : idx + n_esc]
        idx += n_esc

        localized.disclaimer = translated[idx]
        idx += 1

        for otc in localized.otc_suggestions:
            otc.use_case = translated[idx]
            otc.guidance = translated[idx + 1]
            otc.contraindication_notes = translated[idx + 2]
            idx += 3

        localized.language = target_lang
        return localized

    async def translate_batch(
        self,
        texts: list[str],
        target_lang: SupportedLanguage,
    ) -> list[str]:
        """Translate a list of strings in one single batched Gemini request."""
        if not texts:
            return []
        settings = get_settings()
        if settings.offline_mode or (
            not settings.sarvam_api_key and not settings.gemini_api_key
        ):
            return texts

        if settings.gemini_api_key and not settings.sarvam_api_key:
            raw = await self._gemini_generate(
                [
                    {
                        "text": (
                            f"Translate each string in the following JSON array into "
                            f"{_gemini_lang_label(target_lang)} by meaning, using natural "
                            f"medical and everyday terms (never literal word-for-word "
                            f"transliteration). Return ONLY a JSON array of the exact same "
                            f"length ({len(texts)}):\n\n{json.dumps(texts, ensure_ascii=False)}"
                        )
                    }
                ],
                json_mode=True,
            )
            if raw:
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list) and len(parsed) == len(texts):
                        return [str(item) for item in parsed]
                except json.JSONDecodeError:
                    pass

        return list(
            await asyncio.gather(
                *(self.translate_from_english(t, target_lang) for t in texts)
            )
        )
