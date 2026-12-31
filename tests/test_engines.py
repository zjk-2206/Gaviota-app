"""Automated tests for Gaviota's pencil sketch, colored ASCII engines, and UI."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from gaviota.core.ascii_art import (
    CHARSETS,
    VIDEO_STYLES,
    AsciiOptions,
    export_ascii_html,
    render_ascii_image,
    render_ascii_video,
)
from gaviota.core.image_io import load_image_rgb, save_image_rgb
from gaviota.core.pencil import PENCIL_PRESETS, PencilOptions, render_pencil_sketch


@pytest.fixture
def sample_photo() -> np.ndarray:
    """Generate a colorful synthetic test photo with clear shapes and gradients."""
    h, w = 240, 320
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :, 0] = np.clip((xx / w) * 255, 0, 255).astype(np.uint8)
    img[:, :, 1] = np.clip((yy / h) * 255, 0, 255).astype(np.uint8)
    img[:, :, 2] = 140
    # Add a crisp dark circle and light rectangle for edge/detail verification
    dist = (xx - 160) ** 2 + (yy - 120) ** 2
    img[dist < 45**2] = (35, 90, 210)
    img[30:80, 40:120] = (240, 210, 60)
    return img


def test_pencil_presets_produce_distinct_results(sample_photo: np.ndarray) -> None:
    outputs: dict[str, np.ndarray] = {}
    for key in PENCIL_PRESETS:
        opts = PencilOptions.from_preset(key)
        out = render_pencil_sketch(sample_photo, opts)
        assert out.shape == sample_photo.shape
        assert out.dtype == np.uint8
        outputs[key] = out

    # Ensure different detail presets produce genuinely different outputs
    diff_soft_vs_hyper = float(
        np.mean(np.abs(outputs["suave"].astype(np.float32) - outputs["hiperdetallado"].astype(np.float32)))
    )
    assert diff_soft_vs_hyper > 3.0


def test_ascii_image_preserves_colors(sample_photo: np.ndarray) -> None:
    for charset_key in CHARSETS:
        opts = AsciiOptions(columns=60, charset=charset_key, font_size=10)
        out = render_ascii_image(sample_photo, opts)
        assert out.ndim == 3 and out.shape[2] == 3
        assert out.dtype == np.uint8
        # Verify color channels are not grayscale (colors are preserved)
        rg_diff = float(np.mean(np.abs(out[:, :, 0].astype(np.float32) - out[:, :, 1].astype(np.float32))))
        assert rg_diff > 2.0


def test_ascii_html_export(sample_photo: np.ndarray, tmp_path: Path) -> None:
    html_file = export_ascii_html(sample_photo, tmp_path / "art.html", AsciiOptions(columns=50))
    content = html_file.read_text(encoding="utf-8")
    assert "<pre>" in content
    assert "rgb(" in content


@pytest.mark.parametrize("style_key", list(VIDEO_STYLES.keys()))
def test_ascii_video_mp4_all_styles(sample_photo: np.ndarray, tmp_path: Path, style_key: str) -> None:
    progress_calls: list[tuple[int, int]] = []
    opts = AsciiOptions(columns=48, font_size=10, video_style=style_key, duration_sec=1.0, fps=12)
    out = render_ascii_video(
        sample_photo,
        tmp_path / f"ascii_{style_key}.mp4",
        opts,
        on_progress=lambda c, t: progress_calls.append((c, t)),
    )
    assert out.is_file()
    assert out.stat().st_size > 1000
    assert len(progress_calls) == 12
    assert progress_calls[-1] == (12, 12)


def test_ascii_video_gif(sample_photo: np.ndarray, tmp_path: Path) -> None:
    opts = AsciiOptions(columns=44, font_size=10, video_style="revelado", duration_sec=1.0, fps=12)
    out = render_ascii_video(sample_photo, tmp_path / "ascii.gif", opts)
    assert out.is_file()
    assert out.stat().st_size > 1000


def test_image_io_roundtrip_unicode(sample_photo: np.ndarray, tmp_path: Path) -> None:
    unicode_path = tmp_path / "foto_ñ_áéíóú.png"
    save_image_rgb(sample_photo, unicode_path)
    loaded = load_image_rgb(unicode_path)
    assert loaded.shape == sample_photo.shape
    assert np.array_equal(loaded, sample_photo)


def test_main_window_offscreen_smoke(sample_photo: np.ndarray, tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from gaviota.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    photo_path = tmp_path / "test.png"
    save_image_rgb(sample_photo, photo_path)

    win = MainWindow(initial_image=str(photo_path))
    assert win._full_image is not None
    # Switch between Pencil and ASCII modes
    win._on_mode_changed(1)
    assert win._mode == "ascii"
    win._on_mode_changed(0)
    assert win._mode == "pencil"
    win.close()
    app.processEvents()


def test_mobile_pillow_fallback_without_opencv(
    sample_photo: np.ndarray, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify pencil & colored ASCII GIF engines work purely with Pillow+NumPy (Android)."""
    import gaviota.core.ascii_art as ascii_mod
    import gaviota.core.image_io as io_mod
    import gaviota.core.pencil as pencil_mod

    monkeypatch.setattr(pencil_mod, "cv2", None)
    monkeypatch.setattr(ascii_mod, "cv2", None)
    monkeypatch.setattr(io_mod, "cv2", None)

    resized = io_mod.resize_for_preview(sample_photo, max_dimension=160)
    assert max(resized.shape[:2]) == 160

    sketch = pencil_mod.render_pencil_sketch(resized, PencilOptions.from_preset("hiperdetallado"))
    assert sketch.shape == resized.shape

    ascii_img = ascii_mod.render_ascii_image(resized, AsciiOptions(columns=40, font_size=10))
    assert ascii_img.ndim == 3 and ascii_img.shape[2] == 3

    gif_out = ascii_mod.render_ascii_video(
        resized,
        tmp_path / "mobile_anim.gif",
        AsciiOptions(columns=36, font_size=10, video_style="enfoque", duration_sec=0.5, fps=10),
    )
    assert gif_out.is_file() and gif_out.stat().st_size > 500
