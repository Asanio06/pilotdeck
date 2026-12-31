"""Presets de réglages par type d'appareil.

Un preset ne touche QUE les champs de « feeling » (sensibilité, fluidité, zone morte, expo,
gain translation) : les inversions d'axes et les autres réglages restent tels quels.
"""

from __future__ import annotations

PRESETS: dict[str, dict] = {
    # Avion léger / VFR : équilibré, un peu de douceur au centre
    "Avion léger": {"sensitivity": 2.6, "smoothing": 40.0, "deadzone_deg": 0.4,
                    "expo": 0.10, "trans_gain": 1.0},
    # Liner : plus lisse, moins ample, zone morte un peu plus large
    "Liner": {"sensitivity": 2.0, "smoothing": 55.0, "deadzone_deg": 0.6,
              "expo": 0.25, "trans_gain": 0.8},
    # Hélico / voltige : réactif, peu de lissage, translation généreuse
    "Hélico": {"sensitivity": 3.0, "smoothing": 28.0, "deadzone_deg": 0.3,
               "expo": 0.0, "trans_gain": 1.2},
    # Réactif : pour ceux qui veulent le minimum de filtre
    "Réactif": {"sensitivity": 2.8, "smoothing": 18.0, "deadzone_deg": 0.3,
                "expo": 0.0, "trans_gain": 1.0},
}


def apply_preset(settings, name: str) -> bool:
    """Applique le preset ``name`` aux réglages. Renvoie False si nom inconnu."""
    data = PRESETS.get(name)
    if not data:
        return False
    for key, value in data.items():
        setattr(settings, key, float(value))
    return True


__all__ = ["PRESETS", "apply_preset"]
