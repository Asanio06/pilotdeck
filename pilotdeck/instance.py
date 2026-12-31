"""Verrou d'instance unique.

Deux PilotDeck simultanés écriraient dans le même ``FT_SharedMem`` (jitter, conflit NPClient).
Le verrou est un mutex nommé sous Windows (libéré par l'OS à la mort du process) et un
``flock`` sur ``<config>/pilotdeck.lock`` ailleurs. En cas de doute, on ne bloque jamais.
"""

from __future__ import annotations

import os
from pathlib import Path

_handle = None  # conserve le verrou jusqu'à la fin du process


def acquire_single_instance(name: str = "PilotDeck.SingleInstance") -> bool:
    """True si cette instance détient le verrou (ou si le verrou est indisponible)."""
    global _handle
    if _handle is not None:
        return True
    if os.name == "nt":
        try:
            import ctypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.restype = ctypes.c_void_p
            k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            h = k32.CreateMutexW(None, False, name)
            err = ctypes.get_last_error()
            if not h:
                return True
            if err == 183:  # ERROR_ALREADY_EXISTS
                try:
                    k32.CloseHandle(h)
                except Exception:
                    pass
                return False
            _handle = h
            return True
        except Exception:
            return True
    try:
        import fcntl

        from .config import config_dir

        path = Path(config_dir()) / "pilotdeck.lock"
        path.parent.mkdir(parents=True, exist_ok=True)
        f = open(path, "w", encoding="utf-8")
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            return False
        f.write(str(os.getpid()))
        f.flush()
        _handle = f
        return True
    except Exception:
        return True


def release_single_instance() -> None:
    """Libère le verrou (surtout utile aux tests ; l'OS le libère de toute façon)."""
    global _handle
    h = _handle
    _handle = None
    if h is None:
        return
    try:
        if os.name == "nt":
            import ctypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            k32.CloseHandle(h)
        else:
            h.close()
    except Exception:
        pass


__all__ = ["acquire_single_instance", "release_single_instance"]
