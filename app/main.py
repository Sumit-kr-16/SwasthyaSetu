"""FastAPI application entrypoint for SwasthyaSetu."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import get_settings
from app.schemas import (
    ChatTurnRequest,
    ChatTurnResponse,
    ClinicalIntakePayload,
    FinalReport,
    SupportedLanguage,
    TriageResult,
    VisionScoreResult,
)
from app.services.orchestrator import orchestrator

BASE_DIR = Path(__file__).resolve().parent.parent
UI_STATIC_DIR = BASE_DIR / "ui" / "static"
UPLOAD_DIR = BASE_DIR / "tmp" / "uploads"
ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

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
