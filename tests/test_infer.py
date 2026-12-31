"""Delegate GPU optionnel + repli CPU (issue #19)."""

import pytest

from pilotdeck.config import Settings
from pilotdeck.resources import model_path, sample_image_path


def test_infer_gpu_default_is_off():
    assert Settings().infer_gpu is False


def test_landmarker_uses_cpu_by_default():
    if not model_path().exists():
        pytest.skip("modèle absent")
    from pilotdeck.pose.landmarker import HeadLandmarker

    lm = HeadLandmarker(model_path())
    try:
        assert lm.backend == "cpu"
    finally:
        lm.close()


def test_landmarker_gpu_attempt_never_raises():
    """prefer_gpu=True : GPU si possible, sinon repli CPU silencieux, detect() ne lève jamais."""
    if not model_path().exists() or not sample_image_path().exists():
        pytest.skip("modèle ou image absents")
    import cv2

    from pilotdeck.pose.landmarker import HeadLandmarker

    lm = HeadLandmarker(model_path(), prefer_gpu=True)
    try:
        assert lm.backend in ("gpu", "cpu")
        img = cv2.imread(str(sample_image_path()))
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pose = lm.detect(rgb, 1000)
        assert lm.backend in ("gpu", "cpu")
        if pose is not None:
            assert abs(pose.yaw) < 45.0
    finally:
        lm.close()
