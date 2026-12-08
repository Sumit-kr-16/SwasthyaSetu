"""Core Pydantic data contracts and clinical enums for SwasthyaSetu."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class TriageLevel(str, Enum):
    """Deterministic urgency classification tiers."""

    LOW = "LOW"
    MID = "MID"
    HIGH = "HIGH"


class AgeGroup(str, Enum):
    """Patient age vulnerability bracket."""

    INFANT_CHILD = "infant_child"
    ADULT = "adult"
    ELDERLY = "elderly"


class VisualSymptomCategory(str, Enum):
    """Standardized clinical visual anchors for MedSigLIP-448 zero-shot scoring."""

    SUPERFICIAL_ABRASION_CUT = "superficial_abrasion_cut"
    THERMAL_OR_CHEMICAL_BURN = "thermal_or_chemical_burn"
    ALLERGIC_OR_INFECTIOUS_RASH = "allergic_or_infectious_rash"
    DEEP_LACERATION_ACTIVE_BLEEDING = "deep_laceration_active_bleeding"
    LOCALIZED_BRUISING_SWELLING = "localized_bruising_swelling"
    PURULENT_OR_INFECTED_WOUND = "purulent_or_infected_wound"


class SupportedLanguage(str, Enum):
    """MVP supported input/output languages."""

    EN = "en"
    HI = "hi"
    KN = "kn"
    TA = "ta"
    TE = "te"
    MR = "mr"
    BN = "bn"
    GU = "gu"
    ML = "ml"


class ClinicalIntakePayload(BaseModel):
    """Structured handoff payload emitted by Chat VLM to the Triage Engine."""

    session_id: str = Field(..., min_length=1, description="Unique session identifier.")
    image_uri: Optional[str] = Field(
        default=None,
        description="Optional URI or local path to the uploaded symptom image.",
    )
    normalized_symptoms: list[str] = Field(
        default_factory=list,
        description="Standardized English clinical symptom terms.",
    )
    suspected_causes: list[str] = Field(
        default_factory=list,
        description="Candidate causes narrowed during OPQRST interview.",
    )
    pain_scale: int = Field(
        ...,
        ge=1,
        le=10,
        description="Self-reported pain/discomfort severity on a 1-10 scale.",
    )
    duration_hours: float = Field(
        ...,
        ge=0.0,
        description="Elapsed symptom duration in hours.",
    )
    age_group: AgeGroup = Field(
        default=AgeGroup.ADULT,
        description="Patient age bracket for risk weighting and OTC filtering.",
    )
    allergies: list[str] = Field(
        default_factory=list,
        description="Reported drug or substance allergies.",
    )
    pregnant_or_nursing: bool = Field(
        default=False,
        description="Whether the patient is pregnant or nursing.",
    )
    red_flag_symptoms_reported: list[str] = Field(
        default_factory=list,
        description="Any critical red-flag symptoms surfaced during intake.",
    )
    language: SupportedLanguage = Field(
        default=SupportedLanguage.EN,
        description="User's preferred conversation language.",
    )

    @field_validator("allergies", mode="before")
    @classmethod
    def _normalize_allergies(cls, value: list[str] | None) -> list[str]:
        if not value:
            return []
        cleaned = [item.strip() for item in value if item and item.strip().lower() != "none"]
        return cleaned
