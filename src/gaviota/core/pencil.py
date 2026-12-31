"""Pencil sketch rendering engine with multiple artistic detail presets."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter, ImageOps

try:
    import cv2  # type: ignore[import-not-found]
except ImportError:
    cv2 = None  # type: ignore[assignment]


@dataclass(frozen=True)
class PencilPreset:
    key: str
    label: str
    description: str
    detail_level: int      # 1..100
    shading: int           # 0..100
    contrast: int          # 50..150
    paper_texture: int     # 0..100
    tinted_paper: bool


PENCIL_PRESETS: dict[str, PencilPreset] = {
    "suave": PencilPreset(
        key="suave",
        label="Boceto suave",
        description="Trazos limpios y minimalistas, ideal para retratos delicados.",
        detail_level=28,
        shading=25,
        contrast=95,
        paper_texture=15,
        tinted_paper=False,
    ),
    "clasico": PencilPreset(
        key="clasico",
        label="Lápiz clásico",
        description="Equilibrio natural entre contornos y sombreado de grafito.",
        detail_level=55,
        shading=48,
        contrast=105,
        paper_texture=25,
        tinted_paper=False,
    ),
    "detallado": PencilPreset(
        key="detallado",
        label="Grafito detallado",
        description="Mayor definición en texturas, líneas finas y volumen.",
        detail_level=78,
        shading=62,
        contrast=112,
        paper_texture=30,
        tinted_paper=True,
    ),
    "hiperdetallado": PencilPreset(
        key="hiperdetallado",
        label="Hiperdetallado",
        description="Máxima precisión tipo portaminas con micro-trazos y sombras ricas.",
        detail_level=95,
        shading=74,
        contrast=120,
        paper_texture=22,
        tinted_paper=True,
    ),
    "carboncillo": PencilPreset(
        key="carboncillo",
        label="Carboncillo",
        description="Sombras profundas, alto contraste y trazo expresivo.",
        detail_level=68,
        shading=88,
        contrast=132,
        paper_texture=45,
        tinted_paper=True,
    ),
}


@dataclass
class PencilOptions:
    preset: str = "clasico"
    detail_level: int = 55     # 1..100
    shading: int = 48          # 0..100
    contrast: int = 105        # 50..150
    paper_texture: int = 25    # 0..100
    tinted_paper: bool = False

    @classmethod
    def from_preset(cls, preset_key: str) -> "PencilOptions":
        p = PENCIL_PRESETS.get(preset_key, PENCIL_PRESETS["clasico"])
        return cls(
            preset=p.key,
            detail_level=p.detail_level,
            shading=p.shading,
            contrast=p.contrast,
            paper_texture=p.paper_texture,
            tinted_paper=p.tinted_paper,
        )


def _odd_kernel(size: float, minimum: int = 3, maximum: int = 151) -> int:
    k = int(round(size))
    k = max(minimum, min(maximum, k))
    if k % 2 == 0:
        k += 1
    return k


def _color_dodge(base: np.ndarray, blend: np.ndarray) -> np.ndarray:
    """Classic Photoshop-style color dodge blend for uint8 grayscale images."""
    base_f = base.astype(np.float32)
    denom = np.maximum(255.0 - blend.astype(np.float32), 1.0)
    dodged = (base_f * 255.0) / denom
    return np.clip(dodged, 0.0, 255.0)


def _gaussian_blur_u8(gray: np.ndarray, ksize: int) -> np.ndarray:
    if cv2 is not None:
        return cv2.GaussianBlur(gray, (ksize, ksize), 0)
    radius = max(0.8, ksize / 4.2)
    return np.asarray(
        Image.fromarray(gray, mode="L").filter(ImageFilter.GaussianBlur(radius=radius)),
        dtype=np.uint8,
    )


def _sobel_magnitude(gray: np.ndarray) -> np.ndarray:
    if cv2 is not None:
        gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        return cv2.magnitude(gx, gy)
    g = np.pad(gray.astype(np.float32), 1, mode="edge")
    gx = (
        -g[:-2, :-2] + g[:-2, 2:]
        - 2.0 * g[1:-1, :-2] + 2.0 * g[1:-1, 2:]
        - g[2:, :-2] + g[2:, 2:]
    )
    gy = (
        -g[:-2, :-2] - 2.0 * g[:-2, 1:-1] - g[:-2, 2:]
        + g[2:, :-2] + 2.0 * g[2:, 1:-1] + g[2:, 2:]
    )
    return np.hypot(gx, gy)


def _procedural_paper_grain(height: int, width: int, strength: float) -> np.ndarray:
    """Generate a subtle deterministic paper & diagonal graphite grain map centered at 1.0."""
    if strength <= 0.001:
        return np.ones((height, width), dtype=np.float32)

    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, (height, width)).astype(np.float32)
    if cv2 is not None:
        kernel = np.zeros((5, 5), dtype=np.float32)
        np.fill_diagonal(kernel, 1.0 / 5.0)
        grain = cv2.filter2D(noise, -1, kernel)
    else:
        # Vectorized diagonal 5-tap average without OpenCV
        grain = (
            noise
            + np.roll(noise, (1, 1), axis=(0, 1))
            + np.roll(noise, (-1, -1), axis=(0, 1))
            + np.roll(noise, (2, 2), axis=(0, 1))
            + np.roll(noise, (-2, -2), axis=(0, 1))
        ) * 0.2
    std = float(np.std(grain)) + 1e-6
    grain = np.clip(grain / (2.5 * std), -1.0, 1.0)
    return 1.0 + grain * (0.09 * strength)


def render_pencil_sketch(image_rgb: np.ndarray, options: PencilOptions | None = None) -> np.ndarray:
    """Convert an RGB uint8 image into a realistic pencil sketch (RGB uint8)."""
    opts = options or PencilOptions()
    h, w = image_rgb.shape[:2]
    scale_ref = max(h, w) / 1000.0

    detail = np.clip(opts.detail_level, 1, 100) / 100.0
    shading = np.clip(opts.shading, 0, 100) / 100.0
    contrast = np.clip(opts.contrast, 50, 150) / 100.0
    paper_strength = np.clip(opts.paper_texture, 0, 100) / 100.0

    if cv2 is not None:
        gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    else:
        gray = np.clip(
            0.299 * image_rgb[:, :, 0] + 0.587 * image_rgb[:, :, 1] + 0.114 * image_rgb[:, :, 2],
            0,
            255,
        ).astype(np.uint8)

    # 1. Pre-conditioning based on detail level:
    if detail < 0.45:
        if cv2 is not None:
            sigma_color = 45 + (0.45 - detail) * 60
            gray_prep = cv2.bilateralFilter(gray, 7, sigma_color, 45)
        else:
            radius = 1.0 + (0.45 - detail) * 2.2
            gray_prep = np.asarray(
                Image.fromarray(gray, mode="L").filter(ImageFilter.GaussianBlur(radius=radius)),
                dtype=np.uint8,
            )
    else:
        if cv2 is not None:
            clahe_clip = 1.2 + (detail - 0.45) * 3.2
            clahe = cv2.createCLAHE(clipLimit=clahe_clip, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)
        else:
            enhanced = np.asarray(ImageOps.autocontrast(Image.fromarray(gray, mode="L"), cutoff=1), dtype=np.uint8)
        mix = min(1.0, (detail - 0.45) / 0.55)
        gray_prep = np.clip(
            gray.astype(np.float32) * (1.0 - 0.65 * mix) + enhanced.astype(np.float32) * (0.65 * mix),
            0,
            255,
        ).astype(np.uint8)
        if detail > 0.72:
            blur_usm = _gaussian_blur_u8(gray_prep, _odd_kernel(max(3, 5 * scale_ref), minimum=3, maximum=15))
            amount = 0.35 + (detail - 0.72) * 1.6
            gray_prep = np.clip(
                gray_prep.astype(np.float32) * (1.0 + amount) - blur_usm.astype(np.float32) * amount,
                0,
                255,
            ).astype(np.uint8)

    # 2. Multi-scale color dodge
    inverted = 255 - gray_prep

    broad_k = _odd_kernel((35 - detail * 14) * max(0.6, scale_ref), minimum=9, maximum=121)
    broad_blur = _gaussian_blur_u8(inverted, broad_k)
    sketch_broad = _color_dodge(gray_prep, broad_blur)

    fine_k = _odd_kernel((13 - detail * 8) * max(0.6, scale_ref), minimum=3, maximum=41)
    fine_blur = _gaussian_blur_u8(inverted, fine_k)
    sketch_fine = _color_dodge(gray_prep, fine_blur)

    fine_weight = 0.20 + detail * 0.55
    sketch = sketch_broad * (1.0 - fine_weight) + sketch_fine * fine_weight

    # 3. Fine contour & micro-edge reinforcement for higher detail presets
    if detail > 0.35:
        mag = _sobel_magnitude(gray_prep)
        p95 = float(np.percentile(mag, 95)) + 1e-5
        edges = np.clip(mag / p95, 0.0, 1.0)
        edge_strength = (detail - 0.35) * 0.52
        sketch = sketch * (1.0 - edge_strength * np.power(edges, 1.25))

    # 4. Graphite shading
    if shading > 0.01:
        shadow_map = 1.0 - (gray_prep.astype(np.float32) / 255.0)
        tone_darken = 1.0 - (shading * 0.42) * np.power(shadow_map, 1.35)
        sketch = sketch * tone_darken
        gamma = 1.0 + shading * 0.65
        sketch = 255.0 * np.power(np.clip(sketch / 255.0, 0.0, 1.0), gamma)

    # 5. Charcoal extra boost
    if opts.preset == "carboncillo":
        sketch = 255.0 * np.power(np.clip(sketch / 255.0, 0.0, 1.0), 1.22)

    # 6. Contrast adjustment around paper highlight
    if abs(contrast - 1.0) > 0.01:
        pivot = 215.0
        sketch = pivot + (sketch - pivot) * contrast

    # 7. Subtle procedural paper grain
    if paper_strength > 0.01:
        grain = _procedural_paper_grain(h, w, paper_strength)
        sketch = sketch * grain

    sketch_u8 = np.clip(sketch, 0.0, 255.0).astype(np.uint8)

    # 8. Paper tone
    if opts.tinted_paper:
        s = sketch_u8.astype(np.float32) / 255.0
        r = 31.0 + s * (246.0 - 31.0)
        g = 30.0 + s * (242.0 - 30.0)
        b = 28.0 + s * (233.0 - 28.0)
        return np.stack([r, g, b], axis=-1).clip(0, 255).astype(np.uint8)

    return np.stack([sketch_u8, sketch_u8, sketch_u8], axis=-1)
