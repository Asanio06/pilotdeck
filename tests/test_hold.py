"""Gel de précision au repos (StillHold 0.28) : en mouvement → pose exacte ; au repos → gel."""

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
    assert not h.locked and not h.frozen


def test_slow_pan_never_freezes_and_has_no_extra_latency():
    h = StillHold(ON)
    for i in range(240):                             # panoramique 2 °/s sur 4 s
        pose = Pose(yaw=2.0 * (i + 1) * DT)
        o = h.apply(pose, DT)
        assert not h.frozen
        assert abs(o.yaw - pose.yaw) < 1e-9          # aucune douceur ajoutée : sortie = pose


def test_slower_pan_still_never_freezes():
    h = StillHold(ON)
    for i in range(360):                             # 1,5 °/s : dérive 0,45° > 0,35° sur 0,30 s
        pose = Pose(yaw=1.5 * (i + 1) * DT)
        o = h.apply(pose, DT)
        assert not h.frozen
        assert abs(o.yaw - pose.yaw) < 1e-9


def test_fast_motion_follows_without_latency():
    h = StillHold(ON)
    for i in range(1, 60):
        yaw = 300.0 * i * DT
        o = h.apply(Pose(yaw=yaw), DT)
        assert abs(o.yaw - yaw) < 1e-9
        assert not h.frozen


def test_rest_noise_freezes():
    h = StillHold(ON)
    rng = random.Random(1)
    frozen_at = None
    outs = []
    for i in range(240):
        p = Pose(yaw=10.0 + rng.uniform(-0.05, 0.05),
                 pitch=rng.uniform(-0.05, 0.05), roll=rng.uniform(-0.05, 0.05))
        outs.append(h.apply(p, DT))
        if h.frozen and frozen_at is None:
            frozen_at = i
    assert frozen_at is not None and frozen_at * DT <= 0.5
    assert all(outs[i] == outs[-1] for i in range(frozen_at + 1, len(outs)))


def test_freeze_after_stop_then_break_smooth():
    h = StillHold(ON)
    rng = random.Random(11)
    yaw = 0.0
    for _ in range(30):                              # mouvement franc à 200 °/s
        yaw += 200.0 * DT
        h.apply(Pose(yaw=yaw), DT)
    frozen_at = None
    outs = []
    for i in range(60):                              # arrêt sur la cible + bruit ±0,03°
        o = h.apply(Pose(yaw=yaw + rng.uniform(-0.03, 0.03)), DT)
        outs.append(o)
        if h.frozen and frozen_at is None:
            frozen_at = i
    assert frozen_at is not None and frozen_at * DT <= 0.65
    assert all(outs[i] == outs[-1] for i in range(frozen_at + 1, len(outs)))
    ref = outs[-1].yaw
    # petit écart sous les 0,6° de rupture : reste gelé
    o = h.apply(Pose(yaw=ref + 0.4), DT)
    assert h.frozen and o.yaw == ref
    # mouvement volontaire au-delà : dégel + reprise douce (offset), pas de saut
    o = h.apply(Pose(yaw=ref + 1.0), DT)
    assert not h.frozen and not h.locked
    assert 0.0 < (o.yaw - ref) < 1.0
    # s'il reste immobile à ce nouvel endroit : regel après ~0,30 s
    for _ in range(40):
        h.apply(Pose(yaw=ref + 1.0), DT)
    assert h.frozen


def test_disabled_passthrough():
    h = StillHold(HoldParams(enabled=False))
    for _ in range(40):
        o = h.apply(Pose(yaw=0.1), DT)
    assert o.yaw == 0.1 and not h.locked


def test_translations_never_touched():
    h = StillHold(ON)
    for i in range(60):                              # immobile en rotation, translation vive
        h.apply(Pose(yaw=0.0, x=0.5 * i), DT)
    assert h.frozen
    o = h.apply(Pose(yaw=0.0, x=123.0), DT)
    assert o.x == 123.0 and o.yaw == 0.0             # translation intacte, rotation gelée
