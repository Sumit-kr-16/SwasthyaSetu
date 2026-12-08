"""Unit tests for medical term glossary preservation and NLP Gateway."""

import pytest

from app.schemas import FinalReport, SupportedLanguage, TriageLevel, VisualSymptomCategory
from app.services.medical_glossary import preserve_medical_terms
from app.services.nlp_gateway import NLPGateway


def test_glossary_preserves_regional_clinical_terms() -> None:
    raw = "Patient has chakatte with khujli and mild sujan on arm."
    normalized = preserve_medical_terms(raw)
    assert "hives / localized rash" in normalized
    assert "itching / pruritus" in normalized
    assert "swelling" in normalized


def test_glossary_handles_devanagari_terms() -> None:
    raw = "हाथ पर जलन और फफोला है"
    normalized = preserve_medical_terms(raw)
    assert "burning sensation" in normalized
    assert "blister" in normalized


@pytest.mark.asyncio
async def test_nlp_gateway_offline_translation_and_localization() -> None:
    gateway = NLPGateway()
    translated = await gateway.translate_to_english(
        "chakatte aur jalan", SupportedLanguage.HI
    )
    assert "hives / localized rash" in translated
    assert "burning sensation" in translated

    report = FinalReport(
        session_id="nlp-1",
        triage_level=TriageLevel.LOW,
        visual_category=VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH,
        summary="Mild contact rash.",
        immediate_actions=["Wash gently with lukewarm water."],
        escalation_triggers=["Seek care if swelling spreads."],
        disclaimer="Verify with a pharmacist.",
    )
    localized = await gateway.localize_report(report, SupportedLanguage.HI)
    assert localized.language == SupportedLanguage.HI
    assert localized.summary == "Mild contact rash."
