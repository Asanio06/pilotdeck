"""Journal fichier (rotation simple) + mode verbeux."""

from pilotdeck import log as jlog


def test_log_writes_and_verbose_switch(monkeypatch, tmp_path):
    monkeypatch.setattr("pilotdeck.config.config_dir", lambda: tmp_path)
    jlog.set_verbose(False)
    jlog.log("évènement normal")
    jlog.log("détail caché", verbose=True)
    txt = jlog.log_path().read_text(encoding="utf-8")
    assert "évènement normal" in txt and "détail caché" not in txt
    jlog.set_verbose(True)
    jlog.log("détail visible", verbose=True)
    txt = jlog.log_path().read_text(encoding="utf-8")
    assert "détail visible" in txt
    assert jlog.tail(1).strip().endswith("détail visible")
    jlog.set_verbose(False)


def test_log_rotates_when_big(monkeypatch, tmp_path):
    monkeypatch.setattr("pilotdeck.config.config_dir", lambda: tmp_path)
    p = jlog.log_path(); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x" * (jlog._MAX_BYTES + 10), encoding="utf-8")
    jlog.log("après rotation")
    txt = p.read_text(encoding="utf-8")
    assert "après rotation" in txt and len(txt) < 1000
