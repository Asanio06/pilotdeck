"""MediaPipe Face Landmarker -> pose 6DoF dans la convention interne.

Le maillage facial (478 points) et la matrice de transformation sont produits
localement par le modèle `face_landmarker.task` (MediaPipe, Apache-2.0).
On n'utilise que la matrice de pose (rigide) : elle est insensible aux
mouvements de mâchoire par construction (le modèle 3D canonique est rigide).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional

import numpy as np

from ..core.pose import Pose

# MediaPipe : matrice 4x4 « canonical face model -> camera »
#   repère caméra : +X droite, +Y haut, +Z vers le spectateur (caméra)
# Conversion vers la convention FreeTrack/TrackIR (cf. core/pose.py) :
#   yaw   = +asin(R[0,2])  (nez vers +X = tête tournée à gauche du pilote)
#   pitch = +asin(R[1,2])  (nez vers +Y = tête levée)
#   roll  = -atan2(R[1,0], R[1,1])  (rotation horaire vue caméra = penché à droite)
#   x,y,z en mm (la matrice MediaPipe est en cm) ; z positif = vers l'avant (écran)
SIGN_YAW = 1.0
SIGN_PITCH = 1.0
SIGN_ROLL = -1.0
SIGN_X = 1.0
SIGN_Y = 1.0
SIGN_Z = -1.0


# Indices MediaPipe Face Landmarker (478 points, iris incluse)
_R_EYE_OUT, _R_EYE_IN, _R_IRIS = 33, 133, 468      # œil droit du sujet (à gauche dans l'image)
_L_EYE_IN, _L_EYE_OUT, _L_IRIS = 362, 263, 473     # œil gauche du sujet (à droite dans l'image)
_R_LID_TOP, _R_LID_BOT = 159, 145
_L_LID_TOP, _L_LID_BOT = 386, 374


def gaze_from_landmarks(landmarks) -> Optional[tuple[float, float]]:
    """Regard (gx, gy) ∈ ~[-1, 1] depuis les landmarks d'iris.

    gx > 0 : yeux déviés vers la droite de l'image (= gauche du pilote, comme le yaw).
    gy > 0 : yeux levés.  None si les points sont absents ou dégénérés.
    """
    try:
        def px(i: int) -> float:
            return float(landmarks[i].x)

        def py(i: int) -> float:
            return float(landmarks[i].y)

        def frac(a: float, b: float, v: float):
            d = b - a
            return (v - a) / d if abs(d) > 1e-6 else None

        tr = frac(px(_R_EYE_OUT), px(_R_EYE_IN), px(_R_IRIS))
        tl = frac(px(_L_EYE_IN), px(_L_EYE_OUT), px(_L_IRIS))
        vr = frac(py(_R_LID_TOP), py(_R_LID_BOT), py(_R_IRIS))
        vl = frac(py(_L_LID_TOP), py(_L_LID_BOT), py(_L_IRIS))
        hs = [t for t in (tr, tl) if t is not None]
        vs = [t for t in (vr, vl) if t is not None]
        if not hs or not vs:
            return None
        gx = 2.0 * (sum(hs) / len(hs) - 0.5)
        gy = 2.0 * (0.45 - sum(vs) / len(vs))
        return max(-1.5, min(1.5, gx)), max(-1.5, min(1.5, gy))
    except Exception:
        return None


def _orthonormalize(R: np.ndarray) -> np.ndarray:
    u, _, vt = np.linalg.svd(R)
    rn = u @ vt
    if np.linalg.det(rn) < 0:
        u[:, -1] *= -1.0
        rn = u @ vt
    return rn


def matrix_to_pose(matrix) -> Pose:
    """Matrice 4x4 MediaPipe -> Pose (degrés, millimètres)."""
    m = np.asarray(matrix, dtype=np.float64).reshape(4, 4)
    r = _orthonormalize(m[:3, :3])
    yaw = math.degrees(math.asin(max(-1.0, min(1.0, r[0, 2]))))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, r[1, 2]))))
    roll = math.degrees(math.atan2(r[1, 0], r[1, 1]))
    tx, ty, tz = float(m[0, 3]), float(m[1, 3]), float(m[2, 3])
    return Pose(
        yaw=SIGN_YAW * yaw,
        pitch=SIGN_PITCH * pitch,
        roll=SIGN_ROLL * roll,
        x=SIGN_X * tx * 10.0,
        y=SIGN_Y * ty * 10.0,
        z=SIGN_Z * tz * 10.0,
    )


class HeadLandmarker:
    """Wrapper MediaPipe Face Landmarker (mode VIDEO, une seule tête).

    ``prefer_gpu`` tente le delegate GPU MediaPipe ; en cas d'échec (pas de contexte GL,
    version de pilote…) on retombe silencieusement sur le delegate CPU. ``backend`` expose
    le delegate réellement actif ("cpu" / "gpu") — affiché dans le Diagnostic.
    """

    def __init__(self, model_path: str | Path, prefer_gpu: bool = False):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        self._mp = mp
        self._mp_python = mp_python
        self._vision = vision
        self.model_path = str(model_path)
        self._options: dict = dict(
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=0.4,
            min_face_presence_confidence=0.4,
            min_tracking_confidence=0.4,
            output_facial_transformation_matrixes=True,
            output_face_blendshapes=False,
        )
        self.backend = "cpu"
        self._lm = None
        if prefer_gpu:
            try:
                self._lm = self._create(mp_python.BaseOptions.Delegate.GPU)
                self.backend = "gpu"
            except Exception:
                self._lm = None
        if self._lm is None:
            self._lm = self._create()
            self.backend = "cpu"
        self._last_ts = 0
        self.last_box: Optional[tuple[float, float, float, float]] = None
        self.last_gaze: Optional[tuple[float, float]] = None

    def _create(self, delegate=None):
        base = self._mp_python.BaseOptions(model_asset_path=self.model_path)
        if delegate is not None:
            base = self._mp_python.BaseOptions(model_asset_path=self.model_path,
                                               delegate=delegate)
        options = self._vision.FaceLandmarkerOptions(base_options=base, **self._options)
        return self._vision.FaceLandmarker.create_from_options(options)

    def detect(self, rgb: np.ndarray, ts_ms: int) -> Optional[Pose]:
        """Renvoie la pose ou None si aucun visage (repli CPU si le GPU échoue en vol)."""
        try:
            return self._detect(rgb, ts_ms)
        except Exception:
            if self.backend != "gpu":
                raise
            try:
                self.close()
            except Exception:
                pass
            self.backend = "cpu"
            self._last_ts = 0
            self._lm = self._create()
            return self._detect(rgb, ts_ms)

    def _detect(self, rgb: np.ndarray, ts_ms: int) -> Optional[Pose]:
        ts = max(int(ts_ms), self._last_ts + 1)
        self._last_ts = ts
        rgb = np.ascontiguousarray(rgb)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._lm.detect_for_video(image, ts)
        if not result.face_landmarks or not result.facial_transformation_matrixes:
            self.last_box = None
            self.last_gaze = None
            return None
        lm = result.face_landmarks[0]
        xs = [p.x for p in lm]
        ys = [p.y for p in lm]
        if xs and ys:
            pad = 0.06
            self.last_box = (max(0.0, min(xs) - pad), max(0.0, min(ys) - pad),
                             min(1.0, max(xs) + pad), min(1.0, max(ys) + pad))
        else:
            self.last_box = None
        self.last_gaze = gaze_from_landmarks(lm)
        return matrix_to_pose(result.facial_transformation_matrixes[0])

    def close(self) -> None:
        try:
            self._lm.close()
        except Exception:
            pass


__all__ = ["HeadLandmarker", "matrix_to_pose", "gaze_from_landmarks"]
