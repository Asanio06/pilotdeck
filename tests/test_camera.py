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


class _FakeVideoCap:
    """Fake cv2.VideoCapture minimal pour tester ``CameraStream._open`` sans matériel."""

    def __init__(self, fps=60.0, width=1280.0, height=720.0, opened=True, grab_ok=True):
        from pilotdeck import camera as cam_mod

        cv = cam_mod.cv2
        self.opened = opened
        self.props = {cv.CAP_PROP_FPS: float(fps),
                      cv.CAP_PROP_FRAME_WIDTH: float(width),
                      cv.CAP_PROP_FRAME_HEIGHT: float(height)}
        self.grab_ok = grab_ok
        self.sets = 0
        self._next = time.perf_counter()

    def isOpened(self):
        return self.opened

    def get(self, prop):
        return self.props.get(prop, 0.0)

    def set(self, prop, val):
        self.sets += 1
        if prop in self.props:
            self.props[prop] = float(val)
        return True

    def read(self):
        return (True, object()) if self.grab_ok else (False, None)

    def grab(self):
        from pilotdeck import camera as cam_mod

        if not self.grab_ok:
            return False
        period = 1.0 / max(1.0, float(self.props[cam_mod.cv2.CAP_PROP_FPS]))
        self._next += period
        delay = self._next - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        return True

    def release(self):
        self.opened = False


def test_open_uses_constructor_format_single_open(tmp_path, monkeypatch):
    import pilotdeck.camera as cam_mod
    import pilotdeck.config as cfg

    monkeypatch.setattr(cfg, "config_dir", lambda: tmp_path)
    created = []

    def fake(index, api=None, params=None):
        cap = _FakeVideoCap(fps=60.0)
        created.append((api, params, cap))
        return cap

    monkeypatch.setattr(cam_mod.cv2, "VideoCapture", fake)
    cs = CameraStream(0, 1280, 720, 60)
    cap = cs._open()
    assert cap is not None
    assert len(created) == 1                    # une seule ouverture
    assert created[0][1] is not None            # format passé au constructeur
    assert created[0][2].sets == 0              # _apply() non appelée (preset)
    assert CameraStream._load_choice() == {
        "backend": cam_mod._backend_name(cam_mod._backends()[0]),
        "width": 1280, "height": 720, "fps": 60}


def test_open_retries_next_format_on_same_handle_when_slow(tmp_path, monkeypatch):
    import pilotdeck.camera as cam_mod
    import pilotdeck.config as cfg

    monkeypatch.setattr(cfg, "config_dir", lambda: tmp_path)
    created = []

    def fake(index, api=None, params=None):
        # driver qui ignore le FPS du constructeur (reste 30) mais obéit à cap.set(FPS)
        cap = _FakeVideoCap(fps=30.0)
        created.append((api, params, cap))
        return cap

    monkeypatch.setattr(cam_mod.cv2, "VideoCapture", fake)
    cs = CameraStream(0, 1280, 720, 60)
    cap = cs._open()
    assert cap is not None
    assert len(created) == 1                    # même handle réutilisé, pas de réouverture
    assert created[0][2].sets >= 4              # _apply() a réglé le format du 2e candidat
    assert CameraStream._load_choice()["width"] == 640
    assert CameraStream._load_choice()["fps"] == 60


def test_open_falls_back_to_plain_open_when_params_rejected(tmp_path, monkeypatch):
    import pilotdeck.camera as cam_mod
    import pilotdeck.config as cfg

    monkeypatch.setattr(cfg, "config_dir", lambda: tmp_path)
    plain = []

    def fake(index, api=None, params=None):
        if params is not None:
            raise TypeError("params non supportés")
        cap = _FakeVideoCap(fps=60.0)
        plain.append(cap)
        return cap

    monkeypatch.setattr(cam_mod.cv2, "VideoCapture", fake)
    cs = CameraStream(0, 1280, 720, 60)
    cap = cs._open()
    assert cap is not None and len(plain) == 1
    assert plain[0].sets >= 4                   # repli : _apply() applique le format
