"""Hook NPClient : possède la clé registre qui dit à MSFS où trouver NPClient64.dll.

Règles :
  * sauvegarde de la valeur précédente avant la première écriture ;
  * écriture de NOTRE dossier (bridge/) au démarrage ;
  * restauration de la valeur précédente à la sortie propre ;
  * idempotent : si la clé pointe déjà sur nous (après un crash), on ne
    réécrase pas la sauvegarde.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from ..config import Settings

NPCLIENT_SUBKEY = r"Software\NaturalPoint\NATURALPOINT\NPClient Location"
FREETRACK_SUBKEY = r"Software\Freetrack\FreetrackClient"


class HookManager:
    def __init__(self, bridge_dir: Path, settings: Settings):
        self.bridge_dir = Path(bridge_dir)
        self.settings = settings
        self._installed = False
        self._saved_this_run = False

    # ------------------------------------------------------------------ utils
    @staticmethod
    def _norm(p: str | None) -> str:
        if not p:
            return ""
        return str(p).replace("\\", "/").rstrip("/").lower()

    def _ours(self) -> str:
        return self._norm(str(self.bridge_dir))

    # ------------------------------------------------------------------- win
    def _read(self) -> str | None:
        if os.name != "nt":
            return None
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NPCLIENT_SUBKEY) as key:
                value, _ = winreg.QueryValueEx(key, "Path")
                return str(value)
        except OSError:
            return None

    def _write(self, value: str | None) -> None:
        if os.name != "nt":
            return
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, NPCLIENT_SUBKEY, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            if value is None:
                try:
                    winreg.DeleteValue(key, "Path")
                except OSError:
                    pass
            else:
                winreg.SetValueEx(key, "Path", 0, winreg.REG_SZ, value)

    # ------------------------------------------------------------------- API
    def current_path(self) -> str | None:
        return self._read()

    def is_ours(self) -> bool:
        return self._norm(self._read()) == self._ours()

    def install(self) -> None:
        """Pointe NPClient Location vers notre dossier bridge/."""
        if os.name != "nt":
            self._installed = True
            return
        current = self._read()
        if current is not None and self._norm(current) != self._ours():
            # première fois : on mémorise ce qu'il y avait avant (pour restauration)
            self.settings.hook_previous = current
            self.settings.hook_previous_existed = True
        elif current is None and self.settings.hook_previous is None:
            self.settings.hook_previous_existed = False
        target = str(self.bridge_dir).replace("\\", "/")
        if not target.endswith("/"):
            target += "/"
        self._write(target)
        self._installed = True
        self._saved_this_run = True

    def restore(self) -> None:
        """Restaure la valeur précédente (ou retire la valeur Path)."""
        if os.name != "nt" or not self._installed:
            return
        try:
            if self.settings.hook_previous_existed and self.settings.hook_previous:
                self._write(self.settings.hook_previous)
            else:
                self._write(None)
        except OSError:
            pass

    # ------------------------------------------------------- dossier bridge
    def ensure_bridge_dir(self, source_dir: Path) -> Path:
        """Copie NPClient64.dll / NPClient.dll dans %LOCALAPPDATA%\\PilotDeck\\bridge."""
        base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else None
        if base:
            dst = Path(base) / "PilotDeck" / "bridge"
        else:  # tests / Linux
            dst = self.bridge_dir
        dst.mkdir(parents=True, exist_ok=True)
        src = Path(source_dir)
        for name in ("NPClient64.dll", "NPClient.dll"):
            s = src / name
            d = dst / name
            if s.exists() and (not d.exists() or s.stat().st_size != d.stat().st_size):
                try:
                    shutil.copyfile(s, d)
                except OSError:
                    pass
        self.bridge_dir = dst
        return dst


__all__ = ["HookManager", "NPCLIENT_SUBKEY", "FREETRACK_SUBKEY"]
