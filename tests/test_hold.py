"""Verrouillage au repos (StillHold) — anti-tremble (#20)."""

import random

from pilotdeck.core.hold import HoldParams, StillHold
from pilotdeck.core.pose import Pose

DT = 1 / 60


def test_noise_is_frozen_after_dwell():
    h = StillHold(HoldParams())
    rng = random.Random(1)
    outs = []
    for _ in range(90):
        p = Pose(yaw=10.0 + rng.uniform(-0.02, 0.02), pitch=rng.uniform(-0.02, 0.02),
                 roll=rng.uniform(-0.02, 0.02))
        outs.append(h.apply(p, DT))
    assert h.locked
    tail = outs[-30:]
    assert all(o == tail[0] for o in tail)          # rotations strictement constantes


def test_fast_motion_follows_without_latency():
    h = StillHold(HoldParams())
    for i in range(20):
        yaw = 300.0 * i * DT
        o = h.apply(Pose(yaw=yaw), DT)
        assert abs(o.yaw - yaw) < 1e-9               # aucune latence ajoutée
        assert not h.locked


def test_locks_after_motion_stops():
    h = StillHold(HoldParams())
    for i in range(30):
        h.apply(Pose(yaw=200.0 * i * DT), DT)
    outs = [h.apply(Pose(yaw=60.0), DT) for _ in range(40)]
    assert h.locked
    assert all(abs(o.yaw - 60.0) < 1e-9 for o in outs)
    assert outs[-1] == outs[-2]


def test_slow_drift_under_break_then_release():
    h = StillHold(HoldParams())
    for _ in range(30):
        h.apply(Pose(), DT)
    assert h.locked
    # dérive très lente : 0,05°/trame = 3 °/s (< 4 °/s) → reste verrouillé tant que |écart| ≤ 0,5°
    outs = []
    for _ in range(8):
        outs.append(h.apply(Pose(yaw=0.05 * (len(outs) + 1)), DT))
    assert h.locked
    assert all(o.yaw == 0.0 for o in outs)
    # la dérive cumulée dépasse 0,5° → libération et suivi immédiat
    o = h.apply(Pose(yaw=0.55), DT)
    assert not h.locked
    assert abs(o.yaw - 0.55) < 1e-9


def test_deliberate_small_move_releases_immediately():
    h = StillHold(HoldParams())
    for _ in range(30):
        h.apply(Pose(), DT)
    assert h.locked
    o = h.apply(Pose(yaw=0.8), DT)                    # bond de 0,8° > seuil de rupture
    assert not h.locked
    assert abs(o.yaw - 0.8) < 1e-9


def test_disabled_passthrough():
    h = StillHold(HoldParams(enabled=False))
    for _ in range(40):
        o = h.apply(Pose(yaw=0.1), DT)
    assert o.yaw == 0.1 and not h.locked


def test_translations_never_frozen():
    h = StillHold(HoldParams())
    for i in range(40):
        h.apply(Pose(yaw=0.0, x=0.5 * i), DT)
    o = h.apply(Pose(yaw=0.0, x=123.0), DT)
    assert h.locked
    assert o.x == 123.0                              # la translation passe toujours
    assert o.yaw == 0.0
