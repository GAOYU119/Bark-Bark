"""Build the README images: docs/preview.png and docs/handover.png."""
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
_tmp_cfg = tempfile.mkdtemp(prefix="barkbark_docs_")
os.environ["APPDATA"] = _tmp_cfg
os.environ["XDG_CONFIG_HOME"] = _tmp_cfg

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication

from bark_bark import config as cfgmod
from bark_bark.breeds import BREEDS
from bark_bark.painter import (
    Bubble, CX, DogPose, H, SidePose, W, _ui_family,
    draw_scene, draw_side_scene,
)
from bark_bark.pet_window import ENTER, FACE, LEAVE, SIDE_HALF, PetWindow


def _font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/arphic/uming.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def build_preview() -> None:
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
        draw_scene(p, [DogPose(breed=b, mouth_open=b.idle_mouth, frown=b.frown, wag=0.35)], [], 0.0)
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
    out = ROOT / "docs" / "preview.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(out))
    print("saved", out, sheet.width(), sheet.height())


def build_handover() -> None:
    app = QApplication.instance() or QApplication([])
    cfg = dict(cfgmod.DEFAULTS)
    cfg["names"] = {}
    cfg["position"] = None
    cfg["greeted"] = True
    cfg["breed"] = "dahuang"
    win = PetWindow(cfg, start_listeners=False, enable_tray=False)
    win.request_switch("corgi")
    t0 = win.switch["t0"]
    tmp = Path(tempfile.mkdtemp(prefix="barkbark_docs_frames_"))

    def shot(idx: int, now: float, bubbles=None, pre_step=None) -> Path:
        if pre_step is not None:
            win._step_switch(pre_step)
        if bubbles is not None:
            win.bubbles = list(bubbles)
        img = win.render_frame_image(now).copy()
        path = tmp / f"h{idx:02d}.png"
        img.save(str(path))
        return path

    old, new = win.switch["old"], win.switch["new"]  # dahuang -> corgi
    plan = []
    # 1 poof + newcomer trots in
    plan.append(("① 冒烟！老狗起身让位，新狗小跑进场", shot(0, t0 + 0.14)))
    # 2 both standing nose to nose
    plan.append(("② 新狗到场，两只狗隔着键盘站定", shot(1, t0 + 0.92)))
    # 3 old dog barks first
    t = t0 + ENTER + 0.42
    plan.append(("③ 面对面叫几声：老狗先开口", shot(
        2, t, bubbles=[Bubble(old.bark_main, t - 0.16, dx=SIDE_HALF, life=0.92, size=16, y0=88.0)])))
    # 4 newcomer answers
    t = t0 + ENTER + 1.04
    plan.append(("④ 新狗不甘示弱，回叫一声", shot(
        3, t, bubbles=[Bubble(new.bark_peak, t - 0.16, dx=-SIDE_HALF, life=0.92, size=17, y0=88.0)])))
    # 5 both bark together
    t = t0 + ENTER + 2.86
    plan.append(("⑤ 谁也不服谁，同时开叫", shot(
        4, t, bubbles=[
            Bubble(old.bark_peak if old.frown >= 0.6 else old.bark_main, t - 0.16,
                   dx=SIDE_HALF * 1.06, life=0.92, size=16, y0=88.0),
            Bubble(new.bark_peak, t - 0.16, dx=-SIDE_HALF * 1.06, life=0.92, size=17, y0=88.0),
        ])))
    # 6 old dog turns and runs off
    t = t0 + ENTER + FACE + 0.46
    plan.append(("⑥ 老狗转身跑开，新狗走上前", shot(5, t, bubbles=[])))
    # 7 poof and settle
    t = t0 + ENTER + FACE + LEAVE + 0.12
    plan.append(("⑦ 一团烟，新狗坐回电脑前", shot(6, t, bubbles=[], pre_step=t)))
    # 8 newcomer on duty
    t_end = t0 + ENTER + FACE + LEAVE + 0.42
    win._step_switch(t_end - 0.28)
    name_b = Bubble(f"我是{win.display_name('corgi')}！", t_end - 0.30, dx=0.0, size=14, y0=96.0, life=1.9)
    plan.append(("⑧ 新狗上岗：请多关照！", shot(7, t_end, bubbles=[name_b])))

    cols, rows = 4, 2
    tw, th = W, H
    pad_top = 34
    sheet = Image.new("RGB", (cols * tw, rows * (th + pad_top)), "#EEF2F8")
    draw = ImageDraw.Draw(sheet)
    font = _font(17)
    for i, (cap, path) in enumerate(plan):
        r, c = divmod(i, cols)
        x0, y0 = c * tw, r * (th + pad_top)
        draw.rectangle([x0, y0, x0 + tw - 1, y0 + pad_top - 1], fill="#E3EAF5")
        draw.text((x0 + 12, y0 + 7), cap, fill="#232838", font=font)
        tile = Image.open(path).convert("RGBA")
        bg = Image.new("RGBA", tile.size, "#F4F7FC")
        bg.alpha_composite(tile)
        sheet.paste(bg.convert("RGB"), (x0, y0 + pad_top))
    out = ROOT / "docs" / "handover.png"
    sheet.save(out)
    print("saved", out, sheet.size)


def main() -> None:
    _app = QApplication.instance() or QApplication([])
    build_preview()
    build_handover()


if __name__ == "__main__":
    main()