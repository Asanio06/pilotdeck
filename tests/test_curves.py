"""Courbes de réponse par axe (3 points, x = 0.25/0.5/0.75)."""

import math

import pytest

from pilotdeck.config import Settings
from pilotdeck.core.mapping import MapParams, apply_curve, apply_deadzone, map_axis, map_pose, normalize_curve
from pilotdeck.core.pose import Pose
from pilotdeck.profiles import apply_profile, snapshot


def test_identity_curve_is_linear():
    for x in (-1.0, -0.3, 0.0, 0.42, 1.0):
        assert apply_curve(x, (0.25, 0.5, 0.75)) == pytest.approx(x)


def test_curve_endpoints_and_shape():
    # courbe « douce au centre » : y(.25)=0.08, y(.5)=0.5, y(.75)=0.92
    c = (0.08, 0.5, 0.92)
    assert apply_curve(0.0, c) == 0.0
    assert apply_curve(1.0, c) == pytest.approx(1.0)
    assert apply_curve(0.25, c) == pytest.approx(0.08)
    assert apply_curve(0.5, c) == pytest.approx(0.5)
    assert apply_curve(-0.25, c) == pytest.approx(-0.08)      # symétrie
    assert apply_curve(0.125, c) == pytest.approx(0.04)       # interpolation 0→0.08
    assert apply_curve(0.9, c) == pytest.approx(0.92 + 0.08 * 0.6)
    # hors bornes : clampé
    assert apply_curve(2.0, c) == pytest.approx(1.0)


def test_curve_invalid_and_clamped_inputs():
    assert normalize_curve(None) is None
    assert normalize_curve([0.1, 0.2]) is None
    assert normalize_curve(["a", 0.5, 0.7]) is None
    assert normalize_curve([-1.0, 2.0, 0.5]) == (0.0, 1.0, 0.5)
    assert apply_curve(0.5, None) == 0.5


def test_map_axis_applies_curve_after_deadzone():
    # à mi-course (sans zone morte, gain 1, limite 100) une courbe douce réduit la sortie
    v_lin = map_axis(50.0, 0.0, 1.0, 100.0)
    v_soft = map_axis(50.0, 0.0, 1.0, 100.0, curve=(0.1, 0.35, 0.7))
    assert v_soft < v_lin
    # sortie = tanh(0.35) × 100 (la limite douce s'applique après la courbe)
    assert v_soft == pytest.approx(100.0 * math.tanh(0.35), abs=0.5)


def test_curves_survive_profile_roundtrip():
    s = Settings(curves={"yaw": [0.1, 0.4, 0.8]})
    snap = snapshot(s)
    assert snap["curves"] == {"yaw": [0.1, 0.4, 0.8]}
    s2 = Settings()
    assert apply_profile(s2, snap) is True
    assert s2.curves == {"yaw": [0.1, 0.4, 0.8]}
    # une copie : modifier le snapshot ne touche pas s2
    snap["curves"]["yaw"][0] = 0.9
    assert s2.curves["yaw"][0] == 0.1


def test_map_pose_uses_per_axis_curve():
    p = MapParams(deadzone_rot=0.0, deadzone_trans=0.0, yaw_gain=1.0, pitch_gain=1.0,
                  roll_gain=1.0, trans_gain=1.0, curves={"yaw": (0.1, 0.3, 0.6)})
    out = map_pose(Pose(yaw=30.0, pitch=30.0, roll=0.0, x=0, y=0, z=0), p)
    assert out.yaw < out.pitch          # yaw passe par la courbe douce, pitch non
    # la courbe yaw est définie sur la plage tête ±curve_yaw_span (50°), pas sur la limite 160°
    x = 30.0 / p.curve_yaw_span
    y_phys = apply_curve(x, (0.1, 0.3, 0.6)) * p.curve_yaw_span
    assert out.yaw == pytest.approx(p.yaw_limit * math.tanh(y_phys / p.yaw_limit), abs=1e-6)


def test_curve_5_points_identity_and_grid():
    from pilotdeck.core.mapping import IDENTITY5

    for x in (-1.0, -0.5, 0.0, 1 / 6, 1 / 3, 0.5, 2 / 3, 5 / 6, 1.0):
        assert apply_curve(x, IDENTITY5) == pytest.approx(x)
    c5 = [0.05, 0.2, 0.5, 0.8, 0.95]
    assert normalize_curve(c5) == tuple(c5)
    assert apply_curve(1 / 6, c5) == pytest.approx(0.05)
    assert apply_curve(0.5, c5) == pytest.approx(0.5)
    assert apply_curve(-2 / 3, c5) == pytest.approx(-0.8)
    mid = (1 / 6 + 2 / 6) / 2
    assert apply_curve(mid, c5) == pytest.approx((0.05 + 0.2) / 2)
    assert normalize_curve([0.1, 0.2, 0.3, 0.4]) is None       # 4 valeurs : refusé


def test_curve_3_points_still_legacy_grid():
    c = (0.08, 0.5, 0.92)
    assert apply_curve(0.25, c) == pytest.approx(0.08)
    assert apply_curve(0.5, c) == pytest.approx(0.5)
    assert apply_curve(0.75, c) == pytest.approx(0.92)


def test_curve_span_domain_and_linear_continuity():
    # plage 50° : mi-plage (25°) = point central de la courbe ; au-delà de 50°, pente 1
    c = (0.1, 0.3, 0.6)
    v_mid = map_axis(25.0, 0.0, 1.0, 1000.0, curve=c, curve_span=50.0)
    assert v_mid == pytest.approx(apply_curve(0.5, c) * 50.0, abs=0.5)
    v_edge = map_axis(50.0, 0.0, 1.0, 1000.0, curve=c, curve_span=50.0)
    assert v_edge == pytest.approx(50.0, abs=0.2)
    v_over = map_axis(70.0, 0.0, 1.0, 1000.0, curve=c, curve_span=50.0)
    assert v_over == pytest.approx(70.0, abs=0.3)       # 50 + (70 − 50) : pas de plafond à 50°
    # symétrie
    v_neg = map_axis(-70.0, 0.0, 1.0, 1000.0, curve=c, curve_span=50.0)
    assert v_neg == pytest.approx(-70.0, abs=0.3)
