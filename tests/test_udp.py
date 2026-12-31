"""Sortie UDP opentrack (format double[6] : TX, TY, TZ en cm ; Yaw/Pitch/Roll en rad)."""

import math
import socket

import pytest

from pilotdeck.core.pose import Pose
from pilotdeck.output.udp import (MultiWriter, UdpPoseWriter, pack_pose, pose_to_opentrack,
                                  unpack_pose)


def test_pose_to_opentrack_units_and_order():
    p = Pose(yaw=90.0, pitch=45.0, roll=-30.0, x=100.0, y=-50.0, z=250.0)
    tx, ty, tz, yaw, pitch, roll = pose_to_opentrack(p)
    assert (tx, ty, tz) == pytest.approx((10.0, -5.0, 25.0))       # mm -> cm
    assert yaw == pytest.approx(math.pi / 2)
    assert pitch == pytest.approx(math.pi / 4)
    assert roll == pytest.approx(-math.pi / 6)                     # deg -> rad
    data = pack_pose(p)
    assert len(data) == 48
    assert unpack_pose(data) == pytest.approx((10.0, -5.0, 25.0, math.pi / 2, math.pi / 4,
                                               -math.pi / 6))


def test_udp_writer_sends_datagram_loopback():
    rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx.bind(("127.0.0.1", 0))
    rx.settimeout(1.5)
    port = rx.getsockname()[1]
    w = UdpPoseWriter("127.0.0.1", port)
    try:
        assert w.write(Pose(yaw=10.0, pitch=5.0, roll=0.0, x=20.0, y=0.0, z=0.0)) is True
        data, _ = rx.recvfrom(64)
        tx, ty, tz, yaw, pitch, roll = unpack_pose(data)
        assert tx == pytest.approx(2.0) and ty == pytest.approx(0.0)
        assert yaw == pytest.approx(math.radians(10.0))
        assert pitch == pytest.approx(math.radians(5.0))
    finally:
        w.close()
        rx.close()


def test_udp_writer_tolerates_missing_receiver():
    w = UdpPoseWriter("127.0.0.1", 9)
    assert w.write(Pose()) in (True, False)   # jamais d'exception
    w.close()
    assert w.write(Pose()) is False           # fermé


def test_multi_writer_broadcasts_and_closes():
    class Dummy:
        def __init__(self):
            self.calls = 0
            self.closed = False

        def write(self, pose, raw=None, cam=(0, 0)):
            self.calls += 1
            return True

        def close(self):
            self.closed = True

    a, b = Dummy(), Dummy()
    m = MultiWriter(a, b)
    assert m.write(Pose()) is True
    m.close()
    assert a.calls == 1 and b.calls == 1 and a.closed and b.closed
