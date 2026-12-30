# -*- mode: python ; coding: utf-8 -*-
"""Spec PyInstaller de PilotDeck (onedir, deux exécutables : GUI + console tools)."""

import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))  # noqa: F821


def _abs(*parts):
    return os.path.join(ROOT, *parts)


datas = [
    (_abs("assets", "models", "face_landmarker.task"), os.path.join("assets", "models")),
    (_abs("assets", "sample", "portrait.jpg"), os.path.join("assets", "sample")),
    (_abs("pilotdeck", "bridge", "NPClient64.dll"), os.path.join("pilotdeck", "bridge")),
    (_abs("pilotdeck", "bridge", "NPClient.dll"), os.path.join("pilotdeck", "bridge")),
]
if os.path.exists(_abs("assets", "icon.ico")):
    datas.append((_abs("assets", "icon.ico"), "assets"))

binaries = []
hiddenimports = []
for pkg in ("mediapipe", "cv2"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

hiddenimports += ["PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"]

# matplotlib est importe par mediapipe.tasks.python.vision.drawing_utils -> OBLIGATOIRE
# matplotlib (et PIL, sa dependance) est importe par mediapipe.tasks.python.vision -> OBLIGATOIRE
excludes = ["tkinter", "sounddevice", "scipy", "IPython", "pytest", "pytest_asyncio"]

a = Analysis(
    [_abs("launcher.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe_gui = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PilotDeck",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=_abs("assets", "icon.ico") if os.path.exists(_abs("assets", "icon.ico")) else None,
)

exe_cli = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PilotDeck-tools",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe_gui,
    exe_cli,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PilotDeck",
)
