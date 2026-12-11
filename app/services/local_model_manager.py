"""Sequential local GPU model runner for 6 GB VRAM laptops (load -> infer -> unload).

Ensures only one heavy model occupies CUDA VRAM at a time by explicitly deleting
model references and calling gc.collect() + torch.cuda.empty_cache() after each call.
"""

from __future__ import annotations

import gc
import tempfile
from pathlib import Path
from typing import Optional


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


def run_medsiglip_local(
    image_path: Path,
    candidate_labels: list[str],
    model_id: str = "google/medsiglip-448",
    hf_token: Optional[str] = None,
) -> dict[str, float]:
    """Load MedSigLIP-448, score image against clinical anchors, then unload VRAM."""
    import torch
    from PIL import Image
    from transformers import AutoModel, AutoProcessor

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    processor = None
    model = None
    try:
        processor = AutoProcessor.from_pretrained(model_id, token=hf_token or None)
        model = AutoModel.from_pretrained(
            model_id,
            torch_dtype=dtype,
            token=hf_token or None,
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


def run_whisper_local(
    audio_bytes: bytes,
    filename: str,
    language_code: str = "en",
    model_size: str = "small",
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

    model = None
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        model = WhisperModel(model_size, device=device, compute_type=compute_type)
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
