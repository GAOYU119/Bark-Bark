"""Render all eleven dogs in their resting pose into one contact sheet.

Usage: python tools/preview_sheet.py [out.png]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication

from bark_bark.breeds import BREEDS
from bark_bark.painter import DogPose, H, W, _ui_family, draw_scene


def main() -> None:
    app = QApplication.instance() or QApplication([])
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "preview.png"
    cols = 4
    rows = (len(BREEDS) + cols - 1) // cols
    sheet = QImage(cols * W, rows * H, QImage.Format.Format_ARGB32_Premultiplied)
    sheet.fill(QColor("#EEF2F8"))
    sp = QPainter(sheet)
    for i, b in enumerate(BREEDS):
        r, c = divmod(i, cols)
        tile = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
        tile.fill(QColor("#F4F7FC"))
        p = QPainter(tile)
        pose = DogPose(breed=b, mouth_open=b.idle_mouth, frown=b.frown, wag=0.35)
        draw_scene(p, [pose], [], 0.0)
        p.end()
        sp.drawImage(c * W, r * H, tile)
        sp.setPen(QPen(QColor("#D6DDEA"), 1.0))
        sp.drawRect(c * W, r * H, W - 1, H - 1)
        f = QFont(_ui_family())
        f.setPixelSize(16)
        f.setBold(True)
        sp.setFont(f)
        sp.setPen(QColor("#232838"))
        sp.drawText(c * W + 14, r * H + 28, f"{b.name} · {b.temperament}")
        f2 = QFont(_ui_family())
        f2.setPixelSize(11)
        sp.setFont(f2)
        sp.setPen(QColor("#6C768C"))
        sp.drawText(c * W + 14, r * H + 45, b.latin)
    sp.end()
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(out))
    print("saved", out, sheet.width(), sheet.height())


if __name__ == "__main__":
    main()