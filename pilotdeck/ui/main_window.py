"""Fenêtre principale, assistant de premier lancement, diagnostic, point d'entrée GUI."""

from __future__ import annotations

import contextlib
import io
import sys
from functools import partial
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__
from ..config import Settings
from ..core.mapping import IDENTITY5 as CURVE_IDENTITY5
from ..joystick import ButtonWatcher, format_binding, joy_count
from ..profiles import PROFILE_FIELDS, snapshot as profile_snapshot
from ..resources import bridge_source_dir, icon_path, model_path
from .theme import COLORS, build_qss
from .widgets import (CameraPreview, Card, CurveCanvas, GradientRoot, HeadDial, HotkeyRow,
                      LogoMark, SliderRow, StatusChip, ToggleCell, make_font, make_label)


# --------------------------------------------------------------------------- main
class MainWindow(GradientRoot):
    def __init__(self, engine, settings: Settings):
        super().__init__()
        self.engine = engine
        self.settings = settings
        self.setWindowTitle("PilotDeck — head tracking pour MSFS")
        self.resize(1180, 820)
        self.setMinimumSize(1100, 780)
        self._wizard: SetupWizard | None = None
        self.hotkey_manager = None
        self.adv_dialog: AdvancedDialog | None = None
        self.curve_dialog: CurveEditorDialog | None = None
        self._tick_n = 0
        self._profile_stamp = 0

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(350)
        self._save_timer.timeout.connect(self._save_settings)

        self._build_ui()

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 18, 26, 12)
        root.setSpacing(14)

        # ---- en-tête
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(LogoMark(44))
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_col.addWidget(make_label("PILOTDECK", size=20, weight=700, spacing=3.2))
        title_col.addWidget(make_label("HEAD TRACKING POUR MSFS 2020 / 2024", size=10,
                                       weight=600, color=COLORS["FAINT"], spacing=1.6))
        head.addLayout(title_col)
        head.addStretch(1)
        self.chip_bridge = StatusChip("TrackIR : …", COLORS["AMBER"])
        self.chip_cam = StatusChip("Caméra : …", COLORS["AMBER"])
        self.chip_sim = StatusChip("Sim : —", COLORS["MUTED"])
        head.addWidget(self.chip_bridge)
        head.addWidget(self.chip_cam)
        head.addWidget(self.chip_sim)
        root.addLayout(head)

        # ---- corps
        body = QHBoxLayout()
        body.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(16)
        right = QVBoxLayout()
        right.setSpacing(16)
        body.addLayout(left, 56)
        body.addLayout(right, 44)
        root.addLayout(body, 1)

        # ================= colonne gauche : pose + caméra
        pose_card = Card("Pose")
        self.chip_state = StatusChip("Démarrage…", COLORS["MUTED"])
        pose_card.add_header_widget(self.chip_state)

        pose_row = QHBoxLayout()
        pose_row.setSpacing(14)
        self.dial = HeadDial()
        self.dial.setFixedSize(252, 252)
        self.dial.deadzone_deg = float(self.settings.deadzone_deg)
        pose_row.addWidget(self.dial)

        nums = QVBoxLayout()
        nums.setSpacing(10)
        big_row = QHBoxLayout()
        big_row.setSpacing(22)
        self.v_yaw, box = self._big_block("YAW")
        big_row.addWidget(box)
        self.v_pitch, box = self._big_block("PITCH")
        big_row.addWidget(box)
        self.v_roll, box = self._big_block("ROLL")
        big_row.addWidget(box)
        big_row.addStretch(1)
        nums.addLayout(big_row)
        small_row = QHBoxLayout()
        small_row.setSpacing(18)
        self.v_x, box = self._small_block("X")
        small_row.addWidget(box)
        self.v_y, box = self._small_block("Y")
        small_row.addWidget(box)
        self.v_z, box = self._small_block("Z")
        small_row.addWidget(box)
        small_row.addStretch(1)
        nums.addLayout(small_row)
        self.lbl_rel = make_label("Tête : lacet +0.0° · tangage +0.0° · roulis +0.0°", size=12,
                                  color=COLORS["MUTED"], mono=True)
        nums.addWidget(self.lbl_rel)
        nums.addStretch(1)
        self.lbl_stats = make_label("Jitter —  ·  Inférence —  ·  — ips", size=11,
                                    color=COLORS["FAINT"], mono=True)
        nums.addWidget(self.lbl_stats)
        pose_row.addLayout(nums, 1)
        pose_card.add_layout(pose_row)
        left.addWidget(pose_card)

        cam_card = Card("Caméra")
        self.lbl_cam_info = make_label("—", size=11, color=COLORS["FAINT"], mono=True)
        cam_card.add_header_widget(self.lbl_cam_info)
        self.preview = CameraPreview()
        self.preview.setMinimumHeight(190)
        cam_card.add(self.preview, 1)
        left.addWidget(cam_card, 1)

        # ================= colonne droite : réglages
        quick = Card("Réglages rapides")
        s = self.settings
        self.sl_sens = SliderRow("Sensibilité", 1.0, 4.0, s.sensitivity, 0.1,
                                 fmt="{:.1f}×", hint="Amplitude du regard (lacet, tangage)")
        self.sl_fluid = SliderRow("Fluidité", 0, 100, s.smoothing, 1,
                                  fmt="{:.0f} %", hint="Lissage du mouvement — plus haut, plus calme")
        self.sl_dead = SliderRow("Zone morte", 0, 8, s.deadzone_deg, 0.1,
                                 fmt="{:.1f}°", hint="Ignore les micro-mouvements autour du centre")
        quick.add(self.sl_sens)
        quick.add(self.sl_fluid)
        quick.add(self.sl_dead)
        self.lbl_profile = make_label("Profil avion : —", size=11, color=COLORS["FAINT"])
        self.lbl_profile.setToolTip(
            "Les réglages sont mémorisés par avion dès que SimConnect donne le titre de l'avion.")
        quick.add(self.lbl_profile)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        self.btn_recenter = QPushButton("⟲  Recentrer  (F9)")
        self.btn_recenter.setObjectName("primary")
        self.btn_recenter.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pause = QPushButton("⏸  Pause  (F10)")
        self.btn_pause.setObjectName("ghost")
        self.btn_pause.setCursor(Qt.CursorShape.PointingHandCursor)
        btns.addWidget(self.btn_recenter, 1)
        btns.addWidget(self.btn_pause, 1)
        quick.add_layout(btns)
        right.addWidget(quick)

        keys = Card("Raccourcis")
        self.key_recenter = HotkeyRow("Recentrer", s.hotkey_recenter)
        self.key_pause = HotkeyRow("Pause / reprise", s.hotkey_pause)
        self.key_recenter.clicked.connect(lambda: self._capture_key("recenter"))
        self.key_pause.clicked.connect(lambda: self._capture_key("pause"))
        keys.add(self.key_recenter)
        keys.add(self.key_pause)
        self.joy_recenter = HotkeyRow("Recentrer · manette", format_binding(s.joy_recenter))
        self.joy_pause = HotkeyRow("Pause · manette", format_binding(s.joy_pause))
        self.joy_recenter.clicked.connect(lambda: self._capture_joy("recenter"))
        self.joy_pause.clicked.connect(lambda: self._capture_joy("pause"))
        keys.add(self.joy_recenter)
        keys.add(self.joy_pause)
        khint = make_label(
            "Cliquez sur une touche pour la changer (F1–F12, Inser, Fin, Page↑↓, Pause). "
            "Manette : cliquer puis appuyer sur un bouton. Actifs même dans MSFS.",
            size=12, color=COLORS["FAINT"])
        khint.setWordWrap(True)
        keys.add(khint)
        right.addWidget(keys, 1)

        # ---- pied
        foot = QHBoxLayout()
        foot.setSpacing(10)
        foot.addWidget(make_label("F9 recentrer   ·   F10 pause — actifs même dans MSFS",
                                  size=11, color=COLORS["FAINT"]))
        self.lbl_error = make_label("", size=11, weight=600, color=COLORS["RED"])
        self.lbl_error.setVisible(False)
        foot.addWidget(self.lbl_error)
        foot.addStretch(1)
        self.btn_advanced = QPushButton("Réglages avancés…")
        self.btn_advanced.setObjectName("link")
        self.btn_advanced.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_advanced.clicked.connect(self._open_advanced)
        foot.addWidget(self.btn_advanced)
        self.btn_diag = QPushButton("Diagnostic")
        self.btn_diag.setObjectName("link")
        self.btn_diag.setCursor(Qt.CursorShape.PointingHandCursor)
        foot.addWidget(self.btn_diag)
        foot.addWidget(make_label(f"v{__version__}", size=11, color=COLORS["FAINT"], mono=True))
        root.addLayout(foot)

        # ---- signaux
        self.sl_sens.valueChanged.connect(self._on_sens)
        self.sl_fluid.valueChanged.connect(self._on_fluid)
        self.sl_dead.valueChanged.connect(self._on_dead)
        self.btn_recenter.clicked.connect(self.engine.request_recenter)
        self.btn_pause.clicked.connect(self.engine.request_toggle_pause)
        self.btn_diag.clicked.connect(self._open_diag)

    # ---------------------------------------------------------------- helpers
    def _big_block(self, name: str):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(make_label(name, size=11, weight=600, color=COLORS["MUTED"], spacing=1.6))
        val = make_label("+0.0°", size=27, weight=700, mono=True)
        v.addWidget(val)
        return val, box

    def _small_block(self, name: str):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(make_label(name, size=11, weight=600, color=COLORS["MUTED"], spacing=1.6))
        val = make_label("+0 mm", size=15, weight=600, mono=True)
        v.addWidget(val)
        return val, box

    # ----------------------------------------------------------------- signaux
    def _schedule_save(self) -> None:
        self._save_timer.start()

    def _save_settings(self) -> None:
        try:
            self.settings.save()
        except OSError:
            pass

    def _on_sens(self, value: float) -> None:
        self.settings.sensitivity = float(value)
        self.engine.pipeline.update_settings(self.settings)
        self._schedule_save()

    def _on_fluid(self, value: float) -> None:
        self.settings.smoothing = float(value)
        self.engine.pipeline.update_settings(self.settings)
        self._schedule_save()

    def _on_expo(self, value: float) -> None:
        self.settings.expo = float(value) / 100.0
        self._schedule_save()

    def _on_autopause(self, checked: bool) -> None:
        self.settings.autopause = bool(checked)
        self._schedule_save()

    def _on_dead(self, value: float) -> None:
        self.settings.deadzone_deg = float(value)
        self.dial.deadzone_deg = float(value)
        self.dial.update()
        self._schedule_save()

    def _on_trans(self, value: float) -> None:
        self.settings.trans_gain = float(value)
        self._schedule_save()

    def _on_amplitude(self, value: float) -> None:
        self.settings.amplitude = float(value)
        self._schedule_save()

    def _on_still_hold(self, checked: bool) -> None:
        self.settings.still_hold = bool(checked)
        try:
            self.engine.pipeline.update_settings(self.settings)
        except Exception:
            pass
        self._schedule_save()
        try:
            from ..log import log
            log(f"lissage renforcé au repos : {'activé (doux)' if checked else 'désactivé'}")
        except Exception:
            pass

    def _on_invert(self, key: str, checked: bool) -> None:
        setattr(self.settings, f"invert_{key}", bool(checked))
        self._schedule_save()

    # ---------------------------------------------------------- raccourcis
    def _hotkey_button(self, action: str) -> HotkeyRow:
        return self.key_recenter if action == "recenter" else self.key_pause

    def _apply_hotkeys(self) -> None:
        if self.hotkey_manager is not None:
            self.hotkey_manager.update({
                "recenter": str(self.settings.hotkey_recenter),
                "pause": str(self.settings.hotkey_pause),
            })

    def _capture_key(self, action: str) -> None:
        attr = f"hotkey_{action}"
        current = str(getattr(self.settings, attr))
        title = "Recentrer" if action == "recenter" else "Pause / reprise"
        dlg = KeyCaptureDialog(self, title, current)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.key:
            return
        key = dlg.key
        other_action = "pause" if action == "recenter" else "recenter"
        other_attr = f"hotkey_{other_action}"
        if str(getattr(self.settings, other_attr)) == key:
            setattr(self.settings, other_attr, current)   # échange les deux touches
            self._hotkey_button(other_action).set_key(current)
        setattr(self.settings, attr, key)
        self._hotkey_button(action).set_key(key)
        self._schedule_save()
        self._apply_hotkeys()

    # ------------------------------------------------------- boutons joystick
    def _joy_row(self, action: str) -> HotkeyRow:
        return self.joy_recenter if action == "recenter" else self.joy_pause

    def _capture_joy(self, action: str) -> None:
        label = "Recentrer" if action == "recenter" else "Pause / reprise"
        dlg = JoyCaptureDialog(self, label)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        attr = f"joy_{action}"
        if dlg.cleared:
            setattr(self.settings, attr, None)
        elif dlg.binding is not None:
            setattr(self.settings, attr, [int(dlg.binding[0]), int(dlg.binding[1])])
        self._joy_row(action).set_key(format_binding(getattr(self.settings, attr)))
        self._schedule_save()

    def _refresh_controls(self) -> None:
        """Réaligne les widgets sur les réglages (après changement de profil avion)."""
        s = self.settings
        self.sl_sens.set_value(s.sensitivity)
        self.sl_fluid.set_value(s.smoothing)
        self.sl_dead.set_value(s.deadzone_deg)
        if self.adv_dialog is not None:
            self.adv_dialog.refresh()
        if self.curve_dialog is not None:
            self.curve_dialog._load_axis()
        self.dial.deadzone_deg = float(s.deadzone_deg)
        self.dial.update()

    def _reset_profile_fields(self, confirm: bool = True) -> None:
        """Remet les réglages de suivi aux valeurs d'usine (caméra, touches, Sim inchangés)."""
        if confirm:
            from PySide6.QtWidgets import QMessageBox
            r = QMessageBox.question(
                self, "PilotDeck",
                "Réinitialiser les réglages de suivi aux valeurs d'usine ?\n"
                "(sensibilité, fluidité, zone morte, gains, expo, inversions — "
                "le profil de l'avion actif est réécrit.)")
            if r != QMessageBox.StandardButton.Yes:
                return
        defaults = Settings()
        for k in PROFILE_FIELDS:
            setattr(self.settings, k, getattr(defaults, k))
        title = str(getattr(self.settings, "active_aircraft", "") or "")
        if title and isinstance(getattr(self.settings, "profiles", None), dict):
            self.settings.profiles[title] = profile_snapshot(self.settings)
        self._refresh_controls()
        self._schedule_save()

    def _on_output_mode(self, _index: int) -> None:
        dlg = self.adv_dialog
        if dlg is None:
            return
        self.settings.output_mode = str(dlg.combo_out.currentData() or "trackir")
        self._schedule_save()

    def _on_eye(self, checked: bool) -> None:
        self.settings.eye_gain = 12.0 if checked else 0.0
        self._schedule_save()
        try:
            from ..log import log
            log(f"suivi du regard : {'activé' if checked else 'désactivé'}")
        except Exception:
            pass

    def _on_physics(self, checked: bool) -> None:
        self.settings.physics_gain = 1.0 if checked else 0.0
        self._schedule_save()
        try:
            from ..log import log
            log(f"effets physiques : {'activés (gain 1.0)' if checked else 'désactivés'}")
        except Exception:
            pass

    def _on_ground(self, checked: bool) -> None:
        self.settings.ground_gain = 1.0 if checked else 0.0
        self._schedule_save()
        try:
            from ..log import log
            log(f"roulement & toucher : {'activés (gain 1.0)' if checked else 'désactivés'}")
        except Exception:
            pass

    def _sync_autostart_toggle(self) -> None:
        dlg = self.adv_dialog
        if dlg is None:
            return
        sw = dlg.tgl_autostart.switch
        sw.blockSignals(True)
        sw.setChecked(_autostart_enabled())
        sw.blockSignals(False)

    def _on_autostart(self, checked: bool) -> None:
        from PySide6.QtWidgets import QMessageBox
        from ..msfs_exe import disable, enable, find_exe_xml
        xml = find_exe_xml()
        if xml is None:
            QMessageBox.information(
                self, "PilotDeck",
                "exe.xml de MSFS 2024 introuvable.\nLancez MSFS au moins une fois "
                "(version Store ou Steam) pour qu'il crée ce fichier.")
            self._sync_autostart_toggle()
            return
        ok, msg = enable(xml) if checked else disable(xml)
        if not ok:
            QMessageBox.warning(self, "PilotDeck", msg)
        self._sync_autostart_toggle()

    def _export_profiles(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from ..profiles import export_profiles
        path, _ = QFileDialog.getSaveFileName(self, "Exporter les profils",
                                              "pilotdeck-profils.json", "JSON (*.json)")
        if not path:
            return
        try:
            Path(path).write_text(export_profiles(self.settings), encoding="utf-8")
        except Exception as exc:
            QMessageBox.warning(self, "PilotDeck", f"Export impossible : {exc}")
            return
        n = len(self.settings.profiles or {})
        QMessageBox.information(self, "PilotDeck", f"{n} profil(s) exporté(s).")

    def _import_profiles(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from ..profiles import import_profiles
        path, _ = QFileDialog.getOpenFileName(self, "Importer des profils", "",
                                              "JSON (*.json)")
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8")
        except Exception as exc:
            QMessageBox.warning(self, "PilotDeck", f"Lecture impossible : {exc}")
            return
        n, err = import_profiles(self.settings, text)
        if err:
            QMessageBox.warning(self, "PilotDeck", f"Import refusé : {err}")
            return
        self._refresh_controls()
        self._schedule_save()
        QMessageBox.information(self, "PilotDeck", f"{n} profil(s) importé(s).")

    def _apply_preset(self, name: str) -> None:
        from ..presets import apply_preset
        if apply_preset(self.settings, name):
            self._refresh_controls()
            self._schedule_save()
            try:
                from ..log import log
                log(f"preset appliqué : {name}")
            except Exception:
                pass

    def _open_advanced(self) -> None:
        if self.adv_dialog is None:
            self.adv_dialog = AdvancedDialog(self)
        self.adv_dialog.show()
        self.adv_dialog.raise_()
        self.adv_dialog.activateWindow()

    def _open_curves(self) -> None:
        if self.curve_dialog is None:
            self.curve_dialog = CurveEditorDialog(self)
        self.curve_dialog._load_axis()
        self.curve_dialog.show()
        self.curve_dialog.raise_()
        self.curve_dialog.activateWindow()

    def on_hotkey(self, action: str) -> None:
        if action == "recenter":
            self.engine.request_recenter()
        elif action == "pause":
            self.engine.request_toggle_pause()

    # -------------------------------------------------------------------- tick
    def _tick(self) -> None:
        self._tick_n += 1
        # fenêtre cachée ou minimisée (jeu au premier plan) : on ne peint rien — zéro CPU
        # consommé par l'aperçu, place au thread de tracking
        if not self.isVisible() or self.isMinimized():
            return
        snap = self.engine.snapshot()
        yaw, pitch, roll, x, y, z = snap["out"]

        self.v_yaw.setText(f"{yaw:+.1f}°")
        self.v_pitch.setText(f"{pitch:+.1f}°")
        self.v_roll.setText(f"{roll:+.1f}°")
        self.v_x.setText(f"{x:+.0f} mm")
        self.v_y.setText(f"{y:+.0f} mm")
        self.v_z.setText(f"{z:+.0f} mm")
        rel = snap["rel"]
        self.lbl_rel.setText(
            f"Écart au neutre : lacet {rel[0]:+.1f}° · tangage {rel[1]:+.1f}°")

        st = snap["state"]
        tracking = st == "tracking"
        self.dial.set_pose(yaw, pitch, roll, tracking)

        if st == "tracking":
            self.chip_state.set_state("Visage détecté", COLORS["GREEN"])
        elif st == "uncertain":
            self.chip_state.set_state("Signal faible", COLORS["AMBER"])
        elif st == "lost":
            self.chip_state.set_state("Visage perdu", COLORS["AMBER"])
        elif st == "paused":
            if snap.get("auto_paused") and not snap.get("manual_paused"):
                self.chip_state.set_state("Pause auto (hors cockpit)", COLORS["AMBER"])
            else:
                self.chip_state.set_state("En pause", COLORS["AMBER"])
        elif st == "error":
            self.chip_state.set_state("Erreur", COLORS["RED"])
        else:
            self.chip_state.set_state("Démarrage…", COLORS["MUTED"])

        # pause bouton (manuel seulement : l'auto-pause a son propre libellé)
        paused = bool(snap.get("manual_paused", snap["paused"])) or (
            st == "paused" and not snap.get("auto_paused"))
        self.btn_pause.blockSignals(True)
        self.btn_pause.setChecked(paused)
        self.btn_pause.blockSignals(False)
        self.btn_pause.setText("▶  Reprendre  (F10)" if paused else "⏸  Pause  (F10)")

        # bridge + caméra
        if snap["bridge_ok"]:
            self.chip_bridge.set_state("TrackIR : actif", COLORS["GREEN"])
        else:
            self.chip_bridge.set_state("TrackIR : inactif", COLORS["AMBER"])

        cam = self.engine.camera.status()
        if cam.get("opened"):
            self.chip_cam.set_state(
                f"Caméra {cam['width']}×{cam['height']} · {cam['fps_measured']:.0f} ips",
                COLORS["GREEN"])
            self.lbl_cam_info.setText(
                f"{cam['width']}×{cam['height']} · {cam['backend']}")
        else:
            self.chip_cam.set_state("Caméra : absente", COLORS["RED"])
            self.lbl_cam_info.setText(cam.get("error") or "—")

        self.lbl_stats.setText(
            f"Jitter {snap['jitter']:.2f}°  ·  Inf {snap['inference_ms']:.1f} ms"
            f"  ·  {snap['fps_proc']:.0f} ips  ·  Lat {float(snap.get('latency_ms', 0.0)):.0f} ms")

        prof = snap.get("profile") or {}
        stamp = int(prof.get("stamp") or 0)
        if stamp != self._profile_stamp:
            self._profile_stamp = stamp
            self._refresh_controls()
        pt = str(prof.get("title") or "")
        self.lbl_profile.setText(f"Profil avion : {pt}" if pt else "Profil avion : —")
        self.preview.set_box(snap.get("box"))

        simp = snap.get("sim") or {}
        if simp.get("connected"):
            camst = simp.get("camera_state")
            if camst == 2:
                self.chip_sim.set_state("Sim : cockpit", COLORS["GREEN"])
            elif camst is None:
                self.chip_sim.set_state("Sim : connecté", COLORS["GREEN"])
            else:
                self.chip_sim.set_state("Sim : hors cockpit", COLORS["AMBER"])
            tip = str(simp.get("title") or "MSFS")
            if simp.get("sim_paused"):
                tip += " · sim en pause"
            self.chip_sim.setToolTip(tip)
        else:
            self.chip_sim.set_state("Sim : hors ligne", COLORS["MUTED"])
            self.chip_sim.setToolTip(str(simp.get("error") or "SimConnect inactif"))

        err = str(snap.get("error") or "")
        if err:
            self.lbl_error.setText("⚠ " + err[:140])
            self.lbl_error.setVisible(True)
        else:
            self.lbl_error.setVisible(False)

        # aperçu caméra : chaque tick (25 Hz), 720 px de large — seulement si la fenêtre est
        # réellement visible à l'écran. Entièrement recouverte (sim au premier plan, fenêtre
        # inactive), visibleRegion est vide : on saute resize + conversion QImage pour laisser
        # CPU/GIL au tracking. Fenêtre active → jamais sauté (sécurité si le WM ne rapporte pas
        # l'occlusion correctement).
        try:
            covered = (not self.isActiveWindow()) and self.visibleRegion().isEmpty()
        except Exception:
            covered = False
        frame = None if covered else self.engine.camera.latest()
        if frame is not None:
            try:
                import cv2
                h, w = frame.image.shape[:2]
                if w > 720:
                    small = cv2.resize(frame.image, (720, max(1, int(720 * h / w))),
                                       interpolation=cv2.INTER_AREA)
                else:
                    small = frame.image
                self.preview.set_frame_bgr(small)
            except Exception:
                pass

    # ------------------------------------------------------------ wizard / diag
    def show_wizard(self) -> None:
        if self._wizard is None:
            self._wizard = SetupWizard(self, self)
            self._wizard.finished.connect(self._wizard_done)
        self._wizard.setGeometry(self.rect())
        self._wizard.show()
        self._wizard.raise_()

    def _wizard_done(self) -> None:
        if self._wizard is not None:
            self._wizard.hide()
            self._wizard.deleteLater()
            self._wizard = None
        self._schedule_save()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if self._wizard is not None:
            self._wizard.setGeometry(self.rect())

    def _open_diag(self) -> None:
        DiagnosticsDialog(self, cam_status=self.engine.camera.status,
                          status_fn=self.engine.snapshot).exec()

    def closeEvent(self, event):  # noqa: N802
        self._save_settings()
        super().closeEvent(event)


# ------------------------------------------------------------------------- wizard
class SetupWizard(QWidget):
    finished = Signal()

    def __init__(self, parent: QWidget, main: MainWindow):
        super().__init__(parent)
        self.main = main
        self.engine = main.engine
        self.settings = main.settings
        self.setGeometry(parent.rect())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(1)
        line = QHBoxLayout()
        line.addStretch(1)
        self.card = QFrame()
        self.card.setObjectName("card")
        self.card.setFixedSize(800, 570)
        line.addWidget(self.card)
        line.addStretch(1)
        outer.addLayout(line)
        outer.addStretch(1)

        v = QVBoxLayout(self.card)
        v.setContentsMargins(36, 26, 36, 26)
        v.setSpacing(12)

        top = QHBoxLayout()
        self.lbl_step = make_label("ÉTAPE 1 / 3", size=11, weight=700,
                                   color=COLORS["ACCENT"], spacing=2.0)
        top.addWidget(self.lbl_step)
        top.addStretch(1)
        self.btn_skip = QPushButton("Passer")
        self.btn_skip.setObjectName("link")
        self.btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_skip.clicked.connect(self._skip)
        top.addWidget(self.btn_skip)
        v.addLayout(top)

        self.stack = QStackedWidget()
        v.addWidget(self.stack, 1)
        self._build_pages()

        nav = QHBoxLayout()
        self.btn_back = QPushButton("←  Retour")
        self.btn_back.setObjectName("ghost")
        self.btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back.clicked.connect(self._back)
        nav.addWidget(self.btn_back)
        nav.addStretch(1)
        self.btn_next = QPushButton("Continuer  →")
        self.btn_next.setObjectName("primary")
        self.btn_next.setMinimumWidth(210)
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.clicked.connect(self._next)
        nav.addWidget(self.btn_next)
        v.addLayout(nav)

        self._light_timer = QTimer(self)
        self._light_timer.setInterval(160)
        self._light_timer.timeout.connect(self._update_light)
        self._light_timer.start()
        self._update_nav()

    # ------------------------------------------------------------------- pages
    def _build_pages(self) -> None:
        # --- page 0 : caméra
        p0 = QWidget()
        v0 = QVBoxLayout(p0)
        v0.setContentsMargins(0, 6, 0, 0)
        v0.setSpacing(10)
        v0.addWidget(make_label("Bienvenue à bord", size=26, weight=700))
        sub0 = make_label("Trois étapes, trente secondes : votre caméra, votre lumière, "
                          "votre position de vol.", size=13, color=COLORS["MUTED"])
        sub0.setWordWrap(True)
        v0.addWidget(sub0)
        v0.addSpacing(8)
        v0.addWidget(make_label("CAMÉRA", size=11, weight=700, color=COLORS["FAINT"], spacing=1.8))
        self.combo_cam = QComboBox()
        for i in range(4):
            self.combo_cam.addItem(f"Caméra {i}", i)
        self.combo_cam.setCurrentIndex(max(0, min(3, int(self.settings.camera_index))))
        v0.addWidget(self.combo_cam)
        hint0 = make_label(
            "Brio 4K : 1280×720 @ 60 ips est le meilleur compromis (1080p @ 30 ips = plus de latence). "
            "Fermez Discord/Zoom/OBS qui utilisent déjà la caméra.", size=12, color=COLORS["FAINT"])
        hint0.setWordWrap(True)
        v0.addWidget(hint0)
        self.cam_preview = CameraPreview()
        self.cam_preview.setMinimumHeight(200)
        v0.addWidget(self.cam_preview, 1)
        self.stack.addWidget(p0)

        # --- page 1 : lumière
        p1 = QWidget()
        v1 = QVBoxLayout(p1)
        v1.setContentsMargins(0, 6, 0, 0)
        v1.setSpacing(10)
        v1.addWidget(make_label("Vérifiez votre éclairage", size=26, weight=700))
        v1.addWidget(make_label("Une lumière de face (lampe, écran) et pas de fenêtre derrière vous.",
                                size=13, color=COLORS["MUTED"]))
        self.light_preview = CameraPreview()
        self.light_preview.setMinimumHeight(250)
        v1.addWidget(self.light_preview, 1)
        self.light_bar = QProgressBar()
        self.light_bar.setRange(0, 255)
        self.light_bar.setTextVisible(False)
        self.light_bar.setFixedHeight(12)
        v1.addWidget(self.light_bar)
        self.light_lbl = make_label("Analyse de l'image…", size=13, weight=600,
                                    color=COLORS["MUTED"])
        v1.addWidget(self.light_lbl)
        self.stack.addWidget(p1)

        # --- page 2 : position
        p2 = QWidget()
        v2 = QVBoxLayout(p2)
        v2.setContentsMargins(0, 6, 0, 0)
        v2.setSpacing(10)
        v2.addWidget(make_label("Prenez votre position de vol", size=26, weight=700))
        txt2 = make_label(
            "Asseyez-vous comme dans le cockpit : dossier droit, épaules relâchées, "
            "regard au centre de l'écran. Cette position devient le point zéro du suivi.",
            size=13, color=COLORS["MUTED"])
        txt2.setWordWrap(True)
        v2.addWidget(txt2)
        v2.addSpacing(14)
        for line in (
            "Levez la tête → vous regardez au-dessus du tableau de bord.",
            "Tournez la tête à gauche → la vue pivote à gauche.",
            "Penchez-vous → vous vous déplacez dans le cockpit (X/Y/Z).",
        ):
            lbl = make_label("•  " + line, size=13, color=COLORS["TEXT"])
            lbl.setWordWrap(True)
            v2.addWidget(lbl)
        v2.addStretch(1)
        self.stack.addWidget(p2)

    # -------------------------------------------------------------------- nav
    def _update_nav(self) -> None:
        idx = self.stack.currentIndex()
        self.lbl_step.setText(f"ÉTAPE {idx + 1} / 3")
        self.btn_back.setVisible(idx > 0)
        self.btn_next.setText("Calibrer et terminer" if idx == 2 else "Continuer  →")

    def _next(self) -> None:
        idx = self.stack.currentIndex()
        if idx == 0:
            cam_index = int(self.combo_cam.currentData() or 0)
            if cam_index != int(self.settings.camera_index):
                self.settings.camera_index = cam_index
                self.engine.switch_camera(cam_index)
            self.stack.setCurrentIndex(1)
            self._update_nav()
        elif idx == 1:
            self.stack.setCurrentIndex(2)
            self._update_nav()
        else:
            self._finish(calibrate=True)

    def _back(self) -> None:
        idx = self.stack.currentIndex()
        if idx > 0:
            self.stack.setCurrentIndex(idx - 1)
            self._update_nav()

    def _skip(self) -> None:
        self._finish(calibrate=False)

    def _finish(self, calibrate: bool) -> None:
        self.settings.wizard_done = True
        try:
            self.settings.save()
        except OSError:
            pass
        if calibrate:
            self.engine.request_recenter()
        self.finished.emit()

    # ----------------------------------------------------------------- lumière
    def _update_light(self) -> None:
        idx = self.stack.currentIndex()
        if idx not in (0, 1):
            return
        frame = self.engine.camera.latest()
        if idx == 0:
            if frame is not None:
                try:
                    import cv2
                    h, w = frame.image.shape[:2]
                    self.cam_preview.set_frame_bgr(cv2.resize(
                        frame.image, (640, max(1, int(640 * h / w))),
                        interpolation=cv2.INTER_AREA))
                except Exception:
                    pass
            return
        if frame is None:
            self.light_lbl.setText("En attente de la caméra…")
            self.light_lbl.setStyleSheet(f"color: {COLORS['AMBER']};")
            return
        try:
            import cv2
            h, w = frame.image.shape[:2]
            small = cv2.resize(frame.image, (560, max(1, int(560 * h / w))),
                               interpolation=cv2.INTER_AREA)
            self.light_preview.set_frame_bgr(small)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            mean = float(gray.mean())
        except Exception:
            return
        self.light_bar.setValue(int(mean))
        if mean < 62:
            self.light_lbl.setText("Trop sombre — ajoutez une lumière de face")
            self.light_lbl.setStyleSheet(f"color: {COLORS['AMBER']};")
        elif mean > 215:
            self.light_lbl.setText("Trop clair / contre-jour — baissez la lumière ou tournez-vous")
            self.light_lbl.setStyleSheet(f"color: {COLORS['AMBER']};")
        else:
            self.light_lbl.setText("Éclairage : bon ✓")
            self.light_lbl.setStyleSheet(f"color: {COLORS['GREEN']};")

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(28, 22, 12, 168))


# -------------------------------------------------------------------- diagnostic
class DiagnosticsDialog(QDialog):
    def __init__(self, parent=None, cam_status=None, status_fn=None):
        super().__init__(parent)
        self._cam_status = cam_status
        self._status_fn = status_fn
        self.setWindowTitle("Diagnostic PilotDeck")
        self.resize(760, 600)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        v.setSpacing(10)
        v.addWidget(make_label("Diagnostic", size=20, weight=700))
        v.addWidget(make_label("Auto-test : modèle, pipeline, mémoire partagée et pont NPClient.",
                               size=12, color=COLORS["MUTED"]))
        self.edit = QPlainTextEdit()
        self.edit.setReadOnly(True)
        v.addWidget(self.edit, 1)
        row = QHBoxLayout()
        self.btn_copy = QPushButton("Copier")
        self.btn_copy.setObjectName("ghost")
        self.btn_copy.clicked.connect(self._copy)
        self.btn_close = QPushButton("Fermer")
        self.btn_close.setObjectName("primary")
        self.btn_close.clicked.connect(self.accept)
        row.addStretch(1)
        row.addWidget(self.btn_copy)
        row.addWidget(self.btn_close)
        v.addLayout(row)
        QTimer.singleShot(120, self._run)

    def _run(self) -> None:
        self.edit.setPlainText("Auto-test en cours…")
        buf = io.StringIO()
        try:
            from ..selftest import run_selftest
            with contextlib.redirect_stdout(buf):
                rc = run_selftest()
            text = buf.getvalue() + f"\nCode retour : {rc}"
        except Exception as exc:  # pragma: no cover
            text = f"Erreur pendant l'auto-test : {exc!r}"
        if self._cam_status is not None:
            try:
                cam = self._cam_status()
                lines = ["Caméra :",
                         f"  ouverte : {bool(cam.get('opened'))}",
                         f"  format : {cam.get('width')}×{cam.get('height')} "
                         f"({cam.get('backend', '?')})",
                         f"  annoncé : {float(cam.get('fps') or 0):.0f} ips · "
                         f"mesuré à l'ouverture : {float(cam.get('measured_fps') or 0):.0f} ips",
                         f"  mesuré maintenant : {float(cam.get('fps_measured') or 0):.0f} ips"]
                for n in cam.get("notes", []):
                    lines.append("  · " + n)
                text = "\n".join(lines) + "\n\n" + text
            except Exception:
                pass
        if self._status_fn is not None:
            try:
                st = self._status_fn()
                text = (f"Sortie : {float(st.get('write_hz', 120)):.0f} Hz, "
                        f"gigue de cadence ±{float(st.get('pace_jitter_ms', 0.0)):.2f} ms, "
                        f"latence {float(st.get('latency_ms', 0.0)):.0f} ms, "
                        f"écriture « {st.get('writer')} »\n") + text
                stages = st.get("stages") or {}

                def _tri(key: str) -> str:
                    d = stages.get(key) if isinstance(stages, dict) else None
                    if not isinstance(d, dict):
                        return "—"
                    return (f"{float(d.get('p50', 0.0)):.1f}/{float(d.get('p95', 0.0)):.1f}"
                            f"/{float(d.get('p99', 0.0)):.1f}")

                text = ("Latences ms p50/p95/p99 — attente image " + _tri("age") +
                        " · inférence [" + str(st.get("infer_backend") or "cpu") + "] " +
                        _tri("infer") + " · pipeline " + _tri("pipe") +
                        " · âge écriture " + _tri("write_age") + "\n\n") + text
            except Exception:
                pass
        try:
            from ..log import tail as _log_tail
            jt = _log_tail(40)
            if jt:
                text += "\n\nJournal (40 dernières lignes) :\n" + jt
        except Exception:
            pass
        self.edit.setPlainText(text)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.edit.toPlainText())


class AdvancedDialog(QDialog):
    """Réglages avancés : inversions, gains, expo, auto-pause (fenêtre à part)."""

    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self._win = win
        s = win.settings
        self.setWindowTitle("PilotDeck — réglages avancés")
        self.setModal(False)
        self.resize(700, 950)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 16)
        v.setSpacing(10)
        v.addWidget(make_label("Réglages avancés", size=18, weight=700))
        from ..presets import PRESETS
        prow0 = QHBoxLayout()
        prow0.setSpacing(8)
        prow0.addWidget(make_label("Preset :", size=12, weight=600, color=COLORS["MUTED"]))
        for pname in PRESETS:
            b = QPushButton(pname)
            b.setObjectName("ghost")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip("Applique les réglages « feeling » du preset (inversions conservées)")
            b.clicked.connect(partial(win._apply_preset, pname))
            prow0.addWidget(b)
        prow0.addStretch(1)
        v.addLayout(prow0)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        keys = [("yaw", "Inverser Yaw"), ("pitch", "Inverser Pitch"),
                ("roll", "Inverser Roll"), ("x", "Inverser X"),
                ("y", "Inverser Y"), ("z", "Inverser Z")]
        self.toggles: dict[str, ToggleCell] = {}
        for i, (key, label) in enumerate(keys):
            cell = ToggleCell(label, bool(getattr(s, f"invert_{key}")))
            self.toggles[key] = cell
            grid.addWidget(cell, i // 3, i % 3)
            cell.toggled.connect(partial(win._on_invert, key))
        for col in range(3):
            grid.setColumnStretch(col, 1)
        v.addLayout(grid)
        self.sl_trans = SliderRow("Gain translation", 0.2, 2.5, s.trans_gain, 0.1,
                                  fmt="{:.1f}×", hint="Avant/arrière, gauche/droite, haut/bas")
        self.sl_trans.valueChanged.connect(win._on_trans)
        v.addWidget(self.sl_trans)
        self.sl_expo = SliderRow("Expo (douceur)", 0, 80, s.expo * 100.0, 5, fmt="{:.0f} %",
                                 hint="Courbe plus douce autour du centre (0 % = linéaire)")
        self.sl_expo.valueChanged.connect(win._on_expo)
        v.addWidget(self.sl_expo)
        self.sl_amp = SliderRow(
            "Amplitude (×)", 0.5, 3.0, float(getattr(s, "amplitude", 1.0) or 1.0), 0.05,
            fmt="{:.2f}×",
            hint="Multiplie le débattement de tous les axes (coins du poste : 1,4–2,0 en A320)")
        self.sl_amp.valueChanged.connect(win._on_amplitude)
        v.addWidget(self.sl_amp)
        self.tgl_hold = ToggleCell("Lissage renforcé au repos (doux)",
                                   bool(getattr(s, "still_hold", False)))
        self.tgl_hold.setToolTip(
            "Option (désactivée par défaut, comportement d'origine) : quand la tête s'arrête, "
            "la sortie suit avec un lissage très doux (τ 0,30 s) au lieu du seul One-Euro — le "
            "tremblement résiduel devient invisible, sans gel ni à-coup ; le mouvement reste "
            "immédiat dès qu'on repart (petit retard de veille rattrapé en douceur, τ 0,06 s).")
        self.tgl_hold.toggled.connect(win._on_still_hold)
        v.addWidget(self.tgl_hold)
        self.tgl_autopause = ToggleCell("Pause auto hors cockpit",
                                        bool(getattr(s, "autopause", True)))
        self.tgl_autopause.setToolTip(
            "Met le suivi en pause dès que MSFS quitte la vue cockpit "
            "(menus, carte du monde, vue extérieure, drone…). Nécessite SimConnect.")
        self.tgl_autopause.toggled.connect(win._on_autopause)
        v.addWidget(self.tgl_autopause)
        ahint = make_label("Pause le suivi hors vue cockpit via MSFS (SimConnect). "
                           "Sans SimConnect : réglage ignoré.", size=11, color=COLORS["FAINT"])
        ahint.setWordWrap(True)
        v.addWidget(ahint)
        self.tgl_eye = ToggleCell("Suivi du regard (yeux)", bool(s.eye_gain > 0.0))
        self.tgl_eye.setToolTip("Ajoute un petit débattement yaw/pitch quand les yeux bougent "
                                "(iris MediaPipe) : vise les instruments sans tourner la tête. "
                                "Gain fixe ~12°.")
        self.tgl_eye.toggled.connect(win._on_eye)
        v.addWidget(self.tgl_eye)
        self.tgl_physics = ToggleCell("Effets physiques (G, vibrations)",
                                      float(getattr(s, "physics_gain", 0.0) or 0.0) > 0.0)
        self.tgl_physics.setToolTip(
            "Ajoute à la pose les accélérations lues dans MSFS (SimConnect) : inertie en G "
            "latéral/longitudinal/vertical, turbulence (composante rapide), buffet de "
            "décrochage. Nécessite SimConnect ; décalages bornés (30 mm / 3°).")
        self.tgl_physics.toggled.connect(win._on_physics)
        v.addWidget(self.tgl_physics)
        self.tgl_ground = ToggleCell("Roulement piste & toucher",
                                     float(getattr(s, "ground_gain", 0.0) or 0.0) > 0.0)
        self.tgl_ground.setToolTip(
            "Vibration au roulage (amplitude selon la vitesse et la surface : béton/asphalte "
            "lisses, herbe/gravier rugueux, glace lisse) + impulsion amortie au toucher "
            "d'atterrissage (selon la vitesse verticale). Nécessite SimConnect.")
        self.tgl_ground.toggled.connect(win._on_ground)
        v.addWidget(self.tgl_ground)
        self.tgl_autostart = ToggleCell("Lancer avec MSFS (exe.xml)", _autostart_enabled())
        self.tgl_autostart.setToolTip(
            "Ajoute un bloc PilotDeck dans exe.xml (MSFS Store/Steam) : MSFS démarrera "
            "PilotDeck en même temps que lui. Nécessite l'exécutable Windows.")
        self.tgl_autostart.toggled.connect(win._on_autostart)
        v.addWidget(self.tgl_autostart)
        crow = QHBoxLayout()
        btn_curves = QPushButton("Courbes par axe…")
        btn_curves.setObjectName("ghost")
        btn_curves.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_curves.setToolTip("Ouvrir l'éditeur de courbes de réponse (3 points par axe)")
        btn_curves.clicked.connect(win._open_curves)
        crow.addWidget(btn_curves)
        crow.addStretch(1)
        v.addLayout(crow)
        orow = QHBoxLayout()
        orow.setSpacing(8)
        orow.addWidget(make_label("Sortie :", size=12, weight=600, color=COLORS["MUTED"]))
        self.combo_out = QComboBox()
        for okey, olabel in (("trackir", "TrackIR (MSFS)"),
                             ("udp", "UDP opentrack (MotionDeck)"),
                             ("both", "Les deux")):
            self.combo_out.addItem(olabel, okey)
        self.combo_out.setCurrentIndex(max(0, self.combo_out.findData(
            str(getattr(s, "output_mode", "trackir") or "trackir"))))
        self.combo_out.currentIndexChanged.connect(win._on_output_mode)
        orow.addWidget(self.combo_out, 1)
        v.addLayout(orow)
        ohint = make_label(
            "UDP = 127.0.0.1:4242 (format opentrack « UDP over network »). En mode UDP seul, "
            "PilotDeck n'écrit plus TrackIR et ne touche pas au registre NPClient. "
            "Pris en compte au prochain démarrage.", size=11, color=COLORS["FAINT"])
        ohint.setWordWrap(True)
        v.addWidget(ohint)
        prow = QHBoxLayout()
        prow.setSpacing(8)
        btn_exp = QPushButton("Exporter les profils…")
        btn_exp.setObjectName("ghost")
        btn_exp.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_exp.clicked.connect(win._export_profiles)
        btn_imp = QPushButton("Importer des profils…")
        btn_imp.setObjectName("ghost")
        btn_imp.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_imp.clicked.connect(win._import_profiles)
        prow.addWidget(btn_exp)
        prow.addWidget(btn_imp)
        prow.addStretch(1)
        v.addLayout(prow)
        v.addStretch(1)
        row = QHBoxLayout()
        reset_btn = QPushButton("Réinitialiser les réglages")
        reset_btn.setObjectName("ghost")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(win._reset_profile_fields)
        row.addWidget(reset_btn)
        row.addStretch(1)
        btn = QPushButton("Fermer")
        btn.setObjectName("ghost")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self.close)
        row.addWidget(btn)
        v.addLayout(row)
        # miroirs (scripts, rafraîchissement de profil)
        win.toggles = self.toggles
        win.sl_trans = self.sl_trans
        win.sl_expo = self.sl_expo
        win.sl_amp = self.sl_amp
        win.tgl_autopause = self.tgl_autopause
        win.tgl_autostart = self.tgl_autostart

    def refresh(self) -> None:
        s = self._win.settings
        self.sl_trans.set_value(s.trans_gain)
        self.sl_expo.set_value(s.expo * 100.0)
        self.sl_amp.set_value(float(getattr(s, "amplitude", 1.0) or 1.0))
        self.tgl_hold.switch.blockSignals(True)
        self.tgl_hold.switch.setChecked(bool(getattr(s, "still_hold", False)))
        self.tgl_hold.switch.blockSignals(False)
        for key, cell in self.toggles.items():
            cell.switch.blockSignals(True)
            cell.switch.setChecked(bool(getattr(s, f"invert_{key}")))
            cell.switch.blockSignals(False)
        self.tgl_autopause.switch.blockSignals(True)
        self.tgl_autopause.switch.setChecked(bool(getattr(s, "autopause", True)))
        self.tgl_autopause.switch.blockSignals(False)
        self.tgl_eye.switch.blockSignals(True)
        self.tgl_eye.switch.setChecked(bool(float(getattr(s, "eye_gain", 0.0) or 0.0) > 0.0))
        self.tgl_eye.switch.blockSignals(False)
        self.tgl_physics.switch.blockSignals(True)
        self.tgl_physics.switch.setChecked(
            bool(float(getattr(s, "physics_gain", 0.0) or 0.0) > 0.0))
        self.tgl_physics.switch.blockSignals(False)
        self.tgl_ground.switch.blockSignals(True)
        self.tgl_ground.switch.setChecked(
            bool(float(getattr(s, "ground_gain", 0.0) or 0.0) > 0.0))
        self.tgl_ground.switch.blockSignals(False)
        self.combo_out.blockSignals(True)
        self.combo_out.setCurrentIndex(max(0, self.combo_out.findData(
            str(getattr(s, "output_mode", "trackir") or "trackir"))))
        self.combo_out.blockSignals(False)




class CurveEditorDialog(QDialog):
    """Éditeur de courbes de réponse par axe (3 points draggables, 0/25/50/75/100 %)."""

    AXES = (("yaw", "Yaw"), ("pitch", "Pitch"), ("roll", "Roll"),
            ("x", "X (avant/arrière)"), ("y", "Y (côté)"), ("z", "Z (haut/bas)"))

    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self._win = win
        self.setWindowTitle("PilotDeck — courbes par axe")
        self.setModal(False)
        self.resize(520, 560)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 16)
        v.setSpacing(10)
        v.addWidget(make_label("Courbes par axe", size=18, weight=700))
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(make_label("Axe :", size=12, weight=600, color=COLORS["MUTED"]))
        self.combo = QComboBox()
        for key, label in self.AXES:
            self.combo.addItem(label, key)
        row.addWidget(self.combo, 1)
        v.addLayout(row)
        self.canvas = CurveCanvas()
        v.addWidget(self.canvas, 1)
        hint = make_label(
            "Glissez les 5 points (17 / 33 / 50 / 67 / 83 % de la plage) : plus la courbe monte "
            "tôt, plus l'axe réagit fort autour du centre. La diagonale pointillée = linéaire "
            "(par défaut). Plage de la courbe : 0–50° de lacet (35° tangage, 30° roulis, 80 mm) ; "
            "au-delà, réponse linéaire.", size=11, color=COLORS["FAINT"])
        hint.setWordWrap(True)
        v.addWidget(hint)
        row2 = QHBoxLayout()
        reset_btn = QPushButton("Réinitialiser cet axe")
        reset_btn.setObjectName("ghost")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_axis)
        close_btn = QPushButton("Fermer")
        close_btn.setObjectName("ghost")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        row2.addWidget(reset_btn)
        row2.addStretch(1)
        row2.addWidget(close_btn)
        v.addLayout(row2)
        self.combo.currentIndexChanged.connect(self._load_axis)
        self.canvas.changed.connect(self._on_changed)
        self._load_axis()

    def _axis(self) -> str:
        return str(self.combo.currentData())

    def _load_axis(self) -> None:
        curves = getattr(self._win.settings, "curves", {}) or {}
        pts = curves.get(self._axis()) if isinstance(curves, dict) else None
        self.canvas.set_points(pts if pts else list(CURVE_IDENTITY5))

    def _on_changed(self, pts) -> None:
        s = self._win.settings
        if not isinstance(getattr(s, "curves", None), dict):
            s.curves = {}
        # identité (à 1/6 … 5/6, tolérance 0,01 pour les arrondis du glisser) → pas de courbe
        if len(pts) == 5 and all(abs(a - b) <= 0.01
                                 for a, b in zip(pts, CURVE_IDENTITY5)):
            s.curves.pop(self._axis(), None)
        else:
            s.curves[self._axis()] = [float(x) for x in pts]
        self._win._schedule_save()

    def _reset_axis(self) -> None:
        s = self._win.settings
        if isinstance(getattr(s, "curves", None), dict):
            s.curves.pop(self._axis(), None)
        self.canvas.set_points(list(CURVE_IDENTITY5))
        self._win._schedule_save()


class JoyCaptureDialog(QDialog):
    """Attend l'appui d'un bouton joystick (winmm). « Effacer » retire le binding."""

    def __init__(self, parent, action_label: str):
        super().__init__(parent)
        self.setWindowTitle("Bouton joystick")
        self.setModal(True)
        self.setFixedSize(500, 230)
        self.binding: tuple[int, int] | None = None
        self.cleared = False
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 18)
        v.setSpacing(8)
        v.addWidget(make_label(f"Bouton joystick pour « {action_label} »", size=17, weight=700))
        n = joy_count()
        if n <= 0:
            msg = "Aucun joystick détecté (winmm). Branchez la manette puis réessayez."
        else:
            msg = "Appuyez sur un bouton de votre joystick…"
        self.prompt = make_label(msg, size=15, weight=700, color=COLORS["ACCENT_INK"])
        v.addWidget(self.prompt)
        v.addStretch(1)
        row = QHBoxLayout()
        row.setSpacing(10)
        btn_clear = QPushButton("Effacer le binding")
        btn_clear.setObjectName("ghost")
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.clicked.connect(self._clear)
        btn_cancel = QPushButton("Annuler")
        btn_cancel.setObjectName("ghost")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)
        row.addWidget(btn_clear)
        row.addWidget(btn_cancel)
        row.addStretch(1)
        v.addLayout(row)
        self._watcher = ButtonWatcher() if n > 0 else None
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._poll)
        if self._watcher is not None:
            self._watcher.poll()          # relève l'état initial (boutons déjà tenus)
            self._timer.start()

    def _poll(self) -> None:
        if self._watcher is None:
            return
        hit = self._watcher.poll()
        if hit is not None:
            self.binding = hit
            self._timer.stop()
            self.accept()

    def _clear(self) -> None:
        self._timer.stop()
        self.cleared = True
        self.accept()


def _autostart_enabled() -> bool:
    try:
        from ..msfs_exe import find_exe_xml, is_enabled
        xml = find_exe_xml()
        return bool(xml and is_enabled(xml))
    except Exception:
        return False


# --------------------------------------------------------------- capture touche
_QT_KEY_NAMES = {
    Qt.Key.Key_F1: "F1", Qt.Key.Key_F2: "F2", Qt.Key.Key_F3: "F3", Qt.Key.Key_F4: "F4",
    Qt.Key.Key_F5: "F5", Qt.Key.Key_F6: "F6", Qt.Key.Key_F7: "F7", Qt.Key.Key_F8: "F8",
    Qt.Key.Key_F9: "F9", Qt.Key.Key_F10: "F10", Qt.Key.Key_F11: "F11", Qt.Key.Key_F12: "F12",
    Qt.Key.Key_Insert: "INSERT", Qt.Key.Key_Delete: "DELETE", Qt.Key.Key_Home: "HOME",
    Qt.Key.Key_End: "END", Qt.Key.Key_PageUp: "PAGEUP", Qt.Key.Key_PageDown: "PAGEDOWN",
    Qt.Key.Key_Pause: "PAUSE", Qt.Key.Key_ScrollLock: "SCROLLLOCK",
}


class KeyCaptureDialog(QDialog):
    """Fenêtre modale : appuyez sur la nouvelle touche (Échap pour annuler)."""

    def __init__(self, parent, action_label: str, current: str):
        super().__init__(parent)
        self.setWindowTitle("Changer la touche")
        self.setModal(True)
        self.setFixedSize(480, 210)
        self.key: str | None = None
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 18)
        v.setSpacing(8)
        v.addWidget(make_label(f"Touche pour « {action_label} »", size=17, weight=700))
        v.addWidget(make_label(f"Actuelle : {current}", size=12, color=COLORS["MUTED"]))
        v.addStretch(1)
        self.prompt = make_label("Appuyez sur une touche…", size=15, weight=700,
                                 color=COLORS["ACCENT_INK"])
        v.addWidget(self.prompt)
        v.addStretch(1)
        v.addWidget(make_label(
            "F1–F12, Inser, Suppr, Début, Fin, Page↑↓, Pause, Verr. défil. — Échap pour annuler",
            size=11, color=COLORS["FAINT"]))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def keyPressEvent(self, event):  # noqa: N802
        k = event.key()
        if k == Qt.Key.Key_Escape:
            self.reject()
            return
        name = _QT_KEY_NAMES.get(k)
        if name:
            self.key = name
            self.accept()
        else:
            self.prompt.setText("Touche non utilisable — essayez F1–F12, Inser, Fin…")


# -------------------------------------------------------------------- entrypoint
def run_app(gpu: bool | None = None) -> int:
    settings = Settings.load()
    if gpu:
        settings.infer_gpu = True      # session seulement (--gpu), non persisté
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(build_qss())
    app.setApplicationName("PilotDeck")
    if icon_path().exists():
        app.setWindowIcon(QIcon(str(icon_path())))

    from ..app import Engine
    from ..hotkeys import HotkeyManager
    from ..instance import acquire_single_instance

    if not acquire_single_instance():
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.warning(
            None, "PilotDeck",
            "PilotDeck est déjà lancé.\nFermez l'autre fenêtre avant de relancer "
            "(deux instances écriraient dans la même mémoire partagée).")
        return 0

    engine = Engine(settings, model_path(), bridge_source_dir())
    engine.start()

    win = MainWindow(engine, settings)
    hotkeys = HotkeyManager(
        {"recenter": settings.hotkey_recenter, "pause": settings.hotkey_pause},
        win.on_hotkey)
    win.hotkey_manager = hotkeys
    hotkeys.start()

    win.show()
    if not settings.wizard_done:
        win.show_wizard()

    code = app.exec()
    hotkeys.stop()
    engine.stop()
    return code


__all__ = ["MainWindow", "SetupWizard", "DiagnosticsDialog", "KeyCaptureDialog",
           "CurveEditorDialog", "run_app", "make_font"]
