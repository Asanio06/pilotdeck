"""Précision temporelle Windows et attente hybride (sans dépendance).

Sur Windows, ``time.sleep`` / ``Event.wait`` ont une granularité par défaut de ~15,6 ms
(résolution du timer système) : une boucle à 120 Hz (8,33 ms) « saute » alors des tours et
écrit des paquets irréguliers → saccades dans le sim. ``timeBeginPeriod(1)`` ramène la
granularité à ~1 ms ; ``wait_until`` complète avec une micro-attente active (< 1 ms) pour
un cadencement régulier. Sous Linux/macOS, tout est sans effet (horloge déjà précise).
"""

from __future__ import annotations

import os
import time

_period_set = False


def begin_precision() -> None:
    """Demande une résolution timer 1 ms (Windows uniquement, idempotent)."""
    global _period_set
    if os.name != "nt" or _period_set:
        return
    try:
        import ctypes

        winmm = ctypes.WinDLL("winmm")
        if int(winmm.timeBeginPeriod(1)) == 0:
            _period_set = True
    except Exception:
        pass


def end_precision() -> None:
    """Rend la main au système (timeEndPeriod)."""
    global _period_set
    if os.name != "nt" or not _period_set:
        return
    try:
        import ctypes

        ctypes.WinDLL("winmm").timeEndPeriod(1)
    except Exception:
        pass
    _period_set = False


def boost_current_thread(priority: int = 2) -> None:
    """Priorité du thread courant sous Windows (1 = ABOVE_NORMAL, 2 = HIGHEST)."""
    if os.name != "nt":
        return
    try:
        import ctypes

        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentThread.restype = ctypes.c_void_p
        k32.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
        k32.SetThreadPriority(ctypes.c_void_p(k32.GetCurrentThread()), int(priority))
    except Exception:
        pass


def wait_until(deadline: float, sleeper=None, spin_margin: float = 0.0012) -> None:
    """Attend jusqu'à ``deadline`` (time.perf_counter()) : wait puis micro-attente active."""
    delay = deadline - time.perf_counter()
    if delay <= 0.0:
        return
    if delay > spin_margin:
        rest = delay - spin_margin
        if sleeper is not None:
            sleeper(rest)
        else:
            time.sleep(rest)
    while time.perf_counter() < deadline:
        pass


__all__ = ["begin_precision", "end_precision", "boost_current_thread", "wait_until"]
