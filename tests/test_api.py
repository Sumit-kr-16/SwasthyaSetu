"""End-to-end FastAPI integration tests."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_and_logo_endpoints() -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    logo = client.get("/logo.png")
    assert logo.status_code == 200
    assert logo.headers["content-type"] == "image/png"

    ui_root = client.get("/")
    assert ui_root.status_code == 200
    assert "SwasthyaSetu" in ui_root.text

    css = client.get("/static/styles.css")
    assert css.status_code == 200

    js = client.get("/static/app.js")
    assert js.status_code == 200


def test_session_and_multi_turn_chat_flow() -> None:
    start = client.post("/api/v1/session/start", json={"language": "en"})
    assert start.status_code == 200
    session_id = start.json()["session_id"]

    t1 = client.post(
        "/api/v1/chat/turn",
        json={
            "session_id": session_id,
            "message": "I have a minor scrape on my knee.",
            "language": "en",
        },
    )
    assert t1.status_code == 200
    assert t1.json()["intake_complete"] is False

    t2 = client.post(
        "/api/v1/chat/turn",
        json={
            "session_id": session_id,
            "message": "Started 2 hours ago, pain is 2/10.",
            "language": "en",
        },
    )
    assert t2.status_code == 200
    assert t2.json()["intake_complete"] is False

    t3 = client.post(
        "/api/v1/chat/turn",
        json={
            "session_id": session_id,
            "message": "Adult, no allergies, not pregnant.",
            "language": "en",
        },
    )
    assert t3.status_code == 200
    body = t3.json()
    assert body["intake_complete"] is True
    assert body["final_report"]["triage_level"] == "LOW"
    assert len(body["final_report"]["immediate_actions"]) > 0
    assert len(body["final_report"]["otc_suggestions"]) > 0


def test_direct_triage_assess_high_blocks_otc() -> None:
    resp = client.post(
        "/api/v1/triage/assess",
        json={
            "session_id": "api-high-1",
            "normalized_symptoms": ["deep laceration with active bleeding"],
            "pain_scale": 9,
            "duration_hours": 0.5,
            "age_group": "adult",
            "allergies": [],
            "pregnant_or_nursing": False,
            "red_flag_symptoms_reported": ["uncontrolled bleeding"],
            "language": "en",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["triage"]["triage_level"] == "HIGH"
    assert data["report"]["otc_suggestions"] == []


def test_image_upload_validation_rejects_invalid_mime() -> None:
    resp = client.post(
        "/api/v1/upload/image",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400


def test_image_upload_accepts_valid_png() -> None:
    resp = client.post(
        "/api/v1/upload/image",
        files={"file": ("rash.png", b"\x89PNG\r\n\x1a\nfakepng", "image/png")},
    )
    assert resp.status_code == 200
    assert resp.json()["size_bytes"] > 0


def test_nlp_tts_endpoint_returns_valid_schema() -> None:
    resp = client.post(
        "/api/v1/nlp/tts",
        json={"text": "Wash the wound gently with clean water.", "language": "en"},
    )
    assert resp.status_code == 200
    assert "audio_base64" in resp.json()
