"""Sortie UDP compatible opentrack / MotionDeck (protocole « UDP over network »).

opentrack (module proto-udp, licence ISC) envoie à chaque pose un datagramme de 48 octets :
``double[6]`` dans l'ordre de son API : ``[TX, TY, TZ, Yaw, Pitch, Roll]`` — translations en
centimètres, rotations en radians. C'est exactement ce qu'écoute MotionDeck quand son entrée
de tracking est réglée sur « opentrack(any tracker) » (défaut 127.0.0.1:4242).

Aucune dépendance : socket UDP non bloquant, on ignore les erreurs d'envoi (pas de récepteur).
"""

from __future__ import annotations

import math
import socket
import struct
from typing import Optional

from ..core.pose import Pose, clamp


def pose_to_opentrack(pose: Pose) -> tuple[float, float, float, float, float, float]:
    """Pose interne (degrés / mm) -> (TX, TY, TZ en cm ; Yaw, Pitch, Roll en radians)."""
    return (
        clamp(pose.x, -500.0, 500.0) / 10.0,
        clamp(pose.y, -500.0, 500.0) / 10.0,
        clamp(pose.z, -500.0, 500.0) / 10.0,
        math.radians(pose.yaw),
        math.radians(pose.pitch),
        math.radians(pose.roll),
    )


def pack_pose(pose: Pose) -> bytes:
    """Datagramme opentrack (48 octets, little-endian)."""
    return struct.pack("<6d", *pose_to_opentrack(pose))


def unpack_pose(data: bytes) -> tuple[float, float, float, float, float, float]:
    """Inverse de ``pack_pose`` (tests / récepteurs)."""
    return struct.unpack("<6d", data[:48])


class UdpPoseWriter:
    """Écrit la pose en UDP vers un récepteur opentrack-compatible (MotionDeck…)."""

    available = True
    name = "udp"

    def __init__(self, host: str = "127.0.0.1", port: int = 4242):
        self.addr = (str(host), int(port))
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.setblocking(False)
        self._closed = False
        self.last_error = ""
        self.sent = 0

    def write(self, pose: Pose, raw: Optional[Pose] = None, cam=(1280, 720)) -> bool:
        if self._closed:
            return False
        try:
            self._sock.sendto(pack_pose(pose), self.addr)
            self.sent += 1
            return True
        except Exception as exc:  # récepteur absent, etc. : on n'échoue pas l'app
            self.last_error = str(exc)
            return False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._sock.close()
        except Exception:
            pass


class MultiWriter:
    """Diffuse la pose à plusieurs écrivains (ex. TrackIR + UDP)."""

    name = "multi"
    available = True

    def __init__(self, *writers):
        self._writers = [w for w in writers if w is not None]

    def write(self, pose: Pose, raw: Optional[Pose] = None, cam=(1280, 720)) -> bool:
        ok = True
        for w in self._writers:
            try:
                ok = bool(w.write(pose, raw, cam)) and ok
            except Exception:
                ok = False
        return ok

    def close(self) -> None:
        for w in self._writers:
            try:
                w.close()
            except Exception:
                pass


__all__ = ["pose_to_opentrack", "pack_pose", "unpack_pose", "UdpPoseWriter", "MultiWriter"]
