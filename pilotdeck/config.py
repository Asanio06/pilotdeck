"""Réglages persistants (JSON dans %APPDATA%/PilotDeck ou ~/.config/pilotdeck)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


APP_DIR_NAME = "PilotDeck"


def config_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_DIR_NAME


def config_path() -> Path:
    return config_dir() / "settings.json"


@dataclass
class Settings:
    # caméra
    camera_index: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    camera_fps: int = 60

    # réglages « simples »
    smoothing: float = 40.0          # 0..100 (réactif -> lisse)
    deadzone_deg: float = 1.5
    sensitivity: float = 2.6         # gain yaw (pitch = 0.8x)

    # avancés
    roll_gain: float = 0.8
    trans_gain: float = 1.0
    expo: float = 0.0                 # courbe douce autour du centre (0..0.9)
    eye_gain: float = 0.0             # suivi du regard (yeux) : degrés ajoutés au débattement max (0 = off)
    curves: dict = field(default_factory=dict)   # {axe: [y@25%, y@50%, y@75%]} — vide = linéaire
    invert_yaw: bool = False
    invert_pitch: bool = False
    invert_roll: bool = False
    invert_x: bool = False
    invert_y: bool = False
    invert_z: bool = False

    # hotkeys (noms de touches F1..F12, etc.)
    hotkey_recenter: str = "F9"
    hotkey_pause: str = "F10"

    # sortie de pose : "trackir" (défaut), "udp" (opentrack/MotionDeck) ou "both"
    output_mode: str = "trackir"
    udp_host: str = "127.0.0.1"
    udp_port: int = 4242

    # intégration simulateur (optionnelle, SimConnect)
    autopause: bool = True           # pause auto hors cockpit / sim en pause
    simconnect_dll: str = ""         # chemin explicite vers SimConnect.dll

    # profils par avion (clé = TITLE SimConnect) — mémorisés automatiquement
    profiles: dict = field(default_factory=dict)
    active_aircraft: str = ""

    # boutons joystick [joy_id, bouton] (optionnels, winmm)
    joy_recenter: list | None = None
    joy_pause: list | None = None

    # divers
    wizard_done: bool = False
    neutral: list[float] | None = None

    # hook NPClient (mémoire de restauration)
    hook_previous: str | None = None
    hook_previous_existed: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    def save(self, path: Path | None = None) -> None:
        target = Path(path) if path else config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(target)

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        target = Path(path) if path else config_path()
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return cls()
        except (OSError, ValueError):
            return cls()
        known = {f.name for f in fields(cls)}
        clean = {k: v for k, v in data.items() if k in known}
        try:
            return cls(**clean)
        except TypeError:
            return cls()


__all__ = ["Settings", "config_dir", "config_path"]
