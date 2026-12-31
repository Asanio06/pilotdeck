"""Pipeline de traitement : pose brute -> pose simulée prête pour MSFS.

    brut capteur -> One-Euro -> relative (neutre) -> mapping -> [blend reprise] -> sortie
"""

from __future__ import annotations

from dataclasses import dataclass

from .core.filters import PoseSmoother, RateMeter
from .core.hold import HoldParams, StillHold
from .core.mapping import MapParams, map_pose
from .core.pose import Pose, clamp
from .core.state import TrackingFSM, TrackingState


@dataclass
class PipelineOutput:
    out: Pose                 # pose finale (convention sim, degrés / mm)
    rel: Pose                 # pose filtrée relative au neutre (affichage)
    state: str                # "tracking" | "uncertain" | "lost" | "paused"
    has_face: bool
    jitter: float             # écart-type (deg) sur les 60 derniers échantillons, 0 si inconnu
    vel: Pose = Pose()        # vitesse estimée de la pose finale (degrés/s, mm/s)


class Pipeline:
    def __init__(self, settings):
        self.settings = settings
        self.smoother = PoseSmoother(float(settings.smoothing))
        # verrouillage au repos : gèle la sortie quand la tête ne bouge plus (anti-tremble)
        self.hold = StillHold(HoldParams(
            enabled=bool(getattr(settings, "still_hold", False))))
        self.fsm = TrackingFSM()
        self.neutral: Pose | None = (
            Pose.from_seq(settings.neutral) if getattr(settings, "neutral", None) else None
        )
        self.paused = False
        self._neutral_buf: list[Pose] = []
        self._last_t: float | None = None
        self._last_out = Pose()
        self._blend = Pose()
        self._regain_pending = False
        self._recenter_pending = False
        self._history: list[float] = []
        self.meter = RateMeter()
        self._last_has_face = False
        self._vel = Pose()
        self._vel_prev: Pose | None = None
        self._last_raw: Pose | None = None   # dernière mesure acceptée (porte d'outliers)
        self._reject_n = 0
        self._last_rel = Pose()

    # ------------------------------------------------------------------ API
    def recenter(self) -> None:
        """Le prochain échantillon suivi devient le nouveau neutre."""
        self._recenter_pending = True
        self._neutral_buf.clear()

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False
        self._neutral_buf.clear()
        self.neutral = None
        self._recenter_pending = False
        self.smoother.reset()
        self.hold.reset()
        self.fsm.reset()
        self._vel = Pose()
        self._vel_prev = None
        self._last_raw = None
        self._reject_n = 0

    def update_settings(self, settings) -> None:
        self.settings = settings
        self.smoother.set_smoothing(float(settings.smoothing))
        was = self.hold.p.enabled
        self.hold.p.enabled = bool(getattr(settings, "still_hold", False))
        if was != self.hold.p.enabled:
            self.hold.reset()

    # --------------------------------------------------------------- process
    def process(self, sample: Pose | None, now: float) -> PipelineOutput:
        dt = 1.0 / 60.0 if self._last_t is None else max(1e-3, min(0.1, now - self._last_t))
        self._last_t = now

        if self.paused:
            self._last_has_face = False
            self._vel = Pose()
            self._vel_prev = None
            self._last_raw = None
            self._reject_n = 0
            return PipelineOutput(out=Pose(), rel=Pose(), state="paused", has_face=False,
                                  jitter=0.0, vel=Pose())

        state = self.fsm.update(sample is not None, now)
        if self.fsm.last_event == "regained":
            self._regain_pending = True

        if state is TrackingState.TRACKING and sample is not None:
            # --- porte d'outliers : un saut irréaliste en une trame (glitch de landmark,
            # reflet de lunettes…) est ignoré et la dernière pose est tenue ; après 3 rejets
            # consécutifs on accepte quand même (resynchronisation propre).
            if self._last_raw is not None:
                jump = max(abs(sample.yaw - self._last_raw.yaw),
                           abs(sample.pitch - self._last_raw.pitch),
                           abs(sample.roll - self._last_raw.roll))
                allowed = max(12.0, 400.0 * dt + 8.0)   # 400°/s + marge (au-dessus du pic physiologique)
                if jump > allowed:
                    self._reject_n += 1
                    if self._reject_n < 3:
                        self._push_jitter(self._last_rel.yaw)
                        self._last_has_face = True
                        self.meter.tick(now)
                        return PipelineOutput(out=self._last_out, rel=self._last_rel,
                                              state="tracking", has_face=True,
                                              jitter=self._jitter(), vel=self._vel)
                    self._reject_n = 0
                else:
                    self._reject_n = 0
            self._last_raw = sample

            filtered = self.smoother(sample, dt)

            if self._recenter_pending:
                self.neutral = filtered
                self._recenter_pending = False
                self._neutral_buf.clear()
                self._blend = Pose()
                self._vel = Pose()
                self._vel_prev = None
                self.hold.reset()

            if self.neutral is None:
                # auto-neutre : moyenne des premiers échantillons stables
                self._neutral_buf.append(filtered)
                if len(self._neutral_buf) >= 8:
                    acc = [0.0] * 6
                    for p in self._neutral_buf:
                        for i, v in enumerate(p.as_tuple()):
                            acc[i] += v / len(self._neutral_buf)
                    self.neutral = Pose.from_seq(acc)
                    self.settings.neutral = list(self.neutral.as_tuple())
                    # neutre frais -> aucune reprise à raccorder, sortie remise à zéro
                    self._regain_pending = False
                    self._blend = Pose()
                    self._last_out = Pose()
                    self._vel = Pose()
                    self._vel_prev = None
                    self.hold.reset()
                out_zero = PipelineOutput(
                    out=Pose(), rel=Pose(), state="tracking", has_face=True,
                    jitter=self._jitter(), vel=Pose()
                )
                self._last_has_face = True
                self.meter.tick(now)
                return out_zero

            rel = filtered.shifted(self.neutral)
            # verrouillage au repos (anti-tremble) : rotations gelées dès que la tête s'arrête
            if self.hold.p.enabled:
                rel = self.hold.apply(rel, dt)
            params = MapParams.from_settings(self.settings)
            mapped = map_pose(rel, params)

            if self._regain_pending:
                # reprise après perte : on raccorde en douceur depuis la dernière sortie
                self._blend = self._last_out.shifted(mapped)
                self._regain_pending = False
            if not self._blend.is_zero(1e-6):
                decay = pow(0.001, dt / 0.30)  # décroissance ~300 ms vers 0
                self._blend = self._blend.scaled(decay)
                if abs(self._blend.yaw) + abs(self._blend.pitch) + abs(self._blend.roll) < 0.05:
                    self._blend = Pose()

            out = mapped.plus(self._blend)

            # vitesse estimée de la sortie (pour l'extrapolation bornée côté Engine) :
            # EMA lente (α 0,15 ≈ 1,5 Hz à 60 ips) pour ne pas propager le bruit des landmarks
            if self._vel_prev is not None and dt > 0.0:
                raw_vel = out.shifted(self._vel_prev).scaled(1.0 / dt)
                self._vel = self._vel.scaled(0.85).plus(raw_vel.scaled(0.15))
                self._vel = Pose(
                    clamp(self._vel.yaw, -500.0, 500.0),
                    clamp(self._vel.pitch, -500.0, 500.0),
                    clamp(self._vel.roll, -500.0, 500.0),
                    clamp(self._vel.x, -1500.0, 1500.0),
                    clamp(self._vel.y, -1500.0, 1500.0),
                    clamp(self._vel.z, -1500.0, 1500.0),
                )
            else:
                self._vel = Pose()
            if self.hold.locked:
                self._vel = Pose()      # figé : aucune extrapolation
            self._vel_prev = out
            self._last_rel = rel

            self._last_out = out
            self._push_jitter(rel.yaw)
            self._last_has_face = True
            self.meter.tick(now)
            return PipelineOutput(out=out, rel=rel, state="tracking", has_face=True,
                                  jitter=self._jitter(), vel=self._vel)

        # visage perdu / incertain : on gèle la dernière pose (pas de saut)
        self._last_has_face = False
        self._vel = Pose()
        self._vel_prev = None
        self.hold.reset()
        self._last_raw = None      # re-acquisition : pas de porte d'outliers contre l'ancienne pose
        self._reject_n = 0
        return PipelineOutput(out=self._last_out, rel=Pose(), state=state.value,
                              has_face=False, jitter=self._jitter(), vel=Pose())

    # --------------------------------------------------------------- interne
    def _push_jitter(self, value: float) -> None:
        self._history.append(value)
        if len(self._history) > 60:
            self._history.pop(0)

    def _jitter(self) -> float:
        if len(self._history) < 10:
            return 0.0
        mean = sum(self._history) / len(self._history)
        var = sum((x - mean) ** 2 for x in self._history) / len(self._history)
        return var ** 0.5


__all__ = ["Pipeline", "PipelineOutput"]
