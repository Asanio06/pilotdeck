"""Tests du cœur : pose, filtres, state machine, mapping, pipeline."""

from __future__ import annotations

import math

import pytest

from pilotdeck.config import Settings
from pilotdeck.core.filters import OneEuroFilter, PoseSmoother, smoothing_params
from pilotdeck.core.mapping import MapParams, apply_deadzone, map_axis, map_pose, soft_limit
from pilotdeck.core.pose import Pose, clamp, extrapolate, wrap_angle_deg
from pilotdeck.core.state import TrackingFSM, TrackingState


# ---------------------------------------------------------------------- pose
def test_pose_ops():
    a = Pose(1, 2, 3, 4, 5, 6)
    b = Pose(0.5, 0.5, 0.5, 0.5, 0.5, 0.5)
    assert a.shifted(b) == Pose(0.5, 1.5, 2.5, 3.5, 4.5, 5.5)
    assert a.plus(b) == Pose(1.5, 2.5, 3.5, 4.5, 5.5, 6.5)
    assert a.scaled(2) == Pose(2, 4, 6, 8, 10, 12)
    assert Pose.from_seq(a.as_tuple()) == a
    assert Pose().is_zero()
    with pytest.raises(ValueError):
        Pose.from_seq([1, 2, 3])


def test_clamp_and_wrap():
    assert clamp(5, 0, 3) == 3
    assert clamp(-1, 0, 3) == 0
    assert wrap_angle_deg(190) == pytest.approx(-170)
    assert wrap_angle_deg(-180) == pytest.approx(180)


# ------------------------------------------------------------------- filtres
def test_one_euro_first_sample_passthrough():
    f = OneEuroFilter(1.0, 0.01)
    assert f.filter(10.0, 1 / 60) == 10.0


def test_one_euro_smooths_noise():
    import random
    random.seed(1)
    f = OneEuroFilter(0.6, 0.01)
    noisy = [10.0 + random.uniform(-1, 1) for _ in range(200)]
    out = [f.filter(v, 1 / 60) for v in noisy]
    tail = out[100:]
    std_in = (sum((v - 10) ** 2 for v in noisy[100:]) / 100) ** 0.5
    std_out = (sum((v - 10) ** 2 for v in tail) / 100) ** 0.5
    assert std_out < std_in * 0.5


def test_one_euro_follows_step_quickly():
    f = OneEuroFilter(1.0, 0.05)
    for _ in range(30):
        f.filter(0.0, 1 / 60)
    out = 0.0
    for _ in range(30):          # 0.5 s
        out = f.filter(10.0, 1 / 60)
    assert out > 9.0


def test_smoothing_params_monotonic():
    lo = smoothing_params(0)
    hi = smoothing_params(100)
    assert lo[0] > hi[0] and lo[1] > hi[1]


def test_pose_smoother_passthrough_at_rest():
    s = PoseSmoother(50)
    p = Pose(5, -2, 0.5, 10, 20, -30)
    out = None
    for _ in range(120):
        out = s(p, 1 / 60)
    assert out.yaw == pytest.approx(5, abs=0.05)
    assert out.z == pytest.approx(-30, abs=0.5)


# --------------------------------------------------------------------- state
def test_fsm_lifecycle():
    fsm = TrackingFSM(hold_s=0.3)
    assert fsm.update(False, 0.0) is TrackingState.LOST
    assert fsm.update(True, 1.0) is TrackingState.TRACKING
    assert fsm.last_event == "regained"
    assert fsm.update(False, 1.1) is TrackingState.UNCERTAIN
    assert fsm.update(False, 1.31) is TrackingState.LOST
    assert fsm.update(True, 2.0) is TrackingState.TRACKING
    assert fsm.last_event == "regained"
    assert fsm.update(True, 2.1) is TrackingState.TRACKING
    assert fsm.last_event is None


# ------------------------------------------------------------------- mapping
def test_deadzone():
    assert apply_deadzone(1.0, 2.0) == 0.0
    assert apply_deadzone(-1.9, 2.0) == 0.0
    assert apply_deadzone(3.0, 2.0) == pytest.approx(1.0)
    assert apply_deadzone(-3.0, 2.0) == pytest.approx(-1.0)
    assert apply_deadzone(3.0, 0.0) == 3.0


def test_soft_limit_bounds_and_slope():
    assert soft_limit(0, 50) == 0
    assert abs(soft_limit(1e6, 50)) <= 50
    assert soft_limit(1.0, 1e9) == pytest.approx(1.0, abs=1e-6)


def test_map_axis_invert_gain_limit():
    assert map_axis(10, 0, 1, 1e9) == pytest.approx(10, abs=1e-4)
    assert map_axis(10, 0, 1, 1e9, invert=True) == pytest.approx(-10, abs=1e-4)
    assert map_axis(10, 0, 3, 1e9) == pytest.approx(30, abs=1e-3)
    assert abs(map_axis(90, 0, 3, 100)) <= 100


def test_map_pose_is_zero_at_zero():
    assert map_pose(Pose(), MapParams()).is_zero()


def test_map_pose_monotonic_and_saturated():
    p = MapParams()
    outs = [map_pose(Pose(yaw=v), p).yaw for v in (0, 5, 10, 20, 40, 80, 120)]
    assert all(b >= a - 1e-9 for a, b in zip(outs, outs[1:]))
    assert abs(outs[-1]) <= p.yaw_limit


def test_map_params_from_settings():
    s = Settings(sensitivity=2.0, roll_gain=0.5, invert_yaw=True, deadzone_deg=3.0)
    p = MapParams.from_settings(s)
    assert p.yaw_gain == 2.0 and p.pitch_gain == pytest.approx(1.6)
    assert p.roll_gain == 0.5 and p.invert_yaw is True
    assert p.deadzone_rot == 3.0


# ------------------------------------------------------------------ pipeline
def _run(p, pose, n, t0, dt=1 / 60):
    t = t0
    out = None
    for _ in range(n):
        t += dt
        out = p.process(pose, t)
    return out, t


def test_pipeline_autoneutral_and_step():
    from pilotdeck.pipeline import Pipeline
    s = Settings(smoothing=30, sensitivity=2.5, deadzone_deg=1.0)
    p = Pipeline(s)
    neutral = Pose(yaw=2, pitch=-3, roll=0.5, x=10, y=20, z=-600)
    out, t = _run(p, neutral, 12, 1000.0)
    assert p.neutral is not None and out.state == "tracking"
    out, t = _run(p, Pose(yaw=12, pitch=-3, roll=0.5, x=10, y=20, z=-600), 90, t)
    assert 0.7 * 25 < out.out.yaw < 1.05 * 25


def test_pipeline_hold_on_loss_and_regain():
    from pilotdeck.pipeline import Pipeline
    s = Settings(smoothing=20, sensitivity=2.0, deadzone_deg=1.0)
    p = Pipeline(s)
    neutral = Pose(yaw=0, pitch=0, roll=0, x=0, y=0, z=-500)
    _, t = _run(p, neutral, 12, 100.0)          # auto-neutre sur la pose 0
    pose = Pose(yaw=5, pitch=0, roll=0, x=0, y=0, z=-500)
    out, t = _run(p, pose, 40, t)
    yaw_held = out.out.yaw
    assert yaw_held > 3
    out, t = _run(p, None, 10, t)
    assert out.state in ("uncertain", "lost")
    assert out.out.yaw == pytest.approx(yaw_held)
    out, t = _run(p, pose, 30, t)
    assert out.state == "tracking"


def test_pipeline_pause_resume_no_jump():
    from pilotdeck.pipeline import Pipeline
    s = Settings(smoothing=20, sensitivity=2.0, deadzone_deg=1.0)
    p = Pipeline(s)
    pose = Pose(yaw=8, pitch=-2, roll=0, x=0, y=0, z=-500)
    _, t = _run(p, pose, 40, 500.0)
    p.pause()
    out, t = _run(p, pose, 3, t)
    assert out.state == "paused" and out.out.is_zero()
    p.resume()
    out, t = _run(p, pose, 15, t)
    assert out.state == "tracking"
    assert abs(out.out.yaw) < 5.0     # repart de zéro, pas de saut vers l'ancienne pose


def test_pipeline_recenter():
    from pilotdeck.pipeline import Pipeline
    s = Settings(smoothing=0, sensitivity=2.0, deadzone_deg=0.0)
    p = Pipeline(s)
    pose = Pose(yaw=10)
    _, t = _run(p, pose, 30, 10.0)
    p.recenter()
    out, t = _run(p, pose, 10, t)
    # après recenter, la pose courante est le nouveau zéro -> sortie nulle
    assert abs(out.out.yaw) < 1.0
    # puis un mouvement de +2° au-delà du nouveau zéro ressort amplifié (gain 2)
    _, t = _run(p, Pose(yaw=12), 60, t)
    out, _ = _run(p, Pose(yaw=12), 5, t)
    assert 1.5 < out.out.yaw < 6.0


# ----------------------------------------------------------- latence / vitesse
def test_extrapolate_linear_and_clamped():
    p = Pose(yaw=10, pitch=0, roll=0, x=0, y=0, z=0)
    v = Pose(yaw=100, pitch=-50, roll=0, x=0, y=0, z=0)
    out = extrapolate(p, v, 0.05, horizon=0.07)
    assert out.yaw == pytest.approx(15.0)
    assert out.pitch == pytest.approx(-2.5)
    out = extrapolate(p, v, 0.5, horizon=0.07)   # age > horizon -> plafonné
    assert out.yaw == pytest.approx(17.0)
    assert extrapolate(p, v, 0.0) == p
    assert extrapolate(p, Pose(), 0.05) == p


def test_pipeline_velocity_positive_in_motion_and_zero_at_rest():
    from pilotdeck.pipeline import Pipeline
    s = Settings(smoothing=40, sensitivity=2.0, deadzone_deg=0.0)
    p = Pipeline(s)
    out, t = _run(p, Pose(yaw=0), 15, 10.0)
    assert out.vel.yaw == pytest.approx(0.0, abs=1e-6)
    # montée de 1°/échantillon à 60 Hz => 60°/s physiques => 120°/s en sortie (gain 2)
    out = None
    for i in range(1, 31):
        t += 1 / 60
        out = p.process(Pose(yaw=0.5 * i), t)
    assert out.vel.yaw > 40.0
    # puis immobile : la vitesse retombe
    for _ in range(90):
        t += 1 / 60
        out = p.process(Pose(yaw=15.0), t)
    assert abs(out.vel.yaw) < 5.0


def test_pipeline_velocity_zero_when_lost():
    from pilotdeck.pipeline import Pipeline
    s = Settings(smoothing=40, sensitivity=2.0, deadzone_deg=0.0)
    p = Pipeline(s)
    pose = Pose(yaw=0)
    _, t = _run(p, pose, 15, 5.0)
    for i in range(1, 20):
        t += 1 / 60
        p.process(Pose(yaw=0.5 * i), t)
    t += 1 / 60
    out = p.process(None, t)
    assert out.vel == Pose()
