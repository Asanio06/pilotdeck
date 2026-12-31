"""exe.xml MSFS : ajout/retrait idempotent du bloc PilotDeck."""

from pathlib import Path

from pilotdeck import msfs_exe

SAMPLE = """<?xml version="1.0" encoding="Windows-1252"?>
<SimBase.Document Type="Launch" version="1,0">
  <Descr>Launch</Descr>
  <Filename>exe.xml</Filename>
  <Disabled>False</Disabled>
  <Launch.ManualLoad>False</Launch.ManualLoad>
  <Launch.Addon>
    <Name>AutreOutil</Name>
    <Disabled>False</Disabled>
    <Path>C:\\Other\\tool.exe</Path>
  </Launch.Addon>
</SimBase.Document>
"""


def _xml(tmp_path: Path) -> Path:
    p = tmp_path / "exe.xml"
    p.write_bytes(SAMPLE.encode("cp1252"))
    return p


def test_enable_then_disable_roundtrip(tmp_path):
    p = _xml(tmp_path)
    assert msfs_exe.is_enabled(p) is False
    ok, _msg = msfs_exe.enable(p, path_exe=r"C:\Apps\PilotDeck.exe", args="")
    assert ok is True
    assert msfs_exe.is_enabled(p) is True
    txt = p.read_text(encoding="cp1252")
    assert "PilotDeck" in txt and "AutreOutil" in txt          # bloc existant préservé
    assert txt.count("<Launch.Addon>") == 2
    # idempotent : réactiver ne duplique pas le bloc
    ok, _ = msfs_exe.enable(p, path_exe=r"C:\Apps\PilotDeck.exe", args="")
    assert ok is True
    assert p.read_text(encoding="cp1252").count("<Launch.Addon>") == 2
    assert (tmp_path / "exe.xml.pilotdeck.bak").exists()
    # disable retire uniquement notre bloc
    ok, _ = msfs_exe.disable(p)
    assert ok is True
    assert msfs_exe.is_enabled(p) is False
    assert "AutreOutil" in p.read_text(encoding="cp1252")


def test_enable_refuses_unknown_xml(tmp_path):
    p = tmp_path / "exe.xml"
    p.write_text("<foo></foo>", encoding="utf-8")
    ok, msg = msfs_exe.enable(p, path_exe=r"C:\x\PilotDeck.exe", args="")
    assert ok is False and "SimBase" in msg
    assert p.read_text(encoding="utf-8") == "<foo></foo>"


def test_launch_command_uses_pythonw_when_not_frozen(tmp_path, monkeypatch):
    pw = tmp_path / "pythonw.exe"
    pw.write_bytes(b"")
    py = tmp_path / "python.exe"
    py.write_bytes(b"")
    monkeypatch.setattr("sys.executable", str(py))
    path, args = msfs_exe.launch_command()
    assert path.endswith("pythonw.exe") and args == "-m pilotdeck"
