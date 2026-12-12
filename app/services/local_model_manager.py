"""Sequential local GPU model runner for 6 GB VRAM laptops (load -> infer -> unload).

Ensures only one heavy model occupies CUDA VRAM at a time via an asyncio lock and
explicitly deleting model references + calling gc.collect() + torch.cuda.empty_cache().
"""

from __future__ import annotations

import asyncio
import gc
import tempfile
from pathlib import Path
from typing import Optional

_GPU_LOCK: Optional[asyncio.Lock] = None


def get_gpu_lock() -> asyncio.Lock:
    """Return a singleton asyncio lock to serialize GPU model execution."""
    global _GPU_LOCK
    if _GPU_LOCK is None:
        _GPU_LOCK = asyncio.Lock()
    return _GPU_LOCK


def release_gpu_memory() -> None:
    """Force garbage collection and release cached CUDA VRAM."""
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except ImportError:
        pass


def resolve_medsiglip_source(
    model_id: str = "google/medsiglip-448",
    models_dir: Path = Path("models"),
) -> str:
    """Prefer local models/medsiglip-448 folder if populated, else HF model ID."""
    local_dir = models_dir / "medsiglip-448"
    if (local_dir / "config.json").is_file():
        return str(local_dir)
    return model_id


def run_medsiglip_local(
    image_path: Path,
    candidate_labels: list[str],
    model_id: str = "google/medsiglip-448",
    hf_token: Optional[str] = None,
    models_dir: Path = Path("models"),
) -> dict[str, float]:
    """Load MedSigLIP-448, score image against clinical anchors, then unload VRAM."""
    import torch
    from PIL import Image
    from transformers import AutoModel, AutoProcessor

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    source = resolve_medsiglip_source(model_id=model_id, models_dir=models_dir)
    cache_dir = str(models_dir / "hf_cache")
    (models_dir / "hf_cache").mkdir(parents=True, exist_ok=True)

    processor = None
    model = None
    try:
        processor = AutoProcessor.from_pretrained(
            source,
            token=hf_token or None,
            cache_dir=cache_dir,
        )
        model = AutoModel.from_pretrained(
            source,
            torch_dtype=dtype,
            token=hf_token or None,
            cache_dir=cache_dir,
        ).to(device)
        model.eval()

        image = Image.open(image_path).convert("RGB")
        inputs = processor(
            text=candidate_labels,
            images=image,
            padding="max_length",
            return_tensors="pt",
        ).to(device)

        with torch.no_grad():
            outputs = model(**inputs)
            probs = torch.softmax(outputs.logits_per_image[0], dim=-1).tolist()

        return {
            label: float(score) for label, score in zip(candidate_labels, probs)
        }
    finally:
        del model
        del processor
        release_gpu_memory()


def resolve_whisper_source(
    model_size: str = "small",
    models_dir: Path = Path("models"),
) -> str:
    """Prefer local models/whisper-<size> folder if populated, else model size name."""
    local_dir = models_dir / f"whisper-{model_size}"
    if (local_dir / "model.bin").is_file():
        return str(local_dir)
    return model_size


def run_whisper_local(
    audio_bytes: bytes,
    filename: str,
    language_code: str = "en",
    model_size: str = "small",
    models_dir: Path = Path("models"),
) -> str:
    """Load faster-whisper, transcribe audio, then unload VRAM."""
    from faster_whisper import WhisperModel

    try:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        device = "cpu"

    compute_type = "float16" if device == "cuda" else "int8"
    suffix = Path(filename).suffix or ".webm"
    source = resolve_whisper_source(model_size=model_size, models_dir=models_dir)
    download_root = str(models_dir / "whisper_cache")
    (models_dir / "whisper_cache").mkdir(parents=True, exist_ok=True)

    model = None
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        model = WhisperModel(
            source,
            device=device,
            compute_type=compute_type,
            download_root=download_root,
        )
        segments, _ = model.transcribe(
            str(tmp_path),
            language=None if language_code == "auto" else language_code,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        del model
        release_gpu_memory()
