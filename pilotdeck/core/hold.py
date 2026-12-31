"""Lissage renforcé au repos (« veille douce ») — variante douce de l'anti-tremble (#20).

Historique : la 0.19.0–0.21.0 gelait exactement les rotations dès que la tête s'arrêtait
(« StillHold » sec). Retour terrain : la vue semblait se **figer** puis rattrapait d'un coup,
jugé moins fluide et non naturel. La 0.22.0 :
- **désactive ce lissage par défaut** (retour au comportement 0.17 pur : One-Euro seul) ;
- quand l'option « Lissage renforcé au repos (doux) » est activée, remplace le gel par un
  **suivi très doux** : en veille, la pose de sortie suit l'entrée avec une constante de temps
  longue (τ = 0,30 s) → le bruit résiduel (σ ≈ 0,04°) devient invisible, sans gel ni à-coup,
  et la sortie converge toujours vers la vraie position (aucun décalage accumulé) ;
- à la reprise du mouvement (vitesse > seuil), suivi immédiat ; le petit retard accumulé en
  veille (≤ 1,2° de tête) est rattrapé par un **offset qui s'éteint en douceur** (τ = 0,06 s)
  puis disparaît → aucun saut, aucune latence ajoutée en régime établi.

Réglages (`HoldParams`) : seuil 4 °/s tête (EMA α 0,35), dwell 0,12 s, τ veille 0,30 s,
τ rattrapage 0,06 s.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .pose import Pose


@dataclass
class HoldParams:
    enabled: bool = False            # opt-in (défaut OFF = comportement 0.17)
    still_speed_dps: float = 4.0     # °/s (tête) — en dessous, on considère la tête au repos
    dwell_s: float = 0.12            # durée sous le seuil avant la veille douce
    tau_still_s: float = 0.30        # constante de temps du suivi en veille (doux)
    tau_release_s: float = 0.06      # extinction du retard au sortir de la veille
    ema: float = 0.35                # lissage de l'estimation de vitesse


class StillHold:
    """Veille douce : amortit le résidu au repos sans jamais geler la sortie."""

    def __init__(self, params: HoldParams | None = None):
        self.p = params or HoldParams()
        self._prev: Pose | None = None
        self._rot_s = 0.0
        self._still_t = 0.0
        self._still = False
        self._out: Pose | None = None
        self._offset = Pose()

    # ------------------------------------------------------------------ état
    @property
    def locked(self) -> bool:
        """Vrai pendant la veille douce (utilisé pour couper l'extrapolation du writer)."""
        return self._still

    def reset(self) -> None:
        self._prev = None
        self._rot_s = 0.0
        self._still_t = 0.0
        self._still = False
        self._out = None
        self._offset = Pose()

    # ------------------------------------------------------------------ cœur
    def apply(self, pose: Pose, dt: float) -> Pose:
        """Rotations amorties en veille, translations inchangées ; suivi exact sinon."""
        dt = max(1e-3, min(0.1, float(dt or 1e-3)))
        if self._prev is None or self._out is None:
            self._prev = pose
            self._out = pose
            return pose
        d = pose.shifted(self._prev)
        rot_rate = max(abs(d.yaw), abs(d.pitch), abs(d.roll)) / dt
        a = max(0.01, min(1.0, float(self.p.ema)))
        self._rot_s = self._rot_s * (1.0 - a) + rot_rate * a
        self._prev = pose

        if not self.p.enabled:
            self._still = False
            self._still_t = 0.0
            self._offset = Pose()
            self._out = pose
            return pose

        moving = self._rot_s > self.p.still_speed_dps
        if moving:
            if self._still:                      # sortie de veille : mémorise le retard à rendre
                self._offset = _sub_rot(self._out, pose)
            self._still = False
            self._still_t = 0.0
            if not self._offset.is_zero(1e-6):
                self._offset = self._offset.scaled(
                    math.exp(-dt / max(1e-3, self.p.tau_release_s)))
                if (abs(self._offset.yaw) + abs(self._offset.pitch)
                        + abs(self._offset.roll)) < 1e-4:
                    self._offset = Pose()
            self._out = pose.plus(self._offset)
        else:
            self._offset = Pose()
            self._still_t += dt
            if self._still_t >= self.p.dwell_s:
                self._still = True
            if self._still:
                k = 1.0 - math.exp(-dt / max(1e-3, self.p.tau_still_s))
                self._out = _lerp_rot(self._out, pose, k)
            else:
                self._out = pose

        o = self._out
        return Pose(o.yaw, o.pitch, o.roll, pose.x, pose.y, pose.z)


def _sub_rot(a: Pose, b: Pose) -> Pose:
    return Pose(a.yaw - b.yaw, a.pitch - b.pitch, a.roll - b.roll, 0.0, 0.0, 0.0)


def _lerp_rot(a: Pose, b: Pose, k: float) -> Pose:
    return Pose(a.yaw + (b.yaw - a.yaw) * k,
                a.pitch + (b.pitch - a.pitch) * k,
                a.roll + (b.roll - a.roll) * k,
                b.x, b.y, b.z)


__all__ = ["HoldParams", "StillHold"]
