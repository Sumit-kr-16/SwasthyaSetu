"""Unit tests for sequential local GPU model loading and VRAM release."""

from app.services.local_model_manager import release_gpu_memory


def test_release_gpu_memory_safe_without_torch() -> None:
    """Verify VRAM release helper runs cleanly whether or not torch is installed."""
    release_gpu_memory()
