"""Tests d'intégration : MediaPipe sur l'image d'exemple, config, hook (normalisation)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pilotdeck.config import Settings
from pilotdeck.resources import model_path, sample_image_path


def test_settings_roundtrip(tmp_path: Path):
    p = tmp_path / "settings.json"
    s = Settings(sensitivity=3.1, smoothing=70, invert_yaw=True, neutral=[1, 2, 3, 4, 5, 6])
    s.save(p)
    s2 = Settings.load(p)
    assert s2.sensitivity == 3.1 and s2.smoothing == 70 and s2.invert_yaw is True
    assert s2.neutral == [1, 2, 3, 4, 5, 6]


def test_settings_load_corrupt(tmp_path: Path):
    p = tmp_path / "settings.json"
    p.write_text("{not json", encoding="utf-8")
    assert Settings.load(p) == Settings()


def test_settings_unknown_keys_ignored(tmp_path: Path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"sensitivity": 2.0, "unknown_key": 42}), encoding="utf-8")
    s = Settings.load(p)
    assert s.sensitivity == 2.0 and not hasattr(s, "unknown_key")


def test_hook_norm():
    from pilotdeck.output.hook import HookManager
    assert HookManager._norm("C:\\Foo\\Bridge\\") == HookManager._norm("c:/foo/bridge")


def test_hook_noop_on_linux(tmp_path: Path):
    from pilotdeck.output.hook import HookManager
    hm = HookManager(tmp_path, Settings())
    hm.install()
    assert hm.current_path() is None
    hm.restore()


def test_landmarker_detects_sample_image():
    if not model_path().exists() or not sample_image_path().exists():
        pytest.skip("modèle ou image d'exemple absents")
    import cv2
    from pilotdeck.pose.landmarker import HeadLandmarker

    lm = HeadLandmarker(model_path())
    img = cv2.imread(str(sample_image_path()))
    assert img is not None
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    pose = lm.detect(rgb, 1000)
    assert pose is not None
    # boîte du visage + regard (iris) calculés depuis les 478 landmarks
    assert lm.last_box is not None and all(0.0 <= v <= 1.0 for v in lm.last_box)
    assert lm.last_gaze is not None
    assert -1.5 <= lm.last_gaze[0] <= 1.5 and -1.5 <= lm.last_gaze[1] <= 1.5
    assert abs(pose.yaw) < 45 and abs(pose.pitch) < 45 and abs(pose.roll) < 45
    assert 50 < pose.z < 3000
    # deuxième image (timestamp suivant) : toujours détecté
    pose2 = lm.detect(rgb, 1033)
    assert pose2 is not None
    assert abs(pose2.yaw - pose.yaw) < 2.0


def test_selftest_passes():
    from pilotdeck.selftest import Report, run_selftest
    rc = run_selftest()
    assert rc == 0
