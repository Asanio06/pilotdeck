"""Client SimConnect minimal (Windows, ctypes, lecture seule) — 100 % optionnel.

Lit auprès de Microsoft Flight Simulator :
  * ``CAMERA STATE``  — pour savoir si la vue est dans le cockpit (2) ;
  * ``TITLE``         — nom de l'avion ;
  * évènement ``Pause`` — sim en pause.

Sert à l'auto-pause : hors cockpit (menus, world map, drone, extérieur…) le suivi est mis
en pause, ce qui évite la « sphère qui tourne ». Aucune donnée n'est écrite dans le sim.

Si ``SimConnect.dll`` est introuvable (SDK non installé), le client reste inactif :
``available == False`` et l'application fonctionne exactement comme avant.
"""

from __future__ import annotations

import math
import os
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Optional

# --- constantes (SimConnect.h) ------------------------------------------------
RECV_ID_EXCEPTION = 1
RECV_ID_OPEN = 2
RECV_ID_QUIT = 3
RECV_ID_EVENT = 4
RECV_ID_SIMOBJECT_DATA = 8
RECV_ID_SIMOBJECT_DATA_BYTYPE = 9

DATATYPE_INT32 = 1
DATATYPE_FLOAT64 = 4
DATATYPE_STRING256 = 9
PERIOD_ONCE = 1
PERIOD_SIM_FRAME = 3
PERIOD_SECOND = 4
CONFIGINDEX_LOCAL = 0xFFFFFFFF

DEF_CAMERA = 1
DEF_TITLE = 2
DEF_ACCEL = 3
DEF_STALL = 4
DEF_GROUND = 5
REQ_CAMERA = 1
REQ_TITLE = 2
REQ_ACCEL = 3
REQ_STALL = 4
REQ_GROUND = 5
EVENT_PAUSE = 1

#: valeur de ``CAMERA STATE`` quand la vue est dans le cockpit (docs MSFS)
CAMERA_STATE_COCKPIT = 2

_HDR = struct.Struct("<III")          # dwSize, dwVersion, dwID
_OBJ = struct.Struct("<7I")           # ... dwRequestID, dwObjectID, dwDefineID, flags, entry, outof, count
_EVT = struct.Struct("<4I")           # uGroupID, uEventID, dwData, dwFlags


def parse_dispatch(buf: bytes) -> dict:
    """Décode un paquet ``SIMCONNECT_RECV`` (testable hors Windows)."""
    if len(buf) < _HDR.size:
        return {"id": -1}
    _size, _version, rid = _HDR.unpack_from(buf, 0)
    if rid in (RECV_ID_SIMOBJECT_DATA, RECV_ID_SIMOBJECT_DATA_BYTYPE) and len(buf) >= 40:
        req, _obj, define, _flags, _entry, _outof, count = _OBJ.unpack_from(buf, 12)
        return {"id": rid, "request_id": req, "define_id": define, "count": count,
                "data": bytes(buf[40:])}
    if rid == RECV_ID_EVENT and len(buf) >= _EVT.size + 12:
        group, event_id, data, flags = _EVT.unpack_from(buf, 12)
        return {"id": rid, "event_id": event_id, "data": data, "flags": flags,
                "group_id": group}
    if rid == RECV_ID_EXCEPTION and len(buf) >= 24:
        exc, send_id, index = struct.unpack_from("<3I", buf, 12)
        return {"id": rid, "exception": exc, "send_id": send_id, "index": index}
    return {"id": rid}


def parse_camera_state(data: bytes) -> Optional[int]:
    if len(data) < 4:
        return None
    return int.from_bytes(data[:4], "little", signed=True)


def parse_title(data: bytes) -> str:
    return data.split(b"\x00", 1)[0].decode("utf-8", "replace").strip()


def parse_accel(data: bytes) -> Optional[tuple[float, float, float]]:
    """ACCELERATION BODY X/Y/Z : trois doubles (G) little-endian."""
    if len(data) < 24:
        return None
    ax, ay, az = struct.unpack_from("<3d", data, 0)
    if not all(math.isfinite(v) for v in (ax, ay, az)):
        return None
    return float(ax), float(ay), float(az)


def parse_stall(data: bytes) -> Optional[bool]:
    """STALL WARNING : entier 32 bits (0/1)."""
    if len(data) < 4:
        return None
    return bool(int.from_bytes(data[:4], "little", signed=True))


def parse_ground(data: bytes) -> Optional[tuple[float, float, bool, int]]:
    """GROUND VELOCITY (d), VERTICAL SPEED (d), SIM ON GROUND (i), SURFACE TYPE (i).

    Ordre choisi pour un empilement sans padding (deux doubles puis deux int32 = 24 octets).
    """
    if len(data) < 24:
        return None
    speed, vs, on_ground, surface = struct.unpack_from("<ddii", data, 0)
    if not (math.isfinite(speed) and math.isfinite(vs)):
        return None
    return float(speed), float(vs), bool(on_ground), int(surface)


def should_auto_pause(autopause: bool, connected: bool, camera_state: Optional[int],
                      sim_paused: bool) -> bool:
    """Politique d'auto-pause (pure, testée).

    * rien si l'option est off ou le sim non connecté ;
    * pause si le sim est en pause ;
    * pause si l'état caméra est connu et différent du cockpit.
    """
    if not autopause or not connected:
        return False
    if sim_paused:
        return True
    return camera_state is not None and camera_state != CAMERA_STATE_COCKPIT


def default_dll_candidates(app_dir: Optional[Path] = None) -> list[Path]:
    """Emplacements habituels de SimConnect.dll (x64)."""
    out: list[Path] = []
    env = os.environ.get("PILOTDECK_SIMCONNECT")
    if env:
        out.append(Path(env))
    sdk = os.environ.get("MSFS_SDK")
    if sdk:
        out.append(Path(sdk) / "SimConnect SDK" / "lib" / "SimConnect.dll")
    for base in (r"C:\MSFS 2024 SDK", r"C:\MSFS SDK", r"C:\Program Files\MSFS 2024 SDK"):
        out.append(Path(base) / "SimConnect SDK" / "lib" / "SimConnect.dll")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        out.append(Path(local) / "PilotDeck" / "SimConnect.dll")
    if app_dir is not None:
        out.append(Path(app_dir) / "SimConnect.dll")
    for steam in (r"C:\Program Files (x86)\Steam\steamapps\common",
                  r"C:\Program Files\Steam\steamapps\common",
                  r"D:\SteamLibrary\steamapps\common"):
        out.append(Path(steam) / "MicrosoftFlightSimulator2024" / "SimConnect.dll")
        out.append(Path(steam) / "Microsoft Flight Simulator 2024" / "SimConnect.dll")
    return out


class SimConnectClient:
    """Thread de lecture SimConnect avec reconnexion automatique et état partagé."""

    def __init__(self, dll_path: Optional[str] = None, app_dir: Optional[Path] = None):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._dll_path = Path(dll_path) if dll_path else None
        self._app_dir = app_dir
        self._dll = None
        self._ctypes = None
        self._handle: Optional[int] = None
        self._last_msg = 0.0
        self._state = {
            "connected": False,
            "camera_state": None,
            "sim_paused": False,
            "title": "",
            "accel": None,
            "stall": False,
            "ground_speed": 0.0,
            "vertical_speed": 0.0,
            "on_ground": False,
            "surface_type": -1,
            "error": "",
            "dll": "",
            "available": False,
        }

    # ------------------------------------------------------------------ état
    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._state)

    def _set(self, **kw) -> None:
        with self._lock:
            self._state.update(kw)

    # ------------------------------------------------------------- cycle de vie
    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="PilotDeckSimConnect")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
        self._close()

    # ------------------------------------------------------------------ interne
    def _resolve_dll(self) -> Optional[Path]:
        cands: list[Path] = []
        if self._dll_path is not None:
            cands.append(self._dll_path)
        cands.extend(default_dll_candidates(self._app_dir))
        for c in cands:
            try:
                if c and c.is_file():
                    return c
            except OSError:
                continue
        return None

    def _load(self) -> bool:
        if os.name != "nt":
            self._set(error="SimConnect : disponible sous Windows uniquement")
            return False
        path = self._resolve_dll()
        if path is None:
            self._set(error="SimConnect.dll introuvable (SDK MSFS non installé ?)")
            return False
        try:
            import ctypes

            dll = ctypes.WinDLL(str(path))
            vp = ctypes.c_void_p
            dll.SimConnect_Open.argtypes = [ctypes.POINTER(vp), ctypes.c_char_p, vp,
                                            ctypes.c_uint32, vp, ctypes.c_uint32]
            dll.SimConnect_Open.restype = ctypes.c_long
            dll.SimConnect_Close.argtypes = [vp]
            dll.SimConnect_Close.restype = ctypes.c_long
            dll.SimConnect_AddToDataDefinition.argtypes = [vp, ctypes.c_uint32, ctypes.c_char_p,
                                                           ctypes.c_char_p, ctypes.c_uint32,
                                                           ctypes.c_float, ctypes.c_uint32]
            dll.SimConnect_AddToDataDefinition.restype = ctypes.c_long
            dll.SimConnect_SubscribeToSystemEvent.argtypes = [vp, ctypes.c_uint32,
                                                              ctypes.c_char_p]
            dll.SimConnect_SubscribeToSystemEvent.restype = ctypes.c_long
            dll.SimConnect_RequestDataOnSimObject.argtypes = [vp, ctypes.c_uint32, ctypes.c_uint32,
                                                              ctypes.c_uint32, ctypes.c_uint32,
                                                              ctypes.c_uint32, ctypes.c_uint32,
                                                              ctypes.c_uint32, ctypes.c_uint32]
            dll.SimConnect_RequestDataOnSimObject.restype = ctypes.c_long
            dll.SimConnect_GetNextDispatch.argtypes = [vp, ctypes.POINTER(vp),
                                                       ctypes.POINTER(ctypes.c_uint32)]
            dll.SimConnect_GetNextDispatch.restype = ctypes.c_long
            self._dll = dll
            self._ctypes = ctypes
            self._set(dll=str(path), available=True)
            return True
        except Exception as exc:  # pragma: no cover - Windows
            self._set(error=f"chargement SimConnect.dll : {exc}", available=False)
            return False

    def _open(self) -> bool:  # pragma: no cover - Windows
        ct = self._ctypes
        if self._dll is None or ct is None:
            return False
        h = ct.c_void_p()
        hr = self._dll.SimConnect_Open(ct.byref(h), b"PilotDeck", None, 0, None,
                                       CONFIGINDEX_LOCAL)
        if (hr & 0xFFFFFFFF) != 0 or not h.value:
            self._set(connected=False, error=f"SimConnect_Open : 0x{hr & 0xFFFFFFFF:08X}")
            return False
        self._handle = h.value
        err = ""
        hr = self._dll.SimConnect_AddToDataDefinition(
            h, DEF_CAMERA, b"CAMERA STATE", b"Enum", DATATYPE_INT32, 0.0, 0)
        if (hr & 0xFFFFFFFF) != 0:
            err = f"AddToDataDefinition CAMERA STATE : 0x{hr & 0xFFFFFFFF:08X}"
        hr = self._dll.SimConnect_AddToDataDefinition(
            h, DEF_TITLE, b"TITLE", None, DATATYPE_STRING256, 0.0, 0)
        if (hr & 0xFFFFFFFF) != 0 and not err:
            err = f"AddToDataDefinition TITLE : 0x{hr & 0xFFFFFFFF:08X}"
        hr = self._dll.SimConnect_SubscribeToSystemEvent(h, EVENT_PAUSE, b"Pause")
        if (hr & 0xFFFFFFFF) != 0 and not err:
            err = f"SubscribeToSystemEvent Pause : 0x{hr & 0xFFFFFFFF:08X}"
        hr = self._dll.SimConnect_RequestDataOnSimObject(
            h, REQ_CAMERA, DEF_CAMERA, 0, PERIOD_SECOND, 0, 0, 0, 0)
        if (hr & 0xFFFFFFFF) != 0 and not err:
            err = f"RequestDataOnSimObject CAMERA : 0x{hr & 0xFFFFFFFF:08X}"
        hr = self._dll.SimConnect_RequestDataOnSimObject(
            h, REQ_TITLE, DEF_TITLE, 0, PERIOD_SECOND, 0, 0, 0, 0)
        if (hr & 0xFFFFFFFF) != 0 and not err:
            err = f"RequestDataOnSimObject TITLE : 0x{hr & 0xFFFFFFFF:08X}"
        # Accélérations du corps (G) + alerte de décrochage — pour les effets physiques (#5).
        # Unité « G Force » : si le sim la refuse, on note l'erreur et les effets restent à zéro.
        acc_ok = True
        for var in (b"ACCELERATION BODY X", b"ACCELERATION BODY Y", b"ACCELERATION BODY Z"):
            hr = self._dll.SimConnect_AddToDataDefinition(
                h, DEF_ACCEL, var, b"G Force", DATATYPE_FLOAT64, 0.0, 0)
            if (hr & 0xFFFFFFFF) != 0:
                acc_ok = False
        if acc_ok:
            hr = self._dll.SimConnect_RequestDataOnSimObject(
                h, REQ_ACCEL, DEF_ACCEL, 0, PERIOD_SIM_FRAME, 0, 0, 0, 0)
            if (hr & 0xFFFFFFFF) != 0 and not err:
                err = f"RequestDataOnSimObject ACCEL : 0x{hr & 0xFFFFFFFF:08X}"
        elif not err:
            err = "AddToDataDefinition ACCELERATION BODY : refusé"
        hr = self._dll.SimConnect_AddToDataDefinition(
            h, DEF_STALL, b"STALL WARNING", b"Bool", DATATYPE_INT32, 0.0, 0)
        if (hr & 0xFFFFFFFF) == 0:
            hr = self._dll.SimConnect_RequestDataOnSimObject(
                h, REQ_STALL, DEF_STALL, 0, PERIOD_SIM_FRAME, 0, 0, 0, 0)
        # Sol : vitesse sol, vitesse verticale, contact, type de surface (ordre sans padding).
        gr_ok = True
        for var, unit, dtype in (
                (b"GROUND VELOCITY", b"Knots", DATATYPE_FLOAT64),
                (b"VERTICAL SPEED", b"Feet per minute", DATATYPE_FLOAT64),
                (b"SIM ON GROUND", b"Bool", DATATYPE_INT32),
                (b"SURFACE TYPE", b"Enum", DATATYPE_INT32)):
            hr = self._dll.SimConnect_AddToDataDefinition(h, DEF_GROUND, var, unit, dtype,
                                                          0.0, 0)
            if (hr & 0xFFFFFFFF) != 0:
                gr_ok = False
        if gr_ok:
            hr = self._dll.SimConnect_RequestDataOnSimObject(
                h, REQ_GROUND, DEF_GROUND, 0, PERIOD_SIM_FRAME, 0, 0, 0, 0)
            if (hr & 0xFFFFFFFF) != 0 and not err:
                err = f"RequestDataOnSimObject GROUND : 0x{hr & 0xFFFFFFFF:08X}"
        elif not err:
            err = "AddToDataDefinition GROUND : refusé"
        self._last_msg = time.monotonic()
        self._set(connected=True, error=err, camera_state=None, sim_paused=False,
                  accel=None, stall=False, ground_speed=0.0, vertical_speed=0.0,
                  on_ground=False, surface_type=-1)
        return True

    def _close(self) -> None:  # pragma: no cover - Windows
        if self._handle is not None and self._dll is not None and self._ctypes is not None:
            try:
                self._dll.SimConnect_Close(self._ctypes.c_void_p(self._handle))
            except Exception:
                pass
        self._handle = None
        self._set(connected=False)

    def _handle_msg(self, buf: bytes) -> None:  # pragma: no cover - Windows
        self._last_msg = time.monotonic()
        msg = parse_dispatch(buf)
        rid = msg.get("id")
        if rid in (RECV_ID_SIMOBJECT_DATA, RECV_ID_SIMOBJECT_DATA_BYTYPE):
            data = msg.get("data", b"")
            if msg.get("request_id") == REQ_CAMERA:
                cam = parse_camera_state(data)
                if cam is not None:
                    self._set(camera_state=cam)
            elif msg.get("request_id") == REQ_TITLE:
                self._set(title=parse_title(data))
            elif msg.get("request_id") == REQ_ACCEL:
                acc = parse_accel(data)
                if acc is not None:
                    self._set(accel=acc)
            elif msg.get("request_id") == REQ_STALL:
                st = parse_stall(data)
                if st is not None:
                    self._set(stall=bool(st))
            elif msg.get("request_id") == REQ_GROUND:
                gr = parse_ground(data)
                if gr is not None:
                    self._set(ground_speed=gr[0], vertical_speed=gr[1],
                              on_ground=gr[2], surface_type=gr[3])
        elif rid == RECV_ID_EVENT:
            if msg.get("event_id") == EVENT_PAUSE:
                self._set(sim_paused=bool(msg.get("data", 0)))
        elif rid == RECV_ID_QUIT:
            self._close()
        elif rid == RECV_ID_EXCEPTION:
            self._set(error=f"SimConnect exception {msg.get('exception')} "
                            f"(send {msg.get('send_id')})")

    def _pump(self) -> None:  # pragma: no cover - Windows
        ct = self._ctypes
        assert ct is not None and self._dll is not None
        got = False
        for _ in range(64):
            pdata = ct.c_void_p()
            cb = ct.c_uint32(0)
            hr = self._dll.SimConnect_GetNextDispatch(
                ct.c_void_p(self._handle), ct.byref(pdata), ct.byref(cb))
            if (hr & 0xFFFFFFFF) != 0 or not pdata.value or cb.value == 0:
                break
            got = True
            self._handle_msg(ct.string_at(pdata.value, cb.value))
            if self._handle is None:
                return
        if not got:
            time.sleep(0.005)
        # rien reçu depuis trop longtemps → le sim a dû se fermer : on réessaie
        if self._handle is not None and time.monotonic() - self._last_msg > 8.0:
            self._close()

    def _run(self) -> None:  # pragma: no cover - Windows
        while not self._stop.is_set():
            if self._dll is None:
                if not self._load():
                    self._stop.wait(5.0)
                    continue
            if self._handle is None:
                if not self._open():
                    self._stop.wait(2.5)
                    continue
            try:
                self._pump()
            except Exception as exc:  # pragma: no cover
                self._set(error=f"SimConnect : {exc}")
                self._close()
                self._stop.wait(2.0)


__all__ = [
    "SimConnectClient", "parse_dispatch", "parse_camera_state", "parse_title",
    "parse_accel", "parse_stall", "parse_ground", "should_auto_pause",
    "default_dll_candidates", "CAMERA_STATE_COCKPIT",
]
