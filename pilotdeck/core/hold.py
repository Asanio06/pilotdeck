"""Gel de précision au repos (« StillHold ») — viser/cliquer sans tremblement (#20).

Historique des retours terrain (MSFS + Brio) :
- 0.19–0.21 : gel sec dès l'arrêt → « la vue se fige puis rattrape, pas naturel » ;
- 0.22–0.26 : veille douce (τ 0,30 s) → « quand je fixe la tablette le mouvement ne s'arrête
  jamais, difficile de cliquer un bouton » ;
- 0.27 : veille douce + gel après boule 0,6°/0,30 s → « quand je bouge la tête doucement ça
  freeze régulièrement » (la veille douce imposait τ 0,30 s dès < 8 °/s et le gel se
  déclenchait jusqu'à ~2 °/s).

**0.28.0 — un seul mécanisme, minimal et prévisible** :
- **En mouvement : RIEN.** La sortie égale la pose d'entrée (One-Euro seul, comportement 0.17
  exact) — plus aucune veille douce, plus aucun retard sur les panoramiques lents.
- **Au repos** : si la pose reste dans **0,35° (tête)** d'une référence pendant **0,30 s**
  (⇒ vitesse moyenne < ~1,2 °/s), la sortie est **gelée exactement** (plus un iota de
  mouvement) → on vise et on clique. Un panoramique lent fait > 1,2 °/s : il ne gèle jamais.
- **Dégel** dès que la pose s'écarte de **0,6°** du point gelé (mouvement volontaire) :
  on repart en mode actif, le minuscule écart est rendu par un offset doux (τ 0,06 s) —
  aucun saut.
- Translations jamais touchées. `locked` = gelé (le writer coupe l'extrapolation).

Réglages (`HoldParams`) : `lock_dwell_s` 0,30 s, `drift_eps_deg` 0,35°, `freeze_break_deg`
0,6°, `tau_release_s` 0,06 s. Option **OFF par défaut** (défaut = 0.17).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .pose import Pose


@dataclass
class HoldParams:
    enabled: bool = False            # opt-in (défaut OFF = comportement 0.17)
    lock_dwell_s: float = 0.30       # durée de stabilité (dans drift_eps) avant le gel
    drift_eps_deg: float = 0.35      # dérive max (tête) sur ces 0,30 s → moyenne < ~1,2 °/s
    freeze_break_deg: float = 0.6    # écart (tête) au point gelé qui dégèle
    tau_release_s: float = 0.06      # extinction de l'écart au dégel (douceur)


class StillHold:
    """Gel exact au repos : en mouvement, sortie = pose ; figé après 0,30 s d'immobilité réelle."""

    def __init__(self, params: HoldParams | None = None):
        self.p = params or HoldParams()
        self._out: Pose | None = None
        self._offset = Pose()
        self._frozen = False
        self._freeze_ref = Pose()
        self._ref = Pose()
        self._ref_t = 0.0

    # ------------------------------------------------------------------ état
    @property
    def locked(self) -> bool:
        """Vrai seulement quand la sortie est gelée (le writer coupe alors l'extrapolation)."""
        return self._frozen

    @property
    def frozen(self) -> bool:
        return self._frozen

    def reset(self) -> None:
        self._out = None
        self._offset = Pose()
        self._frozen = False
        self._freeze_ref = Pose()
        self._ref = Pose()
        self._ref_t = 0.0

    # ------------------------------------------------------------------ cœur
    def apply(self, pose: Pose, dt: float) -> Pose:
        """En mouvement : pose exacte ; 0,30 s d'immobilité réelle → sortie gelée."""
        dt = max(1e-3, min(0.1, float(dt or 1e-3)))
        if self._out is None:
            self._out = pose
            self._ref = pose
            return pose

        if not self.p.enabled:
            self._frozen = False
            self._offset = Pose()
            self._out = pose
            self._ref = pose
            self._ref_t = 0.0
            return pose

        if self._frozen:
            if _max_diff(pose, self._freeze_ref) > self.p.freeze_break_deg:
                # dégel : on repart en actif ; l'écart gel→pose est rendu en douceur
                self._offset = _sub_rot(self._out, pose)
                self._frozen = False
                self._ref = pose
                self._ref_t = 0.0
            else:
                self._offset = Pose()
                self._out = self._freeze_ref
                o = self._out
                return Pose(o.yaw, o.pitch, o.roll, pose.x, pose.y, pose.z)

        # --- mode actif : sortie = pose + offset résiduel (dégel), aucune autre latence
        if not self._offset.is_zero(1e-6):
            self._offset = self._offset.scaled(
                math.exp(-dt / max(1e-3, self.p.tau_release_s)))
            if (abs(self._offset.yaw) + abs(self._offset.pitch)
                    + abs(self._offset.roll)) < 1e-4:
                self._offset = Pose()
        self._out = pose.plus(self._offset)

        # --- détecteur d'immobilité : pose stable dans drift_eps pendant lock_dwell_s
        if _max_diff(pose, self._ref) <= self.p.drift_eps_deg:
            self._ref_t += dt
            if self._ref_t >= self.p.lock_dwell_s:
                self._frozen = True
                self._freeze_ref = self._out
                self._offset = Pose()
        else:
            self._ref = pose
            self._ref_t = 0.0

        o = self._out
        return Pose(o.yaw, o.pitch, o.roll, pose.x, pose.y, pose.z)


def _sub_rot(a: Pose, b: Pose) -> Pose:
    return Pose(a.yaw - b.yaw, a.pitch - b.pitch, a.roll - b.roll, 0.0, 0.0, 0.0)


def _max_diff(a: Pose, b: Pose) -> float:
    """Écart angulaire max (deg) entre deux poses de tête (rotations seules)."""
    return max(abs(a.yaw - b.yaw), abs(a.pitch - b.pitch), abs(a.roll - b.roll))


__all__ = ["HoldParams", "StillHold"]
