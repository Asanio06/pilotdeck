"""Tests du client SimConnect (parsing & politique, sans Windows/sim)."""

import struct

from pilotdeck.simconnect import (
    CAMERA_STATE_COCKPIT, RECV_ID_EVENT, RECV_ID_QUIT, RECV_ID_SIMOBJECT_DATA,
    parse_camera_state, parse_dispatch, parse_title, should_auto_pause,
)


def _obj_buf(request_id: int, define_id: int, data: bytes) -> bytes:
    head = struct.pack("<III", 40 + len(data), 4, RECV_ID_SIMOBJECT_DATA)
    body = struct.pack("<7I", request_id, 0, define_id, 0, 1, 1, 1)
    return head + body + data


def _evt_buf(event_id: int, data: int) -> bytes:
    head = struct.pack("<III", 28, 4, RECV_ID_EVENT)
    body = struct.pack("<4I", 0xFFFFFFFF, event_id, data, 0)
    return head + body


def test_parse_simobject_int_camera_state():
    buf = _obj_buf(1, 1, struct.pack("<i", 2))
    msg = parse_dispatch(buf)
    assert msg["id"] == RECV_ID_SIMOBJECT_DATA
    assert msg["request_id"] == 1
    assert parse_camera_state(msg["data"]) == 2
    msg12 = parse_dispatch(_obj_buf(1, 1, struct.pack("<i", 12)))
    assert parse_camera_state(msg12["data"]) == 12


def test_parse_simobject_string_title():
    buf = _obj_buf(2, 2, b"Cessna 172 Skyhawk\x00" + b"\x00" * 20)
    msg = parse_dispatch(buf)
    assert msg["request_id"] == 2
    assert parse_title(msg["data"]) == "Cessna 172 Skyhawk"


def test_parse_event_pause_and_quit():
    msg = parse_dispatch(_evt_buf(1, 1))
    assert msg["id"] == RECV_ID_EVENT and msg["event_id"] == 1 and msg["data"] == 1
    quit_buf = struct.pack("<III", 12, 4, RECV_ID_QUIT)
    assert parse_dispatch(quit_buf)["id"] == RECV_ID_QUIT


def test_parse_garbage_is_safe():
    assert parse_dispatch(b"")["id"] == -1
    assert parse_dispatch(b"\x00" * 8)["id"] == -1
    assert parse_dispatch(b"\x00" * 12)["id"] == 0
    assert parse_camera_state(b"") is None


def test_should_auto_pause_policy():
    # option off ou sim absent -> jamais
    assert should_auto_pause(False, True, 12, False) is False
    assert should_auto_pause(True, False, 12, False) is False
    # cockpit, sim en vol -> actif
    assert should_auto_pause(True, True, CAMERA_STATE_COCKPIT, False) is False
    # hors cockpit (world map 12, extérieur 3, drone 4...) -> pause
    for cam in (3, 4, 12, 13, 21, 24):
        assert should_auto_pause(True, True, cam, False) is True
    # état caméra inconnu -> on ne coupe pas
    assert should_auto_pause(True, True, None, False) is False
    # sim en pause -> pause
    assert should_auto_pause(True, True, 2, True) is True


def test_parse_accel_and_stall():
    import struct

    from pilotdeck.simconnect import parse_accel, parse_stall

    data = struct.pack("<3d", 0.25, -1.0, 0.5)
    assert parse_accel(data) == (0.25, -1.0, 0.5)
    assert parse_accel(b"\x00" * 8) is None                       # trop court
    assert parse_accel(struct.pack("<3d", float("nan"), 0.0, 0.0)) is None
    assert parse_stall(struct.pack("<i", 1)) is True
    assert parse_stall(struct.pack("<i", 0)) is False
    assert parse_stall(b"\x01") is None


def test_parse_ground():
    import struct

    from pilotdeck.simconnect import parse_ground

    data = struct.pack("<ddii", 45.5, -320.0, 1, 14)
    assert parse_ground(data) == (45.5, -320.0, True, 14)
    assert parse_ground(b"\x00" * 10) is None
    assert parse_ground(struct.pack("<ddii", float("nan"), 0.0, 0, 0)) is None
    assert parse_ground(struct.pack("<ddii", 0.0, 0.0, 0, 4)) == (0.0, 0.0, False, 4)
