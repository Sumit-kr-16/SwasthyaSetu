"""JSON + local file persistence for Monitoring documents and medicine reminders."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.schemas import (
    MedicalDocumentRecord,
    MedicineReminderCreate,
    MedicineReminderRecord,
)

DEFAULT_DATA_DIR = Path("data/monitoring")


class MonitoringStore:
    """Stores medical documents and medication reminders on local disk."""

    def __init__(self, data_dir: Path = DEFAULT_DATA_DIR) -> None:
        self.data_dir = data_dir
        self.files_dir = self.data_dir / "files"
        self.docs_index = self.data_dir / "documents.json"
        self.reminders_index = self.data_dir / "reminders.json"

    def _ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)

    def _read_json(self, path: Path) -> list[dict]:
        if not path.exists():
            return []
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []

    def _write_json(self, path: Path, items: list[dict]) -> None:
        self._ensure_dirs()
        path.write_text(json.dumps(items, indent=2), encoding="utf-8")

    # --- Medical Documents ---

    def list_documents(self) -> list[MedicalDocumentRecord]:
        return [MedicalDocumentRecord(**item) for item in self._read_json(self.docs_index)]

    def save_document(
        self,
        title: str,
        category: str,
        filename: str,
        content_type: str,
        content: bytes,
    ) -> MedicalDocumentRecord:
        self._ensure_dirs()
        doc_id = uuid.uuid4().hex[:12]
        ext = Path(filename).suffix.lower() or ".bin"
        stored_name = f"{doc_id}{ext}"
        dest = self.files_dir / stored_name
        dest.write_bytes(content)

        record = MedicalDocumentRecord(
            id=doc_id,
            title=title.strip() or filename,
            category=category.strip() or "general",
            filename=filename,
            content_type=content_type,
            size_bytes=len(content),
            file_url=f"/api/v1/monitoring/documents/{doc_id}/file",
            uploaded_at=datetime.now(timezone.utc).isoformat(),
        )
        items = self._read_json(self.docs_index)
        items.insert(0, record.model_dump())
        self._write_json(self.docs_index, items)
        return record

    def get_document_path(self, doc_id: str) -> Optional[tuple[MedicalDocumentRecord, Path]]:
        for doc in self.list_documents():
            if doc.id == doc_id:
                ext = Path(doc.filename).suffix.lower() or ".bin"
                path = self.files_dir / f"{doc.id}{ext}"
                if path.exists():
                    return doc, path
        return None

    def delete_document(self, doc_id: str) -> bool:
        items = self._read_json(self.docs_index)
        remaining = [item for item in items if item.get("id") != doc_id]
        if len(remaining) == len(items):
            return False
        for item in items:
            if item.get("id") == doc_id:
                ext = Path(item.get("filename", "")).suffix.lower() or ".bin"
                (self.files_dir / f"{doc_id}{ext}").unlink(missing_ok=True)
        self._write_json(self.docs_index, remaining)
        return True

    # --- Medicine Reminders ---

    def list_reminders(self) -> list[MedicineReminderRecord]:
        return [
            MedicineReminderRecord(**item)
            for item in self._read_json(self.reminders_index)
        ]

    def create_reminder(self, payload: MedicineReminderCreate) -> MedicineReminderRecord:
        record = MedicineReminderRecord(
            id=uuid.uuid4().hex[:12],
            medication_name=payload.medication_name.strip(),
            dose=payload.dose.strip(),
            timing=payload.timing,
            frequency=payload.frequency.strip(),
            description=payload.description.strip(),
            image_uri=payload.image_uri,
            enabled=True,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        items = self._read_json(self.reminders_index)
        items.insert(0, record.model_dump())
        self._write_json(self.reminders_index, items)
        return record

    def toggle_reminder(self, reminder_id: str) -> Optional[MedicineReminderRecord]:
        items = self._read_json(self.reminders_index)
        updated: Optional[MedicineReminderRecord] = None
        for item in items:
            if item.get("id") == reminder_id:
                item["enabled"] = not bool(item.get("enabled", True))
                updated = MedicineReminderRecord(**item)
                break
        if updated is not None:
            self._write_json(self.reminders_index, items)
        return updated

    def delete_reminder(self, reminder_id: str) -> bool:
        items = self._read_json(self.reminders_index)
        remaining = [item for item in items if item.get("id") != reminder_id]
        if len(remaining) == len(items):
            return False
        self._write_json(self.reminders_index, remaining)
        return True


monitoring_store = MonitoringStore()
