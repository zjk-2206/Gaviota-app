"""Fast vectorized color-preserving ASCII art engine (image, HTML, MP4 & GIF video)."""

from __future__ import annotations

import html
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

try:
    import cv2  # type: ignore[import-not-found]
except ImportError:
    cv2 = None  # type: ignore[assignment]


CHARSETS: dict[str, tuple[str, str]] = {
    "clasico": ("Clásico", " .:-=+*#%@"),
    "detallado": ("Detallado", " .'`^\",:;Il!i><~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"),
    "bloques": ("Bloques", " ░▒▓█"),
    "matrix": ("Terminal / Matrix", " .:;+=xX$&0123456789"),
    "binario": ("Binario", " 01"),
}

BACKGROUND_MODES: dict[str, tuple[str, tuple[int, int, int] | None]] = {
    "oscuro": ("Oscuro suave", (15, 17, 21)),
    "negro": ("Negro puro", (0, 0, 0)),
    "claro": ("Papel claro", (245, 243, 238)),
    "tenue": ("Color de fondo tenue", None),
}

VIDEO_STYLES: dict[str, tuple[str, str]] = {
    "revelado": ("Revelado progresivo", "La imagen se dibuja progresivamente en caracteres ASCII a color."),
    "matrix": ("Lluvia Matrix a color", "Columnas de caracteres caen revelando la foto con sus colores originales."),
    "vivo": ("Caracteres vivos", "Los caracteres mutan sutilmente manteniendo la foto y sus colores."),
    "enfoque": ("Enfoque progresivo", "Evoluciona desde baja resolución hasta el detalle completo."),
}


@dataclass
class AsciiOptions:
    columns: int = 110            # 40..220
    charset: str = "clasico"      # key in CHARSETS
    font_size: int = 13           # 8..22
    background: str = "oscuro"    # key in BACKGROUND_MODES
    color_boost: float = 1.15     # 0.6..1.8
    brightness: float = 1.10      # 0.6..1.6
    # Video-specific
    video_style: str = "matrix"   # key in VIDEO_STYLES
    duration_sec: float = 4.0     # 2.0..12.0
    fps: int = 24                 # 12..30


_FONT_CANDIDATES = [
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuMono-B.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
    # Android
    "/system/fonts/DroidSansMono.ttf",
    "/system/fonts/RobotoMono-Regular.ttf",
    "/system/fonts/CutiveMono.ttf",
    # Windows
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/lucon.ttf",
    "C:/Windows/Fonts/courbd.ttf",
    "C:/Windows/Fonts/cour.ttf",
]


def _load_mono_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _FONT_CANDIDATES:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, font_size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=font_size)
    except TypeError:
        return ImageFont.load_default()


def _build_glyph_atlas(chars: str, font_size: int) -> tuple[np.ndarray, int, int]:
    """Pre-rasterize each glyph into a float32 mask array of shape (len(chars), cell_h, cell_w)."""
    font = _load_mono_font(font_size)
    # Measure standard monospace cell dimensions
    bbox = font.getbbox("M")
    cell_w = max(5, int(round((bbox[2] - bbox[0]) * 1.05)))
    cell_h = max(8, int(round(font_size * 1.22)))

    masks = np.zeros((len(chars), cell_h, cell_w), dtype=np.float32)
    for idx, ch in enumerate(chars):
        img = Image.new("L", (cell_w, cell_h), 0)
        draw = ImageDraw.Draw(img)
        ch_bbox = font.getbbox(ch)
        ch_w = ch_bbox[2] - ch_bbox[0]
        ch_h = ch_bbox[3] - ch_bbox[1]
        x = (cell_w - ch_w) // 2 - ch_bbox[0]
        y = (cell_h - ch_h) // 2 - ch_bbox[1]
        draw.text((x, y), ch, fill=255, font=font)
        masks[idx] = np.asarray(img, dtype=np.float32) / 255.0

    return masks, cell_w, cell_h


def _resize_rgb(arr: np.ndarray, size_wh: tuple[int, int], nearest: bool = False) -> np.ndarray:
    w, h = size_wh
    if cv2 is not None:
        interp = cv2.INTER_NEAREST if nearest else cv2.INTER_AREA
        return cv2.resize(arr, (w, h), interpolation=interp)
    resample = Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR
    return np.asarray(Image.fromarray(arr).resize((w, h), resample), dtype=arr.dtype)


def _enhance_colors(rgb: np.ndarray, saturation_scale: float, brightness_scale: float) -> np.ndarray:
    """Adjust saturation and luminance while keeping natural color fidelity."""
    if cv2 is not None:
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * saturation_scale, 0.0, 255.0)
        hsv[:, :, 2] = np.clip(hsv[:, :, 2] * brightness_scale, 0.0, 255.0)
        return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    pil = Image.fromarray(rgb, mode="RGB")
    pil = ImageEnhance.Color(pil).enhance(saturation_scale)
    pil = ImageEnhance.Brightness(pil).enhance(brightness_scale)
    return np.asarray(pil, dtype=np.uint8)


def _sample_grid(
    image_rgb: np.ndarray,
    columns: int,
    cell_w: int,
    cell_h: int,
    color_boost: float,
    brightness: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Downsample image to ASCII grid (rows, cols) returning (colors_rgb, luminance_0_1)."""
    h, w = image_rgb.shape[:2]
    cols = max(16, int(columns))
    aspect_ratio = (h / float(w)) * (cell_w / float(cell_h))
    rows = max(10, int(round(cols * aspect_ratio)))

    small = _resize_rgb(image_rgb, (cols, rows), nearest=False)
    enhanced = _enhance_colors(small, color_boost, brightness)
    # Perceptual luminance from original small image
    lum = (
        0.299 * small[:, :, 0].astype(np.float32)
        + 0.587 * small[:, :, 1].astype(np.float32)
        + 0.114 * small[:, :, 2].astype(np.float32)
    ) / 255.0
    return enhanced, np.clip(lum, 0.0, 1.0)


def _compose_grid_frame(
    char_indices: np.ndarray,
    fg_colors: np.ndarray,
    glyph_masks: np.ndarray,
    bg_mode: str,
    bg_override: np.ndarray | None = None,
) -> np.ndarray:
    """Vectorized composition of a colored ASCII frame into an RGB uint8 numpy array."""
    rows, cols = char_indices.shape
    _, cell_h, cell_w = glyph_masks.shape

    # Shape: (rows, cols, cell_h, cell_w, 1)
    alpha = glyph_masks[char_indices][..., None]
    fg = fg_colors.astype(np.float32)[:, :, None, None, :]

    if bg_override is not None:
        bg = bg_override.astype(np.float32)[:, :, None, None, :]
    else:
        bg_tuple = BACKGROUND_MODES.get(bg_mode, BACKGROUND_MODES["oscuro"])[1]
        if bg_tuple is None:
            # Subtle darkened version of each cell's own color
            bg = (fg * 0.18)
        else:
            bg = np.array(bg_tuple, dtype=np.float32).reshape(1, 1, 1, 1, 3)

    blended = fg * alpha + bg * (1.0 - alpha)
    # Reorder to (rows * cell_h, cols * cell_w, 3)
    frame = blended.transpose(0, 2, 1, 3, 4).reshape(rows * cell_h, cols * cell_w, 3)
    return np.clip(frame, 0.0, 255.0).astype(np.uint8)


def _prepare_ascii_data(image_rgb: np.ndarray, options: AsciiOptions):
    chars = CHARSETS.get(options.charset, CHARSETS["clasico"])[1]
    if options.background == "claro":
        # On light paper, denser glyphs represent darker areas
        chars = chars[::-1]
    glyph_masks, cell_w, cell_h = _build_glyph_atlas(chars, options.font_size)
    colors, lum = _sample_grid(
        image_rgb,
        columns=options.columns,
        cell_w=cell_w,
        cell_h=cell_h,
        color_boost=options.color_boost,
        brightness=options.brightness,
    )
    if options.background == "claro":
        # Ensure light colors remain visible on light paper by slightly darkening highlights
        colors = np.clip(colors.astype(np.float32) * 0.85, 0, 230).astype(np.uint8)

    n_chars = len(chars)
    char_indices = np.clip((lum * (n_chars - 1)).round().astype(np.int32), 0, n_chars - 1)
    return chars, glyph_masks, cell_w, cell_h, colors, lum, char_indices


def render_ascii_image(image_rgb: np.ndarray, options: AsciiOptions | None = None) -> np.ndarray:
    """Render an RGB image as a color-preserving ASCII art image (RGB uint8)."""
    opts = options or AsciiOptions()
    _, glyph_masks, _, _, colors, _, char_indices = _prepare_ascii_data(image_rgb, opts)
    return _compose_grid_frame(char_indices, colors, glyph_masks, opts.background)


def export_ascii_html(image_rgb: np.ndarray, out_path: str | Path, options: AsciiOptions | None = None) -> Path:
    """Export the colored ASCII art as a standalone HTML document with selectable text."""
    opts = options or AsciiOptions()
    chars, _, _, _, colors, _, char_indices = _prepare_ascii_data(image_rgb, opts)
    bg_tuple = BACKGROUND_MODES.get(opts.background, BACKGROUND_MODES["oscuro"])[1] or (12, 14, 18)
    bg_hex = f"#{bg_tuple[0]:02x}{bg_tuple[1]:02x}{bg_tuple[2]:02x}"

    rows, cols = char_indices.shape
    lines: list[str] = []
    for r in range(rows):
        spans: list[str] = []
        for c in range(cols):
            ch = html.escape(chars[int(char_indices[r, c])])
            red, green, blue = colors[r, c]
            spans.append(f'<span style="color:rgb({red},{green},{blue})">{ch}</span>')
        lines.append("".join(spans))

    doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Gaviota — Arte ASCII a Color</title>
<style>
  body {{
    margin: 0;
    padding: 24px;
    background: {bg_hex};
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 100vh;
  }}
  pre {{
    font-family: "DejaVu Sans Mono", "Consolas", "Courier New", monospace;
    font-size: {opts.font_size}px;
    line-height: 1.05;
    letter-spacing: 0.04em;
    margin: 0;
    user-select: all;
  }}
</style>
</head>
<body>
<pre>{"\n".join(lines)}</pre>
</body>
</html>
"""
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
    return target


def render_ascii_video(
    image_rgb: np.ndarray,
    out_path: str | Path,
    options: AsciiOptions | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    is_cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Render an animated color-preserving ASCII video (.mp4 or .gif) from a static photo."""
    opts = options or AsciiOptions()
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    chars, glyph_masks, cell_w, cell_h, colors, lum, base_indices = _prepare_ascii_data(image_rgb, opts)
    rows, cols = base_indices.shape
    n_chars = len(chars)
    total_frames = max(12, int(round(opts.duration_sec * opts.fps)))
    rng = np.random.default_rng(1234)

    # Pre-compute per-style animation state
    style = opts.video_style
    if style == "matrix":
        col_speeds = rng.uniform(0.75, 1.45, size=cols)
        col_offsets = rng.uniform(-0.35, 0.0, size=cols)
        row_norm = np.linspace(0.0, 1.0, rows)[:, None]
    elif style == "revelado":
        # Organic top-left to bottom-right + slight noise wave
        yy, xx = np.mgrid[0:rows, 0:cols]
        reveal_map = (0.65 * (yy / max(1, rows - 1)) + 0.35 * (xx / max(1, cols - 1)))
        reveal_map += rng.uniform(-0.08, 0.08, size=(rows, cols))
        reveal_map = (reveal_map - reveal_map.min()) / (reveal_map.max() - reveal_map.min() + 1e-6)
    elif style == "enfoque":
        # Precompute coarse-to-fine levels
        pass

    ext = target.suffix.lower()
    is_gif = ext == ".gif" or cv2 is None
    if is_gif and ext != ".gif":
        target = target.with_suffix(".gif")
    writer = None
    gif_frames: list[Image.Image] = []

    frame_h = rows * cell_h
    frame_w = cols * cell_w
    # Ensure even dimensions for MP4 codecs
    pad_h = frame_h % 2
    pad_w = frame_w % 2

    if not is_gif:
        assert cv2 is not None
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(target), fourcc, float(opts.fps), (frame_w + pad_w, frame_h + pad_h))
        if not writer.isOpened():
            raise RuntimeError("No se pudo inicializar el codificador de video MP4.")

    try:
        for f in range(total_frames):
            if is_cancelled and is_cancelled():
                raise InterruptedError("Exportación de video cancelada.")

            t = f / float(max(1, total_frames - 1))  # 0.0 .. 1.0
            frame_indices = base_indices.copy()
            frame_colors = colors.copy()

            if style == "matrix":
                # Rain heads sweep down each column from 0..1.35 during first 75% of video,
                # then settle on the full colored photo with subtle shimmer
                head_y = (t * 1.45) * col_speeds[None, :] + col_offsets[None, :]
                dist = head_y - row_norm  # > 0 means already passed

                not_reached = dist < 0.0
                leading_edge = (dist >= 0.0) & (dist < 0.07)
                trail = (dist >= 0.07) & (dist < 0.22)

                # Unreached cells stay empty
                frame_indices[not_reached] = 0
                frame_colors[not_reached] = 0

                # Trail cells flicker random characters before locking in
                if np.any(trail):
                    rand_chars = rng.integers(max(1, n_chars // 3), n_chars, size=(rows, cols))
                    flicker = trail & (rng.random((rows, cols)) < 0.55)
                    frame_indices[flicker] = rand_chars[flicker]

                # Leading edge glows brightly (tinted toward original color + white)
                if np.any(leading_edge):
                    rand_head = rng.integers(max(1, n_chars // 2), n_chars, size=(rows, cols))
                    frame_indices[leading_edge] = rand_head[leading_edge]
                    bright = np.clip(frame_colors[leading_edge].astype(np.float32) * 0.5 + 165.0, 0, 255)
                    frame_colors[leading_edge] = bright.astype(np.uint8)

                # Subtle living shimmer after reveal
                if t > 0.65:
                    shimmer = (dist >= 0.22) & (rng.random((rows, cols)) < 0.03)
                    jitter = rng.integers(-1, 2, size=(rows, cols))
                    frame_indices[shimmer] = np.clip(frame_indices[shimmer] + jitter[shimmer], 0, n_chars - 1)

            elif style == "revelado":
                # Smooth sweep during first 78% of video, hold final image for last 22%
                progress = min(1.0, t / 0.78)
                threshold = progress * 1.12
                hidden = reveal_map > threshold
                settling = (reveal_map <= threshold) & (reveal_map > threshold - 0.12)

                frame_indices[hidden] = 0
                frame_colors[hidden] = 0

                if np.any(settling):
                    rand_chars = rng.integers(1, n_chars, size=(rows, cols))
                    frame_indices[settling] = rand_chars[settling]
                    boosted = np.clip(frame_colors[settling].astype(np.float32) * 1.25 + 30.0, 0, 255)
                    frame_colors[settling] = boosted.astype(np.uint8)

            elif style == "vivo":
                # Characters subtly oscillate around their target density + gentle luminance wave
                wave = 0.5 + 0.5 * np.sin(2.0 * np.pi * t + np.linspace(0, 3.0, cols)[None, :])
                mutate_mask = rng.random((rows, cols)) < (0.08 + 0.08 * wave)
                delta = rng.integers(-1, 2, size=(rows, cols))
                frame_indices[mutate_mask] = np.clip(
                    base_indices[mutate_mask] + delta[mutate_mask], 0, n_chars - 1
                )
                # Gentle color pulse (±8%)
                pulse = 0.96 + 0.08 * wave[:, :, None]
                frame_colors = np.clip(colors.astype(np.float32) * pulse, 0, 255).astype(np.uint8)

            elif style == "enfoque":
                # Blocky coarse ASCII smoothly refines to crisp full resolution
                focus_t = min(1.0, t / 0.75)
                block = max(1, int(round(1 + (1.0 - focus_t) ** 1.8 * 7)))
                if block > 1:
                    small_r = max(2, rows // block)
                    small_c = max(2, cols // block)
                    coarse_colors = _resize_rgb(colors, (small_c, small_r), nearest=False)
                    frame_colors = _resize_rgb(coarse_colors, (cols, rows), nearest=True)
                    lum_u8 = np.clip(lum * 255.0, 0, 255).astype(np.uint8)
                    coarse_lum = _resize_rgb(lum_u8, (small_c, small_r), nearest=False)
                    up_lum = _resize_rgb(coarse_lum, (cols, rows), nearest=True).astype(np.float32) / 255.0
                    frame_indices = np.clip((up_lum * (n_chars - 1)).round().astype(np.int32), 0, n_chars - 1)

            frame_rgb = _compose_grid_frame(frame_indices, frame_colors, glyph_masks, opts.background)
            if pad_h or pad_w:
                frame_rgb = np.pad(frame_rgb, ((0, pad_h), (0, pad_w), (0, 0)), mode="edge")

            if is_gif:
                # Cap GIF width for reasonable file size
                pil_frame = Image.fromarray(frame_rgb)
                if pil_frame.width > 960:
                    ratio = 960 / float(pil_frame.width)
                    pil_frame = pil_frame.resize(
                        (960, max(1, int(round(pil_frame.height * ratio)))),
                        Image.Resampling.LANCZOS,
                    )
                gif_frames.append(pil_frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))
            else:
                assert writer is not None
                writer.write(cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR))

            if on_progress:
                on_progress(f + 1, total_frames)

        if is_gif and gif_frames:
            frame_ms = max(20, int(round(1000.0 / opts.fps)))
            gif_frames[0].save(
                target,
                save_all=True,
                append_images=gif_frames[1:],
                duration=frame_ms,
                loop=0,
                optimize=True,
            )
    finally:
        if writer is not None:
            writer.release()

    return target
