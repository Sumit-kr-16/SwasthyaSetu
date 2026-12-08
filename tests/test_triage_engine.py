"""Unit tests for the deterministic Classification & Triage Engine."""

from app.schemas import (
    AgeGroup,
    ClinicalIntakePayload,
    TriageLevel,
    VisionScoreResult,
    VisualSymptomCategory,
)
from app.services.triage_engine import evaluate_triage


def _make_vision(
    category: VisualSymptomCategory = VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT,
    severity: float = 0.20,
    deep_bleeding_prob: float = 0.05,
) -> VisionScoreResult:
    probs = {cat: 0.05 for cat in VisualSymptomCategory}
    probs[category] = 0.75
    probs[VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING] = deep_bleeding_prob
    return VisionScoreResult(
        top_category=category,
        category_probabilities=probs,
        visual_severity_score=severity,
    )


def test_tier1_severe_pain_forces_high() -> None:
    intake = ClinicalIntakePayload(
        session_id="t1-pain",
        pain_scale=8,
        duration_hours=1.0,
        age_group=AgeGroup.ADULT,
    )
    result = evaluate_triage(intake, _make_vision(severity=0.1))
    assert result.triage_level == TriageLevel.HIGH
    assert result.tier1_override_triggered is True
    assert any("pain_scale_severe" in r for r in result.triggered_rules)


def test_tier1_deep_bleeding_prob_forces_high() -> None:
    intake = ClinicalIntakePayload(
        session_id="t1-bleed",
        pain_scale=4,
        duration_hours=0.5,
    )
    vision = _make_vision(
        category=VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING,
        severity=0.85,
        deep_bleeding_prob=0.65,
    )
    result = evaluate_triage(intake, vision)
    assert result.triage_level == TriageLevel.HIGH
    assert result.tier1_override_triggered is True
    assert any("deep_laceration_active_bleeding" in r for r in result.triggered_rules)


def test_tier1_infant_burn_forces_high() -> None:
    intake = ClinicalIntakePayload(
        session_id="t1-infant",
        pain_scale=3,
        duration_hours=1.0,
        age_group=AgeGroup.INFANT_CHILD,
        normalized_symptoms=["small scald on forearm"],
    )
    vision = _make_vision(
        category=VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN,
        severity=0.40,
    )
    result = evaluate_triage(intake, vision)
    assert result.triage_level == TriageLevel.HIGH
    assert result.tier1_override_triggered is True
    assert any("infant_child_high_risk" in r for r in result.triggered_rules)


def test_tier1_red_flag_keyword_forces_high() -> None:
    intake = ClinicalIntakePayload(
        session_id="t1-kw",
        pain_scale=2,
        duration_hours=2.0,
        red_flag_symptoms_reported=["facial swelling and difficulty breathing"],
    )
    result = evaluate_triage(intake, _make_vision(severity=0.15))
    assert result.triage_level == TriageLevel.HIGH
    assert result.tier1_override_triggered is True
    assert any("facial swelling" in r for r in result.triggered_rules)


def test_tier2_low_triage() -> None:
    intake = ClinicalIntakePayload(
        session_id="t2-low",
        pain_scale=2,
        duration_hours=6.0,
        age_group=AgeGroup.ADULT,
    )
    result = evaluate_triage(intake, _make_vision(severity=0.20))
    assert result.triage_level == TriageLevel.LOW
    assert result.tier1_override_triggered is False
    assert result.score_breakdown.composite_score < 0.35


def test_tier2_mid_triage() -> None:
    intake = ClinicalIntakePayload(
        session_id="t2-mid",
        pain_scale=5,
        duration_hours=36.0,
        age_group=AgeGroup.ADULT,
    )
    result = evaluate_triage(intake, _make_vision(severity=0.55))
    assert result.triage_level == TriageLevel.MID
    assert result.tier1_override_triggered is False
    assert 0.35 <= result.score_breakdown.composite_score < 0.70


def test_tier2_high_without_tier1_override() -> None:
    intake = ClinicalIntakePayload(
        session_id="t2-high",
        pain_scale=7,
        duration_hours=72.0,
        age_group=AgeGroup.ELDERLY,
    )
    result = evaluate_triage(
        intake,
        _make_vision(
            category=VisualSymptomCategory.PURULENT_OR_INFECTED_WOUND,
            severity=0.90,
        ),
    )
    assert result.triage_level == TriageLevel.HIGH
    assert result.tier1_override_triggered is False
    assert result.score_breakdown.composite_score >= 0.70
