"""Bilingual regional medical term preservation glossary for Indian languages."""

from __future__ import annotations

import re

REGIONAL_SYMPTOM_GLOSSARY: dict[str, str] = {
    # Hindi / Devanagari & common transliterated symptom terms
    "chakatte": "hives / localized rash",
    "चक्कते": "hives / localized rash",
    "khujli": "itching / pruritus",
    "खुजली": "itching / pruritus",
    "jalan": "burning sensation",
    "जलन": "burning sensation",
    "sujan": "swelling",
    "सूजन": "swelling",
    "ghav": "wound / cut",
    "घाव": "wound / cut",
    "khoon": "bleeding",
    "खून": "bleeding",
    "faphola": "blister",
    "फफोला": "blister",
    "mawad": "pus discharge",
    "मवाद": "pus discharge",
    "bukhar": "fever",
    "बुखार": "fever",
    "dard": "pain",
    "दर्द": "pain",
    "chot": "bruise / injury",
    "चोट": "bruise / injury",
    "saans": "breathing",
    # Kannada / Tamil / Telugu / Marathi / Bengali common terms
    "oota": "swelling",
    "uri": "burning sensation",
    "raktapravaha": "active bleeding",
    "veekam": "swelling",
    "arippu": "itching / pruritus",
    "vapu": "swelling",
    "manta": "burning sensation",
    "khaj": "itching / pruritus",
    "chulkani": "itching / pruritus",
    "foshka": "blister",
}


def preserve_medical_terms(text: str) -> str:
    """Annotate or normalize known regional symptom terms into standardized English."""
    normalized = text
    for regional, clinical in REGIONAL_SYMPTOM_GLOSSARY.items():
        if regional.isascii():
            pattern = re.compile(rf"\b{re.escape(regional)}\b", re.IGNORECASE)
            if pattern.search(normalized):
                normalized = pattern.sub(f"{clinical}", normalized)
        else:
            if regional in normalized:
                normalized = normalized.replace(regional, f" {clinical} ")
    return " ".join(normalized.split())
