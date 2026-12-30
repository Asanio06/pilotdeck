"""Génère assets/icon.ico (PNG 256 + 48 encapsulés dans un ICO) — outil de build."""

from __future__ import annotations

import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def render(size: int) -> bytes:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    # fond arrondi
    m = max(1, int(size * 0.05))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0C1628"))
    p.drawRoundedRect(QRectF(m, m, size - 2 * m, size - 2 * m), size * 0.24, size * 0.24)
    # liseré
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#1F3150"), max(1.0, size * 0.012)))
    p.drawRoundedRect(QRectF(m, m, size - 2 * m, size - 2 * m), size * 0.24, size * 0.24)

    c = QPointF(size / 2.0, size / 2.0)
    r = size * 0.24
    accent = QColor("#49C5FF")
    p.setPen(QPen(accent, max(1.6, size * 0.035)))
    p.drawEllipse(c, r, r)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        p.drawLine(QPointF(c.x() + dx * (r + size * 0.02), c.y() + dy * (r + size * 0.02)),
                   QPointF(c.x() + dx * (r + size * 0.085), c.y() + dy * (r + size * 0.085)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(accent)
    p.drawEllipse(c, size * 0.045, size * 0.045)
    p.setBrush(Qt.BrushStyle.NoBrush)
    soft = QColor("#9FE2FF")
    soft.setAlpha(200)
    p.setPen(QPen(soft, max(1.2, size * 0.028)))
    p.drawArc(QRectF(c.x() - r * 0.58, c.y() - r * 0.58, r * 1.16, r * 1.16),
              int(35 * 16), int(110 * 16))
    p.end()

    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def write_ico(path: str, sizes=(256, 48, 32, 16)) -> None:
    images = [render(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    body = b""
    for s, data in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", 0 if s >= 256 else s, 0 if s >= 256 else s,
                               0, 0, 1, 32, len(data), offset)
        body += data
        offset += len(data)
    with open(path, "wb") as f:
        f.write(header + entries + body)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "icon.ico")
    write_ico(out)
    print("écrit", out, os.path.getsize(out), "octets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
