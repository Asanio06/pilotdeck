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


def test_configs_do_not_probe_90_unless_requested():
    got = CameraStream(0, 1280, 720, 60)._configs()
    assert got[0] == (1280, 720, 60)
    assert (1280, 720, 90) not in got
    assert (640, 480, 30) in got
    assert CameraStream(0, 1280, 720, 90)._configs()[0] == (1280, 720, 90)


def test_measure_fps_rejects_early_slow_format():
    import time

    t0 = time.perf_counter()
    fps = CameraStream._measure_fps(_FakeCap(1 / 30.0), target=90.0)   # 30 ips vs cible 90
    elapsed = time.perf_counter() - t0
    assert fps < 45.0
    assert elapsed < 0.65          # rejet anticipé (sinon la boucle allait jusqu'à 0,9 s)


class _FlakyCap:
    """grab() renvoie False les ``drops`` premiers appels (redémarrage DSHOW), puis marche."""

    def __init__(self, period, drops=2):
        self.period = period
        self.drops = drops
        self.next = time.perf_counter()

    def grab(self):
        self.next += self.period
        delay = self.next - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        if self.drops > 0:
            self.drops -= 1
            return False
        return True


def test_measure_fps_tolerates_transient_failed_grabs():
    fps = CameraStream._measure_fps(_FlakyCap(1 / 100.0, drops=3), target=60.0)
    assert fps > 70.0               # chauffe tolérante : les grab False transitoires n'annulent pas


def test_choice_cache_roundtrip(tmp_path, monkeypatch):
    import pilotdeck.config as cfg

    monkeypatch.setattr(cfg, "config_dir", lambda: tmp_path)
    assert CameraStream._load_choice() is None
    CameraStream._save_choice("DirectShow", (1280, 720, 60))
    assert CameraStream._load_choice() == {
        "backend": "DirectShow", "width": 1280, "height": 720, "fps": 60}
