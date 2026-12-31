"""Roulement piste & toucher d'atterrissage (#6) — module pur, testable."""

from pilotdeck.core.ground import GroundEffects, surface_roughness
from pilotdeck.core.pose import Pose


def _rms(surface, speed=80.0, gain=1.0, seed=7, n=300):
    g = GroundEffects(seed=seed)
    vals = []
    for i in range(n):
        o = g.update(True, speed, surface, 0.0, 1 / 60, gain)
        if i > 60:
            vals.append(o.y)
    return (sum(v * v for v in vals) / max(1, len(vals))) ** 0.5


def test_surface_roughness_ordering():
    assert surface_roughness(0) < surface_roughness(1)      # béton < herbe
    assert surface_roughness(4) < surface_roughness(14)     # asphalte < gravier
    assert surface_roughness(9) <= 0.15                     # glace lisse
    assert surface_roughness(27) == 0.0                     # eau
    assert surface_roughness(None) == surface_roughness("x")  # même défaut


def test_stationary_on_ground_is_silent():
    g = GroundEffects(seed=1)
    out = Pose()
    for _ in range(120):
        out = g.update(True, 0.0, 4, 0.0, 1 / 60, 1.0)
    assert out == Pose()


def test_rough_surface_vibrates_more_than_smooth():
    r_asphalt = _rms(4)
    r_gravel = _rms(14)
    assert r_asphalt > 0.05
    assert r_gravel > r_asphalt * 1.8


def test_faster_rolls_vibrate_more():
    assert _rms(4, speed=80.0) > _rms(4, speed=20.0) * 1.5


def test_gain_zero_is_silent():
    g = GroundEffects(seed=1)
    out = Pose()
    for _ in range(30):
        out = g.update(True, 100.0, 14, -500.0, 1 / 60, 0.0)
    assert out == Pose()


def test_touchdown_impulse_then_decays():
    g = GroundEffects(seed=2)
    for _ in range(10):                                  # approche en l'air
        g.update(False, 140.0, 4, -50.0, 1 / 60, 1.0)
    vals = [g.update(True, 120.0, 4, -400.0, 1 / 60, 1.0).y]   # toucher à -400 ft/min
    for _ in range(30):
        vals.append(g.update(True, 120.0, 4, 0.0, 1 / 60, 1.0).y)
    assert max(abs(v) for v in vals) > 2.0               # impulsion visible
    last = 0.0
    for _ in range(150):                                 # 2,5 s plus tard, vitesse nulle
        last = g.update(True, 0.0, 4, 0.0, 1 / 60, 1.0).y
    assert abs(last) < 0.05                              # retombée


def test_in_air_no_roll_noise():
    g = GroundEffects(seed=5)
    out = Pose()
    for _ in range(120):
        out = g.update(False, 200.0, 14, -100.0, 1 / 60, 1.0)
    assert out == Pose()
