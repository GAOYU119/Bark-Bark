"""Headless smoke test for the Bark Bark state machine and rendering.

Runs with the Qt "offscreen" platform and a throw-away config directory, so
it neither touches the user's config nor grabs global input.

Usage:  python tools/smoke_test.py [montage.png]
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
_tmp_cfg = tempfile.mkdtemp(prefix="barkbark_test_")
os.environ["APPDATA"] = _tmp_cfg
os.environ["XDG_CONFIG_HOME"] = _tmp_cfg

from PIL import Image, ImageDraw
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from bark_bark import config as cfgmod
from bark_bark.breeds import BREEDS
from bark_bark.pet_window import (
    ENTER,
    FACE,
    LEAVE,
    SWITCH_TOTAL,
    PetWindow,
)
from bark_bark.painter import DogPose, SidePose, W, H, bubble_width, draw_scene, draw_side_scene

TMP = Path(tempfile.mkdtemp(prefix="barkbark_frames_"))


def save(img: QImage, name: str) -> Path:
    path = TMP / f"{name}.png"
    img.save(str(path))
    return path


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "_smoke.png"
    app = QApplication.instance() or QApplication([])
    cfg = dict(cfgmod.DEFAULTS)
    cfg["names"] = {}
    cfg["position"] = None
    cfg["greeted"] = True
    cfg["breed"] = "dahuang"
    win = PetWindow(cfg, start_listeners=False, enable_tray=False)

    frames: list[tuple[str, Path]] = []

    # ---- 1. single key press ------------------------------------------------
    t = time.monotonic()
    win._on_key("A", 65)
    assert win.left_up_until > t, "left paw should rise"
    assert win.active_key == "A" and win.active_key_until > t
    assert win.bubbles and win.bubbles[-1].text == "A"
    assert win.mode == "keyboard"
    frames.append(("1 key: A", save(win.render_frame_image(t + 0.05).copy(), "f1")))

    # ---- 2. alternating paw + several rapid keys ----------------------------
    win._on_key("B", 66)
    assert win.right_up_until > t, "right paw should rise on second key"
    win._on_key("空格", 32)
    win._on_key("C", 67)
    win._on_key("Enter", 13)
    win._on_key("D", 68)
    labels = [b.text for b in win.bubbles]
    assert labels == ["B", "空格", "C", "Enter", "D"], labels  # capped at 5, A dropped
    for i in range(len(win.bubbles)):
        for j in range(i + 1, len(win.bubbles)):
            b1, b2 = win.bubbles[i], win.bubbles[j]
            gap = abs(b1.dx - b2.dx) - (bubble_width(b1.text, b1.size)
                                       + bubble_width(b2.text, b2.size)) / 2
            assert gap > 4.0, f"bubbles overlap: {b1.text} vs {b2.text} (gap={gap:.1f})"
    frames.append(("2 rapid keys", save(win.render_frame_image(time.monotonic() + 0.05).copy(), "f2")))

    # ---- 3. mouse mode ------------------------------------------------------
    win._on_mouse(24, -8)
    assert win.mode == "mouse"
    win.dmx, win.dmy, win.mouse_blend = 20.0, -8.0, 1.0
    frames.append(("3 mouse mode", save(win.render_frame_image(time.monotonic() + 0.03).copy(), "f3")))

    # ---- 4. keyboard again clears mouse mode --------------------------------
    win._on_key("K", 75)
    assert win.mode == "keyboard"
    win.mouse_blend = 0.0

    # ---- 5. handover (side-view face-off) -----------------------------------
    win.bubbles.clear()
    win.request_switch("corgi")
    sw_t0 = win.switch["t0"]
    frames.append(("4 enter: newcomer trots in",
                   save(win.render_frame_image(sw_t0 + 0.48).copy(), "f4")))

    t_face = sw_t0 + ENTER + 1.0
    win._step_switch(t_face)
    assert win.switch is not None and win.switch["barks_done"] >= 2
    assert len(win.bubbles) >= 1
    frames.append(("5 face-off: barking", save(win.render_frame_image(t_face).copy(), "f5")))

    t_voice = sw_t0 + ENTER + 1.5
    win._step_switch(t_voice)
    frames.append(("6 face-off: answering", save(win.render_frame_image(t_voice).copy(), "f6")))

    t_leave = sw_t0 + ENTER + FACE + 0.50
    win._step_switch(t_leave)
    frames.append(("7 old dog leaves", save(win.render_frame_image(t_leave).copy(), "f7")))

    t_settle = sw_t0 + ENTER + FACE + LEAVE + 0.22
    win._step_switch(t_settle)
    assert win.switch is not None and win.switch["named"]
    frames.append(("8 poof: corgi sits down", save(win.render_frame_image(t_settle).copy(), "f8")))

    win._step_switch(sw_t0 + SWITCH_TOTAL + 0.05)
    assert win.switch is None and win.breed_id == "corgi", (win.switch, win.breed_id)
    assert cfg["breed"] == "corgi"
    frames.append(("9 done: corgi on duty",
                   save(win.render_frame_image(sw_t0 + SWITCH_TOTAL + 0.25).copy(), "f9")))

    # ---- 6. pending switch while animating ----------------------------------
    win.request_switch("husky")
    win.request_switch("shiba")  # queued while husky is walking in
    win._step_switch(win.switch["t0"] + SWITCH_TOTAL + 0.05)
    assert win.breed_id == "husky" and win.switch is not None and win.switch["new_id"] == "shiba"
    win._step_switch(win.switch["t0"] + SWITCH_TOTAL + 0.05)
    assert win.breed_id == "shiba" and win.switch is None
    frames.append(("10 queued switch -> shiba",
                   save(win.render_frame_image(time.monotonic() + 0.25).copy(), "f10")))

    # ---- 7. config persistence ---------------------------------------------
    stored = cfgmod.load_config()
    assert stored["breed"] == "shiba", stored

    # ---- 8. every breed renders in both views --------------------------------
    for b in BREEDS:
        img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        draw_scene(p, [DogPose(breed=b, mouth_open=b.idle_mouth)],
                   [], 0.0)
        p.end()
        assert img.pixelColor(185, 185).alpha() > 100, f"front view empty for {b.id}"
        img2 = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
        img2.fill(0)
        p2 = QPainter(img2)
        draw_side_scene(p2, [SidePose(breed=b, x=0.0, facing=1.0, mouth_open=b.idle_mouth)])
        draw_side_scene(p2, [SidePose(breed=b, x=0.0, facing=1.0, mouth_open=b.idle_mouth)])
        p2.end()
        assert img2.pixelColor(185, 250).alpha() > 20, f"side view empty for {b.id}"
    print("11 breeds OK (front + side)")

    # ---- montage ------------------------------------------------------------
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
    print("ALL ASSERTIONS PASSED")
    print("montage:", out)


if __name__ == "__main__":
    main()