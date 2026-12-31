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
    ts: float           # time.perf_counter() au moment du read()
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


def fps_threshold(fps: int) -> float:
    """Seuil d'acceptation d'un format : 80 % de la cible, au moins 12 ips.

    Exemples : 60 → 48 ; 30 → 24. Un format à 30 ips annoncé qui ne délivre que 10 ips
    ne doit JAMAIS être accepté (règle « fps ≤ 30 → accepté » supprimée en 0.5.2).
    """
    return max(12.0, 0.8 * float(fps))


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
        self._ready = threading.Event()
        self._notes: list[str] = []
        self._new = threading.Event()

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
                "notes": list(self._notes),
            }

    def _fps_measured(self) -> float:
        now = time.perf_counter()
        recent = [t for t in self._stamps if t >= now - 1.0]
        if len(recent) < 2:
            return 0.0
        span = recent[-1] - recent[0]
        return (len(recent) - 1) / span if span > 0 else 0.0

    def wait_ready(self, timeout: float = 8.0) -> bool:
        """Attend la fin de la première négociation caméra (probe des ips)."""
        return self._ready.wait(timeout)

    def wait_new(self, timeout: float = 0.05) -> None:
        """Attend (au plus timeout) qu'une nouvelle image soit publiée — remplace le polling."""
        self._new.wait(timeout)
        self._new.clear()

    def _write_notes(self) -> None:
        try:
            from .config import config_dir
            path = config_dir() / "camera.log"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(self._notes) + "\n", encoding="utf-8")
        except Exception:
            pass
        try:
            from .log import log
            for note in self._notes:
                log("caméra: " + note, verbose=True)
        except Exception:
            pass

    def _set_actual(self, w: int, h: int, fps: float, backend: str, measured: float) -> None:
        with self._lock:
            self._actual = {"width": w, "height": h, "fps": fps, "backend": backend,
                            "measured_fps": measured}
            self._error = ""

    @staticmethod
    def _measure_fps(cap, target: float = 60.0) -> float:
        """Ips réels de la caméra ouverte : chauffe, puis chronomètre 1re → Nème image.

        - **chauffe tolérante** : jusqu'à 1,2 s pour obtenir 2 images (après un changement de
          format DirectShow redémarre le flux et renvoie parfois quelques ``grab()`` False) ;
        - sortie anticipée dès 6 images si le débit dépasse déjà 80 % de la cible ;
        - **rejet anticipé** dès 8 images si le débit est sous 72 % de la cible ;
        - tolère jusqu'à 8 échecs de grab consécutifs pendant la mesure ;
        - fenêtre max 0,9 s / 24 images. Utilise grab() (pas de décodage) pour ne pas
          mesurer le coût du décodage JPEG.
        """
        deadline = time.perf_counter() + 1.2
        got = 0
        while time.perf_counter() < deadline and got < 2:
            try:
                if cap.grab():
                    got += 1
                else:
                    time.sleep(0.01)
            except Exception:
                return 0.0
        if got < 2:
            return 0.0
        t_first = None
        t_last = None
        n = 0
        misses = 0
        started = time.perf_counter()
        need = fps_threshold(int(target))
        while n < 24 and time.perf_counter() - started < 0.9:
            try:
                ok = cap.grab()
            except Exception:
                break
            if not ok:
                misses += 1
                if misses > 8:
                    break
                time.sleep(0.005)
                continue
            misses = 0
            now = time.perf_counter()
            if t_first is None:
                t_first = now
            t_last = now
            n += 1
            if t_first is not None and (t_last - t_first) > 0.02:
                rate = (n - 1) / (t_last - t_first)
                if n >= 6 and rate >= need:
                    break
                if n >= 8 and rate < 0.72 * float(target):
                    break
        if t_first is None or t_last is None:
            return 0.0
        span = t_last - t_first
        return (n - 1) / span if span > 0.02 else 0.0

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
        # Format demandé d'abord, puis échelle 60 → 30. Le 720p@90 n'est tenté que si
        # l'utilisateur demande ≥ 90 ips (camera_fps: 90 dans settings.json) : le sonder à
        # chaque lancement coûtait plusieurs secondes quand la caméra reste à 60.
        for cfg in ((self.width, self.height, self.fps),
                    (1280, 720, 90) if self.fps >= 90 else None,
                    (1280, 720, 60), (640, 480, 60), (1280, 720, 30), (640, 480, 30)):
            if cfg is not None and cfg not in out:
                out.append(cfg)
        return out

    # ------------------------------------------------------------- cache de format
    @staticmethod
    def _choice_path():
        try:
            from .config import config_dir
            return config_dir() / "camera_choice.json"
        except Exception:
            return None

    @classmethod
    def _load_choice(cls) -> Optional[dict]:
        """Dernier format accepté pour cette machine (accélère les lancements suivants)."""
        path = cls._choice_path()
        if path is None:
            return None
        try:
            import json
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and int(data.get("width", 0)) > 0 \
                    and int(data.get("fps", 0)) > 0:
                return data
        except Exception:
            pass
        return None

    @classmethod
    def _save_choice(cls, backend_name: str, cfg: tuple[int, int, int]) -> None:
        path = cls._choice_path()
        if path is None:
            return
        try:
            import json
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"backend": str(backend_name),
                                        "width": int(cfg[0]), "height": int(cfg[1]),
                                        "fps": int(cfg[2])}), encoding="utf-8")
        except Exception:
            pass

    def _open_capture(self, backend: int, cfg: tuple[int, int, int]):
        """Ouvre la caméra en passant le format AU CONSTRUCTEUR (une seule négociation).

        ``cv2.VideoCapture(index, api, [FOURCC, W, H, FPS])`` applique tout à l'ouverture ;
        s'il refuse (vieux build OpenCV ou driver) on retombe sur l'ouverture simple, puis
        ``_apply`` sera appelé par l'appelant (``preset=False``).

        On ne vérifie **pas** la résolution ici : certains drivers DirectShow ne la rapportent
        qu'après la première image ; une vérification immédiate provoquait une double ouverture.
        La résolution réelle est de toute façon mesurée et journalisée après le premier ``read``.
        """
        w, h, fps = (int(cfg[0]), int(cfg[1]), int(cfg[2]))
        try:
            cap = cv2.VideoCapture(self.index, backend, [
                cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"),
                cv2.CAP_PROP_BUFFERSIZE, 1,
                cv2.CAP_PROP_FRAME_WIDTH, w,
                cv2.CAP_PROP_FRAME_HEIGHT, h,
                cv2.CAP_PROP_FPS, fps,
            ])
            if cap is not None and cap.isOpened():
                return cap, True
            if cap is not None:
                cap.release()
        except Exception:
            pass
        try:
            return cv2.VideoCapture(self.index, backend), False
        except Exception:
            return None, False

    def _open(self) -> Optional[cv2.VideoCapture]:
        """Essaie les backends × formats (ouverture avec format au constructeur), mesure les ips.

        Le format qui a réussi la dernière fois (``camera_choice.json``) est réessayé en
        premier avec son backend : relance rapide. Une seule ouverture par backend ; les
        formats suivants sont appliqués sur le même handle. Accepte dès que le débit mesuré
        atteint 80 % de la cible (60 → 48, 30 → 24). Aucun format accepté sans mesure. Si
        rien n'atteint la cible, on rouvre le meilleur mesuré. Essais + durées dans
        ``self._notes``.
        """
        last_err = ""
        best: Optional[tuple[float, int, tuple[int, int, int]]] = None  # (fps, backend, cfg)
        self._notes = []

        cfgs = self._configs()
        backends = list(_backends())
        choice = self._load_choice()
        if choice:
            try:
                pref = (int(choice.get("width")), int(choice.get("height")),
                        int(choice.get("fps")))
            except (TypeError, ValueError):
                pref = None
            if pref is not None and 320 <= pref[0] <= 4096 and 120 <= pref[1] <= 2160 \
                    and 15 <= pref[2] <= 240:
                if pref in cfgs:
                    cfgs.remove(pref)
                cfgs.insert(0, pref)
                bname_pref = str(choice.get("backend") or "")
                backends.sort(key=lambda b: 0 if _backend_name(b) == bname_pref else 1)

        for backend in backends:
            bname = _backend_name(backend)
            t_open = time.perf_counter()
            cap, preset = self._open_capture(backend, cfgs[0])
            if cap is None or not cap.isOpened():
                last_err = f"caméra {self.index} impossible à ouvrir ({bname})"
                if cap is not None:
                    cap.release()
                continue
            self._notes.append(
                f"{bname} : ouverture en {(time.perf_counter() - t_open) * 1000.0:.0f} ms"
                + (" (format au constructeur)" if preset else ""))
            for idx, (w, h, fps) in enumerate(cfgs):
                t0 = time.perf_counter()
                try:
                    if idx > 0 or not preset:
                        self._apply(cap, w, h, fps)
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        last_err = (f"caméra {self.index} ouverte mais aucune image "
                                    f"({bname})")
                        continue
                    fps_est = self._measure_fps(cap, target=float(fps))
                except Exception as exc:  # pragma: no cover - dépend du matériel
                    last_err = str(exc)
                    continue
                aw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                ah = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                af = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
                self._notes.append(
                    f"{bname} {w}×{h}@{fps} → {aw}×{ah}, annoncé {af:.0f} ips, "
                    f"mesuré {fps_est:.0f} ips ({(time.perf_counter() - t0) * 1000.0:.0f} ms)")
                need = fps_threshold(int(fps))
                if fps_est >= need:
                    self._set_actual(aw, ah, af, bname, fps_est)
                    self._save_choice(bname, (w, h, fps))
                    return cap
                if best is None or fps_est > best[0]:
                    best = (fps_est, backend, (w, h, fps))
            cap.release()

        if best is not None:   # aucun format n'atteint la cible : on rouvre le meilleur
            fps_est, backend, (w, h, fps) = best
            cap = cv2.VideoCapture(self.index, backend)
            if cap.isOpened():
                try:
                    self._apply(cap, w, h, fps)
                    ok, _ = cap.read()
                except Exception:
                    ok = False
                if ok:
                    self._set_actual(int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                                     int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                                     float(cap.get(cv2.CAP_PROP_FPS) or 0.0),
                                     _backend_name(backend), fps_est)
                    return cap
            cap.release()
        with self._lock:
            self._error = last_err or "aucune caméra"
        return None

    def run(self) -> None:  # pragma: no cover - matériel
        try:
            from .win_timer import boost_current_thread
            boost_current_thread(1)
        except Exception:
            pass
        cap: Optional[cv2.VideoCapture] = None
        failures = 0
        opened_at = 0.0
        checked = False
        while not self._stop_evt.is_set():
            if cap is None:
                cap = self._open()
                self._write_notes()
                self._ready.set()
                if cap is None:
                    self._opened = False
                    self._stop_evt.wait(1.0)
                    continue
                self._opened = True
                failures = 0
                opened_at = time.perf_counter()
                checked = False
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
            now = time.perf_counter()
            self._seq += 1
            self._frame = Frame(frame, now, self._seq)
            self._new.set()
            self._stamps.append(now)
            if len(self._stamps) > 180:
                self._stamps = self._stamps[-120:]
            # watchdog : débit réel très inférieur au négocié → une seule renégociation
            if not checked and now - opened_at > 5.0:
                checked = True
                measured = self._fps_measured()
                announced = float(self._actual.get("fps") or 0.0)
                if 0.0 < measured < 20.0 and announced >= 24.0 and measured < 0.6 * announced:
                    self._notes.append(
                        f"watchdog : {measured:.0f} ips réels < 60 % de {announced:.0f} annoncé "
                        "→ renégociation")
                    self._write_notes()
                    cap.release()
                    cap = None
                    self._opened = False
                    self._stop_evt.wait(0.3)
        if cap is not None:
            cap.release()
        self._opened = False


__all__ = ["Frame", "CameraStream", "probe_cameras", "fps_threshold", "cv2", "np"]
