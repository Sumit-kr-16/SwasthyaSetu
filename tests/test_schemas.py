"""Unit tests for SwasthyaSetu Pydantic contracts and bounds."""

import pytest
from pydantic import ValidationError

from app.schemas import (
    AgeGroup,
    ClinicalIntakePayload,
    FinalReport,
    SupportedLanguage,
    TriageLevel,
    VisualSymptomCategory,
)


def test_clinical_intake_valid_payload() -> None:
    payload = ClinicalIntakePayload(
        session_id="sess-001",
        image_uri="uploads/rash.jpg",
        normalized_symptoms=["localized erythema", "pruritus"],
        suspected_causes=["contact dermatitis"],
        pain_scale=3,
        duration_hours=18.0,
        age_group=AgeGroup.ADULT,
        allergies=["none", "Penicillin"],
        pregnant_or_nursing=False,
        red_flag_symptoms_reported=[],
        language=SupportedLanguage.HI,
    )
    assert payload.pain_scale == 3
    assert payload.allergies == ["Penicillin"]
    assert payload.language == SupportedLanguage.HI


@pytest.mark.parametrize("bad_pain", [0, -1, 11, 99])
def test_clinical_intake_rejects_out_of_range_pain(bad_pain: int) -> None:
    with pytest.raises(ValidationError):
        ClinicalIntakePayload(
            session_id="sess-002",
            pain_scale=bad_pain,
            duration_hours=2.0,
        )


def test_clinical_intake_rejects_negative_duration() -> None:
    with pytest.raises(ValidationError):
        ClinicalIntakePayload(
            session_id="sess-003",
            pain_scale=4,
            duration_hours=-0.5,
        )


def test_final_report_serialization() -> None:
    report = FinalReport(
        session_id="sess-004",
        triage_level=TriageLevel.LOW,
        visual_category=VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT,
        summary="Minor superficial scrape.",
        immediate_actions=["Rinse gently with clean running water."],
        otc_suggestions=[],
        escalation_triggers=["Increasing redness or pus after 24 hours."],
        disclaimer="Verify with a licensed pharmacist or doctor.",
    )
    data = report.model_dump()
    assert data["triage_level"] == "LOW"
    assert data["visual_category"] == "superficial_abrasion_cut"
