"""Boucles temps réel du moteur, vérifiées sans matériel (caméra et landmarker factices).

- `_writer_loop` : cadence ~120 Hz, période médiane ≈ 8,3 ms, aucun trou, âge mesuré,
  mise en pause → écrit des poses neutres.
- `_run` : chaîne complète caméra factice → image → (landmarker factice) → pipeline → slot,
  statut publié (`state == tracking`, `has_face`, `fps_proc`, `inference_ms`).
"""

from __future__ import annotations

import threading
import time

import numpy as np

import pilotdeck.app as app_mod
from pilotdeck.app import Engine
from pilotdeck.camera import Frame
from pilotdeck.config import Settings
from pilotdeck.core.pose import Pose


class _CapWriter:
    name = "capture"

    def __init__(self):
        self.writes = []
        self.times = []

    def write(self, pose, cam=None):
        self.times.append(time.perf_counter())
        self.writes.append(pose)


def _make_engine(tmp_path) -> Engine:
    return Engine(Settings(wizard_done=True, output_mode="udp"),
                  tmp_path / "model.task", tmp_path / "bridge")


def test_writer_loop_paces_120hz_with_live_feed(tmp_path):
    e = _make_engine(tmp_path)
    cap = _CapWriter()
    e.writer = cap
    stop_feed = threading.Event()

    def feed():
        yaw = 0.0
        while not stop_feed.is_set():
            now = time.perf_counter()
            with e._slot_lock:
                e._slot = (Pose(yaw=yaw), Pose(yaw=60.0), now, False, 1280, 720)
            yaw += 60.0 * 0.0167
            time.sleep(0.0167)

    ft = threading.Thread(target=feed, daemon=True)
    ft.start()
    wt = threading.Thread(target=e._writer_loop, daemon=True)
    wt.start()
    time.sleep(1.0)
    e._writer_stop.set()
    wt.join(timeout=2.0)
    stop_feed.set()
    ft.join(timeout=1.0)

    n = len(cap.writes)
    assert 80 <= n <= 160, f"{n} écritures en 1 s (attendu ~120)"
    assert n == len(cap.times)
    dts = [b - a for a, b in zip(cap.times, cap.times[1:])]
    med = sorted(dts)[len(dts) // 2]
    assert 0.006 <= med <= 0.011, f"période médiane {med * 1000:.1f} ms (attendu ~8,3)"
    assert max(dts) < 0.10, f"trou de {max(dts) * 1000:.0f} ms dans la cadence"
    # âges mesurés (l'âge slot→écriture est instrumenté à chaque tick)
    assert e._st_write_age.count > 50
    # la pose écrite suit le flux (lacet croissant)
    assert cap.writes[-1].yaw > cap.writes[0].yaw
    # pause : sortie neutre (l'événement d'arrêt doit être réarmé avant de relancer la boucle)
    with e._slot_lock:
        e._slot = (Pose(yaw=99.0), Pose(), time.perf_counter(), True, 1280, 720)
    cap.writes.clear()
    e._writer_stop.clear()
    wt = threading.Thread(target=e._writer_loop, daemon=True)
    wt.start()
    time.sleep(0.15)
    e._writer_stop.set()
    wt.join(timeout=2.0)
    assert cap.writes and all(p.yaw == 0.0 for p in cap.writes[-3:])


class _FakeLM:
    backend = "fake"
    last_box = None
    last_gaze = None

    def __init__(self, *args, **kwargs):
        pass

    def detect(self, rgb, ts):
        time.sleep(0.001)
        return Pose(yaw=5.0, pitch=1.0, roll=0.0, x=0.0, y=0.0, z=600.0)


class _FakeCamera:
    """Caméra factice : fournit une image 640×360 à ~60 Hz."""

    def __init__(self):
        self.frame = None
        self._stop = threading.Event()

    def latest(self):
        return self.frame

    def wait_new(self, timeout: float = 0.05) -> None:
        time.sleep(0.002)

    def run(self):
        img = np.zeros((360, 640, 3), dtype=np.uint8)
        seq = 0
        while not self._stop.is_set():
            seq += 1
            self.frame = Frame(img, time.perf_counter(), seq)
            time.sleep(0.016)

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()


def test_run_loop_end_to_end_with_fake_camera(tmp_path, monkeypatch):
    monkeypatch.setattr(app_mod, "HeadLandmarker", _FakeLM)
    e = _make_engine(tmp_path)
    cam = _FakeCamera()
    e.camera = cam
    cam.start()
    rt = threading.Thread(target=e._run, daemon=True)
    rt.start()
    time.sleep(0.8)
    e._stop_evt.set()
    rt.join(timeout=2.0)
    cam._stop.set()

    snap = e.snapshot()
    assert snap["state"] == "tracking" and snap["has_face"] is True
    assert snap["fps_proc"] > 10.0
    assert snap["inference_ms"] > 0.0
    assert e._st_infer.count >= 5              # des images ont traversé l'inférence
    assert e._slot[2] > 0.0                    # slot horodaté rempli
    yaw, pitch = snap["out"][0], snap["out"][1]
    assert abs(yaw) < 90.0 and abs(pitch) < 60.0
