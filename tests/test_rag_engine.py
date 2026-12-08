"""Unit and integration tests for the triage-gated RAG engine."""

from pathlib import Path

from app.schemas import (
    AgeGroup,
    ClinicalIntakePayload,
    ScoreBreakdown,
    TriageLevel,
    TriageResult,
    VisualSymptomCategory,
)
from app.services.rag_engine import RAGEngine


def _make_triage(
    level: TriageLevel,
    category: VisualSymptomCategory,
) -> TriageResult:
    return TriageResult(
        triage_level=level,
        visual_category=category,
        tier1_override_triggered=(level == TriageLevel.HIGH),
        triggered_rules=["test-rule"],
        score_breakdown=ScoreBreakdown(
            pain_component=0.2,
            duration_component=0.1,
            visual_component=0.2,
            age_component=0.2,
            composite_score=0.2 if level == TriageLevel.LOW else 0.8,
        ),
    )


def test_high_triage_blocks_all_otc_suggestions(tmp_path: Path) -> None:
    engine = RAGEngine(index_dir=tmp_path / "idx")
    intake = ClinicalIntakePayload(
        session_id="rag-high",
        normalized_symptoms=["deep laceration with active bleeding"],
        pain_scale=9,
        duration_hours=0.5,
    )
    triage = _make_triage(
        TriageLevel.HIGH,
        VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING,
    )
    report = engine.generate_report(intake, triage)
    assert report.otc_suggestions == []
    assert len(report.immediate_actions) > 0
    assert "EMERGENCY" in report.disclaimer


def test_mid_triage_blocks_all_otc_suggestions(tmp_path: Path) -> None:
    engine = RAGEngine(index_dir=tmp_path / "idx")
    intake = ClinicalIntakePayload(
        session_id="rag-mid",
        normalized_symptoms=["painful burn with blisters"],
        pain_scale=5,
        duration_hours=12.0,
    )
    triage = _make_triage(
        TriageLevel.MID,
        VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN,
    )
    report = engine.generate_report(intake, triage)
    assert report.otc_suggestions == []
    assert len(report.immediate_actions) > 0
    assert len(report.escalation_triggers) > 0
    assert "pharmacist" in report.disclaimer.lower()


def test_low_triage_returns_otc_and_filters_contraindications(tmp_path: Path) -> None:
    engine = RAGEngine(index_dir=tmp_path / "idx")
    intake = ClinicalIntakePayload(
        session_id="rag-low-preg",
        normalized_symptoms=["mild itchy rash"],
        pain_scale=2,
        duration_hours=6.0,
        pregnant_or_nursing=True,
        allergies=["hydrocortisone"],
    )
    triage = _make_triage(
        TriageLevel.LOW,
        VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH,
    )
    report = engine.generate_report(intake, triage)
    returned_names = [s.ingredient.lower() for s in report.otc_suggestions]
    assert not any("hydrocortisone" in name for name in returned_names)
    assert not any("cetirizine" in name for name in returned_names)
    assert len(report.escalation_triggers) > 0


def test_low_triage_adult_no_allergies_receives_safe_otc(tmp_path: Path) -> None:
    engine = RAGEngine(index_dir=tmp_path / "idx")
    intake = ClinicalIntakePayload(
        session_id="rag-low-ok",
        normalized_symptoms=["minor superficial scrape"],
        pain_scale=2,
        duration_hours=2.0,
        age_group=AgeGroup.ADULT,
    )
    triage = _make_triage(
        TriageLevel.LOW,
        VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT,
    )
    report = engine.generate_report(intake, triage)
    assert len(report.otc_suggestions) > 0
    assert len(report.immediate_actions) > 0
