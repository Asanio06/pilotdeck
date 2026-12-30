"""Capture webcam : thread dédié, « dernière image seulement », horodatée à la lecture."""

from __future__ import annotations

import os
import sys
import threading
import time
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class Frame:
    image: np.ndarray   # BGR
    ts: float           # time.monotonic() au moment du read()
    seq: int


def _backends() -> list[int]:
    if os.name == "nt":
        return [cv2.CAP_DSHOW, cv2.CAP_MSMF]
    if sys.platform.startswith("linux"):
        return [cv2.CAP_V4L2, cv2.CAP_ANY]
    return [cv2.CAP_ANY]


def _backend_name(api: int) -> str:
    return {
        cv2.CAP_DSHOW: "DirectShow",
        cv2.CAP_MSMF: "MediaFoundation",
        cv2.CAP_V4L2: "V4L2",
        cv2.CAP_ANY: "auto",
    }.get(api, str(api))


def probe_cameras(max_index: int = 5) -> list[dict]:
    """Liste les caméras ouvrables : index, résolution, fps annoncés."""
    found: list[dict] = []
    for backend in _backends()[:1] if os.name == "nt" else _backends()[:1]:
        for i in range(max_index):
            cap = None
            try:
                cap = cv2.VideoCapture(i, backend)
                if not cap.isOpened():
                    continue
                ok, frame = cap.read()
                if not ok or frame is None:
                    continue
                found.append({
                    "index": i,
                    "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                    "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                    "fps": float(cap.get(cv2.CAP_PROP_FPS) or 0.0),
                    "backend": _backend_name(backend),
                })
            except Exception:
                pass
            finally:
                if cap is not None:
                    cap.release()
    return found


class CameraStream(threading.Thread):
    """Lit la webcam en continu et publie la dernière image.

    Ne garde jamais plus d'une image : pas de file d'attente, donc pas de latence
    qui s'accumule si le traitement est plus lent que la caméra.
    """

    CONFIGS = [(1280, 720, 60), (1280, 720, 30), (640, 480, 60), (640, 480, 30)]

    def __init__(self, index: int = 0, width: int = 1280, height: int = 720, fps: int = 60):
        super().__init__(daemon=True, name="PilotDeckCamera")
        self.index = int(index)
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self._stop_evt = threading.Event()
        self._frame: Optional[Frame] = None
        self._seq = 0
        self._opened = False
        self._error: str = ""
        self._lock = threading.Lock()
        self._actual = {"width": self.width, "height": self.height, "fps": float(self.fps),
                        "backend": ""}
        self._stamps: list[float] = []

    # ------------------------------------------------------------------ API
    def latest(self) -> Optional[Frame]:
        return self._frame

    def stop(self) -> None:
        self._stop_evt.set()

    @property
    def opened(self) -> bool:
        return self._opened

    def status(self) -> dict:
        with self._lock:
            return {
                "opened": self._opened,
                "error": self._error,
                **self._actual,
                "fps_measured": self._fps_measured(),
            }

    def _fps_measured(self) -> float:
        now = time.monotonic()
        recent = [t for t in self._stamps if t >= now - 1.0]
        if len(recent) < 2:
            return 0.0
        span = recent[-1] - recent[0]
        return (len(recent) - 1) / span if span > 0 else 0.0

    # --------------------------------------------------------------- interne
    @staticmethod
    def _apply(cap, w: int, h: int, fps: int) -> None:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, fps)

    def _configs(self) -> list[tuple[int, int, int]]:
        out: list[tuple[int, int, int]] = []
        for cfg in ((self.width, self.height, self.fps), (1280, 720, 60), (640, 480, 60),
                    (1280, 720, 30), (640, 480, 30)):
            if cfg not in out:
                out.append(cfg)
        return out

    def _open(self) -> Optional[cv2.VideoCapture]:
        """Essaie backends × formats, mesure les ips réels, garde le meilleur.

        Accepte dès que le 1er format atteint ~80 % de la cible (60 -> 48 ips) ; sinon explore
        (640×480@60, 720p@30…) pour éviter un 720p@30 par défaut qui ajouterait de la latence.
        """
        last_err = ""
        best: Optional[tuple[float, int, tuple[int, int, int]]] = None  # (fps, backend, cfg)
        for backend in _backends():
            for (w, h, fps) in self._configs():
                cap = cv2.VideoCapture(self.index, backend)
                if not cap.isOpened():
                    last_err = f"caméra {self.index} impossible à ouvrir ({_backend_name(backend)})"
                    cap.release()
                    continue
                try:
                    self._apply(cap, w, h, fps)
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        last_err = (f"caméra {self.index} ouverte mais aucune image "
                                    f"({_backend_name(backend)})")
                        cap.release()
                        continue
                    t0 = time.monotonic()
                    n = 0
                    while n < 18 and time.monotonic() - t0 < 0.5:
                        ok2, _f = cap.read()
                        if not ok2:
                            break
                        n += 1
                    elapsed = time.monotonic() - t0
                    fps_est = n / elapsed if elapsed > 0.05 else 0.0
                except Exception as exc:  # pragma: no cover - dépend du matériel
                    last_err = str(exc)
                    cap.release()
                    continue
                aw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                ah = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                af = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
                target = fps if fps <= 30 else min(fps * 0.8, 50.0)
                if fps_est >= target or fps <= 30:
                    with self._lock:
                        self._actual = {"width": aw, "height": ah, "fps": af,
                                        "backend": _backend_name(backend)}
                        self._error = ""
                    return cap
                if best is None or fps_est > best[0]:
                    best = (fps_est, backend, (w, h, fps))
                cap.release()

        if best is not None:   # aucun format n'atteint la cible : on rouvre le meilleur
            _fps_est, backend, (w, h, fps) = best
            cap = cv2.VideoCapture(self.index, backend)
            if cap.isOpened():
                try:
                    self._apply(cap, w, h, fps)
                    ok, _ = cap.read()
                except Exception:
                    ok = False
                if ok:
                    with self._lock:
                        self._actual = {"width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                                        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                                        "fps": float(cap.get(cv2.CAP_PROP_FPS) or 0.0),
                                        "backend": _backend_name(backend)}
                        self._error = ""
                    return cap
            cap.release()
        with self._lock:
            self._error = last_err or "aucune caméra"
        return None

    def run(self) -> None:  # pragma: no cover - matériel
        cap: Optional[cv2.VideoCapture] = None
        failures = 0
        while not self._stop_evt.is_set():
            if cap is None:
                cap = self._open()
                if cap is None:
                    self._opened = False
                    self._stop_evt.wait(1.0)
                    continue
                self._opened = True
                failures = 0
            try:
                ok, frame = cap.read()
            except Exception:
                ok, frame = False, None
            if not ok or frame is None:
                failures += 1
                if failures >= 15:
                    cap.release()
                    cap = None
                    self._opened = False
                    self._stop_evt.wait(0.5)
                else:
                    time.sleep(0.02)
                continue
            now = time.monotonic()
            self._seq += 1
            self._frame = Frame(frame, now, self._seq)
            self._stamps.append(now)
            if len(self._stamps) > 180:
                self._stamps = self._stamps[-120:]
        if cap is not None:
            cap.release()
        self._opened = False


__all__ = ["Frame", "CameraStream", "probe_cameras", "cv2", "np"]
