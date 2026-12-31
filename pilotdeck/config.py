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
    deadzone_deg: float = 0.4        # zone morte radiale soustractive (0,4° ≈ 1° de vue à gain 2,6)
    sensitivity: float = 2.6         # gain yaw (pitch = 0.8x)
    amplitude: float = 1.0           # multiplicateur de débattement global (tous les axes)
    still_hold: bool = False         # lissage renforcé au repos « doux » (opt-in, défaut OFF)

    # avancés
    roll_gain: float = 0.8
    trans_gain: float = 1.0
    expo: float = 0.0                 # courbe douce autour du centre (0..0.9)
    eye_gain: float = 0.0             # suivi du regard (yeux) : degrés ajoutés au débattement max (0 = off)
    infer_gpu: bool = False           # tente le delegate GPU MediaPipe (repli CPU automatique)
    physics_gain: float = 0.0         # effets physiques G/turbulence/buffet (0 = off, 1 = nominal)
    ground_gain: float = 0.0          # roulement piste + toucher (vibrations, 0 = off)
    gyro_enabled: bool = False        # gyroscope USB série (#17) : prédiction haute fréquence
    gyro_port: str = ""               # ex. "COM3"
    gyro_baud: int = 115200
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
    schema: int = 2                  # version du format (migrations)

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
            s = cls(**clean)
        except TypeError:
            return cls()
        if "schema" not in data:
            s.schema = 0        # fichier antérieur au versionnage : migration à appliquer
        # migration 1 (fluidité 0.11) : zone morte 1,5° par défaut → 0,4° (le centre collait)
        if int(getattr(s, "schema", 0) or 0) < 1:
            try:
                if abs(float(s.deadzone_deg) - 1.5) < 1e-6:
                    s.deadzone_deg = 0.4
            except (TypeError, ValueError):
                s.deadzone_deg = 0.4
            profs = getattr(s, "profiles", None)
            if isinstance(profs, dict):
                for prof in profs.values():
                    if not isinstance(prof, dict):
                        continue
                    try:
                        if abs(float(prof.get("deadzone_deg", -1.0)) - 1.5) < 1e-6:
                            prof["deadzone_deg"] = 0.4
                    except (TypeError, ValueError):
                        pass
            s.schema = 1
        # migration 2 (0.22) : le verrouillage au repos « sec » activé par défaut en 0.19–0.21
        # était jugé non naturel (la vue semblait se figer) → désactivé par défaut, variante douce
        if int(getattr(s, "schema", 0) or 0) < 2:
            s.still_hold = False
            s.schema = 2
        return s


__all__ = ["Settings", "config_dir", "config_path"]
