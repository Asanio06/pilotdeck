"""Auto-test sans interface : vérifie modèle, pipeline et (sous Windows) le pont NPClient.

Utilisé par :
  * `pilotdeck --self-test` (l'utilisateur, pour diagnostiquer) ;
  * la CI GitHub (exécutable packagé, validation du bundle) ;
  * le développeur (`python -m pilotdeck --self-test`).

Sortie : lignes [ok]/[KO] + un rapport JSON si --json PATH. Code retour 0/1.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append(Check(name, bool(ok), detail))
        print(f"[{'ok' if ok else 'KO'}] {name}" + (f" — {detail}" if detail else ""))


def _check_model(report: Report, image_path: Path) -> Optional[tuple]:
    from .pose.landmarker import HeadLandmarker
    from .resources import model_path

    mp = model_path()
    report.add("modèle face_landmarker.task présent", mp.exists(), str(mp))
    if not mp.exists() or not image_path.exists():
        report.add("image de test présente", image_path.exists(), str(image_path))
        return None
    try:
        lm = HeadLandmarker(mp)
    except Exception as exc:
        report.add("chargement du modèle", False, repr(exc))
        return None
    report.add("chargement du modèle", True, "MediaPipe FaceLandmarker (VIDEO)")
    import cv2
    import numpy as np
    img = cv2.imread(str(image_path))
    if img is None:
        report.add("lecture image", False, str(image_path))
        return None
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    t0 = time.perf_counter()
    pose = None
    for i in range(3):
        pose = lm.detect(np.ascontiguousarray(rgb), 1000 + i * 33)
    ms = (time.perf_counter() - t0) * 1000.0 / 3.0
    if pose is None:
        report.add("détection visage", False, "aucun visage détecté sur l'image de test")
        return None
    plausible = (abs(pose.yaw) < 45 and abs(pose.pitch) < 45 and abs(pose.roll) < 45
                 and 50 < pose.z < 3000)
    report.add("détection visage", True, f"pose yaw={pose.yaw:+.1f} pitch={pose.pitch:+.1f} "
                                         f"roll={pose.roll:+.1f} z={pose.z:.0f}mm ({ms:.1f} ms/image)")
    report.add("pose plausible", plausible)
    return pose


def _check_pipeline(report: Report) -> None:
    from .config import Settings
    from .core.pose import Pose
    from .pipeline import Pipeline

    s = Settings(smoothing=30.0, sensitivity=2.5, deadzone_deg=1.0)
    p = Pipeline(s)
    t = 1000.0
    neutral = Pose(yaw=2.0, pitch=-3.0, roll=0.5, x=10.0, y=20.0, z=-600.0)
    # 12 images immobiles -> auto-neutre
    for _ in range(12):
        t += 1 / 60
        out = p.process(neutral, t)
    report.add("auto-neutre", p.neutral is not None and out.state == "tracking",
               f"neutre={p.neutral}")
    # échelon de +10° de yaw
    for _ in range(90):
        t += 1 / 60
        out = p.process(Pose(yaw=12.0, pitch=-3.0, roll=0.5, x=10.0, y=20.0, z=-600.0), t)
    expected = 10.0 * 2.5
    ok = 0.70 * expected < out.out.yaw < 1.05 * expected
    report.add("réponse à un échelon de lacet (+10°)", ok,
               f"sortie={out.out.yaw:+.1f}° (attendu ≈ {expected:.0f}°)")
    # perte de visage : la pose est gelée
    held = out.out.yaw
    for _ in range(30):
        t += 1 / 60
        out_lost = p.process(None, t)
    report.add("gel sur perte de visage", abs(out_lost.out.yaw - held) < 1e-6 and
               out_lost.state in ("uncertain", "lost"), out_lost.state)
    # pause -> sortie zéro
    p.pause()
    t += 1 / 60
    out_p = p.process(Pose(yaw=12.0), t)
    report.add("pause -> pose neutre", out_p.state == "paused" and out_p.out.is_zero(),)
    # reprise -> auto-neutre, pas de saut
    p.resume()
    for _ in range(10):
        t += 1 / 60
        out_r = p.process(Pose(yaw=12.0), t)
    report.add("reprise sans saut", abs(out_r.out.yaw) < 5.0, f"yaw={out_r.out.yaw:+.1f}°")


def _check_mapping(report: Report) -> None:
    from .core.mapping import MapParams, map_axis, map_pose
    from .core.pose import Pose

    report.add("deadzone", map_axis(1.0, 2.0, 3.0, 180) == 0.0
               and abs(map_axis(12.0, 2.0, 3.0, 1000) - 30.0) < 1.0)
    report.add("inversion", abs(map_axis(10.0, 0.0, 1.0, 10000.0, invert=True) + 10.0) < 0.05)
    p = MapParams()
    p.invert_yaw = True
    out = map_pose(Pose(yaw=5.0), p)
    report.add("map_pose inversion", out.yaw < 0)


def _check_windows(report: Report) -> None:
    """Écrit une pose dans FT_SharedMem et la relit via NPClient64.dll (sans MSFS)."""
    if os.name != "nt":
        report.add("pont NPClient (Windows)", True, "ignoré hors Windows")
        return
    import ctypes

    from .core.pose import Pose
    from .output.freetrack import FT_HEAP_SIZE, FreeTrackWriter
    from .output.hook import HookManager
    from .config import Settings
    from .resources import bridge_source_dir

    # --- shared memory -----------------------------------------------------
    try:
        w = FreeTrackWriter()
    except Exception as exc:
        report.add("création FT_SharedMem", False, repr(exc))
        return
    report.add("création FT_SharedMem", True, f"heap {FT_HEAP_SIZE} octets")

    test_pose = Pose(yaw=10.0, pitch=5.0, roll=-3.0, x=25.0, y=-12.0, z=40.0)
    ok = w.write(test_pose, cam=(1280, 720))
    report.add("écriture pose dans FT_SharedMem", ok)

    # --- DLL NPClient64 ----------------------------------------------------
    dll_path = bridge_source_dir() / "NPClient64.dll"
    if not dll_path.exists():
        report.add("NPClient64.dll présente", False, str(dll_path))
        w.close()
        return
    report.add("NPClient64.dll présente", True, f"{dll_path.stat().st_size} octets")

    class TirData(ctypes.Structure):
        _fields_ = [
            ("status", ctypes.c_short), ("frame", ctypes.c_short), ("cksum", ctypes.c_uint),
            ("roll", ctypes.c_float), ("pitch", ctypes.c_float), ("yaw", ctypes.c_float),
            ("tx", ctypes.c_float), ("ty", ctypes.c_float), ("tz", ctypes.c_float),
            ("padding", ctypes.c_float * 9),
        ]

    try:
        dll = ctypes.WinDLL(str(dll_path))
        dll.NP_GetData.argtypes = [ctypes.POINTER(TirData)]
        dll.NP_GetData.restype = ctypes.c_int
        data = TirData()
        rc = dll.NP_GetData(ctypes.byref(data))
        exp_yaw = math.radians(10.0) * 16383.0 / math.pi
        exp_pitch = math.radians(5.0) * 16383.0 / math.pi
        exp_tx = 25.0 * 16383.0 / 500.0
        # opentrack npclient : NP_GetData renvoie NPCLIENT_STATUS_OK (0) si des données sont
        # présentes, NPCLIENT_STATUS_DISABLED (1) si la pose est nulle.
        ok = (rc == 0 and abs(data.yaw - exp_yaw) < 20 and abs(data.pitch - exp_pitch) < 20
              and abs(data.tx - exp_tx) < 20 and abs(data.roll) > 0 and data.status == 0)
        report.add("lecture par NPClient64.NP_GetData", ok,
                   f"rc={rc} yaw={data.yaw:.0f}/{exp_yaw:.0f} pitch={data.pitch:.0f}/"
                   f"{exp_pitch:.0f} tx={data.tx:.0f}/{exp_tx:.0f}")
    except Exception as exc:
        report.add("lecture par NPClient64.NP_GetData", False, repr(exc))

    w.close()

    # --- hook registre (écrit puis restaure) -------------------------------
    try:
        s = Settings()
        hm = HookManager(bridge_source_dir(), s)
        before = hm.current_path()
        hm.install()
        ours = hm.is_ours()
        hm.restore()
        after = hm.current_path()
        report.add("hook NPClient (écriture/restauration)", ours and after == before,
                   f"avant={before!r} après={after!r}")
    except Exception as exc:
        report.add("hook NPClient (écriture/restauration)", False, repr(exc))


def run_selftest(image_path: Optional[str | Path] = None, json_path: Optional[str] = None) -> int:
    from .resources import sample_image_path

    report = Report()
    report.add("Python", True, sys.version.split()[0])
    report.add("Plateforme", True, f"{sys.platform} / os.name={os.name}")

    img = Path(image_path) if image_path else sample_image_path()
    _check_model(report, img)
    _check_pipeline(report)
    _check_mapping(report)
    _check_windows(report)

    if json_path:
        try:
            Path(json_path).write_text(json.dumps(
                [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in report.checks],
                indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    print(f"\nRésultat : {'OK' if report.ok else 'ÉCHEC'} "
          f"({sum(c.ok for c in report.checks)}/{len(report.checks)})")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(run_selftest())
