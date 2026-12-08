"""Zero-shot medical visual symptom scorer using google/medsiglip-448."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Optional

import httpx

from app.config import get_settings
from app.schemas import VisionScoreResult, VisualSymptomCategory

CLINICAL_VISUAL_ANCHORS: dict[VisualSymptomCategory, str] = {
    VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT: (
        "superficial skin abrasion, minor scrape, or shallow cut without active heavy bleeding"
    ),
    VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN: (
        "thermal burn, scald, blistering, or chemical burn on skin"
    ),
    VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH: (
        "localized erythematous rash, hives, contact dermatitis, or allergic skin eruption"
    ),
    VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING: (
        "deep open laceration wound with active bleeding requiring urgent medical care"
    ),
    VisualSymptomCategory.LOCALIZED_BRUISING_SWELLING: (
        "localized contusion, skin bruising, hematoma, or blunt soft-tissue swelling"
    ),
    VisualSymptomCategory.PURULENT_OR_INFECTED_WOUND: (
        "purulent infected wound with pus discharge, warmth, and spreading redness"
    ),
}

_CATEGORY_SEVERITY_WEIGHTS: dict[VisualSymptomCategory, float] = {
    VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT: 0.20,
    VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH: 0.30,
    VisualSymptomCategory.LOCALIZED_BRUISING_SWELLING: 0.35,
    VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN: 0.65,
    VisualSymptomCategory.PURULENT_OR_INFECTED_WOUND: 0.75,
    VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING: 0.95,
}


def compute_visual_severity(
    probabilities: dict[VisualSymptomCategory, float],
) -> float:
    """Compute calibrated 0.0-1.0 visual severity from category probabilities."""
    total = sum(probabilities.values())
    if total <= 0:
        return 0.25
    weighted = sum(
        (prob / total) * _CATEGORY_SEVERITY_WEIGHTS[cat]
        for cat, prob in probabilities.items()
    )
    return round(min(max(weighted, 0.0), 1.0), 4)


async def score_image_hf(
    image_path: Path,
    hf_token: str,
    model_id: str = "google/medsiglip-448",
) -> VisionScoreResult:
    """Query Hugging Face Inference API for zero-shot image classification."""
    image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    anchor_to_cat = {anchor: cat for cat, anchor in CLINICAL_VISUAL_ANCHORS.items()}
    payload = {
        "inputs": image_b64,
        "parameters": {"candidate_labels": list(anchor_to_cat.keys())},
    }
    headers = {"Authorization": f"Bearer {hf_token}"}
    url = f"https://api-inference.huggingface.co/models/{model_id}"

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        items = response.json()

    probs: dict[VisualSymptomCategory, float] = {
        cat: 0.0 for cat in VisualSymptomCategory
    }
    for entry in items:
        cat = anchor_to_cat.get(entry.get("label", ""))
        if cat is not None:
            probs[cat] = float(entry.get("score", 0.0))

    top_cat = max(probs, key=lambda c: probs[c])
    return VisionScoreResult(
        top_category=top_cat,
        category_probabilities=probs,
        visual_severity_score=compute_visual_severity(probs),
        model_used=model_id,
    )
