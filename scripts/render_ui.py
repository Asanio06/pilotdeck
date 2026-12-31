"""Rendu hors écran de l'UI avec un moteur factice — sert à vérifier le design (dev)."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from PySide6.QtWidgets import QApplication

from pilotdeck.config import Settings
from pilotdeck.ui.main_window import MainWindow
from pilotdeck.ui.theme import build_qss


class FakeCamera:
    def __init__(self):
        self.img = cv2.imread("assets/sample/portrait.jpg")
        self.img = cv2.resize(self.img, (1280, 720))
        import numpy as _np
        # flou volontaire : la capture de doc ne doit pas exhiber le portrait d'exemple
        self.img = cv2.GaussianBlur(self.img, (0, 0), 14)

    def status(self):
        return {"opened": True, "error": "", "width": 1280, "height": 720, "fps": 60.0,
                "backend": "DirectShow", "fps_measured": 59.4}

    def latest(self):
        class F: pass
        f = F(); f.image = self.img; f.seq = 1; f.ts = 0.0
        return f


class FakePipeline:
    def update_settings(self, s): pass


class FakeEngine:
    def __init__(self, settings):
        self.settings = settings
        self.camera = FakeCamera()
        self.pipeline = FakePipeline()
        self.state = dict(state="tracking", has_face=True,
                          out=(24.6, -7.3, 3.1, 12.0, -4.0, 18.0), rel=(9.4, -3.4, 3.1, 12.0, -4.0, 18.0),
                          jitter=0.04, inference_ms=6.2, fps_proc=59.0, latency_ms=14.0, paused=False,
                          manual_paused=False, auto_paused=False,
                          sim={"connected": True, "camera_state": 2, "sim_paused": False,
                               "title": "Cessna 172 Skyhawk", "error": "", "dll": "",
                               "available": True},
                          box=(0.36, 0.18, 0.66, 0.62),
                          profile={"title": "Cessna 172 Skyhawk", "applied": True, "stamp": 1},
                          writer="freetrack", bridge_ok=True, error="")
    def snapshot(self):
        return dict(self.state)
    def request_recenter(self): pass
    def request_toggle_pause(self): pass
    def switch_camera(self, i): pass


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(build_qss())
    settings = Settings(wizard_done=True)
    eng = FakeEngine(settings)
    win = MainWindow(eng, settings)
    win.show()
    import time
    for _ in range(20):
        app.processEvents()
        win._tick()
        time.sleep(0.02)
    out = "/tmp/pilotdeck_ui.png"
    win.grab().save(out)
    print("saved", out)

    # fenêtre « réglages avancés »
    win._open_advanced()
    app.processEvents()
    win.adv_dialog.grab().save("/tmp/pilotdeck_adv.png")
    win.adv_dialog.close()
    app.processEvents()

    # éditeur de courbes (avec une courbe douce pour l'illustration)
    settings.curves = {"yaw": [0.08, 0.5, 0.92]}
    win._open_curves()
    app.processEvents()
    win.curve_dialog.grab().save("/tmp/pilotdeck_curves.png")
    win.curve_dialog.close()
    settings.curves = {}
    app.processEvents()

    # wizard pages
    win.show_wizard()
    app.processEvents()
    win.grab().save("/tmp/pilotdeck_wiz1.png")
    win._wizard.stack.setCurrentIndex(1)
    win._wizard._update_nav()
    app.processEvents()
    win._wizard._update_light()
    app.processEvents()
    win.grab().save("/tmp/pilotdeck_wiz2.png")
    win._wizard.stack.setCurrentIndex(2)
    win._wizard._update_nav()
    app.processEvents()
    win.grab().save("/tmp/pilotdeck_wiz3.png")
    print("wizard saved")


if __name__ == "__main__":
    main()
