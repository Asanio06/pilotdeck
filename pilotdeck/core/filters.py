"""Filtres de lissage.

One-Euro (Casiez et al. 2012) : coupe basse adaptative — lisse fort au repos,
suit vite quand le mouvement s'accélère (donc pas de latence perçue en tournant la tête).

Le slider « Fluidité » (0-100) pilote les paramètres :
    Fluidité 100 -> beaucoup de lissage (coupe basse)
    Fluidité 0   -> quasi brut (réactif, un peu plus bruyant)
"""

from __future__ import annotations

import math
from typing import Optional

from .pose import Pose


def _alpha(cutoff_hz: float, dt: float) -> float:
    if cutoff_hz <= 0.0:
        return 1.0
    tau = 1.0 / (2.0 * math.pi * cutoff_hz)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    """One-Euro 1D. `filter(value, dt)` — dt en secondes.

    `max_cutoff` plafonne la coupure : même à très grande vitesse on garde un filtrage
    minimal (≈ 11 ms de constante de temps à 14 Hz), ce qui évite de laisser passer
    tout le bruit des landmarks quand la tête bouge vite.
    """

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.03, d_cutoff: float = 1.0,
                 max_cutoff: float = 14.0):
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self.max_cutoff = float(max_cutoff)
        self._x: Optional[float] = None
        self._dx: float = 0.0
        self._y: Optional[float] = None

    def reset(self) -> None:
        self._x = None
        self._dx = 0.0
        self._y = None

    def filter(self, value: float, dt: float) -> float:
        if dt <= 0.0 or not math.isfinite(dt):
            dt = 1e-3
        if self._x is None:
            self._x = value
            self._dx = 0.0
            self._y = value
            return value

        raw_dx = (value - self._x) / dt
        self._dx = self._dx + _alpha(self.d_cutoff, dt) * (raw_dx - self._dx)
        cutoff = min(self.max_cutoff, self.min_cutoff + self.beta * abs(self._dx))
        alpha = _alpha(cutoff, dt)
        self._y = alpha * value + (1.0 - alpha) * self._y  # type: ignore[operator]
        self._x = value
        return self._y  # type: ignore[return-value]

    def __call__(self, value: float, dt: float) -> float:
        return self.filter(value, dt)


def smoothing_params(smoothing: float) -> tuple[float, float]:
    """(min_cutoff, beta) depuis le slider 0..100 — réglage « type 1€ » pour une pose en degrés.

    Référence (1€ filter, Casiez 2012 ; pratiques opentrack/EWMA) : au repos, fcmin ~0,6–1,5 Hz
    efface le jitter des landmarks ; en mouvement, fc = fcmin + beta·|vitesse| ; beta ≈ 0,03–0,05
    Hz/(°/s) donne τ ≈ 15–20 ms à 200°/s (réactif sans laisser passer le bruit).
        Fluidité 0   -> fcmin 3,0 Hz, beta 0,10  (très réactif, un peu plus bruyant)
        Fluidité 100 -> fcmin 0,55 Hz, beta 0,015 (très lisse, léger retard)
    """
    s = max(0.0, min(100.0, float(smoothing))) / 100.0
    min_cutoff = 3.0 * (0.55 / 3.0) ** s
    beta = 0.10 * (0.015 / 0.10) ** s
    return min_cutoff, beta


class PoseSmoother:
    """Applique un One-Euro par axe à une Pose (rotations et translations séparées)."""

    AXES = ("yaw", "pitch", "roll", "x", "y", "z")

    def __init__(self, smoothing: float = 55.0):
        self._smoothing = -1.0
        self._filters: dict[str, OneEuroFilter] = {}
        self.set_smoothing(smoothing)

    def set_smoothing(self, smoothing: float) -> None:
        if abs(smoothing - self._smoothing) < 1e-6:
            return
        self._smoothing = smoothing
        rot_c, rot_b = smoothing_params(smoothing)
        # translations : un peu plus lissées (bruit de profondeur MediaPipe), beta plus faible
        tr_c, tr_b = rot_c * 0.7, rot_b * 0.5
        new_filters = {
            "yaw": OneEuroFilter(rot_c, rot_b, 1.0, 14.0),
            "pitch": OneEuroFilter(rot_c, rot_b, 1.0, 14.0),
            "roll": OneEuroFilter(rot_c, rot_b, 1.0, 10.0),
            "x": OneEuroFilter(tr_c, tr_b, 1.0, 8.0),
            "y": OneEuroFilter(tr_c, tr_b, 1.0, 8.0),
            "z": OneEuroFilter(max(0.25, tr_c * 0.6), tr_b * 0.4, 1.0, 6.0),
        }
        # Conserve l'état interne (x, dx, y) : bouger le curseur Fluidité en vol ne doit pas
        # rejeter la pose sur la dernière mesure brute (saut visible d'un ou deux degrés).
        for axis, f in new_filters.items():
            old = self._filters.get(axis)
            if old is not None:
                f._x, f._dx, f._y = old._x, old._dx, old._y
        self._filters = new_filters

    def reset(self) -> None:
        for f in self._filters.values():
            f.reset()

    def __call__(self, pose: Pose, dt: float) -> Pose:
        vals = [f.filter(v, dt) for f, v in zip(
            (self._filters[a] for a in self.AXES), pose.as_tuple())]
        return Pose(*vals)


class RateMeter:
    """Mesure un débit (fps) sur une fenêtre glissante."""

    def __init__(self, window: float = 1.0):
        self._window = window
        self._stamps: list[float] = []

    def tick(self, now: float) -> None:
        self._stamps.append(now)
        cutoff = now - self._window
        if len(self._stamps) > 2 and self._stamps[0] < cutoff - self._window:
            self._stamps = [t for t in self._stamps if t >= cutoff - self._window]

    def rate(self, now: float) -> float:
        recent = [t for t in self._stamps if t >= now - self._window]
        if len(recent) < 2:
            return 0.0
        span = recent[-1] - recent[0]
        if span <= 0:
            return 0.0
        return (len(recent) - 1) / span


__all__ = ["OneEuroFilter", "PoseSmoother", "smoothing_params", "RateMeter"]
