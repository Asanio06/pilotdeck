"""Thème visuel : palette et feuille de style Qt (QSS)."""

from __future__ import annotations

from string import Template

COLORS = {
    "BG0": "#070C15",
    "BG1": "#0C1628",
    "CARD": "#101B2F",
    "BORDER": "#1F3150",
    "TEXT": "#E8F0FF",
    "MUTED": "#9BB1D2",
    "FAINT": "#8CA3C7",
    "ACCENT": "#49C5FF",
    "ACCENT_SOFT": "#9FE2FF",
    "AMBER": "#FFB454",
    "GREEN": "#3FE0A0",
    "RED": "#FF6B7A",
}

_QSS = Template(r"""
QWidget {
    color: $TEXT;
    font-family: "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans";
    font-size: 13px;
}
QFrame#card {
    background-color: #101B2F;
    border: 1px solid $BORDER;
    border-radius: 18px;
}
QLabel { background: transparent; }
QLabel#title {
    color: $MUTED;
}
QLabel#muted { color: $MUTED; }
QLabel#faint { color: $FAINT; font-size: 11px; }
QLabel#num {
    font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono";
}
QLabel#bigNum {
    font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono";
    font-size: 27px;
    font-weight: 700;
}
QLabel#midNum {
    font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono";
    font-size: 15px;
    font-weight: 600;
    color: $TEXT;
}
QFrame#chip {
    background-color: #0F1B30;
    border: 1px solid $BORDER;
    border-radius: 15px;
}
QLabel#chipText { font-size: 12px; font-weight: 600; color: $MUTED; }
QPushButton#primary {
    background-color: $ACCENT;
    color: #04121F;
    border: none;
    border-radius: 12px;
    padding: 12px 16px;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#primary:hover { background-color: #6AD4FF; }
QPushButton#primary:pressed { background-color: #37A9E6; }
QPushButton#ghost {
    background-color: #15243D;
    color: #D7E6FF;
    border: 1px solid #2A3E60;
    border-radius: 12px;
    padding: 12px 16px;
    font-size: 14px;
    font-weight: 600;
}
QPushButton#ghost:hover { border-color: #3E5C88; background-color: #182B48; }
QPushButton#ghost:checked { border-color: $ACCENT; color: $ACCENT_SOFT; background-color: #17304D; }
QPushButton#link {
    background: transparent;
    border: none;
    color: $MUTED;
    font-size: 12px;
    padding: 4px 6px;
}
QPushButton#link:hover { color: $ACCENT; }
QSlider::groove:horizontal { height: 6px; background: #1B2A44; border-radius: 3px; }
QSlider::sub-page:horizontal { background: $ACCENT; border-radius: 3px; }
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -6px 0;
    border-radius: 8px; background: #EAF6FF; border: 2px solid $ACCENT;
}
QSlider::handle:horizontal:hover { border-color: #8BE0FF; }
QComboBox {
    background: #15243D; border: 1px solid #2A3E60; border-radius: 10px;
    padding: 8px 12px; color: $TEXT;
}
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView {
    background: #142338; border: 1px solid #2A3E60;
    selection-background-color: #23406A; color: $TEXT;
}
QPlainTextEdit {
    background: #0B1526; border: 1px solid $BORDER; border-radius: 12px;
    color: $TEXT; font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono"; font-size: 12px;
}
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #24385A; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QProgressBar {
    background: #142238; border: 1px solid $BORDER; border-radius: 6px;
    height: 12px; text-align: center; color: transparent;
}
QProgressBar::chunk { background: $ACCENT; border-radius: 5px; }
""")


def build_qss() -> str:
    return _QSS.substitute(COLORS)


__all__ = ["COLORS", "build_qss"]
