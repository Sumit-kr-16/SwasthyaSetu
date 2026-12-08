"""Knowledge base parser, chunker, and TF-IDF vector index builder."""

from __future__ import annotations

import json
import pickle
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer

KB_ROOT = Path(__file__).resolve().parent
DEFAULT_INDEX_DIR = KB_ROOT / "index"


@dataclass
class KnowledgeChunk:
    """Structured document chunk with clinical gating metadata."""

    chunk_id: str
    title: str
    source_type: str  # "first_aid" | "otc_monograph"
    source: str
    categories: list[str]
    triage_gate: str  # "ALL" | "LOW_ONLY"
    avoid_allergies: list[str]
    avoid_pregnant_or_nursing: bool
    avoid_age_groups: list[str]
    sections: dict[str, list[str]]
    text: str


def _parse_csv(raw: str) -> list[str]:
    items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    return [item for item in items if item != "none"]


def parse_markdown_document(path: Path, source_type: str) -> KnowledgeChunk:
    """Parse a structured knowledge-base markdown file into a KnowledgeChunk."""
    lines = path.read_text(encoding="utf-8").splitlines()
    title = path.stem.replace("_", " ").title()
    meta: dict[str, str] = {}
    sections: dict[str, list[str]] = {}
    current_section: str | None = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("# ") and title == path.stem.replace("_", " ").title():
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            current_section = line[3:].strip()
            sections.setdefault(current_section, [])
            continue
        if current_section is None and ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip().lower()] = val.strip()
            continue
        if current_section is not None:
            cleaned = line.lstrip("- ").strip()
            if len(cleaned) > 2 and cleaned[0].isdigit() and cleaned[1] == ".":
                cleaned = cleaned[2:].strip()
            sections[current_section].append(cleaned)

    raw_categories = meta.get("categories") or meta.get("category", "")
    categories = _parse_csv(raw_categories)

    return KnowledgeChunk(
        chunk_id=f"{source_type}:{path.stem}",
        title=title,
        source_type=source_type,
        source=meta.get("source", "Verified Clinical Guideline"),
        categories=categories,
        triage_gate=meta.get("triage_gate", "ALL").upper(),
        avoid_allergies=_parse_csv(meta.get("avoid_allergies", "")),
        avoid_pregnant_or_nursing=meta.get("avoid_pregnant_or_nursing", "false").lower()
        == "true",
        avoid_age_groups=_parse_csv(meta.get("avoid_age_groups", "")),
        sections=sections,
        text="\n".join(
            [title, *[f"{sec}: {' '.join(items)}" for sec, items in sections.items()]]
        ),
    )


def load_all_chunks(kb_root: Path = KB_ROOT) -> list[KnowledgeChunk]:
    """Load and parse all first-aid protocols and OTC monographs."""
    chunks: list[KnowledgeChunk] = []
    first_aid_dir = kb_root / "red_cross_first_aid"
    otc_dir = kb_root / "openfda_otc_monographs"

    for md_path in sorted(first_aid_dir.glob("*.md")):
        chunks.append(parse_markdown_document(md_path, source_type="first_aid"))
    for md_path in sorted(otc_dir.glob("*.md")):
        chunks.append(parse_markdown_document(md_path, source_type="otc_monograph"))

    return chunks


def build_index(
    kb_root: Path = KB_ROOT,
    output_dir: Path = DEFAULT_INDEX_DIR,
) -> dict[str, Any]:
    """Build TF-IDF vector index and persist chunks + vectorizer to disk."""
    chunks = load_all_chunks(kb_root)
    output_dir.mkdir(parents=True, exist_ok=True)

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform([c.text for c in chunks])

    chunks_path = output_dir / "chunks.json"
    chunks_path.write_text(
        json.dumps([asdict(c) for c in chunks], indent=2),
        encoding="utf-8",
    )

    vectorizer_path = output_dir / "tfidf_index.pkl"
    with vectorizer_path.open("wb") as fh:
        pickle.dump({"vectorizer": vectorizer, "matrix": matrix}, fh)

    return {
        "total_chunks": len(chunks),
        "first_aid_count": sum(1 for c in chunks if c.source_type == "first_aid"),
        "otc_count": sum(1 for c in chunks if c.source_type == "otc_monograph"),
        "output_dir": str(output_dir),
    }


if __name__ == "__main__":
    summary = build_index()
    print(json.dumps(summary, indent=2))
