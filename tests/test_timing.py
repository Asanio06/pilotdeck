"""Attente hybride haute précision (win_timer) — logique commune à toutes plateformes."""

import time

from pilotdeck.win_timer import (begin_precision, boost_current_thread, end_precision,
                                 wait_until)


def test_wait_until_respects_deadline():
    t0 = time.perf_counter()
    wait_until(t0 + 0.02)
    elapsed = time.perf_counter() - t0
    assert 0.0195 <= elapsed < 0.08


def test_wait_until_uses_sleeper_then_spins():
    calls = []

    def sleeper(d):
        calls.append(d)
        time.sleep(d)

    t0 = time.perf_counter()
    wait_until(t0 + 0.03, sleeper)
    assert len(calls) == 1 and 0.015 < calls[0] < 0.03
    assert time.perf_counter() - t0 >= 0.029


def test_wait_until_past_deadline_returns_immediately():
    t0 = time.perf_counter()
    wait_until(t0 - 1.0)
    assert time.perf_counter() - t0 < 0.01


def test_precision_helpers_are_safe_noops_off_windows():
    begin_precision()
    boost_current_thread(1)
    end_precision()   # aucune exception, aucun effet hors Windows
