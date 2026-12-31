"""Roulement au sol et toucher d'atterrissage — module pur, testable (issue #6).

Entrées SimConnect (lecture seule) :
    ``GROUND VELOCITY`` (kt), ``VERTICAL SPEED`` (ft/min), ``SIM ON GROUND`` (bool),
    ``SURFACE TYPE`` (enum ``RunwaySurfaceType`` MSFS).

Sortie : pose additive (mm / degrés) :
    - **roulement** : vibration y (et x/roulis légers) dont l'amplitude croît avec la vitesse
      au sol et la rugosité de la surface (béton/asphalte lisses, herbe/gravier/terre rugueux,
      glace lisse, eau nulle) ; bruit filtré (~35 Hz) ;
    - **toucher** : à la transition air → sol, impulsion amortie (oscillation 6 Hz, décroissance
      ~0,25 s) proportionnelle à la vitesse verticale (|VS| / 300 ft/min, bornée).
Tout est multiplié par un gain global (``settings.ground_gain``, 0 = désactivé).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .pose import Pose, clamp

#: rugosité relative par ``SURFACE TYPE`` (enum RunwaySurfaceType MSFS) — 0 lisse, 1 très rugueux
SURFACE_ROUGHNESS: dict[int, float] = {
    0: 0.25, 4: 0.30, 17: 0.30, 19: 0.35, 23: 0.30, 15: 0.30, 16: 0.40, 18: 0.50,
    20: 0.60, 24: 0.50, 32: 0.25,
    7: 0.45, 5: 0.50, 1: 0.60, 6: 0.70, 3: 0.85,
    12: 0.75, 21: 0.70, 14: 0.90, 22: 0.85, 10: 0.50, 13: 0.80, 11: 0.80,
    8: 0.60, 9: 0.10,
    2: 0.0, 26: 0.0, 27: 0.0, 28: 0.0, 29: 0.0, 30: 0.0, 31: 0.0,
}
DEFAULT_ROUGHNESS = 0.35


def surface_roughness(surface_type) -> float:
    """Rugosité (0..1) d'un ``SURFACE TYPE`` (enum MSFS) ; valeur par défaut sinon."""
    try:
        return SURFACE_ROUGHNESS.get(int(surface_type), DEFAULT_ROUGHNESS)
    except (TypeError, ValueError):
        return DEFAULT_ROUGHNESS


@dataclass
class GroundParams:
    k_roll_mm: float = 5.0          # mm d'amplitude à 100 % rugosité et saturation de vitesse
    k_roll_roll_deg: float = 0.25   # ° de roulis vibratoire
    speed_ref_kt: float = 60.0      # vitesse où l'amplitude sature
    noise_hz: float = 35.0          # bande du bruit de roulement
    k_touch_mm: float = 22.0        # mm d'impulsion pour |VS| = touch_vs_ref_fpm
    k_touch_pitch_deg: float = 0.8
    touch_vs_ref_fpm: float = 300.0
    touch_hz: float = 6.0
    touch_decay_s: float = 0.25
    max_mm: float = 30.0
    max_deg: float = 3.0


class GroundEffects:
    """Vibration de roulement + impulsion de toucher (pose additive)."""

    def __init__(self, params: GroundParams | None = None, seed: int | None = None):
        self.p = params or GroundParams()
        self._rng = random.Random(seed)
        self._noise = 0.0
        self._on_ground_prev = False
        self._t = 0.0
        self._t_touch = -100.0
        self._impulse = 0.0
        self._out = Pose()

    def reset(self) -> None:
        self._noise = 0.0
        self._on_ground_prev = False
        self._t = 0.0
        self._t_touch = -100.0
        self._impulse = 0.0
        self._out = Pose()

    def update(self, on_ground, speed_kt, surface_type, vs_fpm, dt: float,
               gain: float) -> Pose:
        dt = max(0.0, min(0.1, float(dt or 0.0)))
        try:
            gain = max(0.0, float(gain or 0.0))
        except (TypeError, ValueError):
            gain = 0.0
        self._t += dt
        og = bool(on_ground)

        # transition air → sol : mémorise l'impulsion (proportionnelle à la vitesse verticale)
        if og and not self._on_ground_prev:
            try:
                v = abs(float(vs_fpm or 0.0))
            except (TypeError, ValueError):
                v = 0.0
            if v > 20.0:
                self._impulse = min(1.5, v / self.p.touch_vs_ref_fpm)
                self._t_touch = self._t
        self._on_ground_prev = og

        # bruit blanc passe-bas (bande ~ noise_hz), renormalisé
        if dt > 0.0:
            a = 1.0 - math.exp(-2.0 * math.pi * self.p.noise_hz * dt)
            self._noise += a * (self._rng.uniform(-1.0, 1.0) - self._noise)
        noise = max(-1.5, min(1.5, self._noise * 3.0))

        x = y = roll = pitch = 0.0
        if gain > 0.0 and og:
            try:
                sp = max(0.0, float(speed_kt or 0.0))
            except (TypeError, ValueError):
                sp = 0.0
            r = surface_roughness(surface_type)
            frac = min(1.0, sp / max(1.0, self.p.speed_ref_kt))
            amp = self.p.k_roll_mm * r * (frac ** 1.3) * gain
            y += amp * noise
            x += amp * 0.25 * noise
            roll += self.p.k_roll_roll_deg * r * frac * gain * noise

        if gain > 0.0 and self._impulse > 0.0:
            age = self._t - self._t_touch
            env = math.exp(-age / max(1e-3, self.p.touch_decay_s))
            if env < 0.01:
                self._impulse = 0.0
            else:
                osc = math.sin(2.0 * math.pi * self.p.touch_hz * age)
                y += -self.p.k_touch_mm * self._impulse * env * osc * gain
                pitch += self.p.k_touch_pitch_deg * self._impulse * env * osc * gain

        md, mm = self.p.max_deg, self.p.max_mm
        self._out = Pose(
            0.0,
            clamp(pitch, -md, md),
            clamp(roll, -md, md),
            clamp(x, -mm, mm),
            clamp(y, -mm, mm),
            0.0,
        )
        return self._out


__all__ = ["SURFACE_ROUGHNESS", "DEFAULT_ROUGHNESS", "surface_roughness",
           "GroundParams", "GroundEffects"]
