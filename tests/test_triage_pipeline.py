"""Integration tests for the unified vision + triage assessment pipeline."""

import pytest

from app.schemas import AgeGroup, ClinicalIntakePayload, TriageLevel, VisualSymptomCategory
from app.services.triage_engine import assess_case


@pytest.mark.asyncio
async def test_assess_case_low_rash() -> None:
    intake = ClinicalIntakePayload(
        session_id="pipe-low",
        normalized_symptoms=["mild itchy rash on forearm"],
        pain_scale=2,
        duration_hours=6.0,
        age_group=AgeGroup.ADULT,
    )
    vision, triage = await assess_case(intake)
    assert vision.top_category == VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH
    assert triage.triage_level == TriageLevel.LOW


@pytest.mark.asyncio
async def test_assess_case_high_deep_bleeding() -> None:
    intake = ClinicalIntakePayload(
        session_id="pipe-high",
        normalized_symptoms=["deep laceration with active bleeding on hand"],
        pain_scale=6,
        duration_hours=0.5,
        age_group=AgeGroup.ADULT,
    )
    vision, triage = await assess_case(intake)
    assert vision.top_category == VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING
    assert triage.triage_level == TriageLevel.HIGH
    assert triage.tier1_override_triggered is True
