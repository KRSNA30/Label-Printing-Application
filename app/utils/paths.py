"""Runtime path helpers for source and packaged execution."""

from __future__ import annotations

import sys
from pathlib import Path


def executable_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    return Path(sys.argv[0]).resolve()


def bundled_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS).resolve()  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[2]


def asset_path(filename: str) -> Path | None:
    """Return an existing JPG/JPEG asset from internal bundled assets."""
    # Always check bundled root first (MEIPASS for exe, project root for dev)
    bundled = bundled_root() / "assets" / filename
    if bundled.exists():
        return bundled
    
    # Fallback for dev environment if bundled_root is miscalculated
    local = Path(__file__).resolve().parents[2] / "assets" / filename
    if local.exists():
        return local
        
    return None
