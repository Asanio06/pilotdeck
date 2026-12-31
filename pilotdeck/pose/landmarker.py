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
    """Wrapper MediaPipe Face Landmarker (mode VIDEO, une seule tête)."""

    def __init__(self, model_path: str | Path):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        self._mp = mp
        options = vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=0.4,
            min_face_presence_confidence=0.4,
            min_tracking_confidence=0.4,
            output_facial_transformation_matrixes=True,
            output_face_blendshapes=False,
        )
        self._lm = vision.FaceLandmarker.create_from_options(options)
        self._last_ts = 0
        self.last_box: Optional[tuple[float, float, float, float]] = None
        self.model_path = str(model_path)

    def detect(self, rgb: np.ndarray, ts_ms: int) -> Optional[Pose]:
        """Renvoie la pose ou None si aucun visage."""
        ts = max(int(ts_ms), self._last_ts + 1)
        self._last_ts = ts
        rgb = np.ascontiguousarray(rgb)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._lm.detect_for_video(image, ts)
        if not result.face_landmarks or not result.facial_transformation_matrixes:
            self.last_box = None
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
        return matrix_to_pose(result.facial_transformation_matrixes[0])

    def close(self) -> None:
        try:
            self._lm.close()
        except Exception:
            pass


__all__ = ["HeadLandmarker", "matrix_to_pose"]
