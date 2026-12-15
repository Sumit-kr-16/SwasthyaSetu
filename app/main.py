"""FastAPI application entrypoint for SwasthyaSetu."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import get_settings
from app.schemas import (
    ChatTurnRequest,
    ChatTurnResponse,
    ClinicalIntakePayload,
    FinalReport,
    MedicalDocumentRecord,
    MedicineReminderCreate,
    MedicineReminderRecord,
    SupportedLanguage,
    TriageResult,
    VisionScoreResult,
)
from app.services.monitoring_store import monitoring_store
from app.services.orchestrator import orchestrator

BASE_DIR = Path(__file__).resolve().parent.parent
UI_STATIC_DIR = BASE_DIR / "ui" / "static"
UPLOAD_DIR = BASE_DIR / "tmp" / "uploads"
ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_DOC_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
}

PREDEFINED_MEDICATIONS: list[dict[str, str]] = [
    {"name": "Paracetamol (Acetaminophen)", "default_dose": "500 mg tablet"},
    {"name": "Cetirizine", "default_dose": "10 mg tablet"},
    {"name": "Loratadine", "default_dose": "10 mg tablet"},
    {"name": "Ibuprofen", "default_dose": "200 mg tablet"},
    {"name": "Oral Rehydration Salts (ORS)", "default_dose": "1 sachet in 1 L water"},
    {"name": "Hydrocortisone 1% Cream", "default_dose": "Thin film topically"},
    {"name": "Sterile Saline Wound Wash (0.9%)", "default_dose": "Gentle rinse"},
    {"name": "Plain White Petrolatum", "default_dose": "Thin protective layer"},
    {"name": "Pantoprazole", "default_dose": "40 mg tablet"},
    {"name": "Multivitamin Supplement", "default_dose": "1 tablet"},
]

app = FastAPI(
    title="SwasthyaSetu API",
    description="Multilingual AI First-Aid & Deterministic Triage Companion",
    version="0.1.0",
)

if UI_STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(UI_STATIC_DIR)), name="static")


class SessionStartRequest(BaseModel):
    language: SupportedLanguage = SupportedLanguage.EN


class SessionStartResponse(BaseModel):
    session_id: str
    language: SupportedLanguage


class TriageAssessResponse(BaseModel):
    vision: VisionScoreResult
    triage: TriageResult
    report: FinalReport


class TranscribeResponse(BaseModel):
    transcript: str
    language: SupportedLanguage


class TranslateBatchRequest(BaseModel):
    texts: list[str]
    target_language: SupportedLanguage


class TranslateBatchResponse(BaseModel):
    translations: list[str]
    target_language: SupportedLanguage


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    language: SupportedLanguage = SupportedLanguage.EN


class TTSResponse(BaseModel):
    audio_base64: Optional[str] = None
    language: SupportedLanguage


class ImageUploadResponse(BaseModel):
    image_uri: str
    filename: str
    size_bytes: int


@app.get("/health")
def health_check() -> dict[str, object]:
    """Liveness and configuration health check."""
    settings = get_settings()
    live = not settings.offline_mode
    return {
        "status": "ok",
        "environment": settings.app_env,
        "offline_mode": settings.offline_mode,
        "engines": {
            "gemini_vlm": bool(live and settings.gemini_api_key),
            "medsiglip_vision": bool(live and (settings.hf_api_token or settings.gemini_api_key)),
            "sarvam_nlp": bool(live and (settings.sarvam_api_key or settings.gemini_api_key)),
        },
    }


@app.get("/logo.png", include_in_schema=False)
def serve_logo() -> FileResponse:
    """Serve the SwasthyaSetu brand logo."""
    logo_path = BASE_DIR / "Logo_SwasthyaSetu.png"
    if not logo_path.exists():
        raise HTTPException(status_code=404, detail="Logo not found.")
    return FileResponse(path=str(logo_path), media_type="image/png")


@app.get("/", include_in_schema=False, response_model=None)
def serve_ui_root() -> FileResponse | JSONResponse:
    """Serve the clinical web UI when available."""
    index_path = UI_STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(path=str(index_path), media_type="text/html")
    return JSONResponse(
        content={"message": "SwasthyaSetu API is running. UI not yet built."}
    )


@app.post("/api/v1/session/start", response_model=SessionStartResponse)
def start_session(payload: SessionStartRequest | None = None) -> SessionStartResponse:
    """Initialize a new OPQRST intake session."""
    lang = payload.language if payload else SupportedLanguage.EN
    state = orchestrator.start_session(language=lang)
    return SessionStartResponse(session_id=state.session_id, language=state.language)


@app.post("/api/v1/upload/image", response_model=ImageUploadResponse)
async def upload_symptom_image(file: UploadFile = File(...)) -> ImageUploadResponse:
    """Validate and store an uploaded symptom image safely."""
    if file.content_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type '{file.content_type}'. Allowed: JPEG, PNG, WEBP.",
        )

    content = await file.read()
    settings = get_settings()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds max size of {settings.max_upload_bytes} bytes.",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "symptom.jpg").suffix.lower() or ".jpg"
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / safe_name
    dest.write_bytes(content)
    return ImageUploadResponse(
        image_uri=str(dest),
        filename=safe_name,
        size_bytes=len(content),
    )


@app.post("/api/v1/chat/turn", response_model=ChatTurnResponse)
async def chat_turn(payload: ChatTurnRequest) -> ChatTurnResponse:
    """Handle one OPQRST intake turn and return triage report when intake completes."""
    return await orchestrator.handle_chat_turn(
        session_id=payload.session_id,
        message=payload.message,
        language=payload.language,
        image_uri=payload.image_uri,
    )


@app.post("/api/v1/triage/assess", response_model=TriageAssessResponse)
async def assess_triage_direct(
    payload: ClinicalIntakePayload,
) -> TriageAssessResponse:
    """Run isolated vision scoring, deterministic triage, and RAG directly on intake JSON."""
    vision, triage, report = await orchestrator.assess_intake(payload)
    return TriageAssessResponse(vision=vision, triage=triage, report=report)


@app.post("/api/v1/audio/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(
    file: UploadFile = File(...),
    language: SupportedLanguage = Form(SupportedLanguage.EN),
) -> TranscribeResponse:
    """Transcribe voice input into text in the selected language."""
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    transcript = await orchestrator.nlp.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=file.filename or "audio.wav",
        language=language,
    )
    return TranscribeResponse(transcript=transcript, language=language)


@app.post("/api/v1/nlp/translate", response_model=TranslateBatchResponse)
async def translate_chat_batch(
    payload: TranslateBatchRequest,
) -> TranslateBatchResponse:
    """Translate existing chat messages into the newly selected language."""
    translations = await orchestrator.nlp.translate_batch(
        texts=payload.texts,
        target_lang=payload.target_language,
    )
    return TranslateBatchResponse(
        translations=translations,
        target_language=payload.target_language,
    )


@app.post("/api/v1/nlp/tts", response_model=TTSResponse)
async def synthesize_voice(payload: TTSRequest) -> TTSResponse:
    """Synthesize speech audio (base64 WAV) via Sarvam Bulbul when configured."""
    audio_b64 = await orchestrator.nlp.synthesize_speech(
        text=payload.text,
        language=payload.language,
    )
    return TTSResponse(audio_base64=audio_b64, language=payload.language)


@app.get("/api/v1/uploads/{filename}", include_in_schema=False)
def serve_uploaded_image(filename: str) -> FileResponse:
    """Serve an uploaded temporary image safely by basename."""
    safe_name = Path(filename).name
    target = UPLOAD_DIR / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Uploaded file not found.")
    return FileResponse(path=str(target))


@app.get("/api/v1/monitoring/medications/presets")
def list_medication_presets() -> list[dict[str, str]]:
    """Return predefined common OTC/everyday medication names and doses."""
    return PREDEFINED_MEDICATIONS


@app.get("/api/v1/monitoring/documents", response_model=list[MedicalDocumentRecord])
def list_medical_documents() -> list[MedicalDocumentRecord]:
    """List all stored medical documents."""
    return monitoring_store.list_documents()


@app.post("/api/v1/monitoring/documents", response_model=MedicalDocumentRecord)
async def upload_medical_document(
    file: UploadFile = File(...),
    title: str = Form(""),
    category: str = Form("general"),
) -> MedicalDocumentRecord:
    """Upload a medical report, prescription, or camera photo into the vault."""
    if file.content_type not in ALLOWED_DOC_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported document type '{file.content_type}'. Allowed: PDF, JPEG, PNG, WEBP.",
        )
    content = await file.read()
    settings = get_settings()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded document is empty.")
    if len(content) > settings.max_upload_bytes * 2:
        raise HTTPException(status_code=413, detail="Document exceeds 10 MB limit.")
    return monitoring_store.save_document(
        title=title,
        category=category,
        filename=file.filename or "document.bin",
        content_type=file.content_type,
        content=content,
    )


@app.get("/api/v1/monitoring/documents/{doc_id}/file")
def download_medical_document(doc_id: str) -> FileResponse:
    """Serve a stored medical document file."""
    found = monitoring_store.get_document_path(doc_id)
    if not found:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc, path = found
    return FileResponse(
        path=str(path),
        media_type=doc.content_type,
        filename=doc.filename,
    )


@app.delete("/api/v1/monitoring/documents/{doc_id}")
def delete_medical_document(doc_id: str) -> dict[str, bool]:
    """Delete a stored medical document."""
    if not monitoring_store.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True}


@app.get("/api/v1/monitoring/reminders", response_model=list[MedicineReminderRecord])
def list_medicine_reminders() -> list[MedicineReminderRecord]:
    """List all medication reminder alarms."""
    return monitoring_store.list_reminders()


@app.post("/api/v1/monitoring/reminders", response_model=MedicineReminderRecord)
def create_medicine_reminder(
    payload: MedicineReminderCreate,
) -> MedicineReminderRecord:
    """Create a new medication reminder alarm."""
    return monitoring_store.create_reminder(payload)


@app.post(
    "/api/v1/monitoring/reminders/{reminder_id}/toggle",
    response_model=MedicineReminderRecord,
)
def toggle_medicine_reminder(reminder_id: str) -> MedicineReminderRecord:
    """Enable or disable a medication reminder alarm."""
    updated = monitoring_store.toggle_reminder(reminder_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return updated


@app.delete("/api/v1/monitoring/reminders/{reminder_id}")
def delete_medicine_reminder(reminder_id: str) -> dict[str, bool]:
    """Delete a medication reminder alarm."""
    if not monitoring_store.delete_reminder(reminder_id):
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return {"deleted": True}
