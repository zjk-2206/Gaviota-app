"""Cross-platform resource path resolution (dev & PyInstaller bundles)."""

from __future__ import annotations

import sys
from pathlib import Path


def get_assets_dir() -> Path:
    """Return the path to the bundled `assets` directory."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidate = Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
        if candidate.is_dir():
            return candidate
    # Source tree: <repo>/src/gaviota/resources.py -> <repo>/assets
    repo_assets = Path(__file__).resolve().parents[2] / "assets"
    if repo_assets.is_dir():
        return repo_assets
    return Path.cwd() / "assets"


def get_asset_path(filename: str) -> Path:
    return get_assets_dir() / filename
