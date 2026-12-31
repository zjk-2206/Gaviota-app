"""Main minimalist application window for Gaviota."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from gaviota import __app_name__, __version__
from gaviota.resources import get_asset_path
from gaviota.core.ascii_art import (
    BACKGROUND_MODES,
    CHARSETS,
    VIDEO_STYLES,
    AsciiOptions,
)
from gaviota.core.image_io import load_image_rgb, resize_for_preview
from gaviota.core.pencil import PENCIL_PRESETS, PencilOptions
from gaviota.ui.widgets import ImageCanvas, LabeledSlider
from gaviota.ui.workers import ImageExportWorker, PreviewWorker, VideoExportWorker


class MainWindow(QMainWindow):
    """Minimalist, calm, modern studio window for Pencil Sketch & Colored ASCII."""

    def __init__(self, initial_image: str | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"{__app_name__} — Boceto a Lápiz & Arte ASCII")
        self.resize(1220, 780)
        self.setMinimumSize(940, 620)

        # State
        self._source_path: Path | None = None
        self._full_image: np.ndarray | None = None
        self._preview_source: np.ndarray | None = None
        self._current_rendered: np.ndarray | None = None
        self._mode: str = "pencil"  # "pencil" | "ascii"
        self._showing_original: bool = False

        self._pencil_opts = PencilOptions.from_preset("clasico")
        self._ascii_opts = AsciiOptions()

        self._preview_req_id: int = 0
        self._active_workers: set[object] = set()
        self._image_export_worker: ImageExportWorker | None = None
        self._video_export_worker: VideoExportWorker | None = None

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(85)
        self._debounce_timer.timeout.connect(self._run_preview_render)

        self._build_ui()
        self._bind_shortcuts()
        self._sync_action_states()

        if initial_image:
            self.load_photo(initial_image)

    # ------------------------------------------------------------------ UI setup
    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_top_bar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        # Left/Center: Canvas + bottom floating status pill
        canvas_container = QWidget()
        canvas_layout = QVBoxLayout(canvas_container)
        canvas_layout.setContentsMargins(0, 0, 0, 0)
        canvas_layout.setSpacing(0)

        self.canvas = ImageCanvas()
        self.canvas.fileDropped.connect(self.load_photo)
        self.canvas.clickedEmpty.connect(self._open_photo_dialog)
        self.canvas.zoomChanged.connect(self._on_zoom_changed)
        canvas_layout.addWidget(self.canvas, 1)

        # Discreet bottom info bar under canvas
        bottom_bar = QFrame()
        bottom_bar.setStyleSheet(
            "background-color: #121418; border-top: 1px solid #1E222A;"
        )
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(18, 8, 18, 8)
        bottom_layout.setSpacing(12)

        self.status_label = QLabel("Sin imagen cargada · Arrastra una foto o pulsa Abrir foto")
        self.status_label.setObjectName("StatusText")

        self.zoom_label = QLabel("100%")
        self.zoom_label.setObjectName("StatusText")

        self.fit_btn = QPushButton("Ajustar")
        self.fit_btn.setProperty("role", "ghost")
        self.fit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fit_btn.clicked.connect(self.canvas.reset_view)

        bottom_layout.addWidget(self.status_label, 1)
        bottom_layout.addWidget(self.zoom_label)
        bottom_layout.addWidget(self.fit_btn)
        canvas_layout.addWidget(bottom_bar)

        body.addWidget(canvas_container, 1)
        body.addWidget(self._build_sidebar())

        outer.addLayout(body, 1)

    def _build_top_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(58)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(14)

        # Brand (logo + wordmark)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)

        logo_path = get_asset_path("icon.png")
        if logo_path.is_file():
            logo_lbl = QLabel()
            logo_lbl.setStyleSheet("background: transparent;")
            pix = QPixmap(str(logo_path)).scaled(
                34,
                34,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_lbl.setPixmap(pix)
            brand_row.addWidget(logo_lbl)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        title = QLabel(__app_name__)
        title.setObjectName("AppTitle")
        subtitle = QLabel(f"Estudio visual · v{__version__}")
        subtitle.setObjectName("AppSubtitle")
        brand_col.addWidget(title)
        brand_col.addWidget(subtitle)
        brand_row.addLayout(brand_col)
        layout.addLayout(brand_row)

        layout.addStretch(1)

        # Centered Mode Switcher
        switcher = QFrame()
        switcher.setObjectName("ModeSwitcher")
        sw_layout = QHBoxLayout(switcher)
        sw_layout.setContentsMargins(4, 4, 4, 4)
        sw_layout.setSpacing(4)

        self.btn_mode_pencil = QPushButton("Boceto a Lápiz")
        self.btn_mode_pencil.setProperty("role", "mode-tab")
        self.btn_mode_pencil.setCheckable(True)
        self.btn_mode_pencil.setChecked(True)
        self.btn_mode_pencil.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_mode_ascii = QPushButton("ASCII a Color")
        self.btn_mode_ascii.setProperty("role", "mode-tab")
        self.btn_mode_ascii.setCheckable(True)
        self.btn_mode_ascii.setCursor(Qt.CursorShape.PointingHandCursor)

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.btn_mode_pencil, 0)
        self.mode_group.addButton(self.btn_mode_ascii, 1)
        self.mode_group.idClicked.connect(self._on_mode_changed)

        sw_layout.addWidget(self.btn_mode_pencil)
        sw_layout.addWidget(self.btn_mode_ascii)
        layout.addWidget(switcher)

        layout.addStretch(1)

        # Right actions: Compare Original + Open Photo
        self.btn_original = QPushButton("Ver original")
        self.btn_original.setProperty("role", "secondary")
        self.btn_original.setCheckable(True)
        self.btn_original.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_original.setToolTip("Alternar vista con la foto original (Espacio)")
        self.btn_original.toggled.connect(self._on_toggle_original)

        self.btn_open = QPushButton("Abrir foto")
        self.btn_open.setProperty("role", "primary")
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.setToolTip("Abrir una foto desde tu equipo (Ctrl+O)")
        self.btn_open.clicked.connect(self._open_photo_dialog)

        layout.addWidget(self.btn_original)
        layout.addWidget(self.btn_open)
        return bar

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(340)

        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(0, 0, 0, 0)
        sb_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.controls_stack = QStackedWidget()
        self.controls_stack.setStyleSheet("background: transparent;")
        self.controls_stack.addWidget(self._build_pencil_panel())
        self.controls_stack.addWidget(self._build_ascii_panel())

        scroll.setWidget(self.controls_stack)
        sb_layout.addWidget(scroll, 1)
        return sidebar

    # ------------------------------------------------------------ Pencil Panel
    def _build_pencil_panel(self) -> QWidget:
        panel = QWidget()
        panel.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 20, 22)
        layout.setSpacing(16)

        sec_presets = QLabel("Estilo de boceto")
        sec_presets.setProperty("role", "section")
        layout.addWidget(sec_presets)

        self.pencil_preset_group = QButtonGroup(self)
        self.pencil_preset_group.setExclusive(True)
        self._preset_buttons: dict[str, QPushButton] = {}

        preset_col = QVBoxLayout()
        preset_col.setSpacing(7)
        for key, preset in PENCIL_PRESETS.items():
            btn = QPushButton(preset.label)
            btn.setProperty("role", "preset")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(preset.description)
            if key == self._pencil_opts.preset:
                btn.setChecked(True)
            btn.clicked.connect(lambda _checked, k=key: self._apply_pencil_preset(k))
            self.pencil_preset_group.addButton(btn)
            self._preset_buttons[key] = btn
            preset_col.addWidget(btn)
        layout.addLayout(preset_col)

        self.pencil_preset_hint = QLabel(PENCIL_PRESETS[self._pencil_opts.preset].description)
        self.pencil_preset_hint.setProperty("role", "hint")
        self.pencil_preset_hint.setWordWrap(True)
        layout.addWidget(self.pencil_preset_hint)

        # Fine-tuning card
        card = QFrame()
        card.setProperty("role", "card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(15, 15, 15, 15)
        card_layout.setSpacing(14)

        sec_adjust = QLabel("Ajustes finos")
        sec_adjust.setProperty("role", "section")
        card_layout.addWidget(sec_adjust)

        self.sl_pencil_detail = LabeledSlider(
            "Nivel de detalle", 1, 100, self._pencil_opts.detail_level, "%"
        )
        self.sl_pencil_shading = LabeledSlider(
            "Sombreado de grafito", 0, 100, self._pencil_opts.shading, "%"
        )
        self.sl_pencil_contrast = LabeledSlider(
            "Contraste", 50, 150, self._pencil_opts.contrast, "%"
        )
        self.sl_pencil_paper = LabeledSlider(
            "Textura de papel", 0, 100, self._pencil_opts.paper_texture, "%"
        )
        self.chk_tinted_paper = QCheckBox("Papel cálido (tono crema)")
        self.chk_tinted_paper.setChecked(self._pencil_opts.tinted_paper)
        self.chk_tinted_paper.setCursor(Qt.CursorShape.PointingHandCursor)

        for sl in (
            self.sl_pencil_detail,
            self.sl_pencil_shading,
            self.sl_pencil_contrast,
            self.sl_pencil_paper,
        ):
            sl.valueChanged.connect(self._on_pencil_controls_changed)
            card_layout.addWidget(sl)

        self.chk_tinted_paper.toggled.connect(self._on_pencil_controls_changed)
        card_layout.addWidget(self.chk_tinted_paper)
        layout.addWidget(card)

        layout.addStretch(1)

        self.btn_save_pencil = QPushButton("Guardar boceto (PNG / JPG)")
        self.btn_save_pencil.setProperty("role", "primary")
        self.btn_save_pencil.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_pencil.clicked.connect(self._export_pencil_image)
        layout.addWidget(self.btn_save_pencil)

        return panel

    # ------------------------------------------------------------- ASCII Panel
    def _build_ascii_panel(self) -> QWidget:
        panel = QWidget()
        panel.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 20, 22)
        layout.setSpacing(16)

        # Appearance card
        card = QFrame()
        card.setProperty("role", "card")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(15, 15, 15, 15)
        c_layout.setSpacing(12)

        sec_ascii = QLabel("Estilo ASCII a color")
        sec_ascii.setProperty("role", "section")
        c_layout.addWidget(sec_ascii)

        lbl_charset = QLabel("Conjunto de caracteres")
        lbl_charset.setProperty("role", "hint")
        self.cmb_charset = QComboBox()
        for key, (label, _chars) in CHARSETS.items():
            self.cmb_charset.addItem(label, key)
        self.cmb_charset.currentIndexChanged.connect(self._on_ascii_controls_changed)

        lbl_bg = QLabel("Fondo")
        lbl_bg.setProperty("role", "hint")
        self.cmb_bg = QComboBox()
        for key, (label, _rgb) in BACKGROUND_MODES.items():
            self.cmb_bg.addItem(label, key)
        self.cmb_bg.currentIndexChanged.connect(self._on_ascii_controls_changed)

        c_layout.addWidget(lbl_charset)
        c_layout.addWidget(self.cmb_charset)
        c_layout.addWidget(lbl_bg)
        c_layout.addWidget(self.cmb_bg)

        self.sl_ascii_cols = LabeledSlider(
            "Columnas (detalle)", 40, 220, self._ascii_opts.columns, " cols"
        )
        self.sl_ascii_font = LabeledSlider(
            "Tamaño de fuente", 8, 22, self._ascii_opts.font_size, " px"
        )
        self.sl_ascii_sat = LabeledSlider(
            "Fidelidad / saturación", 60, 180, int(self._ascii_opts.color_boost * 100), "%"
        )
        self.sl_ascii_bright = LabeledSlider(
            "Brillo del texto", 60, 160, int(self._ascii_opts.brightness * 100), "%"
        )

        for sl in (
            self.sl_ascii_cols,
            self.sl_ascii_font,
            self.sl_ascii_sat,
            self.sl_ascii_bright,
        ):
            sl.valueChanged.connect(self._on_ascii_controls_changed)
            c_layout.addWidget(sl)

        layout.addWidget(card)

        # Export Image row
        img_btns = QHBoxLayout()
        img_btns.setSpacing(8)
        self.btn_save_ascii_img = QPushButton("Guardar imagen")
        self.btn_save_ascii_img.setProperty("role", "primary")
        self.btn_save_ascii_img.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_ascii_img.clicked.connect(self._export_ascii_image)

        self.btn_save_ascii_html = QPushButton("HTML")
        self.btn_save_ascii_html.setProperty("role", "secondary")
        self.btn_save_ascii_html.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_ascii_html.setToolTip("Exportar texto ASCII a color seleccionable en formato HTML")
        self.btn_save_ascii_html.clicked.connect(self._export_ascii_html)

        img_btns.addWidget(self.btn_save_ascii_img, 1)
        img_btns.addWidget(self.btn_save_ascii_html)
        layout.addLayout(img_btns)

        # Video Export card
        v_card = QFrame()
        v_card.setProperty("role", "card")
        v_layout = QVBoxLayout(v_card)
        v_layout.setContentsMargins(15, 15, 15, 15)
        v_layout.setSpacing(12)

        sec_video = QLabel("Video ASCII a color")
        sec_video.setProperty("role", "section")
        v_layout.addWidget(sec_video)

        self.cmb_video_style = QComboBox()
        for key, (label, _desc) in VIDEO_STYLES.items():
            self.cmb_video_style.addItem(label, key)
        self.cmb_video_style.setCurrentIndex(1)  # Matrix by default
        self.cmb_video_style.currentIndexChanged.connect(self._on_video_style_changed)
        v_layout.addWidget(self.cmb_video_style)

        self.video_style_hint = QLabel(VIDEO_STYLES["matrix"][1])
        self.video_style_hint.setProperty("role", "hint")
        self.video_style_hint.setWordWrap(True)
        v_layout.addWidget(self.video_style_hint)

        self.sl_video_dur = LabeledSlider("Duración", 2, 12, int(self._ascii_opts.duration_sec), " s")
        self.sl_video_fps = LabeledSlider("Fluidez", 12, 30, self._ascii_opts.fps, " fps")
        v_layout.addWidget(self.sl_video_dur)
        v_layout.addWidget(self.sl_video_fps)

        self.video_progress = QProgressBar()
        self.video_progress.setRange(0, 100)
        self.video_progress.setValue(0)
        self.video_progress.setTextVisible(False)
        self.video_progress.setVisible(False)
        v_layout.addWidget(self.video_progress)

        v_btn_row = QHBoxLayout()
        v_btn_row.setSpacing(8)
        self.btn_export_video = QPushButton("Generar video (MP4 / GIF)")
        self.btn_export_video.setProperty("role", "secondary")
        self.btn_export_video.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_video.clicked.connect(self._export_ascii_video)

        self.btn_cancel_video = QPushButton("Cancelar")
        self.btn_cancel_video.setProperty("role", "ghost")
        self.btn_cancel_video.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel_video.setVisible(False)
        self.btn_cancel_video.clicked.connect(self._cancel_video_export)

        v_btn_row.addWidget(self.btn_export_video, 1)
        v_btn_row.addWidget(self.btn_cancel_video)
        v_layout.addLayout(v_btn_row)

        layout.addWidget(v_card)
        layout.addStretch(1)
        return panel

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self._open_photo_dialog)
        QShortcut(QKeySequence("Space"), self, activated=self._toggle_original_shortcut)
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self.canvas.reset_view)

    # -------------------------------------------------------------- Photo Load
    def _open_photo_dialog(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar foto",
            str(self._source_path.parent) if self._source_path else "",
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif);;Todos los archivos (*)",
        )
        if file_path:
            self.load_photo(file_path)

    def load_photo(self, path: str) -> None:
        try:
            full_img = load_image_rgb(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo abrir la imagen", str(exc))
            return

        self._source_path = Path(path)
        self._full_image = full_img
        self._preview_source = resize_for_preview(full_img, max_dimension=1200)
        self._current_rendered = None
        self._showing_original = False
        self.btn_original.blockSignals(True)
        self.btn_original.setChecked(False)
        self.btn_original.blockSignals(False)

        h, w = full_img.shape[:2]
        self.status_label.setText(f"{self._source_path.name}  ·  {w} × {h} px")
        self.canvas.set_image(self._preview_source, reset_view=True)
        self._sync_action_states()
        self._schedule_preview()

    # ------------------------------------------------------------- Mode & Opts
    def _on_mode_changed(self, idx: int) -> None:
        self._mode = "pencil" if idx == 0 else "ascii"
        self.controls_stack.setCurrentIndex(idx)
        if self._preview_source is not None:
            self._schedule_preview(immediate=True)

    def _apply_pencil_preset(self, preset_key: str) -> None:
        preset = PENCIL_PRESETS[preset_key]
        self._pencil_opts = PencilOptions.from_preset(preset_key)
        self.pencil_preset_hint.setText(preset.description)

        self.sl_pencil_detail.setValue(preset.detail_level)
        self.sl_pencil_shading.setValue(preset.shading)
        self.sl_pencil_contrast.setValue(preset.contrast)
        self.sl_pencil_paper.setValue(preset.paper_texture)
        self.chk_tinted_paper.blockSignals(True)
        self.chk_tinted_paper.setChecked(preset.tinted_paper)
        self.chk_tinted_paper.blockSignals(False)

        self._schedule_preview(immediate=True)

    def _on_pencil_controls_changed(self) -> None:
        self._pencil_opts.detail_level = self.sl_pencil_detail.value()
        self._pencil_opts.shading = self.sl_pencil_shading.value()
        self._pencil_opts.contrast = self.sl_pencil_contrast.value()
        self._pencil_opts.paper_texture = self.sl_pencil_paper.value()
        self._pencil_opts.tinted_paper = self.chk_tinted_paper.isChecked()
        self._schedule_preview()

    def _on_ascii_controls_changed(self) -> None:
        self._ascii_opts.charset = self.cmb_charset.currentData()
        self._ascii_opts.background = self.cmb_bg.currentData()
        self._ascii_opts.columns = self.sl_ascii_cols.value()
        self._ascii_opts.font_size = self.sl_ascii_font.value()
        self._ascii_opts.color_boost = self.sl_ascii_sat.value() / 100.0
        self._ascii_opts.brightness = self.sl_ascii_bright.value() / 100.0
        self._schedule_preview()

    def _on_video_style_changed(self) -> None:
        key = self.cmb_video_style.currentData()
        self._ascii_opts.video_style = key
        self.video_style_hint.setText(VIDEO_STYLES[key][1])

    def _on_toggle_original(self, checked: bool) -> None:
        self._showing_original = checked
        if self._preview_source is None:
            return
        if checked:
            self.canvas.set_image(self._preview_source, reset_view=False)
        elif self._current_rendered is not None:
            self.canvas.set_image(self._current_rendered, reset_view=False)

    def _toggle_original_shortcut(self) -> None:
        if self._preview_source is not None:
            self.btn_original.toggle()

    def _on_zoom_changed(self, percent: int) -> None:
        self.zoom_label.setText(f"{percent}%")

    # --------------------------------------------------------- Preview Workers
    def _schedule_preview(self, immediate: bool = False) -> None:
        if self._preview_source is None:
            return
        if immediate:
            self._debounce_timer.stop()
            self._run_preview_render()
        else:
            self._debounce_timer.start()

    def _run_preview_render(self) -> None:
        if self._preview_source is None:
            return
        self._preview_req_id += 1
        req_id = self._preview_req_id

        # Snapshot current options so background thread reads immutable values
        pencil_snap = PencilOptions(
            preset=self._pencil_opts.preset,
            detail_level=self._pencil_opts.detail_level,
            shading=self._pencil_opts.shading,
            contrast=self._pencil_opts.contrast,
            paper_texture=self._pencil_opts.paper_texture,
            tinted_paper=self._pencil_opts.tinted_paper,
        )
        ascii_snap = AsciiOptions(
            columns=self._ascii_opts.columns,
            charset=self._ascii_opts.charset,
            font_size=self._ascii_opts.font_size,
            background=self._ascii_opts.background,
            color_boost=self._ascii_opts.color_boost,
            brightness=self._ascii_opts.brightness,
        )

        self.canvas.set_busy_text("Procesando vista previa...")
        worker = PreviewWorker(req_id, self._preview_source, self._mode, pencil_snap, ascii_snap)
        self._active_workers.add(worker)
        worker.finished_preview.connect(self._on_preview_done)
        worker.failed.connect(self._on_preview_failed)
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()

    def _cleanup_worker(self, worker: object) -> None:
        self._active_workers.discard(worker)
        if hasattr(worker, "deleteLater"):
            worker.deleteLater()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._debounce_timer.stop()
        if self._video_export_worker is not None:
            self._video_export_worker.request_cancel()
        for w in list(self._active_workers):
            if hasattr(w, "isRunning") and w.isRunning():
                w.wait(3000)
        if self._image_export_worker is not None and self._image_export_worker.isRunning():
            self._image_export_worker.wait(3000)
        if self._video_export_worker is not None and self._video_export_worker.isRunning():
            self._video_export_worker.wait(3000)
        super().closeEvent(event)

    def _on_preview_done(self, req_id: int, result_rgb: np.ndarray) -> None:
        if req_id != self._preview_req_id:
            return
        self._current_rendered = result_rgb
        self.canvas.set_busy_text("")
        if not self._showing_original:
            self.canvas.set_image(result_rgb, reset_view=False)

    def _on_preview_failed(self, req_id: int, error_msg: str) -> None:
        if req_id != self._preview_req_id:
            return
        self.canvas.set_busy_text("")
        self.status_label.setText(f"Error al procesar: {error_msg}")

    # ----------------------------------------------------------------- Exports
    def _default_output_path(self, suffix: str, ext: str) -> str:
        if self._source_path is None:
            return f"gaviota_{suffix}.{ext}"
        return str(self._source_path.with_name(f"{self._source_path.stem}_{suffix}.{ext}"))

    def _export_pencil_image(self) -> None:
        if self._full_image is None:
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar boceto a lápiz",
            self._default_output_path(f"lapiz_{self._pencil_opts.preset}", "png"),
            "Imagen PNG (*.png);;Imagen JPEG (*.jpg *.jpeg);;Imagen WebP (*.webp)",
        )
        if not out_path:
            return
        self._start_image_export(out_path, "pencil")

    def _export_ascii_image(self) -> None:
        if self._full_image is None:
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar imagen ASCII a color",
            self._default_output_path("ascii", "png"),
            "Imagen PNG (*.png);;Imagen JPEG (*.jpg *.jpeg)",
        )
        if not out_path:
            return
        self._start_image_export(out_path, "ascii_image")

    def _export_ascii_html(self) -> None:
        if self._full_image is None:
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar arte ASCII como HTML a color",
            self._default_output_path("ascii", "html"),
            "Documento HTML (*.html)",
        )
        if not out_path:
            return
        self._start_image_export(out_path, "ascii_html")

    def _start_image_export(self, out_path: str, kind: str) -> None:
        assert self._full_image is not None
        self.canvas.set_busy_text("Exportando en alta calidad...")
        self._sync_action_states(exporting=True)

        worker = ImageExportWorker(
            self._full_image,
            out_path,
            kind,
            PencilOptions(**self._pencil_opts.__dict__),
            AsciiOptions(**self._ascii_opts.__dict__),
        )
        worker.completed.connect(self._on_image_export_done)
        worker.failed.connect(self._on_export_failed)
        worker.finished.connect(worker.deleteLater)
        self._image_export_worker = worker
        worker.start()

    def _on_image_export_done(self, saved_path: str) -> None:
        self._image_export_worker = None
        self.canvas.set_busy_text("")
        self._sync_action_states()
        self.status_label.setText(f"Guardado en: {Path(saved_path).name}")

    def _export_ascii_video(self) -> None:
        if self._preview_source is None:
            return
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar video ASCII a color",
            self._default_output_path(f"ascii_{self.cmb_video_style.currentData()}", "mp4"),
            "Video MP4 (*.mp4);;Animación GIF (*.gif)",
        )
        if not out_path:
            return

        opts = AsciiOptions(
            columns=self.sl_ascii_cols.value(),
            charset=self.cmb_charset.currentData(),
            font_size=self.sl_ascii_font.value(),
            background=self.cmb_bg.currentData(),
            color_boost=self.sl_ascii_sat.value() / 100.0,
            brightness=self.sl_ascii_bright.value() / 100.0,
            video_style=self.cmb_video_style.currentData(),
            duration_sec=float(self.sl_video_dur.value()),
            fps=self.sl_video_fps.value(),
        )

        self.video_progress.setValue(0)
        self.video_progress.setVisible(True)
        self.btn_cancel_video.setVisible(True)
        self.canvas.set_busy_text("Generando video ASCII...")
        self._sync_action_states(exporting=True)

        worker = VideoExportWorker(self._preview_source, out_path, opts)
        worker.progress.connect(self._on_video_progress)
        worker.completed.connect(self._on_video_done)
        worker.cancelled.connect(self._on_video_cancelled)
        worker.failed.connect(self._on_export_failed)
        worker.finished.connect(worker.deleteLater)
        self._video_export_worker = worker
        worker.start()

    def _cancel_video_export(self) -> None:
        if self._video_export_worker is not None:
            self._video_export_worker.request_cancel()
            self.canvas.set_busy_text("Cancelando...")

    def _on_video_progress(self, current: int, total: int) -> None:
        pct = int(round((current / float(max(1, total))) * 100))
        self.video_progress.setValue(pct)
        self.canvas.set_busy_text(f"Generando video... {pct}%")

    def _on_video_done(self, saved_path: str) -> None:
        self._video_export_worker = None
        self.video_progress.setVisible(False)
        self.btn_cancel_video.setVisible(False)
        self.canvas.set_busy_text("")
        self._sync_action_states()
        self.status_label.setText(f"Video guardado: {Path(saved_path).name}")

    def _on_video_cancelled(self) -> None:
        self._video_export_worker = None
        self.video_progress.setVisible(False)
        self.btn_cancel_video.setVisible(False)
        self.canvas.set_busy_text("")
        self._sync_action_states()
        self.status_label.setText("Exportación de video cancelada")

    def _on_export_failed(self, error_msg: str) -> None:
        self._image_export_worker = None
        self._video_export_worker = None
        self.video_progress.setVisible(False)
        self.btn_cancel_video.setVisible(False)
        self.canvas.set_busy_text("")
        self._sync_action_states()
        QMessageBox.critical(self, "Error al exportar", error_msg)

    def _sync_action_states(self, exporting: bool = False) -> None:
        has_img = self._full_image is not None
        enabled = has_img and not exporting
        self.btn_original.setEnabled(has_img)
        self.btn_save_pencil.setEnabled(enabled)
        self.btn_save_ascii_img.setEnabled(enabled)
        self.btn_save_ascii_html.setEnabled(enabled)
        self.btn_export_video.setEnabled(enabled)
        self.btn_open.setEnabled(not exporting)
