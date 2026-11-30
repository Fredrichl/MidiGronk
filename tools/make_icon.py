"""Render the MidiGronk icon (a MIDI DIN socket with a gronk-ish grin) to PNG."""

import math
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QImage, QPainter, QPen

SIZE = 512
out = Path(sys.argv[1] if len(sys.argv) > 1 else "src/midigronk/resources/icon.png")

app = QGuiApplication([])
img = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
img.fill(Qt.GlobalColor.transparent)
p = QPainter(img)
p.setRenderHint(QPainter.RenderHint.Antialiasing)

# Rounded square background
p.setPen(Qt.PenStyle.NoPen)
p.setBrush(QBrush(QColor("#2b2f3a")))
p.drawRoundedRect(QRectF(16, 16, SIZE - 32, SIZE - 32), 96, 96)

# DIN socket ring
c = QPointF(SIZE / 2, SIZE / 2)
p.setBrush(QBrush(QColor("#f5e66e")))
p.drawEllipse(c, 190, 190)
p.setBrush(QBrush(QColor("#2b2f3a")))
p.drawEllipse(c, 150, 150)
# Key notch
p.drawRect(QRectF(SIZE / 2 - 28, SIZE / 2 + 140, 56, 60))

# Five pins at 180 degree arc
colors = ["#9be29b", "#9cc8f5", "#f7c779", "#d4b0f2", "#f5a3b5"]
for i, ang in enumerate((180, 135, 90, 45, 0)):
    a = math.radians(ang)
    x = SIZE / 2 + 100 * math.cos(a)
    y = SIZE / 2 - 100 * math.sin(a) + 20
    p.setBrush(QBrush(QColor(colors[i])))
    p.drawEllipse(QPointF(x, y), 26, 26)

# Grin
pen = QPen(QColor("#f5e66e"), 14)
pen.setCapStyle(Qt.PenCapStyle.RoundCap)
p.setPen(pen)
p.setBrush(Qt.BrushStyle.NoBrush)
p.drawArc(QRectF(SIZE / 2 - 60, SIZE / 2 + 10, 120, 80), 200 * 16, 140 * 16)
p.end()

out.parent.mkdir(parents=True, exist_ok=True)
img.save(str(out))
print(f"wrote {out}")
