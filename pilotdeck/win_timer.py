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
    """Demande une résolution timer 1 ms (Windows uniquement, idempotent).

    Désactive aussi l'EcoQoS / « ignore timer resolution » de Windows 11 : quand la fenêtre
    est occluse (jeu au premier plan) le système applique sinon un throttling d'énergie qui
    ignore timeBeginPeriod.
    """
    global _period_set
    if os.name != "nt":
        return
    _disable_power_throttling()
    if _period_set:
        return
    try:
        import ctypes

        winmm = ctypes.WinDLL("winmm")
        if int(winmm.timeBeginPeriod(1)) == 0:
            _period_set = True
    except Exception:
        pass


def _disable_power_throttling() -> None:
    """SetProcessInformation(ProcessPowerThrottling) : coupe EcoQoS + impose nos timers."""
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetProcessInformation.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                    ctypes.c_void_p, wintypes.DWORD]
        kernel32.SetProcessInformation.restype = wintypes.BOOL

        class _PowerThrottlingState(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG),
                        ("StateMask", wintypes.ULONG)]

        for mask in (0x1 | 0x4, 0x1):    # EXECUTION_SPEED + IGNORE_TIMER_RESOLUTION
            pt = _PowerThrottlingState(1, mask, 0)
            if kernel32.SetProcessInformation(kernel32.GetCurrentProcess(), 4,
                                              ctypes.byref(pt), ctypes.sizeof(pt)):
                break
    except Exception:
        pass


def mmcss_begin(task: str = "Pro Audio") -> int:
    """Passe le thread courant sous MMCSS (« Pro Audio ») — handle à rendre via mmcss_end.

    Le planificateur multimédia de Windows traite ce thread comme un flux audio : latence de
    réveil basse et régulière, sans la brutalité d'une priorité temps réel. 0 si indisponible.
    """
    if os.name != "nt":
        return 0
    try:
        import ctypes
        from ctypes import wintypes

        avrt = ctypes.WinDLL("avrt")
        avrt.AvSetMmThreadCharacteristicsW.argtypes = [wintypes.LPCWSTR,
                                                        ctypes.POINTER(wintypes.DWORD)]
        avrt.AvSetMmThreadCharacteristicsW.restype = wintypes.HANDLE
        avrt.AvSetMmThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
        idx = wintypes.DWORD(0)
        handle = avrt.AvSetMmThreadCharacteristicsW(task, ctypes.byref(idx))
        if handle:
            avrt.AvSetMmThreadPriority(handle, 1)   # AVRT_PRIORITY_HIGH
            return int(ctypes.cast(handle, ctypes.c_void_p).value or 0)
    except Exception:
        pass
    return 0


def mmcss_end(handle: int) -> None:
    """Rend le handle MMCSS à Windows (AvRevertMmThreadCharacteristics)."""
    if os.name != "nt" or not handle:
        return
    try:
        import ctypes
        from ctypes import wintypes

        avrt = ctypes.WinDLL("avrt")
        avrt.AvRevertMmThreadCharacteristics.argtypes = [wintypes.HANDLE]
        avrt.AvRevertMmThreadCharacteristics(ctypes.c_void_p(handle))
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


__all__ = ["begin_precision", "end_precision", "boost_current_thread", "wait_until",
           "mmcss_begin", "mmcss_end"]
