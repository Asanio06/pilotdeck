"""Presets par type d'appareil."""

from pilotdeck.config import Settings
from pilotdeck.presets import PRESETS, apply_preset


def test_apply_preset_changes_feel_but_keeps_inversions():
    s = Settings(sensitivity=3.9, smoothing=10.0, invert_yaw=True, roll_gain=0.3)
    assert apply_preset(s, "Liner") is True
    assert s.sensitivity == 2.0 and s.smoothing == 55.0 and s.deadzone_deg == 2.0
    assert s.expo == 0.25 and s.trans_gain == 0.8
    # les inversions / gains non listés ne bougent pas
    assert s.invert_yaw is True and s.roll_gain == 0.3


def test_unknown_preset_returns_false_and_changes_nothing():
    s = Settings()
    before = s.to_dict()
    assert apply_preset(s, "Fusée") is False
    assert s.to_dict() == before


def test_presets_values_are_in_range():
    for name, data in PRESETS.items():
        assert 1.0 <= data["sensitivity"] <= 4.0, name
        assert 0.0 <= data["smoothing"] <= 100.0, name
        assert 0.0 <= data["deadzone_deg"] <= 8.0, name
        assert 0.0 <= data["expo"] <= 0.9, name
        assert 0.2 <= data["trans_gain"] <= 2.5, name
