"""Multilingual NLP Gateway for ASR, NMT, glossary preservation, and TTS."""

from __future__ import annotations

import base64
from typing import Optional

import httpx

from app.config import get_settings
from app.schemas import FinalReport, SupportedLanguage
from app.services.medical_glossary import preserve_medical_terms

SARVAM_LANGUAGE_CODES: dict[SupportedLanguage, str] = {
    SupportedLanguage.EN: "en-IN",
    SupportedLanguage.HI: "hi-IN",
    SupportedLanguage.KN: "kn-IN",
    SupportedLanguage.TA: "ta-IN",
    SupportedLanguage.TE: "te-IN",
    SupportedLanguage.MR: "mr-IN",
    SupportedLanguage.BN: "bn-IN",
    SupportedLanguage.GU: "gu-IN",
    SupportedLanguage.ML: "ml-IN",
}


class NLPGateway:
    """Handles Speech-to-Text, Translation (to/from English), and optional TTS."""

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
        if settings.offline_mode or not settings.sarvam_api_key:
            return glossary_normalized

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
        if settings.offline_mode or not settings.sarvam_api_key:
            return text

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
                return resp.json().get("translated_text") or text
        except httpx.HTTPError:
            return text

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language: SupportedLanguage,
    ) -> str:
        """Transcribe uploaded audio via Sarvam Saarika API (or offline placeholder)."""
        settings = get_settings()
        if settings.offline_mode or not settings.sarvam_api_key:
            return "[Offline ASR] Audio received; please review or type symptom details."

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
        """Back-translate FinalReport user-facing fields into the target language."""
        if target_lang == SupportedLanguage.EN:
            return report

        localized = report.model_copy(deep=True)
        localized.summary = await self.translate_from_english(report.summary, target_lang)
        localized.immediate_actions = [
            await self.translate_from_english(step, target_lang)
            for step in report.immediate_actions
        ]
        localized.escalation_triggers = [
            await self.translate_from_english(trig, target_lang)
            for trig in report.escalation_triggers
        ]
        localized.disclaimer = await self.translate_from_english(
            report.disclaimer, target_lang
        )
        localized.language = target_lang
        return localized
