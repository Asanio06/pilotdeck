"""Effets physiques (#5) : filters et bornes — module pur, testable hors Windows."""

from pilotdeck.core.physics import PhysicsEffects, PhysicsParams
from pilotdeck.core.pose import Pose


def _run(eff: PhysicsEffects, accel, n: int = 240, dt: float = 1.0 / 60.0,
         stall: bool = False, gain: float = 1.0) -> Pose:
    out = Pose()
    for _ in range(n):
        out = eff.update(accel, stall, dt, gain)
    return out


def test_zero_when_gain_is_zero():
    e = PhysicsEffects()
    out = _run(e, (0.5, -0.5, 0.5), gain=0.0)
    assert out == Pose()


def test_lateral_g_pulls_head_the_opposite_way():
    e = PhysicsEffects()
    out = _run(e, (0.5, 0.0, 0.0))        # 0,5 G vers la droite
    assert out.x < -3.0                    # la tête est tirée à gauche
    assert out.roll < -0.05                # léger roulis
    assert abs(out.pitch) < 0.2 and abs(out.z) < 0.5


def test_longitudinal_g_pushes_head_back():
    e = PhysicsEffects()
    out = _run(e, (1.0, 0.0, 1.0))        # 1 G vers l'avant
    assert out.z < -8.0
    assert out.pitch < -0.1


def test_outputs_are_clamped():
    e = PhysicsEffects()
    out = _run(e, (9.0, 9.0, 9.0), gain=5.0)
    p = PhysicsParams()
    assert abs(out.x) <= p.max_mm and abs(out.y) <= p.max_mm and abs(out.z) <= p.max_mm
    assert abs(out.pitch) <= p.max_deg and abs(out.roll) <= p.max_deg


def test_stall_buffet_vibrates_only_when_flagged():
    e = PhysicsEffects()
    samples = [round(e.update(None, True, 1 / 60, 1.0).y, 3) for _ in range(120)]
    assert len(set(samples)) > 10                  # oscillation entretenue
    assert max(abs(v) for v in samples) <= PhysicsParams().max_mm

    e2 = PhysicsEffects()
    ys = {round(e2.update(None, False, 1 / 60, 1.0).y, 6) for _ in range(60)}
    assert ys == {0.0}                             # sans buffet : rien


def test_without_accel_the_offset_decays_to_zero():
    e = PhysicsEffects()
    _run(e, (1.0, 0.0, 0.0))
    out = _run(e, None, n=600)                     # 10 s sans données SimConnect
    assert abs(out.x) < 0.5 and abs(out.roll) < 0.05
