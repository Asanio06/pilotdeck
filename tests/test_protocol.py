"""Tests du protocole : layout mémoire FreeTrack, conversion de pose, pose matrix."""

from __future__ import annotations

import ctypes
import math

import pytest

from pilotdeck.core.pose import Pose
from pilotdeck.output.freetrack import FT_HEAP_SIZE, FTData, FTHeap, pose_to_freetrack
from pilotdeck.pose.landmarker import matrix_to_pose


def test_heap_layout_size_and_offsets():
    assert FT_HEAP_SIZE == 108
    assert FTData.DataID.offset == 0
    assert FTData.CamWidth.offset == 4
    assert FTData.CamHeight.offset == 8
    assert FTData.Yaw.offset == 12
    assert FTData.Pitch.offset == 16
    assert FTData.Roll.offset == 20
    assert FTData.X.offset == 24
    assert FTData.Y.offset == 28
    assert FTData.Z.offset == 32
    assert FTData.RawYaw.offset == 36
    assert FTData.RawZ.offset == 56
    assert FTData.X1.offset == 60
    assert FTData.Y4.offset == 88
    assert FTHeap.GameId.offset == 92
    assert FTHeap.table.offset == 96
    assert FTHeap.GameId2.offset == 104


def test_heap_zero_init_and_write():
    heap = FTHeap()
    heap.data.Yaw = 0.5
    heap.data.DataID = 7
    raw = bytes(heap)
    assert len(raw) == 108
    yaw = ctypes.c_float.from_buffer_copy(raw[12:16]).value
    assert yaw == pytest.approx(0.5)


def test_pose_to_freetrack_units_and_clamps():
    yaw, pitch, roll, x, y, z = pose_to_freetrack(
        Pose(yaw=180, pitch=-90, roll=10, x=9999, y=-9999, z=25))
    assert yaw == pytest.approx(math.radians(165), rel=1e-6)
    assert pitch == pytest.approx(math.radians(-85), rel=1e-6)
    assert roll == pytest.approx(math.radians(10), rel=1e-6)
    assert x == 490 and y == -490 and z == 25


def test_matrix_to_pose_identity():
    m = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -60], [0, 0, 0, 1]]
    p = matrix_to_pose(m)
    assert p.yaw == pytest.approx(0, abs=1e-6)
    assert p.pitch == pytest.approx(0, abs=1e-6)
    assert p.roll == pytest.approx(0, abs=1e-6)
    assert p.z == pytest.approx(600, abs=1e-3)   # 60 cm devant -> +600 mm


def test_matrix_to_pose_signs():
    # nez vers +X (droite de l'image = gauche du pilote) -> yaw positif
    m_yaw = [[0, 0, 1, 0], [0, 1, 0, 0], [-1, 0, 0, -60], [0, 0, 0, 1]]
    assert matrix_to_pose(m_yaw).yaw == pytest.approx(90, abs=0.5)
    # nez vers +Y (haut) -> pitch positif
    m_pitch = [[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, -60], [0, 0, 0, 1]]
    assert matrix_to_pose(m_pitch).pitch == pytest.approx(90, abs=0.5)
    # rotation horaire vue caméra (tête penchée à droite) -> roll négatif
    a = math.radians(20)
    m_roll = [[math.cos(a), math.sin(a), 0, 0],
              [-math.sin(a), math.cos(a), 0, 0],
              [0, 0, 1, -60], [0, 0, 0, 1]]
    assert matrix_to_pose(m_roll).roll == pytest.approx(20, abs=0.5)
