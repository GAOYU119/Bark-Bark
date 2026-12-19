"""Generate assets/icon.png (256px) and assets/icon.ico (multi-size)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PIL import Image
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from bark_bark.breeds import get_breed
from bark_bark.painter import draw_icon


def main() -> None:
    app = QApplication.instance() or QApplication([])
    breed = get_breed("dahuang")
    out_dir = ROOT / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    png = out_dir / "icon.png"
    ico = out_dir / "icon.ico"

    img = QImage(512, 512, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    draw_icon(p, breed, 512)
    p.end()
    img.save(str(png))
    pil = Image.open(png).convert("RGBA")
    pil.save(ico, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                                       (128, 128), (256, 256)])
    print("saved", png, ico)


if __name__ == "__main__":
    main()