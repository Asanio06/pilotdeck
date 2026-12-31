"""Instrumentation par étage (#18) : StageStats (percentiles) et formatage."""

import pytest

from pilotdeck.metrics import StageStats, format_stages


def test_stage_stats_percentiles():
    st = StageStats(100)
    for v in range(1, 101):
        st.add(float(v))
    assert st.percentile(50) == pytest.approx(50.0)
    assert st.percentile(95) == pytest.approx(95.0)
    assert st.percentile(99) == pytest.approx(99.0)
    s = st.summary()
    assert s["n"] == 100 and s["p50"] == pytest.approx(50.0)
    assert s["p95"] == pytest.approx(95.0) and s["p99"] == pytest.approx(99.0)


def test_stage_stats_ring_wraps_keeping_last_values():
    st = StageStats(10)
    for v in range(1, 26):          # 25 valeurs : la fenêtre ne garde que 16..25
        st.add(float(v))
    assert st.summary()["n"] == 10
    assert st.percentile(50) == pytest.approx(20.0)
    assert st.percentile(99) == pytest.approx(25.0)
    assert st.last == pytest.approx(25.0)


def test_stage_stats_ignores_invalid_values():
    st = StageStats(4)
    st.add(-1.0)
    st.add(float("nan"))
    st.add(float("inf"))
    st.add("x")                      # type: ignore[arg-type]
    st.add(2.5)
    s = st.summary()
    assert s["n"] == 1 and s["p50"] == pytest.approx(2.5) and s["avg"] == pytest.approx(2.5)


def test_stage_stats_empty_and_format_helpers():
    st = StageStats(8)
    assert st.summary() == {"p50": 0.0, "p95": 0.0, "p99": 0.0, "avg": 0.0, "n": 0}
    assert st.format_line().startswith("p50 0.0")
    stages = {"age": {"p50": 1.0, "p95": 3.0, "p99": 5.0},
              "infer": {"p50": 8.0, "p95": 12.0, "p99": 15.0}, "pipe": {}}
    line = format_stages(stages)
    assert "attente image p50 1.0" in line and "inférence p50 8.0" in line
    assert format_stages({}) == ""
