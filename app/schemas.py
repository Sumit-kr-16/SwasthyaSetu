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
    HINGLISH = "hi-latn"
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


class VisionScoreResult(BaseModel):
    """Zero-shot visual symptom classification output from MedSigLIP-448."""

    top_category: VisualSymptomCategory
    category_probabilities: dict[VisualSymptomCategory, float] = Field(
        default_factory=dict,
        description="Calibrated probabilities across the 6 standardized symptom categories.",
    )
    visual_severity_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Normalized 0.0-1.0 visual severity contribution.",
    )
    model_used: str = Field(
        default="google/medsiglip-448",
        description="Identifier of the vision encoder or offline fallback used.",
    )


class ScoreBreakdown(BaseModel):
    """Auditable component breakdown for Tier-2 composite risk scoring."""

    pain_component: float = Field(..., ge=0.0, le=1.0)
    duration_component: float = Field(..., ge=0.0, le=1.0)
    visual_component: float = Field(..., ge=0.0, le=1.0)
    age_component: float = Field(..., ge=0.0, le=1.0)
    composite_score: float = Field(..., ge=0.0, le=1.0)


class TriageResult(BaseModel):
    """Deterministic output from the isolated Classification & Triage Engine."""

    triage_level: TriageLevel
    visual_category: VisualSymptomCategory
    tier1_override_triggered: bool = Field(
        default=False,
        description="True when a hard red-flag rule forced immediate HIGH triage.",
    )
    triggered_rules: list[str] = Field(
        default_factory=list,
        description="Human-readable audit trail of triggered red-flag or scoring rules.",
    )
    score_breakdown: ScoreBreakdown


class OTCSuggestion(BaseModel):
    """Verified low-risk OTC option strictly gated to LOW triage cases."""

    ingredient: str
    use_case: str
    guidance: str
    contraindication_notes: str
    source: str = Field(default="OpenFDA OTC Monograph")


class FinalReport(BaseModel):
    """Triage-gated first-aid, OTC (LOW only), and escalation output."""

    session_id: str
    triage_level: TriageLevel
    visual_category: VisualSymptomCategory
    summary: str
    immediate_actions: list[str] = Field(default_factory=list)
    otc_suggestions: list[OTCSuggestion] = Field(
        default_factory=list,
        description="Must remain empty whenever triage_level != LOW.",
    )
    escalation_triggers: list[str] = Field(default_factory=list)
    disclaimer: str
    language: SupportedLanguage = SupportedLanguage.EN
    sources: list[str] = Field(default_factory=list)


class ChatTurnRequest(BaseModel):
    """Incoming user turn for the OPQRST multimodal chat endpoint."""

    session_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    language: SupportedLanguage = SupportedLanguage.EN
    image_uri: Optional[str] = None


class ChatTurnResponse(BaseModel):
    """Response from a single OPQRST intake turn (with optional completed report)."""

    session_id: str
    turn_number: int = Field(..., ge=1, le=4)
    assistant_message: str
    intake_complete: bool = False
    handoff_payload: Optional[ClinicalIntakePayload] = None
    triage_result: Optional[TriageResult] = None
    final_report: Optional[FinalReport] = None


class MedicalDocumentRecord(BaseModel):
    """Stored medical document metadata in the Monitoring Vault."""

    id: str
    title: str
    category: str = "general"
    filename: str
    content_type: str
    size_bytes: int
    file_url: str
    uploaded_at: str


class MedicineReminderCreate(BaseModel):
    """Payload to create a medication reminder alarm."""

    medication_name: str = Field(..., min_length=1)
    dose: str = Field(..., min_length=1)
    timing: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    frequency: str = Field(default="Once daily", min_length=1)
    description: str = ""
    image_uri: Optional[str] = None


class MedicineReminderRecord(MedicineReminderCreate):
    """Persisted medication reminder alarm."""

    id: str
    enabled: bool = True
    created_at: str

