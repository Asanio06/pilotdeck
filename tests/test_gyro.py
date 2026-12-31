"""Gyroscope USB (#17) : parsing des lignes série + intégration GyroBuffer."""

import pytest

from pilotdeck.gyro import GyroBuffer, parse_gyro_line


def test_parse_gyro_line():
    assert parse_gyro_line("G 12.5 -3.0 0.25\n") == (12.5, -3.0, 0.25)
    assert parse_gyro_line("g 1 2 3") == (1.0, 2.0, 3.0)
    assert parse_gyro_line("hello") is None
    assert parse_gyro_line("G 1 2") is None
    assert parse_gyro_line("G 1 2 3 4") is None
    assert parse_gyro_line("G nan 0 0") is None
    assert parse_gyro_line("G 5000 0 0") is None
    assert parse_gyro_line("G a b c") is None
    assert parse_gyro_line(None) is None            # type: ignore[arg-type]


def test_buffer_delta_constant_rate_exact():
    b = GyroBuffer()
    t0 = 100.0
    for i in range(11):                              # 0..0,1 s à 100 Hz, yaw 90 °/s
        b.add(t0 + i * 0.01, (90.0, 0.0, 0.0))
    d = b.delta_since(t0, t0 + 0.1)
    assert d is not None
    assert d[0] == pytest.approx(9.0, abs=1e-6)
    assert d[1] == pytest.approx(0.0, abs=1e-9)


def test_buffer_partial_interval_trapezoid():
    b = GyroBuffer()
    t0 = 50.0
    b.add(t0, (0.0, 0.0, 0.0))
    b.add(t0 + 0.01, (100.0, 0.0, 0.0))
    b.add(t0 + 0.02, (200.0, 0.0, 0.0))
    d = b.delta_since(t0, t0 + 0.02)
    assert d[0] == pytest.approx(2.0, abs=1e-9)      # 0,5 + 1,5 = 2,0 °


def test_buffer_needs_data_and_rejects_stale():
    b = GyroBuffer()
    assert b.delta_since(0.0, 0.01) is None          # vide
    b.add(1.0, (50.0, 0.0, 0.0))
    assert b.delta_since(1.0, 1.01) is None          # un seul échantillon
    b.add(1.01, (50.0, 0.0, 0.0))
    assert b.delta_since(1.0, 1.01) is not None
    b2 = GyroBuffer()
    b2.add(10.0, (10.0, 0.0, 0.0))
    b2.add(10.01, (10.0, 0.0, 0.0))
    assert b2.delta_since(20.0, 20.02) is None       # périmé
    assert b2.age(20.0) > 1.0


def test_buffer_age_and_clear():
    b = GyroBuffer()
    assert b.age(5.0) > 1e6
    b.add(5.0, (0.0, 0.0, 0.0))
    assert b.age(5.1) == pytest.approx(0.1, abs=1e-6)
    assert b.count == 1
    b.clear()
    assert b.age(5.1) > 1e6
