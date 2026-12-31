"""Démarrage automatique avec MSFS 2024 : bloc ``<Launch.Addon>`` « PilotDeck » dans exe.xml.

MSFS lit ``exe.xml`` à son lancement pour démarrer des programmes externes :
  * Store : ``%LOCALAPPDATA%\\Packages\\Microsoft.Limitless_8wekyb3d8bbwe\\LocalCache\\exe.xml``
  * Steam : ``%APPDATA%\\Microsoft Flight Simulator 2024\\exe.xml``

On n'écrit QUE notre bloc : sauvegarde unique ``exe.xml.pilotdeck.bak``, suppression du bloc
précédent avant réinsertion (idempotent), XML relu avant écriture, encodage d'origine
conservé (cp1252/utf-8) et retour arrière si le XML produit est invalide.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

BLOCK_NAME = "PilotDeck"

_BLOCK_RE = re.compile(
    r"[ \t]*<Launch\.Addon>\s*<Name>\s*" + BLOCK_NAME + r"\s*</Name>.*?</Launch\.Addon>[ \t]*\r?\n?",
    re.DOTALL,
)
_DECL_RE = re.compile(r'encoding\s*=\s*"([^"]+)"')


def exe_xml_candidates() -> list[Path]:
    out: list[Path] = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        out.append(Path(local) / "Packages" / "Microsoft.Limitless_8wekyb3d8bbwe" /
                   "LocalCache" / "exe.xml")
    appdata = os.environ.get("APPDATA")
    if appdata:
        out.append(Path(appdata) / "Microsoft Flight Simulator 2024" / "exe.xml")
    return out


def find_exe_xml() -> Path | None:
    for p in exe_xml_candidates():
        try:
            if p.is_file():
                return p
        except OSError:
            continue
    return None


def launch_command() -> tuple[str, str] | None:
    """(chemin, ligne de commande) à mettre dans exe.xml, ou None si impossible.

    * exe gelé (PyInstaller) : ``PilotDeck.exe`` sans argument ;
    * bundle portable / venv : ``pythonw.exe -m pilotdeck`` (le ``._pth`` du bundle
      résout le paquet depuis le dossier de l'exe, quel que soit le cwd).
    """
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return str(exe), ""
    name = exe.name.lower()
    if name.startswith("python"):
        pw = exe.with_name("pythonw.exe")
        if pw.exists():
            exe = pw
        return str(exe), "-m pilotdeck"
    return None


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "replace")


def _write_text(path: Path, text: str) -> None:
    """Écrit en conservant l'encodage d'origine si possible (cp1252 sinon utf-8)."""
    decl = _DECL_RE.search(text)
    enc = (decl.group(1) if decl else "utf-8").lower()
    if enc in ("windows-1252", "cp1252", "iso-8859-1", "latin-1"):
        try:
            path.write_bytes(text.encode("cp1252", errors="strict"))
            return
        except UnicodeEncodeError:
            pass  # caractères hors cp1252 → bascule utf-8 + déclaration corrigée
    if decl and "utf" not in enc:
        text = _DECL_RE.sub('encoding="utf-8"', text, count=1)
    path.write_bytes(text.encode("utf-8"))


def _xml_escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def is_enabled(xml_path: Path) -> bool:
    try:
        text = _read_text(xml_path)
    except OSError:
        return False
    m = _BLOCK_RE.search(text)
    if not m:
        return False
    block = m.group(0)
    # un <Disabled>true</Disabled> dans NOTRE bloc = désactivé
    return "<Disabled>true</Disabled>" not in block


def enable(xml_path: Path, path_exe: str | None = None, args: str | None = None) -> tuple[bool, str]:
    try:
        text = _read_text(xml_path)
    except OSError as exc:
        return False, f"lecture de exe.xml impossible : {exc}"

    if path_exe is None:
        cmd = launch_command()
        if cmd is None:
            return False, ("démarrage auto indisponible : lance PilotDeck.exe "
                           "(l'archive portable n'expose pas d'exécutable)")
        path_exe, cmd_args = cmd
        args = cmd_args if args is None else args

    backup = xml_path.with_name(xml_path.name + ".pilotdeck.bak")
    try:
        if not backup.exists():
            shutil.copyfile(xml_path, backup)
    except OSError:
        pass

    block = (
        "  <Launch.Addon>\n"
        f"    <Name>{BLOCK_NAME}</Name>\n"
        "    <Disabled>False</Disabled>\n"
        f"    <Path>{_xml_escape(str(path_exe))}</Path>\n"
        f"    <CommandLine>{_xml_escape(args or '')}</CommandLine>\n"
        "  </Launch.Addon>\n"
    )
    base = _BLOCK_RE.sub("", text)
    idx = base.lower().rfind("</simbase.document>")
    if idx < 0:
        return False, "exe.xml inattendu : balise </SimBase.Document> absente"
    head = base[:idx]
    if head and not head.endswith("\n"):
        head += "\n"
    new_text = head + block + base[idx:]
    try:
        ET.fromstring(new_text.encode("utf-8"))
    except Exception as exc:
        return False, f"exe.xml invalide après édition ({exc}) — fichier non modifié"
    try:
        _write_text(xml_path, new_text)
    except OSError as exc:
        return False, f"écriture de exe.xml impossible : {exc}"
    return True, f"démarrage auto activé ({xml_path})"


def disable(xml_path: Path) -> tuple[bool, str]:
    try:
        text = _read_text(xml_path)
    except OSError as exc:
        return False, f"lecture de exe.xml impossible : {exc}"
    new_text = _BLOCK_RE.sub("", text)
    if new_text == text:
        return True, "déjà absent"
    try:
        _write_text(xml_path, new_text)
    except OSError as exc:
        return False, f"écriture de exe.xml impossible : {exc}"
    return True, "démarrage auto retiré"


__all__ = ["exe_xml_candidates", "find_exe_xml", "launch_command", "is_enabled",
           "enable", "disable", "BLOCK_NAME"]
