"""Minimalist mobile (Android / touch) interface for Gaviota built with Kivy."""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

# Allow running directly from repo root or bundled inside APK
_THIS_DIR = Path(__file__).resolve().parent
_SRC_DIR = _THIS_DIR.parent / "src"
if _SRC_DIR.is_dir() and str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

import numpy as np
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.utils import get_color_from_hex, platform

from gaviota import __app_name__, __version__
from gaviota.core.ascii_art import (
    BACKGROUND_MODES,
    CHARSETS,
    VIDEO_STYLES,
    AsciiOptions,
    render_ascii_image,
    render_ascii_video,
)
from gaviota.core.image_io import (
    SUPPORTED_IMAGE_EXTENSIONS,
    load_image_rgb,
    resize_for_preview,
    save_image_rgb,
)
from gaviota.core.pencil import PENCIL_PRESETS, PencilOptions, render_pencil_sketch

BG_MAIN = get_color_from_hex("#14161A")
BG_BAR = get_color_from_hex("#181B20")
BG_CARD = get_color_from_hex("#1E2229")
ACCENT = get_color_from_hex("#6FA8DC")
TEXT_MAIN = get_color_from_hex("#ECEFF4")
TEXT_MUTED = get_color_from_hex("#9AA3B2")

Window.clearcolor = BG_MAIN


def _find_logo() -> str | None:
    for candidate in (
        _THIS_DIR / "assets" / "logo.png",
        _THIS_DIR.parent / "assets" / "logo.png",
        Path("assets/logo.png"),
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def _output_dir() -> Path:
    if platform == "android":
        base = Path("/sdcard/Pictures/Gaviota")
    else:
        base = Path.home() / "Pictures" / "Gaviota"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _rgb_to_texture(image_rgb: np.ndarray) -> Texture:
    h, w = image_rgb.shape[:2]
    flipped = np.ascontiguousarray(np.flipud(image_rgb), dtype=np.uint8)
    tex = Texture.create(size=(w, h), colorfmt="rgb")
    tex.blit_buffer(flipped.tobytes(), colorfmt="rgb", bufferfmt="ubyte")
    return tex


class PillButton(Button):
    def __init__(self, primary: bool = False, active: bool = False, **kwargs) -> None:
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.font_size = dp(13)
        self.bold = primary or active
        self._primary = primary
        self._active = active
        self.color = get_color_from_hex("#0F1318") if primary else TEXT_MAIN
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()

    def set_active(self, active: bool) -> None:
        self._active = active
        self.bold = active or self._primary
        self._redraw()

    def _redraw(self, *_args) -> None:
        self.canvas.before.clear()
        with self.canvas.before:
            if self._primary:
                Color(*ACCENT)
            elif self._active:
                Color(*get_color_from_hex("#283546"))
            else:
                Color(*get_color_from_hex("#22262E"))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])


class GaviotaMobileApp(App):
    """Touch-friendly minimalist Gaviota app for Android & mobile screens."""

    title = __app_name__

    def build(self) -> BoxLayout:
        self.icon = _find_logo() or ""
        if platform == "android":
            self._request_android_permissions()

        self._source_path: Path | None = None
        self._full_image: np.ndarray | None = None
        self._preview_source: np.ndarray | None = None
        self._current_rendered: np.ndarray | None = None
        self._mode: str = "pencil"
        self._show_original: bool = False
        self._req_id: int = 0

        self._pencil_opts = PencilOptions.from_preset("clasico")
        self._ascii_opts = AsciiOptions(columns=85, font_size=11, duration_sec=3.5, fps=16)

        self._charset_keys = list(CHARSETS.keys())
        self._bg_keys = list(BACKGROUND_MODES.keys())
        self._vstyle_keys = list(VIDEO_STYLES.keys())
        self._preset_keys = list(PENCIL_PRESETS.keys())

        root = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))

        # --- Top Bar ---
        top_bar = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        logo_path = _find_logo()
        if logo_path:
            top_bar.add_widget(KivyImage(source=logo_path, size_hint=(None, None), size=(dp(38), dp(38))))

        title_lbl = Label(
            text=f"[b]{__app_name__}[/b]\n[size=11sp][color=#8C95A6]v{__version__}[/color][/size]",
            markup=True,
            halign="left",
            valign="middle",
            size_hint_x=0.38,
        )
        title_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        top_bar.add_widget(title_lbl)

        self.btn_mode_pencil = PillButton(text="Lápiz", active=True, size_hint_x=0.22)
        self.btn_mode_pencil.bind(on_release=lambda *_: self._set_mode("pencil"))
        self.btn_mode_ascii = PillButton(text="ASCII", active=False, size_hint_x=0.22)
        self.btn_mode_ascii.bind(on_release=lambda *_: self._set_mode("ascii"))
        self.btn_open = PillButton(text="Abrir", primary=True, size_hint_x=0.22)
        self.btn_open.bind(on_release=lambda *_: self._open_file_popup())

        top_bar.add_widget(self.btn_mode_pencil)
        top_bar.add_widget(self.btn_mode_ascii)
        top_bar.add_widget(self.btn_open)
        root.add_widget(top_bar)

        # --- Preview Area ---
        self.preview_img = KivyImage(allow_stretch=True, keep_ratio=True, size_hint_y=0.46)
        root.add_widget(self.preview_img)

        # --- Status Row ---
        status_row = BoxLayout(size_hint_y=None, height=dp(32), spacing=dp(8))
        self.status_lbl = Label(
            text="Toca 'Abrir' para elegir una foto de tu galería",
            color=TEXT_MUTED,
            font_size=dp(12),
            halign="left",
            valign="middle",
        )
        self.status_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.btn_orig = PillButton(text="Original", size_hint_x=None, width=dp(84))
        self.btn_orig.bind(on_release=lambda *_: self._toggle_original())
        status_row.add_widget(self.status_lbl)
        status_row.add_widget(self.btn_orig)
        root.add_widget(status_row)

        # --- Scrollable Controls ---
        self.controls_scroll = ScrollView(size_hint_y=0.42)
        self.controls_box = BoxLayout(
            orientation="vertical", spacing=dp(10), size_hint_y=None, padding=[0, dp(4)]
        )
        self.controls_box.bind(minimum_height=self.controls_box.setter("height"))
        self.controls_scroll.add_widget(self.controls_box)
        root.add_widget(self.controls_scroll)

        self._rebuild_controls()
        return root

    def _request_android_permissions(self) -> None:
        try:
            from android.permissions import Permission, request_permissions  # type: ignore[import-not-found]

            request_permissions(
                [
                    Permission.READ_EXTERNAL_STORAGE,
                    Permission.WRITE_EXTERNAL_STORAGE,
                ]
            )
        except Exception:
            pass

    def _set_mode(self, mode: str) -> None:
        self._mode = mode
        self.btn_mode_pencil.set_active(mode == "pencil")
        self.btn_mode_ascii.set_active(mode == "ascii")
        self._rebuild_controls()
        self._render_preview_async()

    def _toggle_original(self) -> None:
        if self._preview_source is None:
            return
        self._show_original = not self._show_original
        self.btn_orig.set_active(self._show_original)
        target = self._preview_source if self._show_original else (self._current_rendered or self._preview_source)
        self.preview_img.texture = _rgb_to_texture(target)

    def _rebuild_controls(self) -> None:
        self.controls_box.clear_widgets()
        if self._mode == "pencil":
            self._build_pencil_controls()
        else:
            self._build_ascii_controls()

    def _add_slider(self, title: str, mn: float, mx: float, val: float, on_change) -> None:
        row = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(54), spacing=dp(2))
        lbl = Label(text=f"{title}: {int(val)}", color=TEXT_MAIN, font_size=dp(12), halign="left")
        lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        sl = Slider(min=mn, max=mx, value=val, size_hint_y=None, height=dp(30))

        def _changed(_inst, value):
            lbl.text = f"{title}: {int(value)}"
            on_change(value)

        sl.bind(value=_changed)
        row.add_widget(lbl)
        row.add_widget(sl)
        self.controls_box.add_widget(row)

    def _build_pencil_controls(self) -> None:
        # Presets row
        p_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        for key in self._preset_keys:
            preset = PENCIL_PRESETS[key]
            short = preset.label.split()[-1].capitalize()
            btn = PillButton(text=short, active=(key == self._pencil_opts.preset))
            btn.bind(on_release=lambda _b, k=key: self._apply_preset(k))
            p_row.add_widget(btn)
        self.controls_box.add_widget(p_row)

        self._add_slider(
            "Nivel de detalle (%)", 1, 100, self._pencil_opts.detail_level, self._set_pencil_detail
        )
        self._add_slider(
            "Sombreado (%)", 0, 100, self._pencil_opts.shading, self._set_pencil_shading
        )

        cream_btn = PillButton(
            text="Papel crema: Sí" if self._pencil_opts.tinted_paper else "Papel crema: No",
            active=self._pencil_opts.tinted_paper,
            size_hint_y=None,
            height=dp(42),
        )
        cream_btn.bind(on_release=lambda *_: self._toggle_cream())
        self.controls_box.add_widget(cream_btn)

        save_btn = PillButton(text="Guardar boceto (PNG)", primary=True, size_hint_y=None, height=dp(46))
        save_btn.bind(on_release=lambda *_: self._export_async("pencil"))
        self.controls_box.add_widget(save_btn)

    def _build_ascii_controls(self) -> None:
        opts_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        ch_lbl = CHARSETS[self._ascii_opts.charset][0]
        bg_lbl = BACKGROUND_MODES[self._ascii_opts.background][0]

        btn_ch = PillButton(text=f"Estilo: {ch_lbl}")
        btn_ch.bind(on_release=lambda *_: self._cycle_charset())
        btn_bg = PillButton(text=f"Fondo: {bg_lbl}")
        btn_bg.bind(on_release=lambda *_: self._cycle_bg())
        opts_row.add_widget(btn_ch)
        opts_row.add_widget(btn_bg)
        self.controls_box.add_widget(opts_row)

        self._add_slider("Columnas ASCII", 40, 160, self._ascii_opts.columns, self._set_ascii_cols)

        vstyle_lbl = VIDEO_STYLES[self._ascii_opts.video_style][0]
        btn_vs = PillButton(text=f"Efecto video: {vstyle_lbl}", size_hint_y=None, height=dp(42))
        btn_vs.bind(on_release=lambda *_: self._cycle_vstyle())
        self.controls_box.add_widget(btn_vs)

        save_row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        btn_img = PillButton(text="Guardar PNG", primary=True)
        btn_img.bind(on_release=lambda *_: self._export_async("ascii_image"))
        btn_gif = PillButton(text="Generar GIF animado")
        btn_gif.bind(on_release=lambda *_: self._export_async("ascii_gif"))
        save_row.add_widget(btn_img)
        save_row.add_widget(btn_gif)
        self.controls_box.add_widget(save_row)

    def _apply_preset(self, key: str) -> None:
        self._pencil_opts = PencilOptions.from_preset(key)
        self._rebuild_controls()
        self._render_preview_async()

    def _set_pencil_detail(self, val: float) -> None:
        self._pencil_opts.detail_level = int(val)
        self._render_preview_async()

    def _set_pencil_shading(self, val: float) -> None:
        self._pencil_opts.shading = int(val)
        self._render_preview_async()

    def _toggle_cream(self) -> None:
        self._pencil_opts.tinted_paper = not self._pencil_opts.tinted_paper
        self._rebuild_controls()
        self._render_preview_async()

    def _cycle_charset(self) -> None:
        idx = (self._charset_keys.index(self._ascii_opts.charset) + 1) % len(self._charset_keys)
        self._ascii_opts.charset = self._charset_keys[idx]
        self._rebuild_controls()
        self._render_preview_async()

    def _cycle_bg(self) -> None:
        idx = (self._bg_keys.index(self._ascii_opts.background) + 1) % len(self._bg_keys)
        self._ascii_opts.background = self._bg_keys[idx]
        self._rebuild_controls()
        self._render_preview_async()

    def _cycle_vstyle(self) -> None:
        idx = (self._vstyle_keys.index(self._ascii_opts.video_style) + 1) % len(self._vstyle_keys)
        self._ascii_opts.video_style = self._vstyle_keys[idx]
        self._rebuild_controls()

    def _set_ascii_cols(self, val: float) -> None:
        self._ascii_opts.columns = int(val)
        self._render_preview_async()

    def _open_file_popup(self) -> None:
        start_dir = "/sdcard/DCIM" if platform == "android" and os.path.isdir("/sdcard/DCIM") else str(Path.home())
        chooser = FileChooserIconView(
            path=start_dir,
            filters=[f"*{ext}" for ext in SUPPORTED_IMAGE_EXTENSIONS],
        )
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        content.add_widget(chooser)

        btn_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        btn_cancel = PillButton(text="Cancelar")
        btn_ok = PillButton(text="Elegir foto", primary=True)
        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_ok)
        content.add_widget(btn_row)

        popup = Popup(title="Seleccionar foto", content=content, size_hint=(0.94, 0.88))
        btn_cancel.bind(on_release=popup.dismiss)

        def _confirm(*_args):
            if chooser.selection:
                popup.dismiss()
                self._load_photo(chooser.selection[0])

        btn_ok.bind(on_release=_confirm)
        popup.open()

    def _load_photo(self, path: str) -> None:
        try:
            img = load_image_rgb(path, max_dimension=1600)
        except Exception as exc:  # noqa: BLE001
            self.status_lbl.text = f"Error: {exc}"
            return
        self._source_path = Path(path)
        self._full_image = img
        self._preview_source = resize_for_preview(img, max_dimension=800)
        self._show_original = False
        self.btn_orig.set_active(False)
        self.status_lbl.text = f"Cargada: {self._source_path.name}"
        self._render_preview_async()

    def _render_preview_async(self) -> None:
        if self._preview_source is None:
            return
        self._req_id += 1
        req_id = self._req_id
        src = self._preview_source
        mode = self._mode
        p_opts = PencilOptions(**self._pencil_opts.__dict__)
        a_opts = AsciiOptions(**self._ascii_opts.__dict__)
        self.status_lbl.text = "Procesando..."

        def _job():
            try:
                out = render_pencil_sketch(src, p_opts) if mode == "pencil" else render_ascii_image(src, a_opts)
                Clock.schedule_once(lambda *_: self._apply_preview(req_id, out), 0)
            except Exception as exc:  # noqa: BLE001
                Clock.schedule_once(lambda *_: setattr(self.status_lbl, "text", f"Error: {exc}"), 0)

        threading.Thread(target=_job, daemon=True).start()

    def _apply_preview(self, req_id: int, out_rgb: np.ndarray) -> None:
        if req_id != self._req_id:
            return
        self._current_rendered = out_rgb
        if not self._show_original:
            self.preview_img.texture = _rgb_to_texture(out_rgb)
        name = self._source_path.name if self._source_path else "foto"
        self.status_lbl.text = f"Listo · {name}"

    def _export_async(self, kind: str) -> None:
        if self._full_image is None or self._preview_source is None:
            self.status_lbl.text = "Primero abre una foto"
            return
        ts = int(time.time())
        stem = self._source_path.stem if self._source_path else "gaviota"
        out_dir = _output_dir()
        full_img = self._full_image
        prev_img = self._preview_source
        p_opts = PencilOptions(**self._pencil_opts.__dict__)
        a_opts = AsciiOptions(**self._ascii_opts.__dict__)
        self.status_lbl.text = "Exportando..."

        def _job():
            try:
                if kind == "pencil":
                    dest = out_dir / f"{stem}_lapiz_{p_opts.preset}_{ts}.png"
                    save_image_rgb(render_pencil_sketch(full_img, p_opts), dest)
                elif kind == "ascii_image":
                    dest = out_dir / f"{stem}_ascii_{ts}.png"
                    save_image_rgb(render_ascii_image(full_img, a_opts), dest)
                else:
                    dest = out_dir / f"{stem}_ascii_{a_opts.video_style}_{ts}.gif"
                    render_ascii_video(prev_img, dest, a_opts)
                Clock.schedule_once(lambda *_: setattr(self.status_lbl, "text", f"Guardado: {dest.name}"), 0)
            except Exception as exc:  # noqa: BLE001
                Clock.schedule_once(lambda *_: setattr(self.status_lbl, "text", f"Error: {exc}"), 0)

        threading.Thread(target=_job, daemon=True).start()


if __name__ == "__main__":
    GaviotaMobileApp().run()
