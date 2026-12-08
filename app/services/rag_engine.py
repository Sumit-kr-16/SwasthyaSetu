"""Triage-gated First-Aid & OTC Retrieval-Augmented Generation (RAG) Engine."""

from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

from sklearn.metrics.pairwise import cosine_similarity

from app.config import get_settings
from app.schemas import (
    ClinicalIntakePayload,
    FinalReport,
    OTCSuggestion,
    TriageLevel,
    TriageResult,
    VisualSymptomCategory,
)
from knowledge_base.build_index import DEFAULT_INDEX_DIR, KnowledgeChunk, build_index

_LOW_MID_DISCLAIMER = (
    "Safety Notice: Verify any first-aid or over-the-counter option with a licensed "
    "pharmacist or physician before use, especially if symptoms worsen or do not improve."
)
_HIGH_DISCLAIMER = (
    "EMERGENCY NOTICE: This assessment indicates a potentially urgent condition. "
    "Seek immediate emergency medical care (call local emergency services or go to the "
    "nearest emergency room). Do not delay care to take over-the-counter medications."
)


class RAGEngine:
    """Retrieves verified first-aid protocols and strictly triage-gated OTC options."""

    def __init__(self, index_dir: Path | None = None) -> None:
        settings = get_settings()
        self.index_dir = index_dir or settings.knowledge_index_dir or DEFAULT_INDEX_DIR
        self._chunks: list[KnowledgeChunk] = []
        self._vectorizer: Any = None
        self._matrix: Any = None

    def _ensure_loaded(self) -> None:
        if self._chunks and self._vectorizer is not None:
            return
        chunks_path = self.index_dir / "chunks.json"
        vec_path = self.index_dir / "tfidf_index.pkl"
        if not chunks_path.exists() or not vec_path.exists():
            build_index(output_dir=self.index_dir)

        raw_chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        self._chunks = [KnowledgeChunk(**item) for item in raw_chunks]
        with vec_path.open("rb") as fh:
            data = pickle.load(fh)
        self._vectorizer = data["vectorizer"]
        self._matrix = data["matrix"]

    def retrieve(
        self,
        query: str,
        source_type: str,
        category: VisualSymptomCategory | None = None,
        top_k: int = 3,
    ) -> list[KnowledgeChunk]:
        """Retrieve ranked knowledge chunks filtered by source_type and optional category."""
        self._ensure_loaded()
        query_vec = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self._matrix).flatten()

        ranked_indices = scores.argsort()[::-1]
        results: list[KnowledgeChunk] = []
        for idx in ranked_indices:
            chunk = self._chunks[int(idx)]
            if chunk.source_type != source_type:
                continue
            if category is not None and chunk.categories:
                if category.value not in chunk.categories:
                    continue
            results.append(chunk)
            if len(results) >= top_k:
                break
        return results

    @staticmethod
    def _is_otc_safe_for_patient(
        chunk: KnowledgeChunk,
        intake: ClinicalIntakePayload,
    ) -> bool:
        """Filter OTC monograph against patient allergies, age group, and pregnancy."""
        patient_allergies = {a.strip().lower() for a in intake.allergies}
        if any(
            allergen in pa or pa in allergen
            for allergen in chunk.avoid_allergies
            for pa in patient_allergies
        ):
            return False
        if intake.pregnant_or_nursing and chunk.avoid_pregnant_or_nursing:
            return False
        if intake.age_group.value in chunk.avoid_age_groups:
            return False
        return True

    def generate_report(
        self,
        intake: ClinicalIntakePayload,
        triage: TriageResult,
    ) -> FinalReport:
        """Build a strictly triage-gated FinalReport from retrieved medical guidance."""
        query = " ".join(
            [
                triage.visual_category.value.replace("_", " "),
                *intake.normalized_symptoms,
                *intake.suspected_causes,
            ]
        )
        first_aid_chunks = self.retrieve(
            query=query,
            source_type="first_aid",
            category=triage.visual_category,
            top_k=2,
        )

        immediate_actions: list[str] = []
        escalation_triggers: list[str] = []
        sources: list[str] = []

        for chunk in first_aid_chunks:
            sources.append(f"{chunk.title} ({chunk.source})")
            for sec_name, lines in chunk.sections.items():
                lower_sec = sec_name.lower()
                if "escalation" in lower_sec:
                    escalation_triggers.extend(lines)
                else:
                    immediate_actions.extend(lines)

        otc_suggestions: list[OTCSuggestion] = []
        if triage.triage_level == TriageLevel.HIGH:
            summary = (
                "Urgent/High-risk presentation detected. Immediate emergency medical "
                "attention is recommended."
            )
            if not escalation_triggers:
                escalation_triggers.append(
                    "Go to the nearest emergency department or call emergency services immediately."
                )
            disclaimer = _HIGH_DISCLAIMER
        elif triage.triage_level == TriageLevel.MID:
            summary = (
                "Moderate presentation. Please arrange a clinic or physician evaluation "
                "within 12 to 24 hours."
            )
            escalation_triggers.append(
                "Seek immediate emergency care if pain escalates severely, fever develops, "
                "or redness/swelling spreads rapidly."
            )
            disclaimer = _LOW_MID_DISCLAIMER
        else:
            summary = (
                "Low-risk presentation suitable for home first aid and conservative relief."
            )
            otc_chunks = self.retrieve(
                query=query,
                source_type="otc_monograph",
                category=triage.visual_category,
                top_k=3,
            )
            for chunk in otc_chunks:
                if not self._is_otc_safe_for_patient(chunk, intake):
                    continue
                sources.append(f"{chunk.title} ({chunk.source})")
                otc_suggestions.append(
                    OTCSuggestion(
                        ingredient=chunk.title,
                        use_case=" ".join(chunk.sections.get("Use Case", [])),
                        guidance=" ".join(chunk.sections.get("Guidance", [])),
                        contraindication_notes=" ".join(
                            chunk.sections.get("Contraindications", [])
                        ),
                        source=chunk.source,
                    )
                )
            if not escalation_triggers:
                escalation_triggers.append(
                    "Seek medical care if symptoms worsen, fail to improve within 48 hours, "
                    "or show pus, warmth, or fever."
                )
            disclaimer = _LOW_MID_DISCLAIMER

        return FinalReport(
            session_id=intake.session_id,
            triage_level=triage.triage_level,
            visual_category=triage.visual_category,
            summary=summary,
            immediate_actions=immediate_actions,
            otc_suggestions=otc_suggestions,
            escalation_triggers=escalation_triggers,
            disclaimer=disclaimer,
            language=intake.language,
            sources=list(dict.fromkeys(sources)),
        )
