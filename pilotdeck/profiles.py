"""Profils par avion : mémorise les réglages sous le titre SimConnect de l'avion.

Quand le sim change d'avion (TITLE), le profil du nouvel avion est appliqué s'il existe ;
sinon les réglages courants deviennent son point de départ. Les modifications faites dans
l'UI sont ré-enregistrées dans le profil actif (autosave, cf. Engine).
"""

from __future__ import annotations

import json

#: champs mémorisés par avion (ni caméra, ni hotkeys, ni SimConnect)
PROFILE_FIELDS = (
    "sensitivity", "smoothing", "deadzone_deg", "roll_gain", "trans_gain", "expo", "eye_gain",
    "curves", "invert_yaw", "invert_pitch", "invert_roll", "invert_x", "invert_y", "invert_z",
)


def snapshot(settings) -> dict:
    """Réglages courants qui composent un profil (copies pour les structures mutables)."""
    data = {k: getattr(settings, k) for k in PROFILE_FIELDS if hasattr(settings, k)}
    cv = data.get("curves")
    if isinstance(cv, dict):
        data["curves"] = {str(a): [float(v) for v in pts[:3]]
                          for a, pts in cv.items()
                          if isinstance(pts, (list, tuple)) and len(pts) >= 3}
    return data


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
            if k == "curves":
                src = val if isinstance(val, dict) else {}
                val = {str(a): [float(v) for v in pts[:3]]
                       for a, pts in src.items()
                       if isinstance(pts, (list, tuple)) and len(pts) >= 3}
            elif isinstance(cur, bool):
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


def export_profiles(settings) -> str:
    """Sérialise tous les profils d'avion en JSON (format versionné)."""
    data = {"pilotdeck_profiles": 1, "profiles": dict(getattr(settings, "profiles", {}) or {})}
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def import_profiles(settings, text: str) -> tuple[int, str]:
    """Fusionne des profils depuis un JSON. Renvoie (nombre importé, message d'erreur vide si ok)."""
    try:
        data = json.loads(text)
    except Exception as exc:
        return 0, f"JSON invalide : {exc}"
    if isinstance(data, dict) and isinstance(data.get("profiles"), dict):
        profs = data["profiles"]
    else:
        profs = data
    if not isinstance(profs, dict):
        return 0, "format inattendu (objet 'profiles' attendu)"
    n = 0
    for title, prof in profs.items():
        if not isinstance(title, str) or not title.strip() or not isinstance(prof, dict):
            continue
        clean = {}
        for k in PROFILE_FIELDS:
            if k in prof:
                try:
                    clean[k] = bool(prof[k]) if k.startswith("invert_") else float(prof[k])
                except (TypeError, ValueError):
                    continue
        if clean:
            if not isinstance(getattr(settings, "profiles", None), dict):
                settings.profiles = {}
            settings.profiles[title.strip()] = clean
            n += 1
    if n == 0:
        return 0, "aucun profil exploitable dans le fichier"
    return n, ""


__all__ = ["PROFILE_FIELDS", "snapshot", "apply_profile", "switch_aircraft",
           "export_profiles", "import_profiles"]
