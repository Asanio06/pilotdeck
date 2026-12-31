"""Lissage renforcé au repos (« veille douce » + gel de précision) — anti-tremble (#20).

Historique : la 0.19.0–0.21.0 gelait exactement les rotations dès que la tête s'arrêtait
(« StillHold » sec). Retour terrain : la vue semblait se **figer** puis rattrapait d'un coup,
jugé moins fluide et non naturel. La 0.22.0 :
- **désactive ce lissage par défaut** (retour au comportement 0.17 pur : One-Euro seul) ;
- quand l'option « Lissage renforcé au repos (doux) » est activée, remplace le gel par un
  **suivi très doux** : en veille, la pose de sortie suit l'entrée avec une constante de temps
  longue (τ = 0,30 s) → le bruit résiduel (σ ≈ 0,04°) devient invisible, sans gel ni à-coup,
  et la sortie converge toujours vers la vraie position (aucun décalage accumulé) ;
- à la reprise du mouvement (vitesse > seuil), suivi immédiat ; le petit retard accumulé en
  veille (≤ ~2,4° de tête) est rattrapé par un **offset qui s'éteint en douceur** (τ = 0,06 s)
  puis disparaît → aucun saut, aucune latence ajoutée en régime établi.

Hystérésis (0.24.0) : entrée en veille quand la vitesse EMA (α 0,20) reste sous **8 °/s**
pendant 0,15 s cumulés (compteur à fuite) ; sortie seulement au-delà de **18 °/s**.

**Gel de précision (0.27.0)** — « une fois que je fixe la tablette le mouvement ne s'arrête
jamais, difficile de cliquer un bouton » : quand la pose d'entrée reste dans une **boule de
0,6°** autour d'une référence pendant **0,30 s** (indépendamment de la veille), la sortie est
**gelée exactement** (plus un iota de mouvement) → on peut viser et cliquer. Dégel dès que la
tête sort de **1,0°** de la référence (mouvement volontaire, même lent) ou dépasse 18 °/s,
avec le même offset doux au redémarrage (aucun saut). Un panoramique lent (> 2 °/s) ne gèle
jamais (la pose sort de la boule avant 0,30 s). Délai typique arrêt → gel : ~0,35–0,5 s.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .pose import Pose


@dataclass
class HoldParams:
    enabled: bool = False            # opt-in (défaut OFF = comportement 0.17)
    still_speed_dps: float = 8.0     # °/s (tête) : seuil d'ENTRÉE en veille (vitesse EMA)
    exit_speed_dps: float = 18.0     # °/s (tête) : seuil de SORTIE (hystérésis anti-flap)
    dwell_s: float = 0.15            # durée cumulée sous le seuil d'entrée avant la veille
    tau_still_s: float = 0.30        # constante de temps du suivi en veille (doux)
    tau_release_s: float = 0.06      # extinction du retard au sortir de la veille / du gel
    ema: float = 0.20                # lissage de l'estimation de vitesse (moins de pics)
    lock_dwell_s: float = 0.30       # temps dans la boule avant gel exact (précision clic)
    lock_ball_deg: float = 0.6       # rayon (tête) de la boule de gel autour de la référence
    freeze_break_deg: float = 1.0    # écart (tête) qui dégèle : mouvement volontaire


class StillHold:
    """Veille douce puis gel de précision : amortit, puis fige pour permettre de cliquer."""

    def __init__(self, params: HoldParams | None = None):
        self.p = params or HoldParams()
        self._prev: Pose | None = None
        self._rot_s = 0.0
        self._still_t = 0.0
        self._still = False
        self._out: Pose | None = None
        self._offset = Pose()
        self._frozen = False
        self._freeze_ref = Pose()
        self._ball_ref = Pose()
        self._ball_t = 0.0

    # ------------------------------------------------------------------ état
    @property
    def locked(self) -> bool:
        """Vrai en veille douce ou gelé (utilisé pour couper l'extrapolation du writer)."""
        return self._still

    @property
    def frozen(self) -> bool:
        return self._frozen

    def reset(self) -> None:
        self._prev = None
        self._rot_s = 0.0
        self._still_t = 0.0
        self._still = False
        self._out = None
        self._offset = Pose()
        self._frozen = False
        self._freeze_ref = Pose()
        self._ball_ref = Pose()
        self._ball_t = 0.0

    # ------------------------------------------------------------------ cœur
    def apply(self, pose: Pose, dt: float) -> Pose:
        """Rotations amorties en veille, gelées après fixation, translations inchangées."""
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
            self._frozen = False
            self._out = pose
            return pose

        if self._still and self._rot_s > self.p.exit_speed_dps:
            # sortie de veille : mémorise le retard accumulé pour le rendre en douceur
            self._offset = _sub_rot(self._out, pose)
            self._still = False
            self._still_t = 0.0
            self._frozen = False
            self._ball_ref = pose
            self._ball_t = 0.0

        if (self._still and self._frozen
                and _max_diff(pose, self._freeze_ref) > self.p.freeze_break_deg):
            # dégel : mouvement volontaire même lent → on repart en actif, offset doux
            self._offset = _sub_rot(self._out, pose)
            self._still = False
            self._still_t = 0.0
            self._frozen = False
            self._ball_ref = pose
            self._ball_t = 0.0

        if self._still:
            if self._frozen:
                self._offset = Pose()
                self._out = self._freeze_ref          # gel exact : plus aucun mouvement
            else:
                k = 1.0 - math.exp(-dt / max(1e-3, self.p.tau_still_s))
                self._out = _lerp_rot(self._out, pose, k)
                self._offset = Pose()
        else:
            # compteur d'immobilité à fuite : monte sous le seuil d'entrée, redescend au-dessus
            # (robuste aux pics isolés de bruit → pas de va-et-vient veille/actif)
            if self._rot_s < self.p.still_speed_dps:
                self._still_t += dt
            else:
                self._still_t = max(0.0, self._still_t - dt)
            if self._still_t >= self.p.dwell_s:
                self._still = True
                self._out = pose
                self._offset = Pose()
            else:
                if not self._offset.is_zero(1e-6):
                    self._offset = self._offset.scaled(
                        math.exp(-dt / max(1e-3, self.p.tau_release_s)))
                    if (abs(self._offset.yaw) + abs(self._offset.pitch)
                            + abs(self._offset.roll)) < 1e-4:
                        self._offset = Pose()
                self._out = pose.plus(self._offset)

        # gel de précision (indépendant de la veille) : la pose d'entrée reste dans la boule
        # (rayon 0,6° tête) pendant lock_dwell_s → la SORTIE est gelée exactement (clic précis)
        if not self._frozen:
            if _max_diff(pose, self._ball_ref) <= self.p.lock_ball_deg:
                self._ball_t += dt
            else:
                self._ball_ref = pose
                self._ball_t = 0.0
            if self._ball_t >= self.p.lock_dwell_s:
                self._frozen = True
                self._still = True
                self._still_t = self.p.dwell_s
                self._freeze_ref = self._out
                self._offset = Pose()

        o = self._out
        return Pose(o.yaw, o.pitch, o.roll, pose.x, pose.y, pose.z)


def _sub_rot(a: Pose, b: Pose) -> Pose:
    return Pose(a.yaw - b.yaw, a.pitch - b.pitch, a.roll - b.roll, 0.0, 0.0, 0.0)


def _max_diff(a: Pose, b: Pose) -> float:
    """Écart angulaire max (deg) entre deux poses de tête (rotations seules)."""
    return max(abs(a.yaw - b.yaw), abs(a.pitch - b.pitch), abs(a.roll - b.roll))


def _lerp_rot(a: Pose, b: Pose, k: float) -> Pose:
    return Pose(a.yaw + (b.yaw - a.yaw) * k,
                a.pitch + (b.pitch - a.pitch) * k,
                a.roll + (b.roll - a.roll) * k,
                b.x, b.y, b.z)


__all__ = ["HoldParams", "StillHold"]
