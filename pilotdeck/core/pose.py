"""Pose 6DoF.

Convention interne (celle du protocole FreeTrack / TrackIR) :
    yaw   : degrés, positif = tête tournée vers la GAUCHE du pilote
    pitch : degrés, positif = tête levée (regard vers le haut)
    roll  : degrés, positif = tête penchée vers l'épaule GAUCHE
    x     : millimètres, positif = vers la droite
    y     : millimètres, positif = vers le haut
    z     : millimètres, positif = vers l'avant (vers l'écran)

Tout le reste du code (mapping, protocole, UI) travaille dans cette convention.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Pose:
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    # -- opérations utiles -------------------------------------------------
    def shifted(self, other: "Pose") -> "Pose":
        """Pose relative : self - other."""
        return Pose(
            self.yaw - other.yaw,
            self.pitch - other.pitch,
            self.roll - other.roll,
            self.x - other.x,
            self.y - other.y,
            self.z - other.z,
        )

    def plus(self, other: "Pose") -> "Pose":
        return Pose(
            self.yaw + other.yaw,
            self.pitch + other.pitch,
            self.roll + other.roll,
            self.x + other.x,
            self.y + other.y,
            self.z + other.z,
        )

    def scaled(self, k: float) -> "Pose":
        return Pose(self.yaw * k, self.pitch * k, self.roll * k,
                    self.x * k, self.y * k, self.z * k)

    def as_tuple(self) -> tuple[float, ...]:
        return (self.yaw, self.pitch, self.roll, self.x, self.y, self.z)

    @classmethod
    def from_seq(cls, seq) -> "Pose":
        vals = [float(v) for v in seq]
        if len(vals) != 6:
            raise ValueError("une pose attend 6 valeurs (yaw, pitch, roll, x, y, z)")
        return cls(*vals)

    def is_zero(self, eps: float = 1e-9) -> bool:
        return all(abs(v) <= eps for v in self.as_tuple())


def clamp(value: float, low: float, high: float) -> float:
    if value < low:
        return low
    if value > high:
        return high
    return value


def extrapolate(pose: Pose, vel: "Pose", age: float, horizon: float = 0.07) -> Pose:
    """Pose prédite à `age` secondes plus tard, plafonnée à `horizon` (compense la latence)."""
    if age <= 0.0 or horizon <= 0.0:
        return pose
    k = min(age, horizon)
    return Pose(
        pose.yaw + vel.yaw * k,
        pose.pitch + vel.pitch * k,
        pose.roll + vel.roll * k,
        pose.x + vel.x * k,
        pose.y + vel.y * k,
        pose.z + vel.z * k,
    )


def wrap_angle_deg(angle: float) -> float:
    """Ramène un angle dans ]-180, 180]."""
    a = math.fmod(angle + 180.0, 360.0)
    if a <= 0.0:
        a += 360.0
    return a - 180.0


def deg2rad(deg: float) -> float:
    return deg * math.pi / 180.0


__all__ = ["Pose", "clamp", "wrap_angle_deg", "deg2rad", "replace", "extrapolate"]
