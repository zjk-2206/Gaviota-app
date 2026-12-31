"""Reusable minimalist UI widgets for Gaviota."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QImage, QPainter, QPen, QPixmap, QWheelEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from gaviota.core.image_io import SUPPORTED_IMAGE_EXTENSIONS


def numpy_rgb_to_pixmap(image_rgb: np.ndarray) -> QPixmap:
    """Convert an RGB uint8 numpy array to a Qt QPixmap safely."""
    contiguous = np.ascontiguousarray(image_rgb, dtype=np.uint8)
    h, w, ch = contiguous.shape
    bytes_per_line = ch * w
    qimg = QImage(contiguous.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class LabeledSlider(QWidget):
    """Minimalist slider row with title on the left and formatted numeric readout on the right."""

    valueChanged = Signal(int)

    def __init__(
        self,
        label: str,
        minimum: int,
        maximum: int,
        value: int,
        suffix: str = "",
        scale_display: float = 1.0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._suffix = suffix
        self._scale = scale_display

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)

        self.title_label = QLabel(label)
        self.title_label.setStyleSheet("color: #CFD6E2; background: transparent;")
        self.value_label = QLabel()
        self.value_label.setProperty("role", "value")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        header.addWidget(self.title_label)
        header.addStretch()
        header.addWidget(self.value_label)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.valueChanged.connect(self._on_change)

        layout.addLayout(header)
        layout.addWidget(self.slider)
        self._update_label(value)

    def _update_label(self, raw_val: int) -> None:
        if self._scale != 1.0:
            self.value_label.setText(f"{raw_val * self._scale:.2f}{self._suffix}")
        else:
            self.value_label.setText(f"{raw_val}{self._suffix}")

    def _on_change(self, val: int) -> None:
        self._update_label(val)
        self.valueChanged.emit(val)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, val: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(val)
        self._update_label(val)
        self.slider.blockSignals(False)


class ImageCanvas(QWidget):
    """Serene interactive canvas with drag-and-drop, smooth zoom/pan, and empty-state prompt."""

    fileDropped = Signal(str)
    clickedEmpty = Signal()
    zoomChanged = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumSize(360, 300)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._pixmap: QPixmap | None = None
        self._zoom: float = 1.0
        self._fit_mode: bool = True
        self._pan_offset = QPointF(0.0, 0.0)
        self._dragging = False
        self._last_drag_pos = QPointF(0.0, 0.0)
        self._drag_hover = False
        self._busy_text: str = ""

    def set_image(self, image_rgb: np.ndarray | None, reset_view: bool = False) -> None:
        if image_rgb is None:
            self._pixmap = None
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self._pixmap = numpy_rgb_to_pixmap(image_rgb)
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if reset_view:
                self.reset_view()
        self.update()

    def set_busy_text(self, text: str) -> None:
        self._busy_text = text
        self.update()

    def reset_view(self) -> None:
        self._fit_mode = True
        self._zoom = 1.0
        self._pan_offset = QPointF(0.0, 0.0)
        self.zoomChanged.emit(100)
        self.update()

    def _compute_base_scale(self) -> float:
        if self._pixmap is None or self._pixmap.isNull():
            return 1.0
        pad = 48.0
        avail_w = max(1.0, self.width() - pad * 2)
        avail_h = max(1.0, self.height() - pad * 2)
        return min(avail_w / self._pixmap.width(), avail_h / self._pixmap.height(), 1.0)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # Calm canvas background
        painter.fillRect(self.rect(), QColor("#121418"))

        if self._pixmap is None or self._pixmap.isNull():
            self._paint_empty_state(painter)
            return

        base_scale = self._compute_base_scale()
        effective_scale = base_scale * (1.0 if self._fit_mode else self._zoom)

        draw_w = self._pixmap.width() * effective_scale
        draw_h = self._pixmap.height() * effective_scale
        cx = self.width() / 2.0 + self._pan_offset.x()
        cy = self.height() / 2.0 + self._pan_offset.y()

        target_x = int(round(cx - draw_w / 2.0))
        target_y = int(round(cy - draw_h / 2.0))
        target_w = max(1, int(round(draw_w)))
        target_h = max(1, int(round(draw_h)))

        # Subtle frame around preview image
        painter.setPen(QPen(QColor("#262B35"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(target_x - 1, target_y - 1, target_w + 1, target_h + 1)

        painter.drawPixmap(target_x, target_y, target_w, target_h, self._pixmap)

        if self._drag_hover:
            painter.fillRect(self.rect(), QColor(111, 168, 220, 28))
            pen = QPen(QColor("#6FA8DC"), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRoundedRect(self.rect().adjusted(18, 18, -18, -18), 16, 16)

        if self._busy_text:
            badge_w, badge_h = 210, 34
            bx = (self.width() - badge_w) // 2
            by = 20
            painter.setPen(QPen(QColor("#2F3644"), 1))
            painter.setBrush(QColor(24, 27, 32, 230))
            painter.drawRoundedRect(bx, by, badge_w, badge_h, 17, 17)
            painter.setPen(QColor("#CFD6E2"))
            painter.drawText(bx, by, badge_w, badge_h, Qt.AlignmentFlag.AlignCenter, self._busy_text)

    def _paint_empty_state(self, painter: QPainter) -> None:
        margin_x = max(48, int(self.width() * 0.16))
        margin_y = max(48, int(self.height() * 0.18))
        box = self.rect().adjusted(margin_x, margin_y, -margin_x, -margin_y)

        border_color = QColor("#6FA8DC") if self._drag_hover else QColor("#2D3340")
        fill_color = QColor(111, 168, 220, 18) if self._drag_hover else QColor("#16191F")

        painter.setPen(QPen(border_color, 1.5, Qt.PenStyle.DashLine))
        painter.setBrush(fill_color)
        painter.drawRoundedRect(box, 18, 18)

        painter.setPen(QColor("#E8ECF2"))
        title_font = painter.font()
        title_font.setPointSize(14)
        title_font.setWeight(title_font.Weight.DemiBold)
        painter.setFont(title_font)
        painter.drawText(
            box.adjusted(20, -24, -20, 0),
            Qt.AlignmentFlag.AlignCenter,
            "Arrastra una foto aquí",
        )

        sub_font = painter.font()
        sub_font.setPointSize(10)
        sub_font.setWeight(sub_font.Weight.Normal)
        painter.setFont(sub_font)
        painter.setPen(QColor("#8C95A6"))
        painter.drawText(
            box.adjusted(20, 28, -20, 0),
            Qt.AlignmentFlag.AlignCenter,
            "o haz clic para elegir desde tu equipo  ·  PNG, JPG, WebP",
        )

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        if self._pixmap is None:
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.12 if delta > 0 else 1.0 / 1.12
        self._fit_mode = False
        self._zoom = max(0.35, min(6.0, self._zoom * factor))
        self.zoomChanged.emit(int(round(self._zoom * 100)))
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self._pixmap is None:
                self.clickedEmpty.emit()
                return
            self._dragging = True
            self._last_drag_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging and self._pixmap is not None:
            delta = event.position() - self._last_drag_pos
            self._last_drag_pos = event.position()
            self._pan_offset += delta
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if self._pixmap is not None:
            self.reset_view()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS:
                    self._drag_hover = True
                    self.update()
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self._drag_hover = False
        self.update()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self._drag_hover = False
        self.update()
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = url.toLocalFile()
                if Path(path).suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS:
                    self.fileDropped.emit(path)
                    event.acceptProposedAction()
                    return
        event.ignore()
