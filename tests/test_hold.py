"""Veille douce au repos (StillHold, variante douce 0.22) — amortit sans geler."""

import random

from pilotdeck.core.hold import HoldParams, StillHold
from pilotdeck.core.pose import Pose

DT = 1 / 60
ON = HoldParams(enabled=True)


def test_default_is_disabled():
    h = StillHold()                                  # HoldParams(): enabled=False
    assert h.p.enabled is False
    for i in range(60):
        o = h.apply(Pose(yaw=0.03 * (i % 2)), DT)
    assert o.yaw in (0.0, 0.03)                      # aucun traitement
    assert not h.locked


def test_rest_noise_is_damped_then_frozen():
    h = StillHold(ON)
    rng = random.Random(1)
    outs = []
    for _ in range(180):
        p = Pose(yaw=10.0 + rng.uniform(-0.02, 0.02),
                 pitch=rng.uniform(-0.02, 0.02), roll=rng.uniform(-0.02, 0.02))
        outs.append(h.apply(p, DT))
    assert h.locked and h.frozen
    tail = [o.yaw for o in outs[-90:]]
    assert max(tail) - min(tail) <= 0.012           # amorti puis figé
    # après le gel, la sortie est strictement constante (précision de clic)
    assert all(o == outs[-1] for o in outs[-30:])


def test_freeze_after_fixation_and_break_on_move():
    h = StillHold(ON)
    rng = random.Random(7)
    frozen_at = None
    outs = []
    for i in range(240):
        o = h.apply(Pose(yaw=15.0 + rng.uniform(-0.05, 0.05)), DT)
        outs.append(o)
        if h.frozen and frozen_at is None:
            frozen_at = i
    assert frozen_at is not None and frozen_at < 90    # gel atteint en < 1,5 s
    assert all(outs[i] == outs[-1] for i in range(frozen_at + 1, len(outs)))
    ref = outs[-1].yaw
    # petit écart sous le seuil de rupture (1,0°) : reste gelé
    o = h.apply(Pose(yaw=ref + 0.5), DT)
    assert h.frozen and o.yaw == ref
    # mouvement volontaire au-delà : dégel
    o = h.apply(Pose(yaw=ref + 1.5), DT)
    assert not h.frozen and not h.locked
    # pas de saut : la sortie rejoint la pose en douceur (offset)
    assert 0.0 < (o.yaw - ref) < 1.5


def test_no_freeze_during_continuous_motion():
    h = StillHold(ON)
    for i in range(1, 120):
        h.apply(Pose(yaw=40.0 * i * DT), DT)
        assert not h.frozen


def test_fast_motion_follows_without_latency():
    h = StillHold(ON)
    for i in range(1, 30):
        yaw = 300.0 * i * DT
        o = h.apply(Pose(yaw=yaw), DT)
        assert abs(o.yaw - yaw) < 1e-9               # suivi exact en mouvement
        assert not h.locked


def test_settles_smoothly_after_stop():
    h = StillHold(ON)
    for i in range(1, 31):                           # montée à 200°/s jusqu'à 100° (0,5 s)
        h.apply(Pose(yaw=200.0 * i * DT), DT)
    rng = random.Random(3)
    outs = []
    for _ in range(180):                             # arrêt à 100° + bruit de repos ±0,03°
        outs.append(h.apply(Pose(yaw=100.0 + rng.uniform(-0.03, 0.03)), DT))
    assert h.locked
    tail = [o.yaw for o in outs[-90:]]
    assert abs(sum(tail) / len(tail) - 100.0) < 0.05   # converge vers la position d'arrêt
    assert max(tail) - min(tail) < 0.012               # bruit amorti d'un facteur ~4
    steps = [abs(b.yaw - a.yaw) for a, b in zip(outs, outs[1:])]
    assert max(steps) < 1.5                            # aucun saut


def test_resume_is_smooth_and_immediate():
    h = StillHold(ON)
    for _ in range(60):
        h.apply(Pose(), DT)
    assert h.locked
    prev = 0.0
    outs = []
    for i in range(1, 31):
        pose = Pose(yaw=200.0 * i * DT)
        o = h.apply(pose, DT)
        outs.append(o)
        assert abs(o.yaw - prev) < 4.6               # jamais plus que le pas de pose (3,33°) + rattrapage
        prev = o.yaw
    assert not h.locked
    final_pose = 200.0 * 30 * DT
    assert abs(outs[-1].yaw - final_pose) < 0.2       # retard de veille entièrement rattrapé
    # le rattrapage est doux : pas de saut, il s'éteint progressivement
    steps = [b.yaw - a.yaw for a, b in zip([Pose()] + outs, outs)]
    assert steps[0] < 2.0 and steps[1] < 4.6


def test_disabled_passthrough():
    h = StillHold(HoldParams(enabled=False))
    for _ in range(40):
        o = h.apply(Pose(yaw=0.1), DT)
    assert o.yaw == 0.1 and not h.locked


def test_translations_never_damped():
    h = StillHold(ON)
    for i in range(40):
        h.apply(Pose(yaw=0.0, x=0.5 * i), DT)
    o = h.apply(Pose(yaw=0.0, x=123.0), DT)
    assert o.x == 123.0                              # translation intacte
    assert h.locked


def test_hysteresis_no_flapping_with_moderate_noise():
    """Bruit ±0,12° : l'ancien seuil unique (4 °/s) battait veille/actif → tremblement."""
    h = StillHold(ON)
    rng = random.Random(9)
    for _ in range(40):
        h.apply(Pose(yaw=15.0 + rng.uniform(-0.12, 0.12)), DT)
    assert h.locked
    flags, outs = [], []
    for _ in range(300):
        o = h.apply(Pose(yaw=15.0 + rng.uniform(-0.12, 0.12)), DT)
        flags.append(h.locked)
        outs.append(o.yaw)
    assert all(flags)                         # aucune sortie de veille grâce à l'hystérésis
    tail = outs[-180:]
    assert max(tail) - min(tail) < 0.10       # amorti vs 0,24° crête-à-crête en entrée


def test_freeze_within_half_second_after_stop():
    h = StillHold(ON)
    rng = random.Random(11)
    yaw = 0.0
    for _ in range(60):                      # mouvement franc à 200 °/s
        yaw += 200.0 * DT
        h.apply(Pose(yaw=yaw), DT)
    frozen_at = None
    outs = []
    for i in range(60):                      # arrêt sur la cible + bruit ±0,05°
        o = h.apply(Pose(yaw=yaw + rng.uniform(-0.05, 0.05)), DT)
        outs.append(o)
        if h.frozen and frozen_at is None:
            frozen_at = i
    assert frozen_at is not None and frozen_at * DT <= 0.6
    assert all(outs[i] == outs[-1] for i in range(frozen_at + 1, len(outs)))
