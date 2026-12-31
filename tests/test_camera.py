"""Tests de la mesure de débit caméra (sans matériel)."""

import time

from pilotdeck.camera import CameraStream, fps_threshold


def test_fps_threshold_blocks_fake_30fps_config():
    assert fps_threshold(60) == 48.0
    assert fps_threshold(30) == 24.0
    assert fps_threshold(15) == 12.0
    # un « 720p@30 » qui ne délivre que 10 ips ne passe plus le seuil
    assert 10.0 < fps_threshold(30)


class _FakeCap:
    """Imite une caméra qui délivre une image toutes les `period` secondes."""

    def __init__(self, period: float):
        self.period = period
        self._next = time.monotonic()

    def grab(self) -> bool:
        self._next += self.period
        delay = self._next - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        return True


def test_measure_fps_reads_real_rate_fast_camera():
    fps = CameraStream._measure_fps(_FakeCap(1 / 100.0), target=60.0)
    assert 70.0 <= fps <= 130.0          # ~100 ips (sortie anticipée après 6 images)


def test_measure_fps_reads_slow_camera():
    fps = CameraStream._measure_fps(_FakeCap(1 / 12.0), target=60.0)
    assert 8.0 <= fps <= 16.0            # ~12 ips, pas 48


def test_measure_fps_handles_dead_camera():
    class Dead:
        def grab(self):
            return False
    assert CameraStream._measure_fps(Dead(), target=60.0) == 0.0


def test_configs_prefers_720p90_when_60_requested():
    got = CameraStream(0, 1280, 720, 60)._configs()
    assert got[0] == (1280, 720, 90)
    assert (1280, 720, 60) in got and (640, 480, 30) in got
    assert CameraStream(0, 1280, 720, 30)._configs()[0] == (1280, 720, 30)
