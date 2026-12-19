"""Filmstrip of the side-view shift handover, rendered through PetWindow itself.

Usage: python tools/preview_switch.py OLD_ID NEW_ID [out.png]
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
_tmp_cfg = tempfile.mkdtemp(prefix="barkbark_prev_")
os.environ["APPDATA"] = _tmp_cfg
os.environ["XDG_CONFIG_HOME"] = _tmp_cfg

from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication

from bark_bark import config as cfgmod
from bark_bark.pet_window import ENTER, FACE, LEAVE, PetWindow


def main() -> None:
    old_id = sys.argv[1] if len(sys.argv) > 1 else "dahuang"
    new_id = sys.argv[2] if len(sys.argv) > 2 else "doberman"
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / "docs" / "handover.png"
    app = QApplication.instance() or QApplication([])
    cfg = dict(cfgmod.DEFAULTS)
    cfg["names"] = {}
    cfg["position"] = None
    cfg["greeted"] = True
    cfg["breed"] = old_id
    win = PetWindow(cfg, start_listeners=False, enable_tray=False)

    tmp = Path(tempfile.mkdtemp(prefix="barkbark_swframes_"))
    win.request_switch(new_id)
    t0 = win.switch["t0"]
    marks = [
        (0.10, "0.10 poof"),
        (0.30, "0.30 rise"),
        (0.62, "0.62 trot"),
        (0.95, "0.95 arrive"),
        (ENTER + 0.30, "face +0.30 bark"),
        (ENTER + 0.52, "face +0.52"),
        (ENTER + 0.94, "face +0.94 peak"),
        (ENTER + 1.58, "face +1.58"),
        (ENTER + 2.20, "face +2.20"),
        (ENTER + 2.78, "face +2.78 both"),
        (ENTER + FACE + 0.10, "leave +0.10 turn"),
        (ENTER + FACE + 0.30, "leave +0.30"),
        (ENTER + FACE + 0.62, "leave +0.62"),
        (ENTER + FACE + 0.95, "leave +0.95"),
        (ENTER + FACE + LEAVE + 0.08, "settle +0.08"),
        (ENTER + FACE + LEAVE + 0.32, "settle +0.32"),
    ]
    frames = []
    for i, (e, label) in enumerate(marks):
        now = t0 + e
        win._step_switch(now)
        img = win.render_frame_image(now).copy()
        path = tmp / f"f{i:02d}.png"
        img.save(str(path))
        frames.append((label, path))

    cols = 4
    rows = (len(frames) + cols - 1) // cols
    tw, th = 400, 384
    sheet = Image.new("RGB", (cols * tw, rows * th), "#EAF0F8")
    draw = ImageDraw.Draw(sheet)
    for i, (cap, path) in enumerate(frames):
        r, c = divmod(i, cols)
        tile = Image.open(path).convert("RGBA")
        bg = Image.new("RGBA", tile.size, "#EAF0F8")
        bg.alpha_composite(tile)
        sheet.paste(bg.convert("RGB"), (c * tw, r * th))
        draw.text((c * tw + 10, r * th + 8), cap, fill="#2B3040")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print("saved", out, sheet.size)


if __name__ == "__main__":
    main()