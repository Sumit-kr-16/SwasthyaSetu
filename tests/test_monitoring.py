"""Tests for Monitoring medical document vault and medicine reminders."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.schemas import MedicineReminderCreate
from app.services.monitoring_store import MonitoringStore


def test_monitoring_store_documents_and_reminders(tmp_path: Path) -> None:
    store = MonitoringStore(data_dir=tmp_path)

    doc = store.save_document(
        title="Blood Panel",
        category="lab_report",
        filename="cbc.pdf",
        content_type="application/pdf",
        content=b"%PDF-1.4 fake",
    )
    assert len(store.list_documents()) == 1
    found = store.get_document_path(doc.id)
    assert found is not None and found[1].exists()
    assert store.delete_document(doc.id) is True
    assert store.list_documents() == []

    rem = store.create_reminder(
        MedicineReminderCreate(
            medication_name="Paracetamol (Acetaminophen)",
            dose="500 mg tablet",
            timing="08:30",
            frequency="Twice daily",
            description="After breakfast",
        )
    )
    assert rem.enabled is True
    toggled = store.toggle_reminder(rem.id)
    assert toggled is not None and toggled.enabled is False
    assert store.delete_reminder(rem.id) is True


def test_monitoring_api_presets_and_reminder_crud() -> None:
    client = TestClient(app)
    presets = client.get("/api/v1/monitoring/medications/presets")
    assert presets.status_code == 200
    assert len(presets.json()) >= 5

    created = client.post(
        "/api/v1/monitoring/reminders",
        json={
            "medication_name": "Cetirizine",
            "dose": "10 mg tablet",
            "timing": "21:00",
            "frequency": "Once daily",
            "description": "Before sleep",
        },
    )
    assert created.status_code == 200
    rem_id = created.json()["id"]

    toggled = client.post(f"/api/v1/monitoring/reminders/{rem_id}/toggle")
    assert toggled.status_code == 200
    assert toggled.json()["enabled"] is False

    deleted = client.delete(f"/api/v1/monitoring/reminders/{rem_id}")
    assert deleted.status_code == 200
