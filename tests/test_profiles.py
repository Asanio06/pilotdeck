"""Tests profils par avion, expo, joystick (purs, sans Windows)."""

import pytest

from pilotdeck.config import Settings
from pilotdeck.core.mapping import apply_expo, map_axis
from pilotdeck.core.pose import Pose
from pilotdeck.joystick import format_binding, parse_binding
from pilotdeck.profiles import PROFILE_FIELDS, apply_profile, snapshot, switch_aircraft


def test_expo_neutral_at_zero_and_softens_center():
    assert apply_expo(0.5, 0.0) == 0.5
    assert apply_expo(2.0, 0.0) == 2.0          # hors bornes : inchangé si expo=0
    v = apply_expo(0.5, 0.5)
    assert v == pytest.approx(0.5 * 0.5 + 0.5 * 0.125)
    assert apply_expo(-0.5, 0.5) == pytest.approx(-v)
    assert apply_expo(0.5, 5.0) == apply_expo(0.5, 0.9)   # borné à 0.9
    # même signal, sortie plus faible au centre avec expo
    a = map_axis(20.0, 0.0, 1.0, 100.0)
    b = map_axis(20.0, 0.0, 1.0, 100.0, expo=0.6)
    assert b < a


def test_profile_snapshot_apply_roundtrip():
    s = Settings(sensitivity=3.1, smoothing=22.0, deadzone_deg=2.0, expo=0.25,
                 invert_yaw=True, trans_gain=1.4)
    snap = snapshot(s)
    assert set(PROFILE_FIELDS) <= set(snap)
    s2 = Settings()
    assert apply_profile(s2, snap) is True
    assert s2.sensitivity == 3.1 and s2.smoothing == 22.0 and s2.expo == 0.25
    assert s2.invert_yaw is True and s2.trans_gain == 1.4
    assert apply_profile(s2, {"sensitivity": "2.2", "inconnu": 3}) is True
    assert s2.sensitivity == 2.2
    assert apply_profile(s2, "pas un dict") is False


def test_switch_aircraft_saves_and_restores_profiles():
    s = Settings()
    s.sensitivity = 3.5
    r1 = switch_aircraft(s, "Cessna 172 Skyhawk")
    assert r1["changed"] is True and r1["applied"] is False
    assert s.active_aircraft == "Cessna 172 Skyhawk"
    # réglage « Cessna » modifié puis autosave simulé
    s.sensitivity = 3.5
    s.profiles["Cessna 172 Skyhawk"] = snapshot(s)
    # changement d'avion : les réglages courants sont sauvés, le nouveau profil démarre
    s.smoothing = 60.0
    r2 = switch_aircraft(s, "Airbus A320neo")
    assert r2["changed"] is True and r2["applied"] is False
    assert s.profiles["Cessna 172 Skyhawk"]["sensitivity"] == 3.5
    s.sensitivity = 1.8
    s.profiles["Airbus A320neo"] = snapshot(s)
    # retour au Cessna : le profil est réappliqué
    r3 = switch_aircraft(s, "Cessna 172 Skyhawk")
    assert r3["applied"] is True
    assert s.sensitivity == pytest.approx(3.5)
    # même titre -> rien
    assert switch_aircraft(s, "Cessna 172 Skyhawk")["changed"] is False
    assert switch_aircraft(s, "  ")["changed"] is False


def test_joystick_binding_format_parse():
    assert format_binding(None) == "—"
    assert format_binding([1, 5]) == "J1·B5"
    assert format_binding(["x", 5]) == "—"
    assert parse_binding([1, 5]) == (1, 5)
    assert parse_binding([0, 0]) == (0, 0)
    assert parse_binding(None) is None
    assert parse_binding([-1, 2]) is None
    assert parse_binding([0, 99]) is None
    assert parse_binding("1,5") is None


def test_export_import_profiles_roundtrip():
    from pilotdeck.profiles import export_profiles, import_profiles
    a = Settings(profiles={"A320": {"sensitivity": 1.9, "expo": 0.3, "invert_yaw": True}})
    txt = export_profiles(a)
    b = Settings()
    n, err = import_profiles(b, txt)
    assert (n, err) == (1, "")
    assert b.profiles["A320"]["sensitivity"] == 1.9
    assert b.profiles["A320"]["invert_yaw"] is True
    # fichier brut sans enveloppe accepté
    n, err = import_profiles(b, '{"C172": {"smoothing": 55}}')
    assert (n, err) == (1, "")
    assert b.profiles["C172"]["smoothing"] == 55.0
    # erreurs
    assert import_profiles(b, "pas du json")[0] == 0
    assert import_profiles(b, "[1,2,3]")[1]
    assert import_profiles(b, '{"x": "y"}')[1]
