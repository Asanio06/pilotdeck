"""Banc d'essai d'inférence MediaPipe sur la caméra locale (issue #19).

Mesure le coût réel de ``HeadLandmarker.detect`` image par image (caméra réelle, visage réel) :
percentiles p50/p95/p99, débit traité, taux de détection et âge moyen de l'image au départ.
Sans interface : ``python -m pilotdeck --bench-infer 120`` (option ``--gpu`` pour tester le
delegate GPU).
"""

from __future__ import annotations

import statistics
import time


def _pct(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = int(round(p / 100.0 * (len(sorted_vals) - 1)))
    return sorted_vals[max(0, min(len(sorted_vals) - 1, k))]


def bench_infer(n: int = 120, gpu: bool = False, camera_index: int | None = None) -> int:
    import cv2

    from .camera import CameraStream
    from .config import Settings
    from .pose.landmarker import HeadLandmarker
    from .resources import model_path

    settings = Settings.load()
    idx = int(settings.camera_index if camera_index is None else camera_index)
    cam = CameraStream(index=idx, width=int(settings.camera_width),
                       height=int(settings.camera_height), fps=int(settings.camera_fps))
    cam.start()
    cam.wait_ready(8.0)
    st = cam.status()
    print(f"caméra {st.get('width')}×{st.get('height')} ({st.get('backend')}) — "
          f"annoncé {float(st.get('fps') or 0):.0f} ips, "
          f"mesuré {float(st.get('measured_fps') or 0):.0f} ips")
    if not st.get("opened"):
        print(f"caméra indisponible : {st.get('error') or 'inconnue'}")
        cam.stop()
        return 1
    lm = HeadLandmarker(model_path(), prefer_gpu=bool(gpu))
    print(f"délégué MediaPipe : {lm.backend}")

    frame = None
    t_wait = time.perf_counter() + 6.0
    while frame is None and time.perf_counter() < t_wait:
        frame = cam.latest()
        if frame is None:
            time.sleep(0.01)
    if frame is None:
        print("aucune image caméra — abandon")
        cam.stop()
        return 1

    ms: list[float] = []
    waits: list[float] = []
    hits = 0
    last_seq = frame.seq
    t_start = time.perf_counter()
    deadline = t_start + max(10.0, n / 30.0 + 6.0)
    while len(ms) < n and time.perf_counter() < deadline:
        f = cam.latest()
        if f is None or f.seq == last_seq:
            cam.wait_new(0.05)
            continue
        last_seq = f.seq
        img = f.image
        h, w = img.shape[:2]
        if w > 800:   # même prétraitement que l'Engine (PROC_MAX_WIDTH = 640)
            img = cv2.resize(img, (640, max(1, int(round(h * 640 / w)))),
                             interpolation=cv2.INTER_AREA)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        t0 = time.perf_counter()
        pose = lm.detect(rgb, int(f.ts * 1000.0))
        dt = (time.perf_counter() - t0) * 1000.0
        ms.append(dt)
        waits.append((t0 - f.ts) * 1000.0)
        if pose is not None:
            hits += 1
    elapsed = time.perf_counter() - t_start
    cam.stop()
    try:
        cam.join(timeout=1.0)
    except Exception:
        pass
    try:
        lm.close()
    except Exception:
        pass
    if not ms:
        print("aucune image traitée")
        return 1
    s = sorted(ms)
    rate = len(ms) / elapsed if elapsed > 0 else 0.0
    print(f"{len(ms)} images · inférence p50 {_pct(s, 50):.1f} ms · p95 {_pct(s, 95):.1f} ms · "
          f"p99 {_pct(s, 99):.1f} ms · moyenne {statistics.mean(ms):.1f} ms")
    print(f"visage détecté {hits}/{len(ms)} · débit traité {rate:.1f} img/s · "
          f"âge image au départ (moy.) {statistics.mean(waits):.1f} ms")
    return 0


__all__ = ["bench_infer"]
