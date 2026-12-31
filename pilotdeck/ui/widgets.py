"""Widgets dessinés à la main et helpers de mise en page (PySide6)."""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QSlider, QVBoxLayout, QWidget)

from .theme import COLORS
from ..core.mapping import IDENTITY5, apply_curve as _apply_curve

_WEIGHTS = {
    400: QFont.Weight.Normal,
    500: QFont.Weight.Medium,
    600: QFont.Weight.DemiBold,
    700: QFont.Weight.Bold,
}

_MONO = "Cascadia Mono"
_UI = "Segoe UI"


def make_font(size: int, weight: int = 400, spacing: Optional[float] = None,
              family: str = _UI) -> QFont:
    f = QFont(family)
    f.setPixelSize(size)
    f.setWeight(_WEIGHTS.get(weight, QFont.Weight.Normal))
    if spacing is not None:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, float(spacing))
    return f


def make_label(text: str, size: int | None = None, weight: int = 400,
               color: str | None = None, spacing: float | None = None,
               mono: bool = False, parent=None) -> QLabel:
    lbl = QLabel(text, parent)
    if size is not None or spacing is not None or mono:
        lbl.setFont(make_font(size or 13, weight, spacing, _MONO if mono else _UI))
    elif weight != 400:
        lbl.setFont(make_font(13, weight))
    if color:
        lbl.setStyleSheet(f"color: {color};")
    return lbl


class Card(QFrame):
    """Carte arrondie avec un en-tête (titre + widgets à droite)."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(20, 16, 20, 18)
        self.v.setSpacing(12)
        self.head = QHBoxLayout()
        self.head.setSpacing(8)
        self.title = make_label(title.upper(), size=11, weight=700,
                                color=COLORS["MUTED"], spacing=1.8)
        self.head.addWidget(self.title)
        self.head.addStretch(1)
        self.v.addLayout(self.head)

    def add_header_widget(self, w: QWidget) -> None:
        self.head.addWidget(w)

    def add(self, w: QWidget, stretch: int = 0) -> QWidget:
        self.v.addWidget(w, stretch)
        return w

    def add_layout(self, layout) -> None:
        self.v.addLayout(layout)


class StatusChip(QFrame):
    def __init__(self, text: str = "", color: str = COLORS["GREEN"], parent=None):
        super().__init__(parent)
        self.setObjectName("chip")
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 5, 12, 5)
        h.setSpacing(6)
        self.dot = QLabel("●")
        self.dot.setFont(make_font(9))
        self.label = make_label(text, size=12, weight=600, color=COLORS["MUTED"])
        h.addWidget(self.dot)
        h.addWidget(self.label)
        self.set_state(text, color)

    def set_state(self, text: str, color: str, text_color: str | None = None) -> None:
        self.dot.setStyleSheet(f"color: {color};")
        self.label.setText(text)
        self.label.setStyleSheet(f"color: {text_color or COLORS['MUTED']};")
        self.adjustSize()


class LogoMark(QWidget):
    def __init__(self, size: int = 42, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        c = QPointF(w / 2.0, w / 2.0)
        r = w * 0.34
        ink = QColor(COLORS["NAVY"])
        accent = QColor(COLORS["ACCENT"])
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ink, 2.0))
        p.drawEllipse(c, r, r)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            p.drawLine(QPointF(c.x() + dx * (r + 1.5), c.y() + dy * (r + 1.5)),
                       QPointF(c.x() + dx * (r + 6.0), c.y() + dy * (r + 6.0)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(accent)
        p.drawEllipse(c, 3.4, 3.4)
        soft = QColor(COLORS["ACCENT"])
        soft.setAlpha(170)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(soft, 1.6))
        p.drawArc(QRectF(c.x() - r * 0.58, c.y() - r * 0.58, r * 1.16, r * 1.16),
                  int(35 * 16), int(110 * 16))


class HeadDial(QWidget):
    """Cadran : position du regard (yaw/pitch) + inclinaison (roll)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(250, 250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.yaw = 0.0
        self.pitch = 0.0
        self.roll = 0.0
        self.active = False

    def set_pose(self, yaw: float, pitch: float, roll: float, active: bool) -> None:
        changed = (abs(yaw - self.yaw) > 0.02 or abs(pitch - self.pitch) > 0.02
                   or abs(roll - self.roll) > 0.02 or active != self.active)
        self.yaw, self.pitch, self.roll, self.active = yaw, pitch, roll, active
        if changed:
            self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        c = QPointF(w / 2.0, (h - 14.0) / 2.0)
        radius = min(w, h - 14.0) / 2.0 - 8.0

        grad = QRadialGradient(c, radius)
        grad.setColorAt(0.0, QColor("#FFFFFF"))
        grad.setColorAt(1.0, QColor("#F6F1E6"))
        p.setPen(QPen(QColor(COLORS["BORDER"]), 1.5))
        p.setBrush(QBrush(grad))
        p.drawEllipse(c, radius, radius)

        # graduations tous les 10°, majeures tous les 30°
        for deg in range(0, 360, 10):
            ang = math.radians(deg)
            big = deg % 30 == 0
            r1 = radius - (13.0 if big else 9.0)
            r2 = radius - 4.0
            x1 = c.x() + math.sin(ang) * r1
            y1 = c.y() - math.cos(ang) * r1
            x2 = c.x() + math.sin(ang) * r2
            y2 = c.y() - math.cos(ang) * r2
            p.setPen(QPen(QColor("#8C8471" if big else "#CDC4B0"), 1.4 if big else 1.0))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # axes
        p.setPen(QPen(QColor("#E4DCCB"), 1.0))
        p.drawLine(QPointF(c.x() - radius + 22, c.y()), QPointF(c.x() + radius - 22, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - radius + 22), QPointF(c.x(), c.y() + radius - 22))

        # repères G / D
        p.setFont(make_font(10, 600))
        p.setPen(QColor(COLORS["MUTED"]))
        p.drawText(QRectF(c.x() - radius + 8, c.y() - 8, 18, 16),
                   Qt.AlignmentFlag.AlignCenter, "G")
        p.drawText(QRectF(c.x() + radius - 26, c.y() - 8, 18, 16),
                   Qt.AlignmentFlag.AlignCenter, "D")

        span = radius - 30.0
        if self.active:
            yaw_c = max(-1.0, min(1.0, self.yaw / 90.0))
            pitch_c = max(-1.0, min(1.0, self.pitch / 45.0))
            x = c.x() - yaw_c * span
            y = c.y() - pitch_c * span

            p.setPen(Qt.PenStyle.NoPen)
            for rad, alpha in ((30.0, 20), (18.0, 50)):
                p.setBrush(QColor(232, 89, 12, alpha))
                p.drawEllipse(QPointF(x, y), rad, rad)

            # trait de roulis
            roll_rad = math.radians(-self.roll)
            ux, uy = math.cos(roll_rad) * 26.0, math.sin(roll_rad) * 26.0
            p.setPen(QPen(QColor(COLORS["ACCENT"]), 2.4))
            p.drawLine(QPointF(x - ux, y - uy), QPointF(x + ux, y + uy))

            p.setPen(QPen(QColor(COLORS["ACCENT"]), 2.0))
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(x, y), 5.2, 5.2)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#CFC6B4"))
            p.drawEllipse(c, 5.0, 5.0)

        # anneau de zone morte (échelle : ±90° lacet / ±45° tangage)
        dz = getattr(self, "deadzone_deg", 0.0)
        if dz and dz > 0.2 and self.active:
            rdz = radius * (dz / 90.0)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(185, 172, 150), 1.0, Qt.PenStyle.DotLine))
            p.drawEllipse(c, rdz, rdz)

        # légende sous le cadran
        p.setFont(make_font(9, 600, 1.0))
        p.setPen(QColor(COLORS["MUTED"]))
        p.drawText(QRectF(0, h - 16, w, 16), Qt.AlignmentFlag.AlignCenter,
                   "YAW  ←→   ·   PITCH  ↑↓")


class FlatSlider(QSlider):
    """QSlider peint à la main : piste fine arrondie, remplissage accent, poignet rond net.

    Le rendu QSS/Fusion de la poignée était clippé en haut sous Windows (cercle ouvert) :
    ici tout est dessiné nous-mêmes (géométrie et couleurs maîtrisées), et le clic sur la
    piste place directement le poignet.
    """

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setFixedHeight(24)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dragging = False

    # --- géométrie ---------------------------------------------------------
    @staticmethod
    def _margin() -> float:
        return 9.0

    def _track_rect(self) -> QRectF:
        h = 6.0
        return QRectF(self._margin(), (self.height() - h) / 2.0,
                      max(1.0, self.width() - 2.0 * self._margin()), h)

    def _cx(self) -> float:
        span = max(1, self.maximum() - self.minimum())
        t = (self.value() - self.minimum()) / span
        r = self._track_rect()
        return r.left() + t * r.width()

    # --- peinture ----------------------------------------------------------
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._track_rect()
        cy = r.center().y()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#DDD4C0"))
        p.drawRoundedRect(r, 3, 3)
        cx = self._cx()
        if cx > r.left() + 1.0:
            p.setBrush(QColor(COLORS["ACCENT"]))
            p.drawRoundedRect(QRectF(r.left(), r.top(), cx - r.left(), r.height()), 3, 3)
        halo = QColor(COLORS["ACCENT"])
        halo.setAlpha(28)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), 9.5, 9.5)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor(COLORS["ACCENT"]), 2.0))
        p.drawEllipse(QPointF(cx, cy), 7.0, 7.0)

    # --- souris / molette --------------------------------------------------
    def _set_from_x(self, x: float) -> None:
        r = self._track_rect()
        t = (x - r.left()) / r.width()
        t = max(0.0, min(1.0, t))
        raw = self.minimum() + t * (self.maximum() - self.minimum())
        self.setValue(int(round(raw)))

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._set_from_x(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._dragging:
            self._set_from_x(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._dragging = False
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):  # noqa: N802
        d = event.angleDelta().y()
        if d:
            step = max(1, (self.maximum() - self.minimum()) // 50)
            self.setValue(self.value() + (step if d > 0 else -step))
            event.accept()
            return
        super().wheelEvent(event)


class SliderRow(QWidget):
    valueChanged = Signal(float)

    def __init__(self, title: str, minimum: float, maximum: float, value: float,
                 step: float = 0.1, fmt: str = "{:.1f}", hint: str = "", parent=None):
        super().__init__(parent)
        self.minimum = float(minimum)
        self.maximum = float(maximum)
        self.step = float(step)
        self.fmt = fmt
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = make_label(title, size=13, weight=600, color=COLORS["TEXT"])
        self.value_label = make_label(self._fmt(value), size=13, weight=600,
                                      color=COLORS["ACCENT_INK"], mono=True)
        top.addWidget(self.name)
        top.addStretch(1)
        top.addWidget(self.value_label)
        v.addLayout(top)
        self.slider = FlatSlider()
        self.slider.setRange(0, 1000)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(25)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        v.addWidget(self.slider)
        if hint:
            v.addWidget(make_label(hint, size=12, color=COLORS["FAINT"]))
        self._updating = False
        self.set_value(value)
        self.slider.valueChanged.connect(self._on_slider)

    def _to_raw(self, value: float) -> int:
        span = max(1e-9, self.maximum - self.minimum)
        return int(round((value - self.minimum) / span * 1000.0))

    def _from_raw(self, raw: int) -> float:
        v = self.minimum + (self.maximum - self.minimum) * raw / 1000.0
        return round(v / self.step) * self.step if self.step > 0 else v

    def _fmt(self, value: float) -> str:
        """Formatage d'affichage ; virgule décimale à la française (2,6×)."""
        return self.fmt.format(value).replace(".", ",")

    def set_value(self, value: float) -> None:
        self._updating = True
        self.slider.setValue(self._to_raw(value))
        self.value_label.setText(self._fmt(value))
        self._updating = False

    def value(self) -> float:
        return self._from_raw(self.slider.value())

    def _on_slider(self, raw: int) -> None:
        v = self._from_raw(raw)
        self.value_label.setText(self._fmt(v))
        if not self._updating:
            self.valueChanged.emit(v)


class ToggleSwitch(QAbstractButton):
    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(COLORS["ACCENT"]) if on else QColor("#C9BFAA"))
        p.drawRoundedRect(QRectF(0, 0, 44, 24), 12, 12)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor(COLORS["ACCENT"]) if on else QColor("#A99E88"), 1.0))
        p.drawEllipse(QRectF(23 if on else 3, 3, 18, 18))


class ToggleCell(QWidget):
    """Petit libellé + interrupteur, cliquable partout."""

    toggled = Signal(bool)

    def __init__(self, label: str, checked: bool = False, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.label = make_label(label, size=13, weight=500, color=COLORS["TEXT"])
        self.switch = ToggleSwitch(checked)
        h.addWidget(self.switch)
        h.addWidget(self.label)
        h.addStretch(1)
        self.label.mousePressEvent = self._clicked  # type: ignore[assignment]
        self.switch.toggled.connect(self.toggled.emit)

    def _clicked(self, event) -> None:
        self.switch.toggle()

    def isChecked(self) -> bool:  # noqa: N802
        return self.switch.isChecked()

    def setChecked(self, value: bool) -> None:  # noqa: N802
        self.switch.setChecked(value)


class CameraPreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._img: Optional[QImage] = None
        self._box: Optional[tuple] = None
        self.placeholder = "Aucune image caméra"

    def set_box(self, box) -> None:
        """Rectangle du visage en coordonnées normalisées (x0, y0, x1, y1) ou None."""
        if box != self._box:
            self._box = box
            self.update()

    def set_frame_bgr(self, bgr) -> None:
        import cv2
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        self._img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        self.update()

    def clear(self) -> None:
        self._img = None
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.setClipPath(path)
        p.fillRect(r, QColor("#F3EEE2"))
        if self._img is not None and self._img.width() > 0:
            iw, ih = self._img.width(), self._img.height()
            scale = max(r.width() / iw, r.height() / ih)
            dw, dh = iw * scale, ih * scale
            x = r.x() + (r.width() - dw) / 2.0
            y = r.y() + (r.height() - dh) / 2.0
            p.drawImage(QRectF(x, y, dw, dh), self._img)
        else:
            p.setPen(QColor(COLORS["FAINT"]))
            p.setFont(make_font(12))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.placeholder)
        if self._img is not None and self._box is not None:
            bx0, by0, bx1, by1 = self._box
            iw, ih = self._img.width(), self._img.height()
            scale = max(r.width() / iw, r.height() / ih)
            dw, dh = iw * scale, ih * scale
            ox = r.x() + (r.width() - dw) / 2.0
            oy = r.y() + (r.height() - dh) / 2.0
            br = QRectF(ox + bx0 * dw, oy + by0 * dh, (bx1 - bx0) * dw, (by1 - by0) * dh)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 190), 3.0))
            p.drawRoundedRect(br, 10, 10)
            p.setPen(QPen(QColor(COLORS["ACCENT"]), 2.0))
            p.drawRoundedRect(br, 10, 10)
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(COLORS["BORDER"]), 1.0))
        p.drawRoundedRect(r, 14, 14)


class CurveCanvas(QWidget):
    """Éditeur de courbe de réponse : 5 points réglables en y (x = 1/6 … 5/6)."""

    changed = Signal(list)
    _DEFAULT = [float(v) for v in IDENTITY5]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 300)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._pts = list(self._DEFAULT)
        self._drag = -1

    # --- API
    def set_points(self, pts) -> None:
        """Accepte 5 points (nouvelle grille) ou 3 points (ancienne grille, rééchantillonnée)."""
        vals: list[float] = []
        try:
            raw = [max(0.0, min(1.0, float(v))) for v in (pts or [])]
        except (TypeError, ValueError):
            raw = []
        if len(raw) == 5:
            vals = raw
        elif len(raw) == 3:
            vals = [float(_apply_curve(x, raw)) for x in IDENTITY5]
        self._pts = vals if len(vals) == 5 else list(self._DEFAULT)
        self.update()

    def points(self) -> list:
        return list(self._pts)

    # --- géométrie
    def _plot_rect(self) -> QRectF:
        pad = 24.0
        return QRectF(pad, pad, max(1.0, self.width() - 2 * pad),
                      max(1.0, self.height() - 2 * pad))

    def _to_px(self, x: float, y: float) -> QPointF:
        r = self._plot_rect()
        return QPointF(r.left() + x * r.width(), r.bottom() - y * r.height())

    def _y_from_px(self, pos) -> float:
        r = self._plot_rect()
        return max(0.0, min(1.0, (r.bottom() - pos.y()) / max(1.0, r.height())))

    def _nearest(self, pos) -> int:
        best = 26.0
        idx = -1
        for i, x in enumerate(IDENTITY5):
            p = self._to_px(x, self._pts[i])
            d = math.hypot(p.x() - pos.x(), p.y() - pos.y())
            if d <= best:
                best, idx = d, i
        return idx

    # --- peinture
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._plot_rect()
        frame = r.adjusted(-6, -6, 6, 6)
        p.setPen(QPen(QColor(COLORS["BORDER"]), 1.0))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(frame, 12, 12)
        # grille
        p.setPen(QPen(QColor("#EBE4D5"), 1.0))
        for t in IDENTITY5:
            p.drawLine(self._to_px(t, 0), self._to_px(t, 1))
            p.drawLine(self._to_px(0, t), self._to_px(1, t))
        # cadre + diagonale de référence
        p.setPen(QPen(QColor(COLORS["BORDER"]), 1.0))
        p.drawLine(self._to_px(0, 0), self._to_px(1, 0))
        p.drawLine(self._to_px(0, 0), self._to_px(0, 1))
        p.setPen(QPen(QColor(COLORS["FAINT"]), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(self._to_px(0, 0), self._to_px(1, 1))
        # courbe
        pts = [(0.0, 0.0)] + [(x, y) for x, y in zip(IDENTITY5, self._pts)] + [(1.0, 1.0)]
        path = QPainterPath(self._to_px(*pts[0]))
        for x, y in pts[1:]:
            path.lineTo(self._to_px(x, y))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(COLORS["ACCENT"]), 2.6))
        p.drawPath(path)
        # points de contrôle
        for i, x in enumerate(IDENTITY5):
            c = self._to_px(x, self._pts[i])
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor(COLORS["ACCENT"]), 2.0))
            p.drawEllipse(c, 7.0, 7.0)
            if i == self._drag:
                p.setBrush(QColor(COLORS["ACCENT"]))
                p.drawEllipse(c, 3.4, 3.4)
        # repères
        p.setPen(QColor(COLORS["FAINT"]))
        p.setFont(make_font(9, 600))
        for t, lab in ((0, "0"), (1 / 6, "17"), (2 / 6, "33"), (0.5, "50"), (4 / 6, "67"),
                       (5 / 6, "83"), (1, "100")):
            pt = self._to_px(t, 0)
            p.drawText(QRectF(pt.x() - 22, r.bottom() + 6, 44, 14),
                       Qt.AlignmentFlag.AlignCenter, lab)
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            pt = self._to_px(0, t)
            p.drawText(QRectF(0, pt.y() - 7, 20, 14), Qt.AlignmentFlag.AlignRight |
                       Qt.AlignmentFlag.AlignVCenter, str(int(t * 100)))

    # --- souris
    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = self._nearest(event.position())
            if self._drag >= 0:
                self.update()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag >= 0:
            self._pts[self._drag] = round(self._y_from_px(event.position()), 3)
            self.changed.emit(list(self._pts))
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._drag >= 0:
            self._drag = -1
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class GradientRoot(QWidget):
    """Fond de fenêtre : dégradé vertical + halo cyan."""

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0.0, QColor("#F7F3EA"))
        g.setColorAt(1.0, QColor("#ECE5D5"))
        p.fillRect(self.rect(), QBrush(g))
        halo = QRadialGradient(QPointF(self.width() * 0.85, -self.height() * 0.10),
                               self.width() * 0.75)
        halo.setColorAt(0.0, QColor(255, 170, 110, 46))
        halo.setColorAt(1.0, QColor(255, 170, 110, 0))
        p.fillRect(self.rect(), QBrush(halo))


class HotkeyRow(QWidget):
    """Ligne « libellé ... [ touche ] » cliquable pour rebinder."""

    clicked = Signal()

    def __init__(self, label: str, key: str, parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.label = make_label(label, size=13, weight=600, color=COLORS["INK"])
        self.btn = QPushButton(key)
        self.btn.setObjectName("keycap")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.setToolTip("Cliquer pour changer de touche")
        self.btn.clicked.connect(lambda *_: self.clicked.emit())
        h.addWidget(self.label)
        h.addStretch(1)
        h.addWidget(self.btn)

    def set_key(self, key: str) -> None:
        self.btn.setText(key)



__all__ = [
    "make_font", "make_label", "Card", "StatusChip", "LogoMark", "HeadDial",
    "SliderRow", "ToggleSwitch", "ToggleCell", "CameraPreview", "GradientRoot",
    "HotkeyRow", "FlatSlider", "CurveCanvas",
]
