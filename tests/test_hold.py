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


def test_rest_noise_is_damped_not_frozen():
    h = StillHold(ON)
    rng = random.Random(1)
    outs = []
    for _ in range(180):
        p = Pose(yaw=10.0 + rng.uniform(-0.02, 0.02),
                 pitch=rng.uniform(-0.02, 0.02), roll=rng.uniform(-0.02, 0.02))
        outs.append(h.apply(p, DT))
    assert h.locked
    tail = [o.yaw for o in outs[-90:]]
    assert max(tail) - min(tail) < 0.012            # bruit ÷ ~4 par rapport à l'entrée (±0,02)
    # doux : la sortie n'est pas figée strictement (elle converge vers l'entrée)
    assert any(abs(b - a) > 1e-9 for a, b in zip(tail, tail[1:]))
    # les translations ne sont jamais amorties
    assert outs[-1].x == 0.0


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
