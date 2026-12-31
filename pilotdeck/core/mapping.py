"""Mapping pose physique -> pose sim.

Chaîne par axe : inversion -> deadzone -> gain -> limite douce (tanh).
La limite douce donne une courbe en S : 1:1 au centre, saturante aux bords.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .pose import Pose


@dataclass
class MapParams:
    deadzone_rot: float = 1.5     # degrés
    deadzone_trans: float = 6.0   # millimètres
    yaw_gain: float = 2.6
    pitch_gain: float = 2.1
    roll_gain: float = 0.8
    trans_gain: float = 1.0
    yaw_limit: float = 160.0      # degrés
    pitch_limit: float = 85.0
    roll_limit: float = 45.0
    trans_limit: float = 250.0    # millimètres
    invert_yaw: bool = False
    invert_pitch: bool = False
    invert_roll: bool = False
    invert_x: bool = False
    invert_y: bool = False
    invert_z: bool = False
    expo: float = 0.0             # 0 = linéaire ; 0.9 = très doux autour du centre
    curves: dict | None = None    # {axe: (y0.25, y0.5, y0.75)} — None/absent = linéaire
    # Plage (en unités de TÊTE : degrés/ mm) sur laquelle la courbe d'un axe est définie :
    # x du canvas = [0..1] ↔ 0..span (au-delà : continuité linéaire de pente 1).
    curve_yaw_span: float = 50.0
    curve_pitch_span: float = 35.0
    curve_roll_span: float = 30.0
    curve_trans_span: float = 80.0

    @classmethod
    def from_settings(cls, s) -> "MapParams":
        """Construit depuis pilotdeck.config.Settings (duck-typing)."""
        try:
            amp = max(0.1, min(5.0, float(getattr(s, "amplitude", 1.0) or 1.0)))
        except (TypeError, ValueError):
            amp = 1.0
        return cls(
            deadzone_rot=float(s.deadzone_deg),
            deadzone_trans=max(1.0, float(s.deadzone_deg) * 4.0),
            yaw_gain=float(s.sensitivity) * amp,
            pitch_gain=float(s.sensitivity) * 0.8 * amp,
            roll_gain=float(s.roll_gain) * amp,
            trans_gain=float(s.trans_gain) * amp,
            invert_yaw=bool(s.invert_yaw),
            invert_pitch=bool(s.invert_pitch),
            invert_roll=bool(s.invert_roll),
            invert_x=bool(s.invert_x),
            invert_y=bool(s.invert_y),
            invert_z=bool(s.invert_z),
            expo=float(getattr(s, "expo", 0.0)),
            curves=dict(getattr(s, "curves", {}) or {}),
        )


def apply_deadzone(value: float, deadzone: float) -> float:
    """Deadzone soustractive : la sortie repart de 0 sans saut."""
    if deadzone <= 0.0:
        return value
    if abs(value) <= deadzone:
        return 0.0
    return math.copysign(abs(value) - deadzone, value)


def soft_limit(value: float, limit: float) -> float:
    """Saturation douce (tanh) : pente 1 au centre, jamais au-delà de ±limit."""
    if limit <= 0.0:
        return value
    return limit * math.tanh(value / limit)


def apply_expo(value: float, expo: float) -> float:
    """Courbe douce autour du centre : y = (1-k)·x + k·x³ pour x∈[-1,1] (k = expo, 0..0.9)."""
    k = max(0.0, min(0.9, float(expo)))
    if k <= 0.0:
        return value
    x = max(-1.0, min(1.0, value))
    return (1.0 - k) * x + k * x * x * x


CURVE_X = (0.0, 0.25, 0.5, 0.75, 1.0)                 # grille historique 3 points (compat)
# Grille 5 points : x intérieurs à 1/6, 2/6, 3/6, 4/6, 5/6 (≈ 17, 33, 50, 67, 83 %)
CURVE_X5 = (0.0, 1.0 / 6.0, 2.0 / 6.0, 3.0 / 6.0, 4.0 / 6.0, 5.0 / 6.0, 1.0)
IDENTITY3 = (0.25, 0.5, 0.75)
IDENTITY5 = (1.0 / 6.0, 2.0 / 6.0, 3.0 / 6.0, 4.0 / 6.0, 5.0 / 6.0)


def normalize_curve(points):
    """3 (historique) ou 5 valeurs y bornées [0,1] ; None si absentes/invalides.

    Les courbes à 3 points restent évaluées sur la grille 0/25/50/75/100 % (compatibilité
    stricte avec les réglages existants) ; les nouvelles courbes à 5 points utilisent la
    grille 1/6 … 5/6.
    """
    if not isinstance(points, (list, tuple)):
        return None
    try:
        vals = [max(0.0, min(1.0, float(v))) for v in points]
    except (TypeError, ValueError):
        return None
    if len(vals) == 3:
        return tuple(vals)
    if len(vals) >= 5:
        return tuple(vals[:5])
    return None


def apply_curve(value_norm: float, curve) -> float:
    """Courbe de réponse par morceaux : f(0)=0, f(1)=1, points réglables entre les deux.

    ``value_norm`` ∈ [-1, 1] (signe conservé, interpolation sur |x|).
    Accepte 3 points (grille 25/50/75 %) ou 5 points (grille 1/6 … 5/6).
    """
    pts = normalize_curve(curve)
    if pts is None:
        return value_norm
    x = max(-1.0, min(1.0, float(value_norm)))
    sign = -1.0 if x < 0 else 1.0
    ax = abs(x)
    ys = (0.0,) + pts + (1.0,)
    xs = CURVE_X if len(pts) == 3 else CURVE_X5
    n = len(pts) + 1                      # nombre de segments
    for i in range(n):
        x0, x1 = xs[i], xs[i + 1]
        if ax <= x1 or i == n - 1:
            t = (ax - x0) / (x1 - x0) if x1 > x0 else 0.0
            return sign * (ys[i] + (ys[i + 1] - ys[i]) * t)
    return value_norm


def map_axis(value: float, deadzone: float, gain: float, limit: float,
             invert: bool = False, expo: float = 0.0, curve=None,
             curve_span: float = 0.0) -> float:
    """Chaîne par axe : inversion → deadzone → expo → courbe → gain → limite douce.

    ``curve_span`` = plage (unités de tête) de la courbe : x ∈ [0..1] du canvas ↔ 0..span.
    Au-delà de la plage, la réponse continue **linéairement** (pente 1) pour ne pas plafonner
    le débattement. Sans ``curve_span`` (0) la plage retombe sur ``limit`` (ancien comportement).
    """
    v = -value if invert else value
    v = apply_deadzone(v, deadzone)
    if expo > 0.0 and limit > 0.0:
        v = apply_expo(v / limit, expo) * limit
    if curve is not None:
        span = float(curve_span) if curve_span and curve_span > 0.0 else float(limit)
        if span > 0.0:
            x = v / span
            if x > 1.0:
                v = span + (v - span)       # au-delà : continuité linéaire (pente 1)
            elif x < -1.0:
                v = -span + (v + span)
            else:
                v = apply_curve(x, curve) * span
    v = v * gain
    return soft_limit(v, limit)


def map_pose(rel: Pose, p: MapParams) -> Pose:
    """Pose relative (physique, neutre = 0) -> pose simulée."""
    cv = p.curves or {}
    return Pose(
        yaw=map_axis(rel.yaw, p.deadzone_rot, p.yaw_gain, p.yaw_limit, p.invert_yaw, p.expo,
                     cv.get("yaw"), p.curve_yaw_span),
        pitch=map_axis(rel.pitch, p.deadzone_rot, p.pitch_gain, p.pitch_limit, p.invert_pitch,
                       p.expo, cv.get("pitch"), p.curve_pitch_span),
        roll=map_axis(rel.roll, p.deadzone_rot, p.roll_gain, p.roll_limit, p.invert_roll, p.expo,
                      cv.get("roll"), p.curve_roll_span),
        x=map_axis(rel.x, p.deadzone_trans, p.trans_gain, p.trans_limit, p.invert_x, p.expo,
                   cv.get("x"), p.curve_trans_span),
        y=map_axis(rel.y, p.deadzone_trans, p.trans_gain, p.trans_limit, p.invert_y, p.expo,
                   cv.get("y"), p.curve_trans_span),
        z=map_axis(rel.z, p.deadzone_trans, p.trans_gain, p.trans_limit, p.invert_z, p.expo,
                   cv.get("z"), p.curve_trans_span),
    )


__all__ = ["MapParams", "apply_deadzone", "apply_expo", "apply_curve", "normalize_curve",
           "soft_limit", "map_axis", "map_pose", "CURVE_X", "CURVE_X5", "IDENTITY3",
           "IDENTITY5"]
