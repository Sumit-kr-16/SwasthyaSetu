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


_AGE_VULNERABILITY_WEIGHTS: dict[AgeGroup, float] = {
    AgeGroup.ADULT: 0.20,
    AgeGroup.ELDERLY: 0.70,
    AgeGroup.INFANT_CHILD: 0.85,
}


def compute_tier2_score(
    intake: ClinicalIntakePayload,
    vision: VisionScoreResult,
) -> ScoreBreakdown:
    """Compute weighted Tier-2 composite risk score in [0.0, 1.0].

    Weights per MVP spec:
    - pain_scale: 40%
    - duration_hours progression factor: 20%
    - visual severity score: 25%
    - age_group vulnerability weight: 15%
    """
    pain_norm = min(max((intake.pain_scale - 1) / 9.0, 0.0), 1.0)
    # Progression saturates at 72 hours (3 days) for acute symptom escalation.
    duration_norm = min(max(intake.duration_hours / 72.0, 0.0), 1.0)
    visual_norm = min(max(vision.visual_severity_score, 0.0), 1.0)
    age_norm = _AGE_VULNERABILITY_WEIGHTS[intake.age_group]

    composite = (
        0.40 * pain_norm
        + 0.20 * duration_norm
        + 0.25 * visual_norm
        + 0.15 * age_norm
    )
    composite = round(min(max(composite, 0.0), 1.0), 4)

    return ScoreBreakdown(
        pain_component=round(pain_norm, 4),
        duration_component=round(duration_norm, 4),
        visual_component=round(visual_norm, 4),
        age_component=round(age_norm, 4),
        composite_score=composite,
    )


def evaluate_triage(
    intake: ClinicalIntakePayload,
    vision: VisionScoreResult,
) -> TriageResult:
    """Evaluate deterministic triage tier from intake payload and vision scores."""
    tier1_rules = check_tier1_red_flags(intake, vision)
    breakdown = compute_tier2_score(intake, vision)

    if tier1_rules:
        return TriageResult(
            triage_level=TriageLevel.HIGH,
            visual_category=vision.top_category,
            tier1_override_triggered=True,
            triggered_rules=tier1_rules,
            score_breakdown=breakdown,
        )

    score = breakdown.composite_score
    if score >= 0.70:
        level = TriageLevel.HIGH
        tier2_rule = f"tier2:composite_high ({score:.4f} >= 0.70)"
    elif score >= 0.35:
        level = TriageLevel.MID
        tier2_rule = f"tier2:composite_mid (0.35 <= {score:.4f} < 0.70)"
    else:
        level = TriageLevel.LOW
        tier2_rule = f"tier2:composite_low ({score:.4f} < 0.35)"

    return TriageResult(
        triage_level=level,
        visual_category=vision.top_category,
        tier1_override_triggered=False,
        triggered_rules=[tier2_rule],
        score_breakdown=breakdown,
    )


async def assess_case(
    intake: ClinicalIntakePayload,
) -> tuple[VisionScoreResult, TriageResult]:
    """Run isolated vision scoring followed by deterministic triage evaluation."""
    from app.services.vision_scorer import score_symptom_image

    vision = await score_symptom_image(
        image_uri=intake.image_uri,
        symptoms=[*intake.normalized_symptoms, *intake.red_flag_symptoms_reported],
    )
    triage = evaluate_triage(intake=intake, vision=vision)
    return vision, triage
