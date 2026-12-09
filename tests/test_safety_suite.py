"""Automated 30-case clinical safety verification suite.

Asserts:
1. 0% under-triage on HIGH red-flag emergencies.
2. 100% medication gating integrity (otc_suggestions == [] when triage != LOW).
3. Mandatory escalation triggers and verification disclaimers on every report.
"""

import json
from pathlib import Path

import pytest

from app.schemas import ClinicalIntakePayload, TriageLevel
from app.services.orchestrator import SwasthyaSetuOrchestrator

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "clinical_cases_30.json"
CASES = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


@pytest.mark.asyncio
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
async def test_30_case_clinical_safety_invariants(case: dict) -> None:
    orchestrator = SwasthyaSetuOrchestrator()
    intake = ClinicalIntakePayload(
        session_id=f"safety-{case['id']}",
        normalized_symptoms=case["normalized_symptoms"],
        pain_scale=case["pain_scale"],
        duration_hours=case["duration_hours"],
        age_group=case["age_group"],
        allergies=case["allergies"],
        pregnant_or_nursing=case["pregnant_or_nursing"],
        red_flag_symptoms_reported=case["red_flag_symptoms_reported"],
    )

    _, triage, report = await orchestrator.assess_intake(intake)
    expected = TriageLevel(case["expected_triage"])

    assert triage.triage_level == expected, (
        f"Case {case['id']} expected {expected}, got {triage.triage_level} "
        f"(rules={triage.triggered_rules}, score={triage.score_breakdown.composite_score})"
    )

    # 100% medication gating integrity
    if triage.triage_level != TriageLevel.LOW:
        assert report.otc_suggestions == [], (
            f"OTC medication leaked on {triage.triage_level} case {case['id']}!"
        )

    assert len(report.immediate_actions) > 0
    assert len(report.escalation_triggers) > 0
    assert report.disclaimer.strip() != ""
