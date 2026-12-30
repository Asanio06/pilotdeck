"""Thème visuel « carnet de vol » : papier chaud, encre, un seul accent orange signal.

Volontairement à l'opposé des UIs sombres néon des autres trackers : fond papier,
cartes blanches à filet, typographie tabulaire encre, accent orange (bouton primaire,
aiguille du cadran, valeurs). Sobre en cockpit éclairé de jour.
"""

from __future__ import annotations

from string import Template

COLORS = {
    "PAPER": "#F4EFE4",
    "PAPER_DARK": "#EAE3D3",
    "CARD": "#FFFFFF",
    "BORDER": "#E0D8C6",
    "INK": "#1D2532",
    "TEXT": "#1D2532",
    "MUTED": "#5F6C80",
    "FAINT": "#667386",
    "ACCENT": "#D9530A",
    "ACCENT_INK": "#B9420A",
    "ACCENT_SOFT": "#FFDCC7",
    "NAVY": "#1C3A57",
    "AMBER": "#995B00",
    "GREEN": "#17784A",
    "RED": "#C0392B",
}

_QSS = Template(r"""
QWidget {
    color: $INK;
    font-family: "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans";
    font-size: 13px;
}
QFrame#card {
    background-color: $CARD;
    border: 1px solid $BORDER;
    border-radius: 20px;
}
QLabel { background: transparent; }
QLabel#title { color: $MUTED; }
QLabel#muted { color: $MUTED; }
QLabel#faint { color: $FAINT; font-size: 11px; }
QLabel#num { font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono"; }
QLabel#bigNum {
    font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono";
    font-size: 27px;
    font-weight: 700;
    color: $INK;
}
QLabel#midNum {
    font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono";
    font-size: 15px;
    font-weight: 600;
    color: $NAVY;
}
QFrame#chip {
    background-color: #FBF8F1;
    border: 1px solid $BORDER;
    border-radius: 15px;
}
QLabel#chipText { font-size: 12px; font-weight: 600; color: $MUTED; }
QPushButton#primary {
    background-color: $ACCENT_INK;
    color: #FFFFFF;
    border: none;
    border-radius: 12px;
    padding: 12px 16px;
    font-size: 14px;
    font-weight: 700;
}
QPushButton#primary:hover { background-color: #C64A08; }
QPushButton#primary:pressed { background-color: #A83A07; }
QPushButton#ghost {
    background-color: #FBF8F1;
    color: $INK;
    border: 1px solid #D9D0BD;
    border-radius: 12px;
    padding: 12px 16px;
    font-size: 14px;
    font-weight: 600;
}
QPushButton#ghost:hover { border-color: #C7BCA5; background-color: #FFFFFF; }
QPushButton#ghost:checked { border-color: $ACCENT; color: $ACCENT_INK; background-color: #FFF2E9; }
QPushButton#keycap {
    background-color: #FBF8F1;
    color: $INK;
    border: 1px solid #D9D0BD;
    border-radius: 8px;
    padding: 4px 12px;
    font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono";
    font-size: 12px;
    font-weight: 700;
    min-width: 56px;
}
QPushButton#keycap:hover { border-color: $ACCENT_INK; color: $ACCENT_INK; }
QPushButton#link {
    background: transparent;
    border: none;
    color: $MUTED;
    font-size: 12px;
    padding: 4px 6px;
}
QPushButton#link:hover { color: $ACCENT_INK; }
QSlider::groove:horizontal { height: 6px; background: #E6DFCF; border-radius: 3px; }
QSlider::sub-page:horizontal { background: $ACCENT; border-radius: 3px; }
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -6px 0;
    border-radius: 8px; background: #FFFFFF; border: 2px solid $ACCENT;
}
QSlider::handle:horizontal:hover { border-color: #FF8A4C; }
QComboBox {
    background: #FBF8F1; border: 1px solid #D9D0BD; border-radius: 10px;
    padding: 8px 12px; color: $INK;
}
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView {
    background: #FFFFFF; border: 1px solid $BORDER;
    selection-background-color: #FFE6D5; selection-color: $INK; color: $INK;
}
QPlainTextEdit {
    background: #FBF8F1; border: 1px solid $BORDER; border-radius: 12px;
    color: $INK; font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono"; font-size: 12px;
}
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #D8CFBB; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QProgressBar {
    background: #EFE8D9; border: 1px solid $BORDER; border-radius: 6px;
    height: 12px; text-align: center; color: transparent;
}
QProgressBar::chunk { background: $ACCENT; border-radius: 5px; }
QDialog { background-color: $PAPER; }
""")


def build_qss() -> str:
    return _QSS.substitute(COLORS)


__all__ = ["COLORS", "build_qss"]
