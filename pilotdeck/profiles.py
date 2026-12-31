"""Profils par avion : mémorise les réglages sous le titre SimConnect de l'avion.

Quand le sim change d'avion (TITLE), le profil du nouvel avion est appliqué s'il existe ;
sinon les réglages courants deviennent son point de départ. Les modifications faites dans
l'UI sont ré-enregistrées dans le profil actif (autosave, cf. Engine).
"""

from __future__ import annotations

#: champs mémorisés par avion (ni caméra, ni hotkeys, ni SimConnect)
PROFILE_FIELDS = (
    "sensitivity", "smoothing", "deadzone_deg", "roll_gain", "trans_gain", "expo",
    "invert_yaw", "invert_pitch", "invert_roll", "invert_x", "invert_y", "invert_z",
)


def snapshot(settings) -> dict:
    """Réglages courants qui composent un profil."""
    return {k: getattr(settings, k) for k in PROFILE_FIELDS if hasattr(settings, k)}


def apply_profile(settings, data) -> bool:
    """Applique un profil (dict) aux réglages. Renvoie True si au moins un champ changé."""
    if not isinstance(data, dict):
        return False
    changed = False
    for k in PROFILE_FIELDS:
        if k not in data:
            continue
        cur = getattr(settings, k, None)
        val = data[k]
        try:
            if isinstance(cur, bool):
                val = bool(val)
            elif isinstance(cur, int) and not isinstance(cur, bool):
                val = int(round(float(val)))
            elif isinstance(cur, float):
                val = float(val)
        except (TypeError, ValueError):
            continue
        if cur != val:
            changed = True
        setattr(settings, k, val)
    return changed


def switch_aircraft(settings, title: str) -> dict:
    """Bascule le profil actif vers ``title``.

    - mémorise les réglages courants sous l'ancien titre (``settings.active_aircraft``),
    - applique le profil de ``title`` s'il existe, sinon garde les réglages courants.

    Renvoie ``{"title", "applied", "changed"}``.
    """
    title = (title or "").strip()
    previous = str(getattr(settings, "active_aircraft", "") or "")
    if not title or title == previous:
        return {"title": previous, "applied": False, "changed": False}

    if previous:
        settings.profiles[previous] = snapshot(settings)

    settings.active_aircraft = title
    data = settings.profiles.get(title) if isinstance(settings.profiles, dict) else None
    applied = apply_profile(settings, data) if data else False
    return {"title": title, "applied": bool(applied), "changed": True}


__all__ = ["PROFILE_FIELDS", "snapshot", "apply_profile", "switch_aircraft"]
