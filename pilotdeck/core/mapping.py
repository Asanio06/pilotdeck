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

    @classmethod
    def from_settings(cls, s) -> "MapParams":
        """Construit depuis pilotdeck.config.Settings (duck-typing)."""
        return cls(
            deadzone_rot=float(s.deadzone_deg),
            deadzone_trans=max(1.0, float(s.deadzone_deg) * 4.0),
            yaw_gain=float(s.sensitivity),
            pitch_gain=float(s.sensitivity) * 0.8,
            roll_gain=float(s.roll_gain),
            trans_gain=float(s.trans_gain),
            invert_yaw=bool(s.invert_yaw),
            invert_pitch=bool(s.invert_pitch),
            invert_roll=bool(s.invert_roll),
            invert_x=bool(s.invert_x),
            invert_y=bool(s.invert_y),
            invert_z=bool(s.invert_z),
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


def map_axis(value: float, deadzone: float, gain: float, limit: float,
             invert: bool = False) -> float:
    v = -value if invert else value
    v = apply_deadzone(v, deadzone)
    v = v * gain
    return soft_limit(v, limit)


def map_pose(rel: Pose, p: MapParams) -> Pose:
    """Pose relative (physique, neutre = 0) -> pose simulée."""
    return Pose(
        yaw=map_axis(rel.yaw, p.deadzone_rot, p.yaw_gain, p.yaw_limit, p.invert_yaw),
        pitch=map_axis(rel.pitch, p.deadzone_rot, p.pitch_gain, p.pitch_limit, p.invert_pitch),
        roll=map_axis(rel.roll, p.deadzone_rot, p.roll_gain, p.roll_limit, p.invert_roll),
        x=map_axis(rel.x, p.deadzone_trans, p.trans_gain, p.trans_limit, p.invert_x),
        y=map_axis(rel.y, p.deadzone_trans, p.trans_gain, p.trans_limit, p.invert_y),
        z=map_axis(rel.z, p.deadzone_trans, p.trans_gain, p.trans_limit, p.invert_z),
    )


__all__ = ["MapParams", "apply_deadzone", "soft_limit", "map_axis", "map_pose"]
