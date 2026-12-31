"""Journal fichier minimal (``<config>/pilotdeck.log``) + mode verbeux.

- Toujours actif pour les évènements utiles (démarrage, caméra choisie, profil, erreurs) ;
- ``verbose=True`` (flag CLI ``--verbose`` ou variable ``PILOTDECK_VERBOSE=1``) ajoute le
  détail (tous les essais caméra, transitions, hotkeys…).
- Rotation simple : au-delà de 1 Mo, le fichier est remplacé.
"""

from __future__ import annotations

import datetime as _dt
import threading
from pathlib import Path

_LOCK = threading.Lock()
_VERBOSE = False
_MAX_BYTES = 1_000_000


def set_verbose(value: bool = True) -> None:
    global _VERBOSE
    _VERBOSE = bool(value)


def is_verbose() -> bool:
    return _VERBOSE


def log_path() -> Path:
    from .config import config_dir

    return config_dir() / "pilotdeck.log"


def log(message: str, *, verbose: bool = False) -> None:
    """Écrit une ligne horodatée. Ne lève jamais (le journal ne doit pas casser l'app)."""
    if verbose and not _VERBOSE:
        return
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            try:
                if path.exists() and path.stat().st_size > _MAX_BYTES:
                    path.write_text("", encoding="utf-8")
            except OSError:
                pass
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(f"{_dt.datetime.now().strftime('%H:%M:%S')} {message}\n")
    except Exception:
        pass


def tail(n: int = 80) -> str:
    """Dernières lignes du journal (pour le Diagnostic)."""
    try:
        lines = log_path().read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n:])
    except Exception:
        return ""


__all__ = ["set_verbose", "is_verbose", "log_path", "log", "tail"]
