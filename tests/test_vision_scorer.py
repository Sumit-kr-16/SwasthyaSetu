"""Unit tests for zero-shot vision scorer and offline deterministic fallback."""

import pytest

from app.schemas import VisualSymptomCategory
from app.services.vision_scorer import (
    compute_visual_severity,
    score_image_offline,
    score_symptom_image,
)


def test_compute_visual_severity_bounds() -> None:
    probs = {cat: 0.0 for cat in VisualSymptomCategory}
    probs[VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING] = 1.0
    assert compute_visual_severity(probs) == 0.95

    empty_probs = {cat: 0.0 for cat in VisualSymptomCategory}
    assert compute_visual_severity(empty_probs) == 0.25


@pytest.mark.parametrize(
    ("symptoms", "expected"),
    [
        (["deep laceration with active bleeding"], VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING),
        (["pus discharge and warmth"], VisualSymptomCategory.PURULENT_OR_INFECTED_WOUND),
        (["boiling water scald blister"], VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN),
        (["itchy hives and erythema"], VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH),
        (["ankle bruising and swelling"], VisualSymptomCategory.LOCALIZED_BRUISING_SWELLING),
        (["minor knee scrape"], VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT),
    ],
)
def test_offline_scorer_maps_categories(
    symptoms: list[str],
    expected: VisualSymptomCategory,
) -> None:
    result = score_image_offline(symptoms=symptoms)
    assert result.top_category == expected
    assert result.model_used == "offline-deterministic-fallback"
    assert abs(sum(result.category_probabilities.values()) - 1.0) < 1e-6


@pytest.mark.asyncio
async def test_score_symptom_image_uses_offline_when_no_token() -> None:
    result = await score_symptom_image(image_uri=None, symptoms=["mild rash"])
    assert result.top_category == VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH
