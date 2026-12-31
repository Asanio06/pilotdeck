"""Effets physiques additifs (inertie G, turbulence, buffet) — module pur, testable.

MSFS expose via SimConnect les accélérations du corps ``ACCELERATION BODY X/Y/Z`` (en G) et
l'état ``STALL WARNING``. On en dérive de petits décalages ajoutés à la pose finale :

    - G latéral (X)       → glissement x opposé à l'accélération + léger roulis (la tête est
                            tirée dans le virage comme un passager) ;
    - G longitudinal (Z)  → recul/avance z (accélération → la tête part en arrière) + tangage ;
    - G vertical (Y)      → rebond y (bosses, rafales verticales) ;
    - turbulence          → composante haute fréquence des G (a − passe-bas 1,5 Hz, lissée à
                            8 Hz) ajoutée en y/z/roulis ;
    - buffet de décrochage → vibration entretenue (13 Hz + 7 Hz) sur y et roulis.

Tout est borné (±30 mm, ±3°) et multiplié par un gain global (``settings.physics_gain``,
0 = désactivé). Les filtres sont des passe-bas exponentiels dt-aware (aucune dépendance).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .pose import Pose, clamp


@dataclass
class PhysicsParams:
    k_lat_mm: float = 18.0        # mm par G latéral
    k_long_mm: float = 22.0       # mm par G longitudinal
    k_vert_mm: float = 12.0       # mm par G vertical
    k_lat_roll: float = 0.7       # ° par G latéral
    k_long_pitch: float = 0.5     # ° par G longitudinal
    k_turb_mm: float = 10.0       # mm par G de composante rapide
    k_turb_roll: float = 0.5      # ° par G de composante rapide
    k_stall_mm: float = 4.0       # mm d'oscillation au buffet
    k_stall_roll: float = 0.6     # ° d'oscillation au buffet
    lp_hz: float = 1.5            # passe-bas « inertie » sur les G
    fx_hz: float = 8.0            # passe-bas de la composante rapide (turbulence)
    max_mm: float = 30.0
    max_deg: float = 3.0


def _coef(fc_hz: float, dt: float) -> float:
    if fc_hz <= 0.0 or dt <= 0.0:
        return 1.0
    return 1.0 - math.exp(-2.0 * math.pi * fc_hz * dt)


class PhysicsEffects:
    """Filtre les accélérations simulées et produit une pose additive (mm / degrés)."""

    def __init__(self, params: PhysicsParams | None = None):
        self.p = params or PhysicsParams()
        self._lp = [0.0, 0.0, 0.0]   # G lissés (inertie)
        self._fx = [0.0, 0.0, 0.0]   # composante rapide (turbulence)
        self._t = 0.0
        self._out = Pose()

    def reset(self) -> None:
        self._lp = [0.0, 0.0, 0.0]
        self._fx = [0.0, 0.0, 0.0]
        self._t = 0.0
        self._out = Pose()

    def update(self, accel, stall: bool, dt: float, gain: float) -> Pose:
        """``accel`` = (ax, ay, az) en G ou None ; renvoie la pose additive courante."""
        dt = max(0.0, min(0.1, float(dt or 0.0)))
        try:
            gain = max(0.0, float(gain or 0.0))
        except (TypeError, ValueError):
            gain = 0.0
        self._t += dt
        a = [0.0, 0.0, 0.0]
        if isinstance(accel, (tuple, list)) and len(accel) == 3:
            try:
                vals = [float(v) for v in accel]
                if all(math.isfinite(v) for v in vals):
                    a = vals
            except (TypeError, ValueError):
                pass
        al = _coef(self.p.lp_hz, dt)
        af = _coef(self.p.fx_hz, dt)
        for i in range(3):
            self._lp[i] += al * (a[i] - self._lp[i])
            self._fx[i] += af * ((a[i] - self._lp[i]) - self._fx[i])

        p = self.p
        ax, ay, az = self._lp
        fx, fy, fz = self._fx
        x = (-p.k_lat_mm * ax - p.k_turb_mm * fx) * gain
        y = (-p.k_vert_mm * ay - 0.8 * p.k_turb_mm * fy) * gain
        z = (-p.k_long_mm * az - 0.6 * p.k_turb_mm * fz) * gain
        roll = (-p.k_lat_roll * ax - p.k_turb_roll * fx) * gain
        pitch = (-p.k_long_pitch * az - 0.5 * p.k_turb_roll * fz) * gain
        if stall and gain > 0.0:
            w = 0.6 * math.sin(2.0 * math.pi * 13.0 * self._t) + \
                0.4 * math.sin(2.0 * math.pi * 7.0 * self._t + 0.9)
            y += p.k_stall_mm * w * gain
            roll += p.k_stall_roll * w * gain

        md, mm = p.max_deg, p.max_mm
        self._out = Pose(
            0.0,
            clamp(pitch, -md, md),
            clamp(roll, -md, md),
            clamp(x, -mm, mm),
            clamp(y, -mm, mm),
            clamp(z, -mm, mm),
        )
        return self._out


__all__ = ["PhysicsParams", "PhysicsEffects"]
