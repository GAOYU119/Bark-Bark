"""Visual QA for the side-view shift-handover artwork.

Usage:
  python tools/preview_side.py sheet [out.png]            # all breeds in profile
  python tools/preview_side.py scene LEFT RIGHT [out.png] # standoff scene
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

from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication

from bark_bark.breeds import BREEDS, BREED_MAP
from bark_bark.painter import (
    Bubble,
    CX,
    DogPose,
    H,
    SidePose,
    W,
    _ui_family,
    draw_desk,
    draw_side_scene,
)


def tile_scene(fn) -> QImage:
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#EEF2F8"))
    p = QPainter(img)
    fn(p)
    p.end()
    return img


def main() -> None:
    app = QApplication.instance() or QApplication([])
    mode = sys.argv[1] if len(sys.argv) > 1 else "sheet"
    if mode == "sheet":
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "_side_sheet.png"
        cols = 4
        rows = (len(BREEDS) + cols - 1) // cols
        sheet = QImage(cols * W, rows * H, QImage.Format.Format_ARGB32_Premultiplied)
        sheet.fill(QColor("#EEF2F8"))
        sp = QPainter(sheet)
        for i, b in enumerate(BREEDS):
            r, c = divmod(i, cols)

            def fn(p, b=b):
                pose = SidePose(breed=b, x=0.0, facing=1.0, frown=0.35 + 0.65 * b.frown,
                                wag=0.4, mouth_open=b.idle_mouth)
                draw_side_scene(p, [pose])

            sp.drawImage(c * W, r * H, tile_scene(fn))
            sp.setPen(QPen(QColor("#2B3040")))
            f = QFont(_ui_family())
            f.setPixelSize(15)
            f.setBold(True)
            sp.setFont(f)
            sp.drawText(c * W + 14, r * H + 26, f"{b.name} · {b.temperament}")
        sp.end()
        sheet.save(str(out))
        print("saved", out, sheet.width(), sheet.height())
    else:
        left_id = sys.argv[2] if len(sys.argv) > 2 else "dahuang"
        right_id = sys.argv[3] if len(sys.argv) > 3 else "doberman"
        out = Path(sys.argv[4]) if len(sys.argv) > 4 else ROOT / "docs" / "_side_scene.png"
        left = BREED_MAP[left_id]
        right = BREED_MAP[right_id]

        def fn(p):
            neutral = DogPose(breed=right)
            draw_desk(p, CX, neutral, 1.0)
            lp = SidePose(breed=left, x=-96.0, facing=1.0, frown=0.6, bark=0.9, wag=0.5)
            rp = SidePose(breed=right, x=96.0, facing=-1.0, frown=1.0, wag=-0.3,
                          ear_twitch=0.6)
            bubbles = [Bubble("汪！！", 0.0, dx=96.0, life=1.0, size=18, y0=88.0)]
            draw_side_scene(p, [rp, lp], bubbles, 0.28)

        img = tile_scene(fn)
        img.save(str(out))
        print("saved", out)


if __name__ == "__main__":
    main()