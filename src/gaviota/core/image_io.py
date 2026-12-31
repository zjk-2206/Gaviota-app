"""Unicode-safe image loading and saving utilities (Windows & Linux)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

try:
    import cv2  # type: ignore[import-not-found]
except ImportError:
    cv2 = None  # type: ignore[assignment]


SUPPORTED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif")


def load_image_rgb(path: str | Path, max_dimension: int | None = None) -> np.ndarray:
    """Load an image file into an RGB uint8 numpy array, applying EXIF orientation."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"No se encontró la imagen: {file_path}")

    with Image.open(file_path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            background = Image.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            background.paste(rgba, mask=rgba.split()[3])
            rgb_img = background
        else:
            rgb_img = img.convert("RGB")

        if max_dimension is not None:
            w, h = rgb_img.size
            longest = max(w, h)
            if longest > max_dimension:
                scale = max_dimension / float(longest)
                new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
                rgb_img = rgb_img.resize(new_size, Image.Resampling.LANCZOS)

        return np.array(rgb_img, dtype=np.uint8)


def save_image_rgb(image_rgb: np.ndarray, path: str | Path, quality: int = 95) -> Path:
    """Save an RGB uint8 numpy array to disk safely with Unicode path support."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pil_img = Image.fromarray(image_rgb.astype(np.uint8), mode="RGB")
    ext = out_path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        pil_img.save(out_path, format="JPEG", quality=quality, subsampling=0)
    elif ext == ".webp":
        pil_img.save(out_path, format="WEBP", quality=quality)
    else:
        pil_img.save(out_path, format="PNG")
    return out_path


def resize_for_preview(image_rgb: np.ndarray, max_dimension: int = 1280) -> np.ndarray:
    """Downscale an RGB image for fast interactive preview while preserving aspect ratio."""
    h, w = image_rgb.shape[:2]
    longest = max(h, w)
    if longest <= max_dimension:
        return image_rgb
    scale = max_dimension / float(longest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    if cv2 is not None:
        return cv2.resize(image_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return np.asarray(
        Image.fromarray(image_rgb, mode="RGB").resize((new_w, new_h), Image.Resampling.LANCZOS),
        dtype=np.uint8,
    )
