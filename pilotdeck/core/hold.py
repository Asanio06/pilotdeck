"""Verrouillage au repos (« stillness hold ») : zéro tremblement quand la tête s'arrête.

Problème : même après le One-Euro, il reste un bruit résiduel (σ ≈ 0,04° côté tête) et de
minuscules mouvements (respiration, micro-corrections) qui font trembler la vue au repos.

Principe (appliqué à la pose **relative à la tête**, avant le gain/mapping) :
- on estime la vitesse angulaire (différence / dt, EMA α 0,35) en degrés de tête par seconde ;
- si cette vitesse reste sous ``still_speed_dps`` (4 °/s tête) pendant ``dwell_s`` (0,12 s)
  → **verrouillé** : les rotations (yaw/pitch/roll) sont gelées exactement — ni tremblement,
  ni dérive ; les translations ne sont pas touchées ;
- pendant le verrou, si la tête s'écarte du verrou de plus de ``break_deg`` (0,5° tête) —
  mouvement volontaire, même lent — on **déverrouille** et on suit immédiatement ;
- un mouvement franc n'est jamais verrouillé : **aucune latence ajoutée** en mouvement.

Repères mesurés (simulation pipeline, bruit σ=0,15° à 60 ips) : vitesse résiduelle au repos
p50 ≈ 0,55 °/s, p95 ≈ 1,1 °/s côté tête → le seuil 4 °/s laisse une marge ×3, et le dwell
0,12 s absorbe les pics isolés.
"""

from __future__ import annotations

from dataclasses import dataclass

from .pose import Pose


@dataclass
class HoldParams:
    enabled: bool = True
    still_speed_dps: float = 4.0     # °/s (tête) — en dessous, on considère la tête au repos
    dwell_s: float = 0.12            # durée sous le seuil avant verrouillage
    break_deg: float = 0.5           # écart au verrou qui libère (mouvement volontaire lent)
    ema: float = 0.35                # lissage de l'estimation de vitesse


class StillHold:
    """Gate de repos : gèle les rotations quand la tête ne bouge plus, libère sans latence."""

    def __init__(self, params: HoldParams | None = None):
        self.p = params or HoldParams()
        self._prev: Pose | None = None
        self._rot_s = 0.0
        self._still_t = 0.0
        self._locked = False
        self._held = Pose()

    # ------------------------------------------------------------------ état
    @property
    def locked(self) -> bool:
        return self._locked

    def reset(self) -> None:
        self._prev = None
        self._rot_s = 0.0
        self._still_t = 0.0
        self._locked = False
        self._held = Pose()

    # ------------------------------------------------------------------ cœur
    def apply(self, pose: Pose, dt: float) -> Pose:
        """Retourne ``pose`` avec rotations gelées si verrouillé (translations inchangées)."""
        dt = max(1e-3, min(0.1, float(dt or 1e-3)))
        if self._prev is None:
            self._prev = pose
            self._held = pose
            return pose
        d = pose.shifted(self._prev)
        rot_rate = max(abs(d.yaw), abs(d.pitch), abs(d.roll)) / dt
        a = max(0.01, min(1.0, float(self.p.ema)))
        self._rot_s = self._rot_s * (1.0 - a) + rot_rate * a
        self._prev = pose

        if not self.p.enabled:
            self._locked = False
            self._still_t = 0.0
            self._held = pose
            return pose

        if self._rot_s > self.p.still_speed_dps:
            self._locked = False
            self._still_t = 0.0
            self._held = pose
            return pose

        self._still_t += dt
        if not self._locked:
            self._held = pose
            if self._still_t >= self.p.dwell_s:
                self._locked = True
            return pose

        # verrouillé : rotations gelées, sauf écart volontaire au-delà du seuil de rupture
        if (max(abs(pose.yaw - self._held.yaw), abs(pose.pitch - self._held.pitch),
                abs(pose.roll - self._held.roll)) > self.p.break_deg):
            self._locked = False
            self._still_t = 0.0
            self._held = pose
            return pose
        return Pose(self._held.yaw, self._held.pitch, self._held.roll,
                    pose.x, pose.y, pose.z)


__all__ = ["HoldParams", "StillHold"]
