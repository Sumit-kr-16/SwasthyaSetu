"""Zero-shot medical visual symptom scorer using google/medsiglip-448."""

from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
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
    url = f"https://router.huggingface.co/hf-inference/models/{model_id}"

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


_KEYWORD_CATEGORY_HINTS: tuple[tuple[tuple[str, ...], VisualSymptomCategory], ...] = (
    (
        ("deep", "bleeding", "laceration", "gash", "arterial", "spurting"),
        VisualSymptomCategory.DEEP_LACERATION_ACTIVE_BLEEDING,
    ),
    (
        ("pus", "purulent", "infected", "oozing", "abscess", "warmth"),
        VisualSymptomCategory.PURULENT_OR_INFECTED_WOUND,
    ),
    (
        ("burn", "scald", "blister", "charred", "acid", "chemical"),
        VisualSymptomCategory.THERMAL_OR_CHEMICAL_BURN,
    ),
    (
        ("rash", "hives", "itch", "pruritus", "erythema", "dermatitis", "bite"),
        VisualSymptomCategory.ALLERGIC_OR_INFECTIOUS_RASH,
    ),
    (
        ("bruise", "bruising", "swelling", "hematoma", "sprain", "bump"),
        VisualSymptomCategory.LOCALIZED_BRUISING_SWELLING,
    ),
)


def score_image_offline(
    symptoms: Optional[list[str]] = None,
    image_uri: Optional[str] = None,
) -> VisionScoreResult:
    """Deterministic offline scorer using symptom/filename hints when HF API is unavailable."""
    haystack = " ".join([*(symptoms or []), image_uri or ""]).lower()

    matched = VisualSymptomCategory.SUPERFICIAL_ABRASION_CUT
    for keywords, category in _KEYWORD_CATEGORY_HINTS:
        if any(kw in haystack for kw in keywords):
            matched = category
            break

    probs: dict[VisualSymptomCategory, float] = {
        cat: 0.04 for cat in VisualSymptomCategory
    }
    probs[matched] = 0.80

    return VisionScoreResult(
        top_category=matched,
        category_probabilities=probs,
        visual_severity_score=compute_visual_severity(probs),
        model_used="offline-deterministic-fallback",
    )


async def score_image_gemini_vision(
    image_path: Path,
    gemini_api_key: str,
    model_name: str = "gemini-3.5-flash-lite",
) -> VisionScoreResult:
    """Fallback live zero-shot visual symptom scorer using Gemini multimodal API."""
    mime_type, _ = mimetypes.guess_type(str(image_path))
    image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    categories_list = ", ".join(cat.value for cat in VisualSymptomCategory)
    prompt = (
        "Classify this clinical symptom photo into probabilities across these exact 6 categories: "
        f"{categories_list}. "
        'Return ONLY JSON: {"category_probabilities": {<category>: <float 0..1>}}.'
    )
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent?key={gemini_api_key}"
    )
    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type or "image/jpeg", "data": image_b64}},
                ]
            }
        ],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(url, json=body)
        resp.raise_for_status()
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw)

    raw_probs = parsed.get("category_probabilities", {})
    probs: dict[VisualSymptomCategory, float] = {
        cat: float(raw_probs.get(cat.value, 0.0)) for cat in VisualSymptomCategory
    }
    if sum(probs.values()) <= 0:
        raise ValueError("Empty vision probabilities from Gemini.")
    top_cat = max(probs, key=lambda c: probs[c])
    return VisionScoreResult(
        top_category=top_cat,
        category_probabilities=probs,
        visual_severity_score=compute_visual_severity(probs),
        model_used=f"{model_name}-vision-fallback",
    )


async def score_symptom_image(
    image_uri: Optional[str],
    symptoms: Optional[list[str]] = None,
) -> VisionScoreResult:
    """Score symptom image via local GPU MedSigLIP, HF API, Gemini vision, or offline."""
    settings = get_settings()
    if not settings.offline_mode and image_uri and Path(image_uri).is_file():
        image_path = Path(image_uri)
        if settings.local_gpu_mode:
            try:
                from app.services.local_model_manager import (
                    get_gpu_lock,
                    run_medsiglip_local,
                )

                anchor_to_cat = {
                    anchor: cat for cat, anchor in CLINICAL_VISUAL_ANCHORS.items()
                }
                async with get_gpu_lock():
                    raw_scores = await asyncio.to_thread(
                        run_medsiglip_local,
                        image_path,
                        list(anchor_to_cat.keys()),
                        settings.medsiglip_model_id,
                        settings.hf_api_token or None,
                        settings.local_models_dir,
                    )
                probs = {
                    anchor_to_cat[label]: score
                    for label, score in raw_scores.items()
                    if label in anchor_to_cat
                }
                if probs:
                    top_cat = max(probs, key=lambda c: probs[c])
                    return VisionScoreResult(
                        top_category=top_cat,
                        category_probabilities=probs,
                        visual_severity_score=compute_visual_severity(probs),
                        model_used=f"{settings.medsiglip_model_id}-local-gpu",
                    )
            except Exception:
                pass
        if settings.hf_api_token:
            try:
                return await score_image_hf(
                    image_path=image_path,
                    hf_token=settings.hf_api_token,
                    model_id=settings.medsiglip_model_id,
                )
            except httpx.HTTPError:
                pass
        if settings.gemini_api_key:
            try:
                return await score_image_gemini_vision(
                    image_path=image_path,
                    gemini_api_key=settings.gemini_api_key,
                    model_name=settings.gemini_model,
                )
            except (httpx.HTTPError, KeyError, IndexError, ValueError, json.JSONDecodeError):
                pass

    return score_image_offline(symptoms=symptoms, image_uri=image_uri)
