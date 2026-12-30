"""Chemins des ressources (dev et exécutable PyInstaller)."""

from __future__ import annotations

import sys
from pathlib import Path


def _base() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def resource_path(*parts: str) -> Path:
    return _base().joinpath(*parts)


def model_path() -> Path:
    return resource_path("assets", "models", "face_landmarker.task")


def bridge_source_dir() -> Path:
    return resource_path("pilotdeck", "bridge")


def sample_image_path() -> Path:
    return resource_path("assets", "sample", "portrait.jpg")


def icon_path() -> Path:
    return resource_path("assets", "icon.ico")


__all__ = ["resource_path", "model_path", "bridge_source_dir", "sample_image_path", "icon_path"]
