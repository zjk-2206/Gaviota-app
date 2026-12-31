"""Background QThread workers for responsive preview and media export."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal

from gaviota.core.ascii_art import (
    AsciiOptions,
    export_ascii_html,
    render_ascii_image,
    render_ascii_video,
)
from gaviota.core.image_io import save_image_rgb
from gaviota.core.pencil import PencilOptions, render_pencil_sketch


class PreviewWorker(QThread):
    """Renders either a pencil sketch or colored ASCII image preview off the UI thread."""

    finished_preview = Signal(int, object)  # (request_id, np.ndarray RGB)
    failed = Signal(int, str)

    def __init__(
        self,
        request_id: int,
        image_rgb: np.ndarray,
        mode: str,
        pencil_options: PencilOptions,
        ascii_options: AsciiOptions,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.image_rgb = image_rgb
        self.mode = mode
        self.pencil_options = pencil_options
        self.ascii_options = ascii_options

    def run(self) -> None:
        try:
            if self.mode == "pencil":
                result = render_pencil_sketch(self.image_rgb, self.pencil_options)
            else:
                result = render_ascii_image(self.image_rgb, self.ascii_options)
            self.finished_preview.emit(self.request_id, result)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(self.request_id, str(exc))


class ImageExportWorker(QThread):
    """Renders full-resolution output (pencil PNG/JPG, ASCII PNG/JPG, or ASCII HTML)."""

    completed = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        full_image_rgb: np.ndarray,
        out_path: str | Path,
        export_kind: str,  # "pencil" | "ascii_image" | "ascii_html"
        pencil_options: PencilOptions,
        ascii_options: AsciiOptions,
    ) -> None:
        super().__init__()
        self.full_image_rgb = full_image_rgb
        self.out_path = Path(out_path)
        self.export_kind = export_kind
        self.pencil_options = pencil_options
        self.ascii_options = ascii_options

    def run(self) -> None:
        try:
            if self.export_kind == "pencil":
                out_img = render_pencil_sketch(self.full_image_rgb, self.pencil_options)
                save_image_rgb(out_img, self.out_path)
            elif self.export_kind == "ascii_image":
                out_img = render_ascii_image(self.full_image_rgb, self.ascii_options)
                save_image_rgb(out_img, self.out_path)
            elif self.export_kind == "ascii_html":
                export_ascii_html(self.full_image_rgb, self.out_path, self.ascii_options)
            else:
                raise ValueError(f"Tipo de exportación desconocido: {self.export_kind}")
            self.completed.emit(str(self.out_path))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class VideoExportWorker(QThread):
    """Renders an animated colored ASCII MP4 or GIF off the UI thread with progress updates."""

    progress = Signal(int, int)  # (current, total)
    completed = Signal(str)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        image_rgb: np.ndarray,
        out_path: str | Path,
        ascii_options: AsciiOptions,
    ) -> None:
        super().__init__()
        self.image_rgb = image_rgb
        self.out_path = Path(out_path)
        self.ascii_options = ascii_options
        self._cancel_requested = False

    def request_cancel(self) -> None:
        self._cancel_requested = True

    def run(self) -> None:
        try:
            render_ascii_video(
                self.image_rgb,
                self.out_path,
                self.ascii_options,
                on_progress=lambda cur, tot: self.progress.emit(cur, tot),
                is_cancelled=lambda: self._cancel_requested,
            )
            self.completed.emit(str(self.out_path))
        except InterruptedError:
            if self.out_path.exists():
                try:
                    self.out_path.unlink()
                except OSError:
                    pass
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
