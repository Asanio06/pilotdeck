"""Fluidité 0.11 : plafond de coupure 1€, porte d'outliers, migration de la zone morte."""

import json

import pytest

from pilotdeck.config import Settings
from pilotdeck.core.filters import OneEuroFilter, smoothing_params
from pilotdeck.core.pose import Pose
from pilotdeck.pipeline import Pipeline


def test_one_euro_cutoff_is_capped():
    # beta énorme : sans plafond la coupure exploserait (alpha → 1, aucun filtrage)
    f = OneEuroFilter(1.0, 1.0, 1.0, max_cutoff=14.0)
    f.filter(0.0, 1 / 60)
    y0 = f.filter(0.0, 1 / 60)
    y1 = f.filter(60.0, 1 / 60)
    alpha = (y1 - y0) / 60.0          # ≈ 0,59 à 14 Hz / 60 ips (vs ≈1,0 sans plafond)
    assert 0.4 < alpha < 0.8


def test_smoothing_params_recommended_range():
    for s in (0.0, 40.0, 100.0):
        c, b = smoothing_params(s)
        assert 0.3 <= c <= 3.5 and 0.01 <= b <= 0.12
    c40, b40 = smoothing_params(40.0)
    assert 1.0 <= c40 <= 2.0 and 0.03 <= b40 <= 0.06     # ≈ 1,5 Hz / 0,047 : cible littérature


def test_pipeline_outlier_gate_holds_then_resyncs():
    s = Settings(smoothing=0.0, sensitivity=2.0, deadzone_deg=0.0)
    p = Pipeline(s)
    t = 1.0
    for _ in range(20):               # neutre + suivi stable à yaw = 1°
        t += 1 / 60
        out = p.process(Pose(yaw=1.0), t)
    base = out.out.yaw
    assert abs(base) < 1e-6

    t += 1 / 60
    g1 = p.process(Pose(yaw=61.0), t)          # glitch +60° : rejeté, pose tenue
    assert g1.state == "tracking" and g1.out.yaw == pytest.approx(base, abs=1e-9)
    t += 1 / 60
    g2 = p.process(Pose(yaw=61.0), t)          # 2e rejet
    assert g2.out.yaw == pytest.approx(base, abs=1e-9)
    t += 1 / 60
    g3 = p.process(Pose(yaw=61.0), t)          # 3e d'affilée : on resynchronise
    assert abs(g3.out.yaw - base) > 1.0


def test_pipeline_accepts_fast_but_plausible_motion():
    s = Settings(smoothing=0.0, sensitivity=2.0, deadzone_deg=0.0)
    p = Pipeline(s)
    t = 1.0
    for _ in range(20):
        t += 1 / 60
        p.process(Pose(yaw=0.0), t)
    t += 1 / 60
    out = p.process(Pose(yaw=8.0), t)          # 8°/trame ≈ 480°/s : plausible, accepté
    assert out.out.yaw > 1.0


def test_deadzone_migration_only_touches_old_default(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"deadzone_deg": 1.5, "smoothing": 40.0}), encoding="utf-8")
    s = Settings.load(path)
    assert s.deadzone_deg == pytest.approx(0.4) and s.schema == 2

    path.write_text(json.dumps({"deadzone_deg": 2.2}), encoding="utf-8")
    s2 = Settings.load(path)
    assert s2.deadzone_deg == pytest.approx(2.2) and s2.schema == 2

    path.write_text(json.dumps({"deadzone_deg": 1.5, "schema": 1}), encoding="utf-8")
    s3 = Settings.load(path)
    assert s3.deadzone_deg == pytest.approx(1.5)      # déjà migré : on n'y touche plus
    assert s3.schema == 2 and s3.still_hold is False


def test_still_hold_disabled_by_migration_then_respected(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"schema": 1, "still_hold": True}), encoding="utf-8")
    s = Settings.load(path)
    assert s.still_hold is False and s.schema == 2     # défaut 0.19–0.21 réinitialisé

    path.write_text(json.dumps({"schema": 2, "still_hold": True}), encoding="utf-8")
    s2 = Settings.load(path)
    assert s2.still_hold is True                       # choix explicite en schema 2 conservé


def test_deadzone_migration_updates_aircraft_profiles(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({
        "deadzone_deg": 1.5,
        "profiles": {"Cessna 172": {"deadzone_deg": 1.5, "sensitivity": 2.6},
                     "A320": {"deadzone_deg": 2.0, "sensitivity": 2.0}},
    }), encoding="utf-8")
    s = Settings.load(path)
    assert s.deadzone_deg == pytest.approx(0.4)
    assert s.profiles["Cessna 172"]["deadzone_deg"] == pytest.approx(0.4)
    assert s.profiles["A320"]["deadzone_deg"] == pytest.approx(2.0)   # choix utilisateur intact


def test_changing_smoothing_in_flight_does_not_jump():
    """Déplacer le curseur Fluidité pendant le suivi ne doit pas coller la sortie au brut."""
    from pilotdeck.core.filters import PoseSmoother

    sm = PoseSmoother(40.0)
    for _ in range(120):
        sm(Pose(yaw=0.0), 1 / 60)
    before = sm(Pose(yaw=2.0), 1 / 60).yaw
    sm.set_smoothing(60.0)                       # curseur bougé en vol
    after = sm(Pose(yaw=2.0), 1 / 60).yaw
    assert abs(after - before) < 0.35            # sans état conservé : saut à 2.0 (écart 1.7)
    assert before < 1.0 and after < 1.0
