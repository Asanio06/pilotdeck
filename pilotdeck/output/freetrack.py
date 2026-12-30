"""Écriture de la pose dans la shared memory FreeTrack (protocole TrackIR).

Microsoft Flight Simulator lit la pose via le DLL « pont » NPClient64.dll
(celui d'opentrack, licence ISC) chargé depuis le dossier pointé par
HKCU\\Software\\NaturalPoint\\NATURALPOINT\\NPClient Location\\Path.

Layout mémoire (identique à contrib/npclient/npclient.c d'opentrack) :

    offset  taille  champ
    0       4       DataID (int32, incrémenté à chaque trame)
    4       4       CamWidth
    8       4       CamHeight
    12      12      Yaw, Pitch, Roll (float32, RADIANS)
    24      12      X, Y, Z (float32, MILLIMÈTRES)
    36      24      RawYaw, RawPitch, RawRoll, RawX, RawY, RawZ
    60      32      X1..Y4 (points bruts, inutilisés ici)
    92      4       GameId
    96      8       table (chiffrement, zéros)
    104     4       GameId2
    total   108 octets

Convention FreeTrack : yaw/pitch/roll en radians, X/Y/Z en mm.
Le DLL convertit ensuite en unités NPClient (±16383 = ±π rad ; ±16383 = ±500 mm).
"""

from __future__ import annotations

import ctypes
import math
import os
import sys
from typing import Optional

from ..core.pose import Pose, clamp

FT_SHM_NAME = "FT_SharedMem"
FT_MUTEX_NAME = "FT_Mutext"   # (sic) le nom historique du protocole


class FTData(ctypes.Structure):
    _fields_ = [
        ("DataID", ctypes.c_int32),
        ("CamWidth", ctypes.c_int32),
        ("CamHeight", ctypes.c_int32),
        ("Yaw", ctypes.c_float),
        ("Pitch", ctypes.c_float),
        ("Roll", ctypes.c_float),
        ("X", ctypes.c_float),
        ("Y", ctypes.c_float),
        ("Z", ctypes.c_float),
        ("RawYaw", ctypes.c_float),
        ("RawPitch", ctypes.c_float),
        ("RawRoll", ctypes.c_float),
        ("RawX", ctypes.c_float),
        ("RawY", ctypes.c_float),
        ("RawZ", ctypes.c_float),
        ("X1", ctypes.c_float), ("Y1", ctypes.c_float),
        ("X2", ctypes.c_float), ("Y2", ctypes.c_float),
        ("X3", ctypes.c_float), ("Y3", ctypes.c_float),
        ("X4", ctypes.c_float), ("Y4", ctypes.c_float),
    ]


class FTHeap(ctypes.Structure):
    _fields_ = [
        ("data", FTData),
        ("GameId", ctypes.c_int32),
        ("table", ctypes.c_ubyte * 8),
        ("GameId2", ctypes.c_int32),
    ]


FT_HEAP_SIZE = ctypes.sizeof(FTHeap)   # 108
assert FT_HEAP_SIZE == 108, FT_HEAP_SIZE

YAW_LIMIT = 165.0
PITCH_LIMIT = 85.0
ROLL_LIMIT = 45.0
TRANS_LIMIT = 490.0


def pose_to_freetrack(pose: Pose) -> tuple[float, float, float, float, float, float]:
    """Pose interne (deg / mm) -> (yaw, pitch, roll en rad ; x, y, z en mm)."""
    return (
        math.radians(clamp(pose.yaw, -YAW_LIMIT, YAW_LIMIT)),
        math.radians(clamp(pose.pitch, -PITCH_LIMIT, PITCH_LIMIT)),
        math.radians(clamp(pose.roll, -ROLL_LIMIT, ROLL_LIMIT)),
        clamp(pose.x, -TRANS_LIMIT, TRANS_LIMIT),
        clamp(pose.y, -TRANS_LIMIT, TRANS_LIMIT),
        clamp(pose.z, -TRANS_LIMIT, TRANS_LIMIT),
    )


class NullWriter:
    """Écrivain factice (tests, Linux, mode démo)."""

    available = False
    name = "null"

    def write(self, pose: Pose, raw: Optional[Pose] = None, cam=(1280, 720)) -> bool:
        return True

    def close(self) -> None:
        pass


class FreeTrackWriter:
    """Écrivain Windows : crée/ouvre FT_SharedMem et y écrit la pose."""

    available = True
    name = "freetrack"

    def __init__(self) -> None:
        if os.name != "nt":
            raise RuntimeError("FreeTrackWriter n'existe que sous Windows")
        from ctypes import wintypes

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileMappingW.restype = wintypes.HANDLE
        k32.CreateFileMappingW.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
            wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR,
        ]
        k32.MapViewOfFile.restype = ctypes.c_void_p
        k32.MapViewOfFile.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
            wintypes.DWORD, ctypes.c_size_t,
        ]
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k32.WaitForSingleObject.restype = wintypes.DWORD
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.ReleaseMutex.argtypes = [wintypes.HANDLE]
        k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._k32 = k32

        PAGE_READWRITE = 0x04
        FILE_MAP_ALL_ACCESS = 0xF001F

        h_map = k32.CreateFileMappingW(
            ctypes.c_void_p(-1), None, PAGE_READWRITE, 0, FT_HEAP_SIZE, FT_SHM_NAME
        )
        if not h_map:
            raise OSError(ctypes.get_last_error(), "CreateFileMappingW(FT_SharedMem) a échoué")
        self._h_map = h_map

        ptr = k32.MapViewOfFile(h_map, FILE_MAP_ALL_ACCESS, 0, 0, FT_HEAP_SIZE)
        if not ptr:
            err = ctypes.get_last_error()
            k32.CloseHandle(h_map)
            raise OSError(err, "MapViewOfFile(FT_SharedMem) a échoué")
        self._ptr = ptr
        self._heap = FTHeap.from_address(ptr)

        self._h_mutex = k32.CreateMutexW(None, False, FT_MUTEX_NAME)
        self._closed = False

    # ------------------------------------------------------------------ API
    def write(self, pose: Pose, raw: Optional[Pose] = None, cam=(1280, 720)) -> bool:
        if self._closed:
            return False
        yaw, pitch, roll, x, y, z = pose_to_freetrack(pose)
        ryaw, rpitch, rroll, rx, ry, rz = pose_to_freetrack(raw if raw is not None else pose)

        locked = True
        if self._h_mutex:
            res = self._k32.WaitForSingleObject(self._h_mutex, 5)
            locked = (res == 0)  # WAIT_OBJECT_0
        if not locked:
            return False
        try:
            d = self._heap.data
            d.CamWidth = int(cam[0]) if cam else 1280
            d.CamHeight = int(cam[1]) if cam else 720
            d.Yaw, d.Pitch, d.Roll = yaw, pitch, roll
            d.X, d.Y, d.Z = x, y, z
            d.RawYaw, d.RawPitch, d.RawRoll = ryaw, rpitch, rroll
            d.RawX, d.RawY, d.RawZ = rx, ry, rz
            d.DataID = (int(d.DataID) + 1) & 0x7FFFFFFF
        finally:
            if self._h_mutex:
                self._k32.ReleaseMutex(self._h_mutex)
        return True

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._k32.UnmapViewOfFile(self._ptr)
        except Exception:
            pass
        try:
            self._k32.CloseHandle(self._h_map)
        except Exception:
            pass
        if self._h_mutex:
            try:
                self._k32.CloseHandle(self._h_mutex)
            except Exception:
                pass


def make_writer():
    """FreeTrackWriter sous Windows, NullWriter ailleurs."""
    if os.name == "nt":
        try:
            return FreeTrackWriter()
        except Exception as exc:  # pragma: no cover - dépend de l'OS
            print(f"[PilotDeck] écriture FreeTrack indisponible : {exc}", file=sys.stderr)
    return NullWriter()


__all__ = ["FTData", "FTHeap", "FT_HEAP_SIZE", "FreeTrackWriter", "NullWriter",
           "make_writer", "pose_to_freetrack"]
