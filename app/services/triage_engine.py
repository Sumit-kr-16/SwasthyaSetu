"""Isolated deterministic Classification & Triage Engine (Non-LLM).

Guarantees auditable, reproducible safety decisions decoupled from the chat VLM.
"""

from __future__ import annotations

from app.schemas import (
    AgeGroup,
    ClinicalIntakePayload,
    ScoreBreakdown,
    TriageLevel,
    TriageResult,
    VisionScoreResult,
    VisualSymptomCategory,
)

RED_FLAG_KEYWORDS: tuple[str, ...] = (
    "chest pain",
    "difficulty breathing",
    "shortness of breath",
    "facial swelling",
    "tongue swelling",
    "facial/tongue swelling",
    "uncontrolled bleeding",
    "fainting",
    "charred skin",
    "spreading red streaks",
    "high fever",
)

_INFANT_HIGH_RISK_TERMS: tuple[str, ...] = (
    "fever",
    "burn",
    "deep wound",
    "laceration",
    "bleeding",
)


def check_tier1_red_flags(
    intake: ClinicalIntakePayload,
    vision: VisionScoreResult,
) -> list[str]:
    """Return all triggered Tier-1 hard red-flag rules forcing immediate HIGH triage."""
    triggered: list[str] = []

    if intake.pain_scale >= 8:
        triggered.append(f"tier1:pain_scale_severe ({intake.pain_scale}/10 >= 8)")

    deep_bleeding_prob = vision.category_probabilities.get(
        VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING,
        0.0,
    )
    if deep_bleeding_prob > 0.60:
        triggered.append(
            f"tier1:deep_laceration_active_bleeding ({deep_bleeding_prob:.2f} > 0.60)"
        )

    combined_history = " ".join(
        [
            *intake.normalized_symptoms,
            *intake.suspected_causes,
            *intake.red_flag_symptoms_reported,
        ]
    ).lower()

    if intake.age_group == AgeGroup.INFANT_CHILD:
        is_burn_visual = (
            vision.top_category == VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN
        )
        is_deep_visual = (
            vision.top_category
            == VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING
        )
        has_infant_risk_term = any(
            term in combined_history for term in _INFANT_HIGH_RISK_TERMS
        )
        if is_burn_visual or is_deep_visual or has_infant_risk_term:
            triggered.append(
                "tier1:infant_child_high_risk (fever, burn, or deep wound)"
            )

    for keyword in RED_FLAG_KEYWORDS:
        if keyword in combined_history:
            triggered.append(f"tier1:red_flag_keyword ({keyword})")

    return triggered
