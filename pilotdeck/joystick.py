"""Boutons joystick via l'API winmm (joyGetPosEx) — Windows uniquement, 100 % optionnel.

Permet de lier « Recentrer » et « Pause » à un bouton de manette/joystick. Aucun pilote
supplémentaire : winmm expose jusqu'à 16 boutons par périphérique (DirectInput/XInput
récents passent par HID et restent visibles de joyGetPosEx dans la plupart des cas).

Hors Windows, tout est inerte (joy_count() == 0).
"""

from __future__ import annotations

import ctypes
import os
import threading
import time
from typing import Callable, Optional

JOY_RETURNALL = 0xFF
MAX_JOYS = 16
MAX_BUTTONS = 32

# cache du module winmm (None = indisponible / hors Windows)
_MM = None
_MM_LOADED = False


class JOYINFOEX(ctypes.Structure):
    _fields_ = [
        ("dwSize", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("dwXpos", ctypes.c_uint32),
        ("dwYpos", ctypes.c_uint32),
        ("dwZpos", ctypes.c_uint32),
        ("dwRpos", ctypes.c_uint32),
        ("dwUpos", ctypes.c_uint32),
        ("dwVpos", ctypes.c_uint32),
        ("dwButtons", ctypes.c_uint32),
        ("dwButtonNumber", ctypes.c_uint32),
        ("dwPOV", ctypes.c_uint32),
        ("dwReserved1", ctypes.c_uint32),
        ("dwReserved2", ctypes.c_uint32),
    ]


def _winmm():
    global _MM, _MM_LOADED
    if _MM_LOADED:
        return _MM
    _MM_LOADED = True
    if os.name != "nt":
        _MM = None
        return None
    try:
        mm = ctypes.WinDLL("winmm")
        mm.joyGetNumDevs.restype = ctypes.c_uint32
        mm.joyGetPosEx.argtypes = [ctypes.c_uint32, ctypes.POINTER(JOYINFOEX)]
        mm.joyGetPosEx.restype = ctypes.c_uint32
        _MM = mm
    except Exception:  # pragma: no cover - Windows
        _MM = None
    return _MM


def joy_count() -> int:
    """Nombre de joysticks visibles par winmm (0 hors Windows)."""
    mm = _winmm()
    if mm is None:
        return 0
    try:
        n = int(mm.joyGetNumDevs())
        return max(0, min(MAX_JOYS, n))
    except Exception:
        return 0


def read_buttons(joy_id: int) -> int:
    """Masque des boutons appuyés, ou -1 si le périphérique ne répond pas."""
    mm = _winmm()
    if mm is None:
        return -1
    try:
        info = JOYINFOEX()
        info.dwSize = ctypes.sizeof(JOYINFOEX)
        info.dwFlags = JOY_RETURNALL
        rc = int(mm.joyGetPosEx(int(joy_id), ctypes.byref(info)))
        if rc != 0:
            return -1
        return int(info.dwButtons)
    except Exception:
        return -1


def format_binding(binding) -> str:
    """(joy, bouton) -> « J1·B5 » ; None -> « — »."""
    if not binding or len(binding) < 2:
        return "—"
    try:
        return f"J{int(binding[0])}·B{int(binding[1])}"
    except (TypeError, ValueError):
        return "—"


def parse_binding(value) -> Optional[tuple[int, int]]:
    """Normalise [joy, bouton] depuis les réglages (JSON) -> (int, int) ou None."""
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    try:
        joy, btn = int(value[0]), int(value[1])
    except (TypeError, ValueError):
        return None
    if not (0 <= joy < MAX_JOYS and 0 <= btn < MAX_BUTTONS):
        return None
    return joy, btn


class ButtonWatcher:
    """Détection non bloquante d'un nouvel appui (pour la boîte de dialogue de capture)."""

    def __init__(self) -> None:
        self._base: Optional[dict[int, int]] = None

    def poll(self) -> Optional[tuple[int, int]]:
        """À appeler ~30 fois/s. Renvoie (joy, bouton) au premier appui, sinon None."""
        n = joy_count()
        if self._base is None:
            self._base = {j: read_buttons(j) for j in range(n)}
            return None
        for j, base in list(self._base.items()):
            mask = read_buttons(j)
            if mask < 0:
                continue
            base_ok = base if base >= 0 else 0
            new = mask & ~base_ok
            if new:
                for b in range(MAX_BUTTONS):
                    if new & (1 << b):
                        return j, b
        return None


class JoystickBinder(threading.Thread):
    """Surveille les boutons liés et déclenche ``callback(action)`` sur front montant."""

    def __init__(self, bindings_fn: Callable[[], dict], callback: Callable[[str], None],
                 period: float = 0.03):
        super().__init__(daemon=True, name="PilotDeckJoystick")
        self._bindings_fn = bindings_fn
        self._callback = callback
        self._period = period
        self._stop = threading.Event()
        self._prev: dict[tuple[int, int], bool] = {}

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:  # pragma: no cover - matériel
        if joy_count() <= 0:
            return
        while not self._stop.is_set():
            try:
                binds = self._bindings_fn() or {}
            except Exception:
                binds = {}
            for action, raw in binds.items():
                b = parse_binding(raw)
                if b is None:
                    continue
                mask = read_buttons(b[0])
                if mask < 0:
                    self._prev[b] = False
                    continue
                pressed = bool(mask & (1 << b[1]))
                was = self._prev.get(b, False)
                self._prev[b] = pressed
                if pressed and not was:
                    try:
                        self._callback(action)
                    except Exception:
                        pass
            self._stop.wait(self._period)


__all__ = [
    "JOYINFOEX", "joy_count", "read_buttons", "format_binding", "parse_binding",
    "ButtonWatcher", "JoystickBinder", "MAX_BUTTONS", "MAX_JOYS",
]
