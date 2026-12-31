"""Moteur temps réel : caméra -> landmarker -> pipeline -> FreeTrack (sortie 120 Hz) + hook NPClient.

Deux threads :
  * ``_run`` (traitement) : lit la dernière image, estime la pose, la lisse/mappe et publie
    la pose + sa vitesse dans un « slot » atomique.
  * ``_writer_loop`` (sortie) : cadence fixe 120 Hz indépendante de la caméra ; extrapole la
    pose publiée de ``age`` secondes (plafonné) pour compenser la latence, puis écrit dans
    FT_SharedMem. Une cadence fixe évite les micro-saccades quand la caméra est à 30/60 ips.
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path
from typing import Optional

import cv2

from .camera import CameraStream, Frame
from .core.pose import Pose, extrapolate
from .output.freetrack import NullWriter, make_writer
from .output.udp import MultiWriter, UdpPoseWriter
from .output.hook import HookManager
from . import __version__
from .joystick import JoystickBinder
from .log import log
from .pipeline import Pipeline
from .pose.landmarker import HeadLandmarker
from .profiles import snapshot as profile_snapshot, switch_aircraft
from .simconnect import SimConnectClient, should_auto_pause
from .metrics import StageStats, format_stages
from .core.physics import PhysicsEffects
from .core.ground import GroundEffects
from .gyro import GyroBuffer, GyroReader
from .win_timer import (begin_precision, boost_current_thread, end_precision, mmcss_begin,
                        mmcss_end, wait_until)

WRITE_HZ = 120.0
# Prédiction bornée à ~1 période d'image (16,7 ms à 60 ips, 11 ms à 90 ips) : au-delà, l'erreur
# ½·a·τ² et le sur-élan au retournement dépassent le bénéfice (cf. littérature head tracking).
EXTRAPOLATION_HORIZON = 1.0 / 60.0
EXTRAPOLATION_MAX_AGE = 0.050    # au-delà, l'échantillon est trop vieux : pas d'extrapolation
EXTRAPOLATION_MIN_SPEED = 15.0   # deg/s : sous cette vitesse l'extension amplifie du bruit
PROC_MAX_WIDTH = 640            # largeur max de l'image envoyée à MediaPipe


class Engine:
    """Boucle de traitement + boucle de sortie + état publié pour l'UI."""

    def __init__(self, settings, model_path: str | Path, bridge_source_dir: str | Path):
        self.settings = settings
        self.model_path = str(model_path)
        self.bridge_source_dir = Path(bridge_source_dir)

        self.camera = CameraStream(
            index=int(settings.camera_index),
            width=int(settings.camera_width),
            height=int(settings.camera_height),
            fps=int(settings.camera_fps),
        )
        self.pipeline = Pipeline(settings)
        self.writer = self._build_writer()
        self.hook = HookManager(self.bridge_source_dir, settings)
        self.landmarker: Optional[HeadLandmarker] = None
        self.sim = SimConnectClient(
            dll_path=(str(settings.simconnect_dll) or None),
            app_dir=Path(model_path).resolve().parent.parent,
        )
        self._manual_paused = False
        self._auto_applied = False
        self._auto_candidate = False
        self._auto_since = 0.0
        self._profile_title = str(getattr(settings, "active_aircraft", "") or "")
        self._profile_applied = False
        self._profile_stamp = 0
        self._profile_save_t = 0.0
        self._joy = JoystickBinder(self._joy_bindings, self._on_joy)
        self.physics = PhysicsEffects()
        self.ground = GroundEffects()
        self.gyro_buf = GyroBuffer()
        self.gyro_reader: Optional[GyroReader] = None
        self._phys_t = 0.0

        self._stop_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._writer_stop = threading.Event()
        self._wthread: Optional[threading.Thread] = None
        self._recenter_req = threading.Event()
        self._pause_req = threading.Event()

        # slot atomique : (pose, vitesse, timestamp, paused, cam_w, cam_h)
        self._slot_lock = threading.Lock()
        self._slot: tuple = (Pose(), Pose(), 0.0, False, 1280, 720)

        self._status_lock = threading.Lock()
        self._status: dict = {
            "state": "starting",
            "has_face": False,
            "out": (0.0,) * 6,
            "rel": (0.0,) * 6,
            "jitter": 0.0,
            "inference_ms": 0.0,
            "fps_proc": 0.0,
            "paused": False,
            "auto_paused": False,
            "sim": self.sim.snapshot(),
            "box": None,
            "profile": {"title": self._profile_title, "applied": self._profile_applied,
                        "stamp": self._profile_stamp},
            "writer": getattr(self.writer, "name", "null"),
            "bridge_ok": False,
            "error": "",
            "started_at": time.time(),
        }
        self._fps_stamps: list[float] = []
        self._lat_ema = 0.0
        self._pace_ema = 0.0
        self._sim_connected_prev = False
        self._sim_state_prev: object = None
        # instrumentation par étage (#18) : percentiles p50/p95/p99 (Diagnostic + journal)
        self._st_age = StageStats(240)
        self._st_infer = StageStats(240)
        self._st_pipe = StageStats(240)
        self._st_write_age = StageStats(240)
        self._st_pace = StageStats(240)
        self._stats_log_t = 0.0

    # ------------------------------------------------------------- cycle de vie
    def _build_writer(self):
        """Writer selon ``settings.output_mode`` : trackir | udp | both."""
        mode = str(getattr(self.settings, "output_mode", "trackir") or "trackir").lower()
        if mode not in ("trackir", "udp", "both"):
            mode = "trackir"
        base_writer = None
        if mode in ("trackir", "both"):
            base_writer = make_writer()
        if mode == "trackir":
            return base_writer if base_writer is not None else NullWriter()
        udp = UdpPoseWriter(getattr(self.settings, "udp_host", "127.0.0.1"),
                            int(getattr(self.settings, "udp_port", 4242) or 4242))
        if mode == "udp":
            if base_writer is not None:
                try:
                    base_writer.close()
                except Exception:
                    pass
            return udp
        return MultiWriter(base_writer, udp)

    def start(self) -> None:
        log(f"PilotDeck {__version__} — démarrage")
        begin_precision()   # Windows : timer 1 ms (sinon la boucle 120 Hz saute à ~15,6 ms)
        # GIL : quantum court (1 ms) pour que le writer 120 Hz et la caméra n'attendent pas
        # derrière une longue boucle Python (inférence / UI). GC : geler l'existant et relever
        # les seuils → moins de pauses de collecte cyclique pendant le suivi.
        try:
            sys.setswitchinterval(0.001)
        except Exception:
            pass
        try:
            import gc
            gc.collect()
            gc.freeze()
            gc.set_threshold(20000, 50, 50)
        except Exception:
            pass
        self._stats_log_t = time.perf_counter()
        # gyroscope USB optionnel (#17) : lecture série → buffer intégré par le writer 120 Hz
        if (bool(getattr(self.settings, "gyro_enabled", False))
                and str(getattr(self.settings, "gyro_port", "") or "").strip()):
            try:
                self.gyro_buf.clear()
                self.gyro_reader = GyroReader(
                    str(self.settings.gyro_port).strip(),
                    int(getattr(self.settings, "gyro_baud", 115200) or 115200),
                    self.gyro_buf)
                self.gyro_reader.start()
                log(f"gyro : lecture de {self.settings.gyro_port} "
                    f"à {self.settings.gyro_baud} bauds")
            except Exception as exc:
                self.gyro_reader = None
                log(f"gyro : démarrage impossible ({exc})", verbose=True)
        mode = str(getattr(self.settings, "output_mode", "trackir") or "trackir").lower()
        if mode != "udp":
            # en mode UDP seul, MotionDeck (ou un autre outil) écrit le pont NPClient :
            # on ne touche pas au registre NPClient.
            self.hook.ensure_bridge_dir(self.bridge_source_dir)
            try:
                self.hook.install()
            except Exception as exc:  # pragma: no cover
                with self._status_lock:
                    self._status["error"] = f"hook: {exc}"
        log(f"sortie : {mode} ({getattr(self.writer, 'name', '?')})")
        # La caméra négocie seule (ips mesurés) AVANT que MediaPipe ne s'importe/charge :
        # l'import de MediaPipe monopolisait le GIL et faussait la mesure (10 ips mesurés
        # au lieu de 60 → l'app choisissait le mauvais format).
        self.camera.start()
        try:
            ready = self.camera.wait_ready(6.0)
            st = self.camera.status()
            if st.get("opened"):
                log(f"caméra {st.get('width')}×{st.get('height')} ({st.get('backend')}) — "
                    f"{float(st.get('measured_fps') or 0):.0f} ips mesurés")
            elif not ready:
                log("caméra : négociation encore en cours au démarrage", verbose=True)
            else:
                log(f"caméra indisponible : {st.get('error')}")
        except Exception:
            pass
        self.sim.start()
        self._joy.start()

        self._wthread = threading.Thread(target=self._writer_loop, daemon=True,
                                         name="PilotDeckOutput")
        self._wthread.start()
        self._thread = threading.Thread(target=self._run, daemon=True, name="PilotDeckEngine")
        self._thread.start()

    def stop(self) -> None:
        self._stop_evt.set()
        try:
            self._joy.stop()
        except Exception:
            pass
        if self.gyro_reader is not None:
            try:
                self.gyro_reader.stop()
            except Exception:
                pass
        self.sim.stop()
        self.camera.stop()
        self._writer_stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self._wthread is not None:
            self._wthread.join(timeout=1.0)
        try:
            self.hook.restore()
        except Exception:
            pass
        try:
            self.writer.close()
        except Exception:
            pass
        if self.landmarker is not None:
            self.landmarker.close()
        try:
            self.settings.save()
        except Exception:
            pass
        end_precision()

    # --------------------------------------------------------------- commandes
    def request_recenter(self) -> None:
        self._recenter_req.set()

    def request_toggle_pause(self) -> None:
        self._pause_req.set()

    # ------------------------------------------------------------- joystick
    def _joy_bindings(self) -> dict:
        out: dict = {}
        r = getattr(self.settings, "joy_recenter", None)
        p = getattr(self.settings, "joy_pause", None)
        if r:
            out["recenter"] = r
        if p:
            out["pause"] = p
        return out

    def _on_joy(self, action: str) -> None:
        if action == "recenter":
            self.request_recenter()
        elif action == "pause":
            self.request_toggle_pause()

    # --------------------------------------------------------------- profils
    def _update_profile(self, now: float) -> None:
        """Bascule le profil quand l'avion change ; autosave du profil actif (~1 Hz)."""
        simst = self.sim.snapshot()
        title = str(simst.get("title") or "").strip()
        if title and title != self._profile_title:
            res = switch_aircraft(self.settings, title)
            self._profile_title = res["title"]
            self._profile_applied = bool(res["applied"])
            self._profile_stamp += 1
            self._profile_save_t = now
            log(f"profil avion : {res['title']} "
                f"({'appliqué' if res['applied'] else 'nouveau'})")
        elif title and now - self._profile_save_t >= 1.0:
            try:
                self.settings.profiles[title] = profile_snapshot(self.settings)
            except Exception:
                pass
            self._profile_save_t = now

    def switch_camera(self, index: int) -> None:
        """Change de caméra à chaud (utilisé par l'assistant)."""
        self.settings.camera_index = int(index)
        try:
            self.camera.stop()
            self.camera.join(timeout=1.0)
        except Exception:
            pass
        self.camera = CameraStream(
            index=int(index), width=int(self.settings.camera_width),
            height=int(self.settings.camera_height), fps=int(self.settings.camera_fps))
        self.camera.start()

    def set_paused(self, paused: bool) -> None:
        if paused:
            self.pipeline.pause()
        else:
            self.pipeline.resume()
        with self._status_lock:
            self._status["paused"] = bool(paused)

    def _update_auto_pause(self, now: float) -> None:
        """Auto-pause (SimConnect) : hors cockpit / sim en pause → suivi suspendu.

        Anti-rebond 0,4 s pour absorber les transitions de chargement (états caméra brefs).
        """
        simst = self.sim.snapshot()
        raw = should_auto_pause(bool(getattr(self.settings, "autopause", True)),
                                bool(simst.get("connected")),
                                simst.get("camera_state"),
                                bool(simst.get("sim_paused")))
        if raw != self._auto_applied:
            if raw != self._auto_candidate:
                self._auto_candidate = raw
                self._auto_since = now
            elif now - self._auto_since >= 0.4:
                if self._auto_applied != raw:
                    log("auto-pause : suivi suspendu (hors cockpit ou sim en pause)" if raw
                        else "auto-pause : suivi repris (retour cockpit)")
                self._auto_applied = raw
        else:
            self._auto_candidate = raw
        want = self._manual_paused or self._auto_applied
        if want != self.pipeline.paused:
            self.set_paused(want)
        self._update_profile(now)
        connected = bool(simst.get("connected"))
        if connected != self._sim_connected_prev:
            self._sim_connected_prev = connected
            log("SimConnect connecté" if connected else "SimConnect déconnecté")
        with self._status_lock:
            self._status["auto_paused"] = self._auto_applied
            self._status["manual_paused"] = self._manual_paused
            self._status["sim"] = simst
            self._status["profile"] = {"title": self._profile_title,
                                       "applied": self._profile_applied,
                                       "stamp": self._profile_stamp}

    def snapshot(self) -> dict:
        with self._status_lock:
            snap = dict(self._status)
        try:
            snap["stages"] = self._stages_summary()
        except Exception:
            pass
        return snap

    def _stages_summary(self) -> dict:
        return {
            "age": self._st_age.summary(),
            "infer": self._st_infer.summary(),
            "pipe": self._st_pipe.summary(),
            "write_age": self._st_write_age.summary(),
            "pace": self._st_pace.summary(),
        }

    # ------------------------------------------------------------- sortie 120 Hz
    def _writer_loop(self) -> None:  # pragma: no cover - temps réel
        """Cadence absolue 120 Hz : échéance += période, attente hybride (wait + micro-spin).

        L'horodatage se fait avec perf_counter (monotone haute résolution) et non plus
        « travail puis sleep(reste) » : pas de dérive, pas de trou de 15,6 ms sous Windows.
        """
        boost_current_thread(2)
        mmcss = mmcss_begin("Pro Audio")   # planificateur multimédia Windows (sinon HIGHEST)
        period = 1.0 / WRITE_HZ
        next_t = time.perf_counter() + period
        prev_w = None
        while not self._writer_stop.is_set():
            with self._slot_lock:
                pose, vel, ts, paused, camw, camh = self._slot
            now = time.perf_counter()
            try:
                if paused:
                    self.writer.write(Pose(), cam=(camw, camh))
                else:
                    age = now - ts
                    if 0.0 < age <= EXTRAPOLATION_MAX_AGE:
                        self._st_write_age.add(age * 1000.0)
                        self._lat_ema = (age * 1000.0 if self._lat_ema <= 0.0
                                         else self._lat_ema * 0.9 + age * 1000.0 * 0.1)
                        gyro_delta = None
                        if self.gyro_reader is not None:
                            gyro_delta = self.gyro_buf.delta_since(
                                ts, min(now, ts + EXTRAPOLATION_MAX_AGE))
                        if gyro_delta is not None:
                            # #17 : prédiction gyro (intégration des °/s depuis la pose caméra)
                            # pour les rotations ; translation : extrapolation bornée habituelle.
                            h = min(age, EXTRAPOLATION_HORIZON)
                            pose = Pose(pose.yaw + gyro_delta[0],
                                        pose.pitch + gyro_delta[1],
                                        pose.roll + gyro_delta[2],
                                        pose.x + vel.x * h, pose.y + vel.y * h,
                                        pose.z + vel.z * h)
                        else:
                            speed = max(abs(vel.yaw), abs(vel.pitch), abs(vel.roll))
                            if speed >= EXTRAPOLATION_MIN_SPEED:
                                pose = extrapolate(pose, vel, age, EXTRAPOLATION_HORIZON)
                    self.writer.write(pose, cam=(camw, camh))
            except Exception as exc:
                with self._status_lock:
                    self._status["error"] = f"write: {exc}"
            t_w = time.perf_counter()
            if prev_w is not None and not self._writer_stop.is_set():
                dev = abs((t_w - prev_w) - period) * 1000.0
                if dev < 25.0:   # ignore les trous de resynchronisation / pause système
                    self._st_pace.add(dev)
                    self._pace_ema = (dev if self._pace_ema <= 0.0
                                      else self._pace_ema * 0.95 + dev * 0.05)
            prev_w = t_w
            next_t += period
            if next_t < t_w - 0.05:       # retard important : resynchronise
                next_t = t_w + period
            wait_until(next_t, self._writer_stop.wait)
        mmcss_end(mmcss)

    # ------------------------------------------------------------------ boucle
    def _run(self) -> None:  # pragma: no cover - temps réel / matériel
        boost_current_thread(1)
        try:
            self.landmarker = HeadLandmarker(
                self.model_path,
                prefer_gpu=bool(getattr(self.settings, "infer_gpu", False)))
        except Exception as exc:
            with self._status_lock:
                self._status["state"] = "error"
                self._status["error"] = f"modèle: {exc}"
            return

        last_seq = 0
        inf_ema = 0.0
        while not self._stop_evt.is_set():
            # commandes utilisateur
            if self._recenter_req.is_set():
                self._recenter_req.clear()
                self.pipeline.recenter()
            if self._pause_req.is_set():
                self._pause_req.clear()
                self._manual_paused = not self._manual_paused
            nowt = time.perf_counter()
            self._update_auto_pause(nowt)
            if self._st_infer.count > 0 and nowt - self._stats_log_t >= 60.0:
                self._stats_log_t = nowt
                log("latences — " + format_stages(self._stages_summary()))
                fps_proc = float(self._status.get("fps_proc") or 0.0)
                if 0.0 < fps_proc < 50.0:
                    log(f"⚠ cadence de suivi {fps_proc:.0f} ips (< 50) : inférence "
                        f"{float(self._status.get('inference_ms') or 0.0):.1f} ms — "
                        "essayer l'option GPU (--gpu) ou réduire le format caméra")

            frame: Optional[Frame] = self.camera.latest()
            if frame is None or frame.seq == last_seq:
                # réveil immédiat à la prochaine image (plus de polling à 2 ms)
                self.camera.wait_new(0.05)
                continue
            last_seq = frame.seq

            t0 = time.perf_counter()
            self._st_age.add((t0 - frame.ts) * 1000.0)
            try:
                img = frame.image
                h, w = img.shape[:2]
                if w > 800:   # MediaPipe redimensionne de toute façon : on réduit avant cvtColor
                    proc = cv2.resize(img, (PROC_MAX_WIDTH,
                                            max(1, int(round(h * PROC_MAX_WIDTH / w)))),
                                      interpolation=cv2.INTER_AREA)
                else:
                    proc = img
                rgb = cv2.cvtColor(proc, cv2.COLOR_BGR2RGB)
                pose = self.landmarker.detect(rgb, int(frame.ts * 1000.0))
                if pose is not None:
                    eye_g = float(getattr(self.settings, "eye_gain", 0.0) or 0.0)
                    gaze = getattr(self.landmarker, "last_gaze", None)
                    if eye_g > 0.0 and gaze is not None:
                        gx = max(-1.0, min(1.0, gaze[0]))
                        gy = max(-1.0, min(1.0, gaze[1]))
                        pose = Pose(pose.yaw + gx * eye_g,
                                    pose.pitch + gy * eye_g * 0.6,
                                    pose.roll, pose.x, pose.y, pose.z)
            except Exception as exc:
                with self._status_lock:
                    self._status["error"] = f"detect: {exc}"
                time.sleep(0.01)
                continue
            t1 = time.perf_counter()
            self._st_infer.add((t1 - t0) * 1000.0)

            # L'image a été capturée à frame.ts : la pose y correspond. On horodate le pipeline
            # avec ce temps pour que l'âge utilisé par l'extrapolation couvre l'inférence.
            t_sample = min(frame.ts, t1)
            out = self.pipeline.process(pose, t_sample)
            self._st_pipe.add((time.perf_counter() - t1) * 1000.0)
            # effets physiques additifs (#5) : G latéral/longitudinal/vertical, turbulence,
            # buffet de décrochage — gain global (0 = désactivé), données SimConnect en lecture.
            now_p = time.perf_counter()
            dt_p = (now_p - self._phys_t) if self._phys_t > 0.0 else (1.0 / 60.0)
            self._phys_t = now_p
            sim_now = self.sim.snapshot()
            phys = self.physics.update(
                sim_now.get("accel") if sim_now.get("connected") else None,
                bool(sim_now.get("stall")),
                dt_p, float(getattr(self.settings, "physics_gain", 0.0) or 0.0))
            # roulement piste + toucher (#6) : vibration ∝ vitesse × rugosité, impulsion au contact
            g_off = self.ground.update(
                bool(sim_now.get("on_ground")) and bool(sim_now.get("connected")),
                sim_now.get("ground_speed"), sim_now.get("surface_type"),
                sim_now.get("vertical_speed"), dt_p,
                float(getattr(self.settings, "ground_gain", 0.0) or 0.0))
            out_phys = out.out.plus(phys).plus(g_off)
            with self._slot_lock:
                self._slot = (out_phys, out.vel, t_sample, out.state == "paused", w, h)

            inf_ms = (t1 - t0) * 1000.0
            inf_ema = inf_ms if inf_ema == 0.0 else inf_ema * 0.9 + inf_ms * 0.1
            self._fps_stamps.append(t1)
            if len(self._fps_stamps) > 90:
                self._fps_stamps = self._fps_stamps[-60:]
            fps = 0.0
            if len(self._fps_stamps) >= 2:
                span = self._fps_stamps[-1] - self._fps_stamps[0]
                if span > 0:
                    fps = (len(self._fps_stamps) - 1) / span

            with self._status_lock:
                self._status.update({
                    "state": out.state,
                    "has_face": out.has_face,
                    "out": out_phys.as_tuple(),
                    "rel": out.rel.as_tuple(),
                    "jitter": out.jitter,
                    "inference_ms": inf_ema,
                    "fps_proc": fps,
                    "bridge_ok": self.hook.is_ours(),
                    "box": getattr(self.landmarker, "last_box", None),
                    "latency_ms": float(self._lat_ema),
                    "pace_jitter_ms": float(self._pace_ema),
                    "infer_backend": str(getattr(self.landmarker, "backend", "") or ""),
                    "gyro": {
                        "enabled": self.gyro_reader is not None,
                        "count": int(self.gyro_buf.count),
                        "age_ms": round(self.gyro_buf.age(time.perf_counter()) * 1000.0, 1),
                        "error": (self.gyro_reader.error if self.gyro_reader is not None else ""),
                    },
                    "writer": getattr(self.writer, "name", "null"),
                })


__all__ = ["Engine", "Pose", "NullWriter", "WRITE_HZ"]
