"""All vector artwork for Bark Bark, drawn with QPainter.

Two views are provided:
  * the regular front view (a chibi dog sitting at a keyboard / mouse), and
  * a side-view four-legged pose used while two dogs stand nose to nose during
    the shift handover.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

from .breeds import Breed

# ---------------------------------------------------------------------------
# Canvas constants (logical pixels; the window is W x H)
# ---------------------------------------------------------------------------
W = 400
H = 384
CX = 185.0
HEAD_Y = 185.0
OUTLINE_W = 3.2

KB_LEFT = -139.0
KB_TOP = 298.0
KB_W = 250.0
KB_H = 70.0

PAD_RECT = (117.0, 339.0, 92.0, 27.0)
MOUSE_RECT = (133.0, 296.0, 38.0, 54.0)
MOUSE_X = 152.0


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def _smooth(x: float) -> float:
    x = _clamp(x)
    return x * x * (3.0 - 2.0 * x)


def _mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ease_out(x: float) -> float:
    x = _clamp(x)
    return 1.0 - (1.0 - x) ** 2


def _ease_out_back(x: float) -> float:
    x = _clamp(x)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2


def _mix_color(a: QColor, b: QColor, t: float) -> QColor:
    t = _clamp(t)
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
        int(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def _c(color, alpha: int = 255) -> QColor:
    c = QColor(color)
    c.setAlpha(int(_clamp(alpha, 0, 255)))
    return c


def _outline(breed: Breed) -> QColor:
    """Deepened coat colour used for outlines, so dark dogs don't get harsh black."""
    c = QColor(breed.coat_dark)
    lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    if lum < 90:
        c = QColor("#0E0E14")
    else:
        c = c.darker(165)
    return c


def _ellipse_path(cx: float, cy: float, rx: float, ry: float) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), rx, ry)
    return path


def _tilted_oval(p: QPainter, cx: float, cy: float, rx: float, ry: float, deg: float) -> None:
    p.save()
    p.translate(cx, cy)
    p.rotate(deg)
    p.drawEllipse(QPointF(0, 0), rx, ry)
    p.restore()


# ---------------------------------------------------------------------------
# Data passed from the window to the painter
# ---------------------------------------------------------------------------
@dataclass
class Bubble:
    text: str
    t0: float
    dx: float = 0.0
    life: float = 1.15
    size: int = 15
    y0: float = 92.0


@dataclass
class DogPose:
    breed: Breed
    x: float = 0.0
    y: float = 0.0
    left_paw_lift: float = 0.0
    right_paw_lift: float = 0.0
    mouse_blend: float = 0.0
    mouse_dx: float = 0.0
    mouse_dy: float = 0.0
    mouth_open: float = 0.0
    blink: float = 0.0
    ear_twitch: float = 0.0
    wag: float = 0.0
    frown: float = 0.0
    active_key: Optional[str] = None
    key_glow: float = 0.0
    turn: float = 0.0
    bark: float = 0.0
    walk: float = 0.0
    walk_phase: float = 0.0
    desk: float = 1.0
    shadow: bool = True


# ---------------------------------------------------------------------------
# Text metrics & speech bubbles
# ---------------------------------------------------------------------------
def _ui_family() -> str:
    if sys.platform.startswith("win"):
        return "Microsoft YaHei UI"
    if sys.platform == "darwin":
        return "PingFang SC"
    return "Noto Sans CJK SC"


def _char_width(ch: str, size: float) -> float:
    if ord(ch) > 0x2E80:
        return size * 1.0
    if ch == " ":
        return size * 0.34
    if ch in "!！":
        return size * 0.42
    return size * 0.62


def _text_width(text: str, size: float) -> float:
    return sum(_char_width(ch, size) for ch in text)


def bubble_width(text: str, size: int = 15) -> float:
    return max(34.0, _text_width(text, size) + 22.0)


def _draw_bubble(p: QPainter, bubble: Bubble, t: float) -> None:
    age = t - bubble.t0
    if age < 0.0 or age > bubble.life + 0.05:
        return
    pop = _ease_out_back(min(1.0, age / 0.16))
    fade = 1.0 - _smooth((age - (bubble.life - 0.20)) / 0.20)
    appear = _smooth(age / 0.06)
    scale = max(0.0, pop) * (fade if fade > 0 else 0.0)
    if scale <= 0.03:
        return
    alpha = int(255 * _clamp(appear * max(fade, 0.0)))
    if alpha <= 4:
        return

    size = bubble.size
    w = bubble_width(bubble.text, size)
    h = size + 15.0
    cx = CX + bubble.dx
    top = bubble.y0 - 2.0 * math.sin(min(1.0, age / 0.25) * math.pi)
    cy = top + h / 2.0

    p.save()
    p.translate(cx, cy)
    p.scale(scale, scale)
    p.translate(-cx, -cy)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # tail first (behind the body, merged visually)
    tail = QPainterPath()
    tail.moveTo(cx - 6.5, top + h - 2.5)
    tail.lineTo(cx + 0.5, top + h + 8.5)
    tail.lineTo(cx + 6.5, top + h - 2.5)
    tail.closeSubpath()
    body = QPainterPath()
    body.addRoundedRect(QRectF(cx - w / 2.0, top, w, h), 12.0, 12.0)

    border = QColor(43, 48, 64, alpha)
    p.setPen(QPen(border, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QColor(255, 255, 255, alpha))
    p.drawPath(tail)
    p.drawPath(body)
    # hide the seam between tail and body
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, alpha))
    p.drawRect(QRectF(cx - 3.2, top + h - 5.0, 6.4, 4.2))

    font = QFont(_ui_family())
    font.setPixelSize(int(size))
    font.setBold(True)
    p.setFont(font)
    p.setPen(QPen(QColor(43, 48, 64, alpha)))
    p.drawText(QRectF(cx - w / 2.0, top - 1.0, w, h), Qt.AlignmentFlag.AlignCenter, bubble.text)
    p.restore()


# ---------------------------------------------------------------------------
# Keyboard & mouse ("the desk")
# ---------------------------------------------------------------------------
_KEY_ROWS = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="],
    ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P", "[", "]"],
    ["A", "S", "D", "F", "G", "H", "J", "K", "L", ";", "'"],
    ["Z", "X", "C", "V", "B", "N", "M", ",", ".", "/"],
    ["Ctrl", "Win", "Alt", "空格", "Alt", "Fn", "Ctrl"],
]
_ALIASES = {
    "Enter": "空格", "Space": "空格", " ": "空格", "空格": "空格",
    "Backspace": "=", "Tab": "Q", "CapsLock": "A", "Shift": "Z",
    "Esc": "1", "Escape": "1",
}


def _key_rects() -> List[Tuple[str, QRectF]]:
    rects: List[Tuple[str, QRectF]] = []
    top = KB_TOP + 8.0
    row_h = 10.4
    gap = 2.4
    inner_x = CX + KB_LEFT + 7.0
    inner_w = KB_W - 14.0
    for r, row in enumerate(_KEY_ROWS):
        y = top + r * (row_h + gap)
        if len(row) == 1:
            widths = [inner_w]
        elif row[0] == "Ctrl":       # bottom row: space is the wide key
            weights = [1.35, 1.05, 1.05, 5.6, 1.05, 1.0, 1.3]
            total = sum(weights)
            widths = [inner_w * w / total for w in weights]
        elif len(row) == 12:
            weights = [1.0] * 12
            total = sum(weights)
            widths = [inner_w * w / total for w in weights]
        else:
            weights = [1.0] * len(row)
            total = sum(weights)
            widths = [inner_w * w / total for w in weights]
        x = inner_x
        for label, w in zip(row, widths):
            rects.append((label, QRectF(x, y, w - 1.6, row_h)))
            x += w
    return rects


def _draw_keyboard(p: QPainter, cx: float, pose: Optional[DogPose], dy: float = 0.0) -> None:
    if dy > 112.0:
        return
    left = cx + KB_LEFT
    top = KB_TOP + dy
    body_rect = QRectF(left, top, KB_W, KB_H)
    # soft shadow
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 24, 38, 42))
    p.drawRoundedRect(QRectF(left + 3, top + 7, KB_W, KB_H), 15, 15)
    grad = QLinearGradient(0, top, 0, top + KB_H)
    grad.setColorAt(0.0, QColor("#414A61"))
    grad.setColorAt(1.0, QColor("#2B3145"))
    p.setPen(QPen(QColor("#1C2030"), 2.8))
    p.setBrush(grad)
    p.drawRoundedRect(body_rect, 14, 14)

    active = None
    glow = 0.0
    if pose is not None and pose.active_key and pose.key_glow > 0.01:
        active = pose.active_key
        glow = _clamp(pose.key_glow)

    font = QFont("DejaVu Sans")
    font.setPixelSize(6)
    font.setBold(True)
    key_dx = cx - CX
    for label, rect in _key_rects():
        r = rect.translated(key_dx, dy)
        if r.top() > top + KB_H - 2.0:
            continue
        is_active = active is not None and (label == active or _ALIASES.get(active) == label)
        if is_active:
            base = _mix_color(QColor("#DDE3F0"), QColor("#7FDCFF"), glow)
        else:
            base = QColor("#E7EBF5") if label not in ("Ctrl", "Win", "Alt", "Fn") else QColor("#C9CFE0")
        kg = QLinearGradient(0, r.top(), 0, r.bottom())
        kg.setColorAt(0.0, base.lighter(112))
        kg.setColorAt(1.0, base.darker(112))
        p.setPen(Qt.PenStyle.NoPen)
        if is_active:
            p.setBrush(QColor(127, 220, 255, int(110 * glow)))
            p.drawRoundedRect(r.adjusted(-1.6, -1.6, 1.6, 1.6), 4.4, 4.4)
        p.setBrush(kg)
        p.drawRoundedRect(r, 3.2, 3.2)
        if len(label) == 1:
            p.setFont(font)
            p.setPen(QColor("#3A4258"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)


def _draw_mouse(p: QPainter, cx: float, dy: float = 0.0) -> None:
    if dy > 112.0:
        return
    px, py, pw, ph = PAD_RECT
    mx, my, mw, mh = MOUSE_RECT
    pad = QRectF(cx + px, py + dy, pw, ph)
    p.setPen(QPen(QColor("#1D2436"), 2.4))
    pg = QLinearGradient(0, pad.top(), 0, pad.bottom())
    pg.setColorAt(0.0, QColor("#CBD6EC"))
    pg.setColorAt(1.0, QColor("#A9B8D6"))
    p.setBrush(pg)
    p.drawRoundedRect(pad, 12, 12)
    # mouse body
    body = QRectF(cx + mx, my + dy, mw, mh)
    mg = QLinearGradient(0, body.top(), 0, body.bottom())
    mg.setColorAt(0.0, QColor("#FFFFFF"))
    mg.setColorAt(0.55, QColor("#F1F4FB"))
    mg.setColorAt(1.0, QColor("#D6DDEC"))
    p.setPen(QPen(QColor("#2C3346"), 2.6))
    p.setBrush(mg)
    p.drawRoundedRect(body, 17, 17)
    # split line + wheel
    p.setPen(QPen(QColor("#B7C1D6"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(cx + mx + mw / 2.0, my + dy + 4.0),
               QPointF(cx + mx + mw / 2.0, my + dy + 22.0))
    p.setPen(QPen(QColor("#3A4258"), 1.6))
    p.setBrush(QColor("#EEF3FF"))
    p.drawRoundedRect(QRectF(cx + mx + mw / 2.0 - 3.2, my + dy + 8.0, 6.4, 14.0), 3.2, 3.2)


# ---------------------------------------------------------------------------
# Front-view dog artwork
# ---------------------------------------------------------------------------
def _body_rx(b: Breed) -> float:
    return 60.0 * b.body_w


def _front_tail(p: QPainter, b: Breed, outline: QColor, wag: float) -> None:
    kind = b.tail
    if kind in ("short", "docked", "otter"):
        # a tiny nub peeking out on the right side
        p.save()
        p.translate(48.0 * b.body_w, 286.0)
        p.rotate(18.0 + wag * 7.0)
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(_c(b.coat))
        p.drawEllipse(QPointF(8, 0), 15, 11)
        p.restore()
        return
    p.save()
    p.translate(43.0 * b.body_w, 296.0)
    p.rotate(-18.0 + wag * 9.0)
    if kind == "plume":
        s = 1.1 if b.markings == "samoyed" else 1.0
        p.scale(s, s)
        path = QPainterPath()
        path.moveTo(-6, 8)
        path.cubicTo(14, 22, 34, 6, 36, -22)
        path.cubicTo(38, -48, 22, -66, 8, -56)
        path.cubicTo(-2, -48, 2, -30, 4, -13)
        path.closeSubpath()
        g = QLinearGradient(0, -60, 0, 20)
        g.setColorAt(0.0, QColor(b.coat).lighter(108))
        g.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(g)
        p.drawPath(path)
        if b.markings in ("collie", "samoyed", "golden"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#FFFFFF" if b.markings == "samoyed" else b.cream))
            p.drawEllipse(QPointF(22, -50), 13, 12)
    elif kind == "pom":
        s = 1.08 if b.markings == "bichon" else 0.98
        p.translate(14, -24)
        p.scale(s, s)
        path = _ellipse_path(0, 0, 19, 19)
        path = path.united(_ellipse_path(-14, 10, 13, 13))
        path = path.united(_ellipse_path(8, 16, 12, 12))
        path = path.united(_ellipse_path(10, -12, 13, 13))
        path = path.united(_ellipse_path(-10, -10, 12, 12))
        g = QRadialGradient(QPointF(-2, -4), 34)
        g.setColorAt(0.0, QColor(b.coat).lighter(110))
        g.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W / s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(g)
        p.drawPath(path)
    else:  # curl
        path = QPainterPath()
        path.moveTo(-4, 10)
        path.cubicTo(16, 16, 34, 2, 34, -22)
        path.cubicTo(34, -44, 16, -52, 4, -40)
        path.cubicTo(-6, -30, 0, -14, 10, -16)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(outline, 25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(_c(b.coat), 19, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(_c(b.cream, 140), 5.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        tip = QPainterPath()
        tip.moveTo(10, -40)
        tip.quadTo(22, -44, 26, -32)
        p.drawPath(tip)
    p.restore()


def _front_body(p: QPainter, b: Breed, outline: QColor) -> None:
    rx = _body_rx(b)
    cy = 276.0
    ry = 56.0
    body = _ellipse_path(0, cy, rx, ry)
    body = body.united(_ellipse_path(0, 254.0, rx * 0.86, 34.0))
    if b.fluffy:
        for dx, dy, r in ((-rx + 6, 286, 22), (rx - 6, 286, 22), (-rx + 18, 252, 20),
                          (rx - 18, 252, 20), (-rx + 8, 310, 18), (rx - 8, 310, 18)):
            body = body.united(_ellipse_path(dx, dy, r, r))
    g = QLinearGradient(0, cy - ry, 0, cy + ry)
    g.setColorAt(0.0, QColor(b.coat).lighter(104))
    g.setColorAt(0.6, QColor(b.coat))
    g.setColorAt(1.0, QColor(b.coat_dark))
    p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPath(body)

    p.save()
    p.setClipPath(body)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.cream))
    p.drawEllipse(QPointF(0, 296), rx * 0.62, 46.0)
    if b.markings == "doberman":
        p.setBrush(_c(b.cream))
        p.drawEllipse(QPointF(0, 280), 19, 32)
    if b.markings in ("samoyed", "bichon") or b.markings == "poodle":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat_dark, 160), 2.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for dx, dy, rr in ((-28, 258, 15), (0, 250, 16), (28, 258, 15), (-20, 286, 14),
                           (20, 286, 14)):
            fur = QPainterPath()
            fur.moveTo(dx - rr, dy)
            fur.quadTo(dx, dy + rr, dx + rr, dy)
            p.drawPath(fur)
    p.restore()

    if b.ruff:
        ruff = QPainterPath()
        for dx, dy, r in ((-38, 240, 20), (38, 240, 20), (-22, 252, 20), (22, 252, 20),
                          (0, 258, 22)):
            ruff = ruff.united(_ellipse_path(dx, dy, r, r))
        rg = QRadialGradient(QPointF(0, 232), 60)
        rg.setColorAt(0.0, QColor("#FFFFFF"))
        rg.setColorAt(1.0, QColor("#E6E9F1" if b.markings == "samoyed" else "#EDEFF5"))
        p.setPen(QPen(outline, OUTLINE_W * 0.9, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(rg)
        p.drawPath(ruff)


def _collar(p: QPainter, b: Breed, outline: QColor) -> None:
    y = b.collar_y
    w = 86.0 * b.body_w
    rect = QRectF(-w / 2.0, y - 6.0, w, 17.0)
    cg = QLinearGradient(0, rect.top(), 0, rect.bottom())
    cg.setColorAt(0.0, QColor(b.collar).lighter(118))
    cg.setColorAt(0.55, QColor(b.collar))
    cg.setColorAt(1.0, QColor(b.collar).darker(118))
    p.setPen(QPen(QColor(b.collar).darker(165), 2.8))
    p.setBrush(cg)
    p.drawRoundedRect(rect, 8.5, 8.5)
    # little highlight line
    p.setPen(QPen(QColor(255, 255, 255, 70), 1.8, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-w / 2.0 + 14, y - 2.0), QPointF(w / 2.0 - 14, y - 2.0))
    # bone-shaped tag
    tx, ty = 0.0, y + 16.0
    tg = QRadialGradient(QPointF(tx - 3, ty - 3), 14)
    tg.setColorAt(0.0, QColor("#FFF1B8"))
    tg.setColorAt(1.0, QColor("#F2B93B"))
    p.setPen(QPen(QColor("#8C6A1F"), 2.2))
    p.setBrush(tg)
    p.drawEllipse(QPointF(tx, ty), 10.0, 10.0)
    p.setPen(QPen(QColor("#8C6A1F"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(tx - 4.0, ty), QPointF(tx + 4.0, ty))
    p.drawEllipse(QPointF(tx - 4.6, ty - 1.6), 2.0, 2.0)
    p.drawEllipse(QPointF(tx - 4.6, ty + 1.6), 2.0, 2.0)
    p.drawEllipse(QPointF(tx + 4.6, ty - 1.6), 2.0, 2.0)
    p.drawEllipse(QPointF(tx + 4.6, ty + 1.6), 2.0, 2.0)


def _head_outline(b: Breed) -> QPainterPath:
    shape = b.head_shape
    if shape == "broad":
        path = _ellipse_path(0, 0, 54, 45)
        path = path.united(_ellipse_path(0, 16, 46, 32))
    elif shape == "cheeky":
        path = _ellipse_path(0, 0, 52, 44)
        path = path.united(_ellipse_path(-40, 14, 19, 18))
        path = path.united(_ellipse_path(40, 14, 19, 18))
    elif shape == "cloud":
        path = _ellipse_path(0, 0, 48, 43)
        for dx, dy, r in ((-32, -22, 17), (32, -22, 17), (-44, 4, 15), (44, 4, 15),
                          (-28, 26, 17), (28, 26, 17), (0, -32, 17), (0, 30, 16)):
            path = path.united(_ellipse_path(dx, dy, r, r))
    elif shape == "wedge":
        path = _ellipse_path(0, -2, 47, 44)
        path = path.united(_ellipse_path(0, 20, 38, 30))
    elif shape == "sleek":
        path = _ellipse_path(0, -2, 46, 46)
        path = path.united(_ellipse_path(0, 22, 38, 26))
    elif shape == "puff":
        path = _ellipse_path(0, 0, 46, 42)
        for dx, dy, r in ((-30, -20, 17), (30, -20, 17), (-42, 4, 15), (42, 4, 15),
                          (-28, 24, 16), (28, 24, 16), (0, -30, 18), (-14, -30, 15),
                          (14, -30, 15)):
            path = path.united(_ellipse_path(dx, dy, r, r))
    elif shape == "poodle":
        path = _ellipse_path(0, 0, 45, 42)
        for dx, dy, r in ((-36, 6, 14), (36, 6, 14)):
            path = path.united(_ellipse_path(dx, dy, r, r))
    else:  # round
        path = _ellipse_path(0, 0, 50, 45)
    return path


def _head_markings(p: QPainter, b: Breed, head: QPainterPath) -> None:
    m = b.markings
    p.save()
    p.setClipPath(head)
    p.setPen(Qt.PenStyle.NoPen)
    cream = _c(b.cream)
    if m in ("dahuang", "shiba"):
        p.setBrush(cream)
        p.drawEllipse(QPointF(0, 24), 44, 24)
        p.setBrush(_c(b.cream, 235))
        for sx in (-1, 1):
            _tilted_oval(p, sx * (b.eye_gap - 2), -27, 7.5, 4.2, sx * 12)
    elif m == "husky":
        p.setBrush(cream)
        p.drawEllipse(QPointF(0, 22), 42, 26)
        for sx in (-1, 1):
            _tilted_oval(p, sx * (b.eye_gap + 2), -31, 15, 9, sx * 16)
    elif m == "corgi":
        p.setBrush(cream)
        p.drawEllipse(QPointF(0, 25), 42, 24)
        p.drawEllipse(QPointF(0, -8), 12.5, 38)
    elif m == "collie":
        p.setBrush(cream)
        p.drawEllipse(QPointF(0, 25), 40, 24)
        p.drawEllipse(QPointF(0, -8), 11.0, 40)
    elif m == "doberman":
        p.setBrush(_c("#D08B55"))
        for sx in (-1, 1):
            _tilted_oval(p, sx * (b.eye_gap + 1.5), -29, 11.5, 7.0, -sx * 14)
        p.setBrush(_c(b.cream, 235))
        p.drawEllipse(QPointF(0, 24), 36, 24)
    elif m in ("golden", "labrador"):
        p.setBrush(_c(b.cream, 70))
        p.drawEllipse(QPointF(0, -12), 30, 22)
    elif m == "poodle":
        p.setBrush(_c(b.coat_dark, 110))
        p.drawEllipse(QPointF(0, 24), 34, 22)
    elif m == "bichon" or m == "samoyed":
        p.setBrush(_c(b.coat_dark, 70))
        p.drawEllipse(QPointF(0, 20), 38, 20)
    # soft fluff strokes on fluffy breeds
    if b.fluffy:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat_dark, 160), 2.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for pts in (((-34, -14), (-26, -24), (-14, -28)),
                    ((34, -14), (26, -24), (14, -28)),
                    ((-38, 14), (-32, 22), (-24, 26)),
                    ((38, 14), (32, 22), (24, 26))):
            fur = QPainterPath()
            fur.moveTo(*pts[0])
            fur.quadTo(pts[1][0], pts[1][1], pts[2][0], pts[2][1])
            p.drawPath(fur)
    p.restore()


def _draw_erect_ear(p: QPainter, b: Breed, outline: QColor, side: int, twitch: float) -> None:
    es = b.ear_size * (1.0 + 0.06 * twitch)
    p.save()
    p.translate(side * 33.0 * b.ear_spread, -27.0)
    p.rotate(side * (11.0 + 10.0 * b.ear_spread) + side * 1.8 * math.sin(twitch * math.pi))
    p.scale(es, es)
    h = 50.0 if b.ears != "pointed" else 62.0
    w = 18.5 if b.ears != "pointed" else 14.0
    ear = QPainterPath()
    ear.moveTo(-w, 10)
    ear.cubicTo(-w - 3, -h * 0.34, -w * 0.52, -h * 0.82, -1.5, -h)
    ear.cubicTo(w * 0.5, -h * 0.84, w + 1, -h * 0.38, w, 10)
    ear.closeSubpath()
    g = QLinearGradient(0, -h, 0, 10)
    g.setColorAt(0.0, QColor(b.coat).lighter(104))
    g.setColorAt(1.0, QColor(b.coat))
    p.setPen(QPen(outline, OUTLINE_W / es, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPath(ear)
    inner = QPainterPath()
    inner.moveTo(-w * 0.5, 4)
    inner.cubicTo(-w * 0.55, -h * 0.3, -w * 0.25, -h * 0.66, -1, -h * 0.78)
    inner.cubicTo(w * 0.26, -h * 0.64, w * 0.55, -h * 0.28, w * 0.5, 4)
    inner.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.ear_inner))
    p.drawPath(inner)
    if b.ears == "semi":
        # folded-over tip
        fold = QPainterPath()
        fold.moveTo(-w * 0.95, -h * 0.48)
        fold.cubicTo(-w * 0.7, -h * 0.86, w * 0.2, -h * 0.92, w * 0.9, -h * 0.46)
        fold.cubicTo(w * 0.55, -h * 0.34, -w * 0.4, -h * 0.34, -w * 0.95, -h * 0.48)
        fold.closeSubpath()
        p.setPen(QPen(outline, OUTLINE_W / es, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(_c(b.coat_dark))
        p.drawPath(fold)
    p.restore()


def _draw_floppy_ear(p: QPainter, b: Breed, outline: QColor, side: int, twitch: float) -> None:
    L = b.ear_len * (1.0 + 0.04 * twitch)
    p.save()
    p.translate(side * 41.0, -20.0)
    p.scale(side, 1.0)
    p.rotate(-6.0 + 2.5 * twitch)
    ear = QPainterPath()
    ear.moveTo(-4, -4)
    ear.cubicTo(14, -12, 30, 2, 28, 30 * L)
    ear.cubicTo(26, 50 * L, 4, 54 * L, -6, 32 * L)
    ear.cubicTo(-12, 14, -12, 0, -4, -4)
    ear.closeSubpath()
    eg = QLinearGradient(0, -8, 0, 52 * L)
    eg.setColorAt(0.0, QColor(b.coat_dark).lighter(108))
    eg.setColorAt(1.0, QColor(b.coat_dark))
    p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(eg)
    p.drawPath(ear)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(b.coat, 140), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for k in (0.32, 0.56, 0.8):
        fp = QPainterPath()
        fp.moveTo(0, 20 * L * k)
        fp.quadTo(12, 26 * L * k, 20, 16 * L * k)
        p.drawPath(fp)
    if b.feathering:
        p.setPen(QPen(outline, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(_c(b.coat_dark))
        for tx, ty, rx_, ry_, rot in ((8, 46, 6.5, 13, 8), (19, 44, 6.0, 12, -10)):
            p.save()
            p.translate(tx, ty * L)
            p.rotate(rot)
            p.drawEllipse(QPointF(0, ry_ * 0.4), rx_, ry_)
            p.restore()
    p.restore()


def _draw_curly_ear(p: QPainter, b: Breed, outline: QColor, side: int, twitch: float) -> None:
    p.save()
    p.translate(side * 40.0, -6.0)
    p.scale(side, 1.0)
    if b.markings == "bichon":
        circles = ((6, 2, 17, 17), (14, 16, 14, 14), (4, 26, 11, 11))
        base = QColor(b.coat)
        dark = QColor(b.coat_dark)
    else:  # poodle: long curly ear hanging beside the cheek
        circles = ((8, 6, 13, 13), (12, 20, 14, 14), (10, 35, 13, 13), (4, 46, 10, 10))
        base = QColor(b.coat_dark).lighter(108)
        dark = QColor(b.coat_dark).darker(108)
    piece = QPainterPath()
    for cx_, cy_, rx_, ry_ in circles:
        piece = piece.united(_ellipse_path(cx_, cy_, rx_, ry_))
    eg = QLinearGradient(0, -10, 0, 52)
    eg.setColorAt(0.0, base)
    eg.setColorAt(1.0, dark)
    p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(eg)
    p.drawPath(piece)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_c(b.coat if b.markings != "bichon" else b.coat_dark, 160), 1.9,
                  Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for cx_, cy_, rx_, ry_ in circles[:3]:
        sw = QPainterPath()
        sw.moveTo(cx_ - rx_ * 0.5, cy_ - 1)
        sw.quadTo(cx_, cy_ + rx_ * 0.6, cx_ + rx_ * 0.5, cy_ - 2)
        p.drawPath(sw)
    p.restore()


def _draw_eye(p: QPainter, b: Breed, ex: float, ey: float, rx: float, ry: float,
              blink: float, mode: str) -> None:
    bl = _clamp(blink)
    if mode == "squeeze":
        path = QPainterPath()
        path.moveTo(ex - rx, ey - ry * 0.8)
        path.quadTo(ex + rx * 1.05, ey, ex - rx, ey + ry * 0.8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2A211D"), 3.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        return
    if bl >= 0.86:
        path = QPainterPath()
        path.moveTo(ex - rx, ey + 1.5)
        path.quadTo(ex, ey + ry * 0.55, ex + rx, ey + 1.5)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2A211D"), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        return
    ry2 = ry * (1.0 - 0.82 * bl)
    if b.eye_style == "husky":
        p.setPen(QPen(QColor("#27384A"), 2.4))
        g = QRadialGradient(QPointF(ex - 2, ey - 2.5), rx * 1.5)
        g.setColorAt(0.0, QColor("#D4F4FF"))
        g.setColorAt(0.45, QColor(b.eye))
        g.setColorAt(1.0, QColor("#2C7CB0"))
        p.setBrush(g)
        p.drawEllipse(QPointF(ex, ey), rx, ry2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#131A24"))
        p.drawEllipse(QPointF(ex + 0.5, ey + 0.6), rx * 0.46, ry2 * 0.6)
    else:
        p.setPen(QPen(QColor(b.eye).darker(135), 1.5))
        g = QRadialGradient(QPointF(ex - 2.5, ey - 3.5), rx * 1.6)
        if b.eye_style == "amber":
            g.setColorAt(0.0, QColor("#E7B36B"))
            g.setColorAt(0.5, QColor(b.eye))
            g.setColorAt(1.0, QColor("#3F2612"))
        else:
            g.setColorAt(0.0, QColor(b.eye).lighter(170))
            g.setColorAt(0.55, QColor(b.eye))
            g.setColorAt(1.0, QColor(b.eye).darker(160))
        p.setBrush(g)
        p.drawEllipse(QPointF(ex, ey), rx, ry2)
        if b.eye_style == "amber":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2A1709"))
            p.drawEllipse(QPointF(ex + 0.6, ey + 0.4), rx * 0.44, ry2 * 0.58)
    k = ry2 / ry
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 242))
    p.drawEllipse(QPointF(ex - rx * 0.3, ey - ry * 0.36), 3.0 * k + 0.6, 3.0 * k + 0.6)
    p.setBrush(QColor(255, 255, 255, 175))
    p.drawEllipse(QPointF(ex + rx * 0.36, ey + ry * 0.32 * k), 1.6, 1.6)


def _draw_head(p: QPainter, b: Breed, cx: float, pose: DogPose, t: float) -> None:
    hs = b.head_scale
    outline = _outline(b)
    p.save()
    p.translate(cx, HEAD_Y + pose.y)
    p.scale(hs, hs)

    ear_twitch = _clamp(float(pose.ear_twitch or 0.0))
    bark = float(pose.bark or 0.0)
    blink = _clamp(float(pose.blink or 0.0))
    frown = _clamp(float(pose.frown if pose.frown else b.frown))

    # ---- ears behind the head -----------------------------------------------
    for side in (-1, 1):
        if b.ears in ("erect", "semi", "pointed"):
            _draw_erect_ear(p, b, outline, side, ear_twitch)
        elif b.ears == "floppy":
            _draw_floppy_ear(p, b, outline, side, ear_twitch)

    # ---- poodle top-knot behind/above the crown -------------------------------
    if b.markings == "poodle":
        knot = _ellipse_path(0, -44, 19, 17)
        for dx, dy, r in ((-16, -36, 12), (16, -36, 12), (-8, -52, 12), (10, -52, 11),
                          (0, -62, 10)):
            knot = knot.united(_ellipse_path(dx, dy, r, r))
        kg = QRadialGradient(QPointF(-4, -52), 38)
        kg.setColorAt(0.0, QColor(b.coat).lighter(112))
        kg.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(kg)
        p.drawPath(knot)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat_dark, 170), 2.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for sx, sy, mx_, my_, ex, ey in ((-10, -48, -4, -40, -10, -34),
                                         (8, -46, 14, -38, 8, -32)):
            sw = QPainterPath()
            sw.moveTo(sx, sy)
            sw.quadTo(mx_, my_, ex, ey)
            p.drawPath(sw)

    # ---- head silhouette -----------------------------------------------------
    head = _head_outline(b)
    g = QRadialGradient(QPointF(-10, -14), 100)
    g.setColorAt(0.0, QColor(b.coat).lighter(110))
    g.setColorAt(0.65, QColor(b.coat))
    g.setColorAt(1.0, QColor(b.coat_dark))
    p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPath(head)

    _head_markings(p, b, head)

    # ---- muzzle -----------------------------------------------------------------
    my = b.muzzle_y
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.coat_dark, 55))
    p.drawEllipse(QPointF(0, my + b.muzzle_h * 0.52), b.muzzle_w * 0.58, 6.0)
    mg = QRadialGradient(QPointF(-4, my), b.muzzle_w)
    mg.setColorAt(0.0, QColor(b.cream).lighter(103))
    mg.setColorAt(1.0, QColor(b.cream).darker(102))
    p.setBrush(mg)
    p.drawEllipse(QPointF(0, my + 4), b.muzzle_w * 0.5, b.muzzle_h * 0.5)

    # ---- eyes + brow -------------------------------------------------------------
    ey = -4.0
    rx, ry = 10.8, 12.6
    for side in (-1, 1):
        ex = side * b.eye_gap
        if bark > 0.55:
            _draw_eye(p, b, ex, ey, rx, ry, blink, "squeeze")
        else:
            _draw_eye(p, b, ex, ey, rx, ry, blink, "normal")
        # cheek blush for the cheerful ones
        if b.frown < 0.2 and b.energy >= 0.7:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 140, 150, 62))
            _tilted_oval(p, side * (b.eye_gap + 21), 15, 10, 5.5, side * 8)
        if frown > 0.02:
            coat_c = QColor(b.coat_dark)
            lum = 0.299 * coat_c.red() + 0.587 * coat_c.green() + 0.114 * coat_c.blue()
            if lum < 95:
                brow_col = QColor(122, 56, 26, int(255 * (0.4 + 0.6 * frown)))
                if b.markings != "doberman":
                    brow_col = QColor(240, 240, 240, int(225 * frown))
            else:
                brow_col = QColor(59, 43, 35, int(255 * (0.4 + 0.6 * frown)))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(brow_col, 3.2 + 2.6 * frown, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(side * (b.eye_gap + 19), -25.0 - 2.5 * frown),
                       QPointF(side * (b.eye_gap - 13), -13.5 + 1.5 * frown))

    # ---- nose ----------------------------------------------------------------------
    ny = my - 5.0
    nw = b.nose_w
    nose = QPainterPath()
    nose.moveTo(-nw * 0.46, -nw * 0.10)
    nose.cubicTo(-nw * 0.44, -nw * 0.46, nw * 0.44, -nw * 0.46, nw * 0.46, -nw * 0.10)
    nose.cubicTo(nw * 0.46, nw * 0.24, nw * 0.16, nw * 0.42, 0.0, nw * 0.42)
    nose.cubicTo(-nw * 0.16, nw * 0.42, -nw * 0.46, nw * 0.24, -nw * 0.46, -nw * 0.10)
    nose.closeSubpath()
    ng = QLinearGradient(0, ny - nw * 0.5, 0, ny + nw * 0.5)
    ng.setColorAt(0.0, QColor(b.nose).lighter(138))
    ng.setColorAt(1.0, QColor(b.nose))
    p.save()
    p.translate(0, ny)
    p.setPen(QPen(QColor(b.nose).darker(135), 1.6))
    p.setBrush(ng)
    p.drawPath(nose)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawEllipse(QPointF(-nw * 0.16, -nw * 0.2), nw * 0.15, nw * 0.085)
    p.restore()

    # ---- mouth ---------------------------------------------------------------------
    mo = _clamp(max(pose.mouth_open or 0.0, 0.95 * bark))
    mouth_y = min(b.mouth_y, my + b.muzzle_h * 0.52)
    lip = QColor("#3B2B23")
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(lip, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if mo > 0.06:
        # open mouth: dark interior + tongue
        mw = b.smile_w * 0.72
        mh = 9.0 + 15.0 * mo
        mouth = QPainterPath()
        mouth.moveTo(-mw, mouth_y - 1.0)
        mouth.quadTo(0, mouth_y - 4.0, mw, mouth_y - 1.0)
        mouth.cubicTo(mw * 0.95, mouth_y + mh, -mw * 0.95, mouth_y + mh, -mw, mouth_y - 1.0)
        mouth.closeSubpath()
        p.setPen(QPen(lip, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor("#5C2E2E"))
        p.drawPath(mouth)
        if b.tongue:
            tw = 13.0 * b.tongue_scale
            th = (10.0 + 11.0 * mo) * b.tongue_scale
            tg = QLinearGradient(0, mouth_y + 2, 0, mouth_y + th)
            tg.setColorAt(0.0, QColor("#FFA8BC"))
            tg.setColorAt(1.0, QColor("#FF7F9C"))
            p.setPen(QPen(QColor("#D96C86"), 2.0))
            p.setBrush(tg)
            p.drawRoundedRect(QRectF(-tw / 2.0, mouth_y + 2.0, tw, th), tw / 2.0, tw / 2.0)
            p.setPen(QPen(QColor("#E7809A"), 1.8, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(0, mouth_y + 7.0), QPointF(0, mouth_y + th * 0.72))
    else:
        # closed: cute "w" smile
        sw = b.smile_w * 0.52
        drop = 6.5
        path = QPainterPath()
        path.moveTo(0, ny + nw * 0.42)
        path.lineTo(0, mouth_y - 1.0)
        path.moveTo(0, mouth_y - 1.0)
        path.quadTo(-sw * 0.5, mouth_y + drop, -sw, mouth_y - 0.5)
        path.moveTo(0, mouth_y - 1.0)
        path.quadTo(sw * 0.5, mouth_y + drop, sw, mouth_y - 0.5)
        p.setPen(QPen(lip, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
        if b.smile_w >= 21.0 and frown < 0.2:
            # extra upturned corners for the big smilers
            corner = QPainterPath()
            corner.moveTo(-sw - 1.5, mouth_y - 0.5)
            corner.quadTo(-sw - 4.5, mouth_y - 2.5, -sw - 3.5, mouth_y - 5.5)
            corner.moveTo(sw + 1.5, mouth_y - 0.5)
            corner.quadTo(sw + 4.5, mouth_y - 2.5, sw + 3.5, mouth_y - 5.5)
            p.drawPath(corner)

    # whisker dots
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.nose, 85))
    for sx in (-1, 1):
        for dx_, dy_ in ((13.0, 3.0), (18.0, 6.5), (9.0, 8.5)):
            p.drawEllipse(QPointF(sx * (b.muzzle_w * 0.5 - 2 + dx_ * 0.2), my + dy_), 1.4, 1.4)

    # ---- curly ears hang in front of the cheeks ---------------------------------
    if b.ears == "curly":
        for side in (-1, 1):
            _draw_curly_ear(p, b, outline, side, ear_twitch)

    p.restore()


def _paw_positions(b: Breed, pose: DogPose) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Screen positions (absolute) of the left and right front paws."""
    lx = CX - 42.0 * b.body_w
    ly = 314.0 - 15.0 * _clamp(pose.left_paw_lift)
    rx = CX + 42.0 * b.body_w
    ry = 314.0 - 15.0 * _clamp(pose.right_paw_lift)
    mb = _clamp(pose.mouse_blend)
    if mb > 0.001:
        mx = CX + MOUSE_X + pose.mouse_dx
        my = 305.0 + pose.mouse_dy
        rx = _mix(rx, mx, mb)
        ry = _mix(ry, my, mb)
    return (lx, ly), (rx, ry)


def _draw_arm(p: QPainter, b: Breed, outline: QColor, sx: float, sy: float,
              px: float, py: float) -> None:
    col = QColor(b.coat)
    start = QPointF(sx, sy)
    end = QPointF(px, py - 2.0)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(outline, 23.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(start, end)
    p.setPen(QPen(col, 17.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(start, end)


def _draw_paw(p: QPainter, b: Breed, outline: QColor, px: float, py: float,
              paw_scale: float) -> None:
    col = QColor(b.coat)
    paw_col = QColor(b.cream) if b.socks else col
    p.setPen(QPen(outline, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(paw_col)
    p.drawEllipse(QPointF(px, py), 17.0 * paw_scale, 13.0 * paw_scale)
    # toe lines
    p.setPen(QPen(outline, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for k in (-0.35, 0.0, 0.35):
        p.drawLine(QPointF(px + k * 16.0 * paw_scale, py + 2.0),
                   QPointF(px + k * 12.0 * paw_scale, py + 10.0 * paw_scale))


def _draw_paws(p: QPainter, b: Breed, pose: DogPose, cx: float, dy: float,
               stage: str = "all") -> None:
    outline = _outline(b)
    (lx, ly), (rx, ry) = _paw_positions(b, pose)
    lx += pose.x
    rx += pose.x
    ly += pose.y
    ry += pose.y
    if dy > 112.0:
        return
    # arms emerge from just behind the keyboard's top edge
    sy = KB_TOP + dy + 4.0
    lsx = cx - 30.0 * b.body_w
    rsx = cx + 30.0 * b.body_w
    lp_scale = 1.0 + 0.05 * _clamp(pose.left_paw_lift)
    rp_scale = 1.0 + 0.05 * _clamp(pose.right_paw_lift)
    if stage in ("all", "arms"):
        _draw_arm(p, b, outline, lsx, sy, lx, ly)
        _draw_arm(p, b, outline, rsx, sy, rx, ry)
    if stage in ("all", "paws"):
        _draw_paw(p, b, outline, lx, ly, lp_scale)
        _draw_paw(p, b, outline, rx, ry, rp_scale)


def _draw_shadow(p: QPainter, cx: float) -> None:
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(20, 24, 38, 36))
    p.drawEllipse(QPointF(cx + 2.0, 356.0), 104.0, 15.0)
    p.restore()


def _draw_burst(p: QPainter, x: float, y: float, u: float) -> None:
    if u <= 0.0 or u >= 1.0:
        return
    alpha = int(220 * (1.0 - u))
    p.save()
    p.setPen(QPen(QColor(255, 196, 84, alpha), 3.0, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap))
    for i in range(8):
        a = i * math.pi / 4.0 + u * 0.6
        r0 = 16.0 + 22.0 * u
        r1 = r0 + 10.0
        p.drawLine(QPointF(x + math.cos(a) * r0, y + math.sin(a) * r0),
                   QPointF(x + math.cos(a) * r1, y + math.sin(a) * r1))
    p.restore()


def _draw_dog(p: QPainter, pose: DogPose, t: float) -> None:
    b = pose.breed
    outline = _outline(b)
    cx = CX + pose.x
    by = pose.y

    if pose.shadow:
        _draw_shadow(p, cx)

    p.save()
    p.translate(cx, by)
    # hop / breathing motion uses pose.y; x offset is folded into cx above
    _front_tail(p, b, outline, float(pose.wag or 0.0))
    _front_body(p, b, outline)
    p.restore()

    p.save()
    p.translate(cx, by)
    _collar(p, b, outline)
    p.restore()

    _draw_head(p, b, cx, pose, t)

    # arms are drawn first so the keyboard hides them; only the paw shows on the keys
    dk = _clamp(pose.desk)
    dy = (1.0 - dk) * 118.0
    _draw_paws(p, b, pose, CX, dy, "arms")
    if dk > 0.004:
        _draw_keyboard(p, CX, pose, dy)
        _draw_mouse(p, CX, dy)
    _draw_paws(p, b, pose, CX, dy, "paws")


def draw_scene(
    p: QPainter,
    poses: Sequence[DogPose],
    bubbles: Sequence[Bubble],
    t: float,
    burst: Optional[Tuple[float, float, float]] = None,
    puffs: Optional[Sequence[Tuple[float, float, float]]] = None,
) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    for pose in poses:
        _draw_dog(p, pose, t)
    if burst is not None:
        _draw_burst(p, burst[0], burst[1], burst[2])
    if puffs:
        for px, py, pu in puffs:
            draw_puff(p, px, py, pu)
    for bubble in bubbles:
        _draw_bubble(p, bubble, t)


def draw_icon(p: QPainter, breed: Breed, size: int) -> None:
    """App icon: a portrait of the chosen dog on a rounded coloured tile."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale = size / 256.0
    p.save()
    p.scale(scale, scale)
    g = QLinearGradient(0, 0, 0, 256)
    g.setColorAt(0.0, QColor("#FFE9B8"))
    g.setColorAt(1.0, QColor("#FFB86B"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(4, 4, 248, 248), 54, 54)
    # clip to tile so the head never spills outside
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(4, 4, 248, 248), 54, 54)
    p.setClipPath(clip)
    pose = DogPose(breed=breed, shadow=False)
    p.save()
    p.translate(128, 142)
    p.scale(1.04, 1.04)
    p.save()
    p.translate(0, -HEAD_Y)
    _collar(p, breed, _outline(breed))
    p.restore()
    p.translate(-CX, -HEAD_Y)
    _draw_head(p, breed, CX, pose, 0.0)
    p.restore()
    p.restore()


def draw_tray_icon(p: QPainter, breed: Breed, size: int) -> None:
    """Head-only icon used for the system tray (transparent background)."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale = size / 240.0
    p.save()
    p.translate(size / 2.0, size / 2.0 + 2)
    p.scale(scale, scale)
    p.translate(-CX, -158)
    _draw_head(p, breed, CX, DogPose(breed=breed, shadow=False), 0.0)
    p.restore()


# ==========================================================================
# Side-view artwork for the shift-handover (two dogs standing nose to nose)
# ==========================================================================
GROUND_Y = 304.0


@dataclass
class SidePose:
    breed: Breed
    x: float = 0.0
    y: float = 0.0
    facing: float = 1.0       # +1 faces right, -1 faces left (animate through 0 to turn)
    frown: float = 0.0
    bark: float = 0.0
    walk: float = 0.0
    walk_phase: float = 0.0
    wag: float = 0.0
    mouth_open: float = 0.0
    blink: float = 0.0
    ear_twitch: float = 0.0
    head_tilt: float = 0.0
    shadow: bool = True


def draw_bubbles(p: QPainter, bubbles: Sequence[Bubble], t: float) -> None:
    for bubble in bubbles:
        _draw_bubble(p, bubble, t)


def draw_desk(p: QPainter, cx: float, pose: DogPose, desk: float = 1.0) -> None:
    """Draw the shared keyboard + mouse (used while two side-view dogs face off)."""
    dk = _clamp(desk)
    if dk <= 0.004:
        return
    dy = (1.0 - dk) * 118.0
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    _draw_keyboard(p, cx, pose, dy)
    _draw_mouse(p, cx, dy)
    p.restore()


def draw_puff(p: QPainter, x: float, y: float, u: float) -> None:
    """A cartoon poof cloud; *u* runs from 0 (just appearing) to 1 (gone)."""
    if u <= 0.0 or u >= 1.0:
        return
    grow = _ease_out(min(1.0, u / 0.55))
    alpha = 1.0 - _smooth((u - 0.42) / 0.58)
    if alpha <= 0.02:
        return
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    blobs = ((0, 0, 0, 32), (25, 32, 23, 30), (155, 30, 22, 32), (270, 26, 24, 34),
             (90, 28, 21, 28), (212, 30, 20, 26), (332, 28, 20, 28))
    for ang, dist, r, _ in blobs:
        a = math.radians(ang + u * 35.0)
        d = dist * grow * 1.2 + u * 12.0
        rr = r * (0.42 + 0.72 * grow) * (1.0 - 0.18 * u)
        p.setBrush(QColor(250, 250, 253, int(222 * alpha)))
        p.drawEllipse(QPointF(x + math.cos(a) * d, y + math.sin(a) * d * 0.82), rr, rr)
    # a few outward speed lines
    p.setPen(QPen(QColor(150, 158, 176, int(160 * alpha)), 2.6,
                  Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for ang in (-150, -30, 90, 210):
        a = math.radians(ang)
        r0 = 44.0 + 22.0 * grow
        r1 = r0 + 13.0
        p.drawLine(QPointF(x + math.cos(a) * r0, y + math.sin(a) * r0),
                   QPointF(x + math.cos(a) * r1, y + math.sin(a) * r1))
    p.restore()


def draw_side_scene(p: QPainter, poses: Sequence[SidePose],
                    bubbles: Optional[Sequence[Bubble]] = None, t: float = 0.0,
                    puffs: Optional[Sequence[Tuple[float, float, float]]] = None) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    for pose in poses:
        _draw_side_dog(p, pose, t)
    if puffs:
        for px, py, pu in puffs:
            draw_puff(p, px, py, pu)
    if bubbles:
        for bubble in bubbles:
            _draw_bubble(p, bubble, t)


def _draw_side_dog(p: QPainter, pose: SidePose, t: float) -> None:
    b = pose.breed
    outline = _outline(b)
    ox = CX + pose.x
    gy = GROUND_Y + pose.y
    facing = pose.facing
    if abs(facing) < 0.2:
        facing = 0.2 if facing >= 0 else -0.2

    if pose.shadow:
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 40 if b.fluffy else 34))
        p.drawEllipse(QPointF(ox, GROUND_Y + 5.0),
                      80.0 * min(1.0, abs(facing) + 0.25), 11.0)
        p.restore()

    p.save()
    p.translate(ox, gy)
    p.scale(facing, 1.0)

    leg_len = b.leg_len
    hs = b.head_scale * 0.98
    body_y = -(leg_len + 18.0)
    rx = 54.0 * b.body_w + 4.0
    ry = 33.0 + (3.0 if b.fluffy else 0.0)
    hx = 44.0
    hy = body_y - 50.0

    # ---- tail behind everything --------------------------------------------
    _draw_side_tail(p, b, outline, -rx + 7.0, body_y - 8.0, pose)

    # ---- four legs (far pair first, then the near pair) ---------------------
    leg_top = body_y + 16.0
    leg_bottom = -7.0
    far_col = QColor(b.coat).darker(116)
    walk = _clamp(pose.walk)

    def draw_leg(lx: float, phase: float, far: bool) -> None:
        sw = math.sin(pose.walk_phase + phase) * 11.0 * walk
        lift = max(0.0, math.cos(pose.walk_phase + phase)) * 5.5 * walk
        x1 = lx + sw
        y1 = leg_bottom - lift
        start = QPointF(lx, leg_top)
        end = QPointF(x1, y1)
        col = far_col if far else (QColor(b.cream) if b.socks else QColor(b.coat))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(outline, 17.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(start, end)
        p.setPen(QPen(col, 11.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(start, end)
        paw_col = far_col if far else (QColor(b.cream) if b.socks else QColor(b.coat))
        p.setPen(QPen(outline, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(paw_col)
        p.drawEllipse(QPointF(x1 + 3.5, y1 + 1.5), 10.5, 6.8)

    draw_leg(-38.0, 0.0, True)        # back far (diagonal with front near)
    draw_leg(24.0, math.pi, True)     # front far
    draw_leg(-24.0, math.pi, False)   # back near
    draw_leg(38.0, 0.0, False)        # front near

    # ---- body ---------------------------------------------------------------
    body = _ellipse_path(-2.0, body_y, rx, ry)
    body = body.united(_ellipse_path(30.0, body_y + 2.0, 33.0, 30.0))
    body = body.united(_ellipse_path(-34.0, body_y + 2.0, 30.0, 30.0))
    if b.fluffy:
        for dx, dy, r in ((-52, -8, 20), (-58, 8, 18), (52, -6, 20), (58, 10, 18),
                          (-30, -26, 20), (10, -28, 22), (34, -22, 20)):
            body = body.united(_ellipse_path(dx, body_y + dy, r, r))
    g = QLinearGradient(0, body_y - ry, 0, body_y + ry)
    g.setColorAt(0.0, QColor(b.coat).lighter(105))
    g.setColorAt(0.55, QColor(b.coat))
    g.setColorAt(1.0, QColor(b.coat_dark))
    p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPath(body)

    p.save()
    p.setClipPath(body)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.cream))
    p.drawEllipse(QPointF(32.0, body_y + 16.0), 30.0, 26.0)
    p.drawEllipse(QPointF(-2.0, body_y + ry * 0.84), rx * 0.78, ry * 0.40)
    if b.markings == "doberman":
        p.setBrush(_c(b.cream))
        p.drawEllipse(QPointF(16.0, body_y - 4.0), 15.0, 20.0)
    if b.head_shape in ("cloud", "puff") or b.markings == "poodle":
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat_dark, 155), 2.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for cx_, cy_, rr in ((-36, -10, 16), (0, -16, 18), (26, -4, 14), (-18, 10, 14)):
            fur = QPainterPath()
            fur.moveTo(cx_ - rr, body_y + cy_)
            fur.quadTo(cx_, body_y + cy_ + rr, cx_ + rr, body_y + cy_)
            p.drawPath(fur)
    p.restore()

    # ---- fluffy neck ruff (collie / samoyed) --------------------------------
    if b.ruff:
        ruff = QPainterPath()
        for dx, dy, r in ((38, -24, 22), (54, -8, 19), (24, -30, 19), (44, 8, 18)):
            ruff = ruff.united(_ellipse_path(dx, body_y + dy, r, r))
        rg = QRadialGradient(QPointF(40, body_y - 16), 48)
        rg.setColorAt(0.0, QColor("#FFFFFF"))
        rg.setColorAt(1.0, QColor("#E6E9F1" if b.markings == "samoyed" else "#EDEFF5"))
        p.setPen(QPen(outline, OUTLINE_W * 0.9, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(rg)
        p.drawPath(ruff)

    # ---- collar on the neck --------------------------------------------------
    p.save()
    p.translate(34.0, body_y - 26.0)
    p.rotate(34.0)
    cg = QLinearGradient(-6, 0, 6, 0)
    cg.setColorAt(0.0, QColor(b.collar).lighter(112))
    cg.setColorAt(1.0, QColor(b.collar).darker(110))
    p.setPen(QPen(QColor(b.collar).darker(150), 2.4))
    p.setBrush(cg)
    p.drawRoundedRect(QRectF(-5.5, -17.0, 11.0, 38.0), 5.5, 5.5)
    p.restore()
    p.setPen(QPen(QColor("#8C6A1F"), 2.0))
    p.setBrush(QColor("#FFD166"))
    p.drawEllipse(QPointF(49.0, body_y - 2.0), 6.5, 6.5)

    # ---- head ---------------------------------------------------------------
    p.save()
    p.translate(hx, hy)
    p.rotate(pose.head_tilt)
    p.scale(hs, hs)
    _draw_side_head(p, b, outline, pose)
    p.restore()

    # ---- bark arcs in front of the open mouth --------------------------------
    env = _clamp(pose.bark)
    if env > 0.03:
        mx = hx + (44.0 + 8.0) * hs
        my = hy + 4.0 * hs
        alpha = int(235 * min(1.0, env * 1.3))
        span = 54.0
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i, base_r in enumerate((13.0, 21.0, 29.0)):
            r = base_r * (0.84 + 0.4 * (1.0 - env)) * hs
            a = int(alpha * (1.0 - i * 0.18))
            if a <= 4:
                continue
            p.setPen(QPen(QColor(43, 48, 64, a), 3.0, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            center = QPointF(mx - (3.0 + i * 4.0), my)
            rect = QRectF(center.x() - r, center.y() - r, 2 * r, 2 * r)
            p.drawArc(rect, int(-span / 2.0 * 16), int(span * 16))
    p.restore()


def _draw_side_tail(p: QPainter, b: Breed, outline: QColor, ax: float, ay: float,
                    pose: SidePose) -> None:
    p.save()
    p.translate(ax, ay)
    p.rotate(-4.0 + pose.wag * 12.0)
    kind = b.tail
    if kind == "curl":
        path = QPainterPath()
        path.moveTo(0, 0)
        path.cubicTo(-26, -14, -38, -46, -24, -66)
        path.cubicTo(-12, -80, 10, -72, 8, -54)
        path.cubicTo(6, -42, -8, -40, -10, -50)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(outline, 25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(_c(b.coat), 19, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(_c(b.cream, 135), 6, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        tip = QPainterPath()
        tip.moveTo(-11, -64)
        tip.quadTo(-1, -70, 4, -60)
        p.drawPath(tip)
    elif kind == "plume":
        s = 1.08 if b.markings == "samoyed" else 1.0
        p.scale(s, s)
        path = QPainterPath()
        path.moveTo(2, 2)
        path.cubicTo(-20, -8, -42, -36, -40, -68)
        path.cubicTo(-38, -92, -18, -98, -8, -80)
        path.cubicTo(2, -62, 2, -34, 10, -10)
        path.closeSubpath()
        g = QLinearGradient(0, -92, 0, 0)
        g.setColorAt(0.0, QColor(b.coat).lighter(104))
        g.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(g)
        p.drawPath(path)
        p.setPen(QPen(_c(b.coat_dark, 170), 2.1, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for sx, sy, mx_, my_, ex, ey in ((-8, -18, -18, -44, -16, -66),
                                         (-16, -30, -28, -54, -24, -76)):
            fp = QPainterPath()
            fp.moveTo(sx, sy)
            fp.quadTo(mx_, my_, ex, ey)
            p.drawPath(fp)
        if b.markings in ("collie", "samoyed", "golden"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#FFFFFF" if b.markings == "samoyed" else b.cream))
            p.drawEllipse(QPointF(-30, -82), 12, 13)
    elif kind == "otter":
        path = QPainterPath()
        path.moveTo(0, 2)
        path.cubicTo(-24, -2, -46, -14, -56, -34)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(outline, 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
        p.setPen(QPen(_c(b.coat), 18, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)
    elif kind == "short":
        path = _ellipse_path(-12, -4, 16, 14)
        path = path.united(_ellipse_path(-22, -12, 10, 10))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(_c(b.coat))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(b.cream))
        p.drawEllipse(QPointF(-26, -15), 6, 6)
    elif kind == "docked":
        path = QPainterPath()
        path.moveTo(4, 6)
        path.cubicTo(-14, 0, -30, -18, -30, -40)
        path.cubicTo(-29, -50, -19, -50, -16, -38)
        path.cubicTo(-12, -20, -4, -6, 6, 2)
        path.closeSubpath()
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(_c(b.coat))
        p.drawPath(path)
    else:  # pom
        s = 1.06 if b.markings == "bichon" else 0.98
        p.translate(-20, -26)
        p.scale(s, s)
        path = _ellipse_path(0, 0, 16, 16)
        path = path.united(_ellipse_path(-12, 6, 11, 11))
        path = path.united(_ellipse_path(4, -14, 11, 11))
        path = path.united(_ellipse_path(-6, -12, 10, 10))
        g = QRadialGradient(QPointF(-2, -4), 30)
        g.setColorAt(0.0, QColor(b.coat).lighter(106))
        g.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W / s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(g)
        p.drawPath(path)
    p.restore()


def _side_ear(p: QPainter, b: Breed, outline: QColor, ox: float, oy: float,
              scale: float, shaded: bool = False) -> None:
    es = b.ear_size * scale
    p.save()
    p.translate(ox, oy)
    p.scale(es, es)
    ear = QPainterPath()
    if b.ears == "pointed":
        ear.moveTo(-15, 16)
        ear.cubicTo(-20, -8, -16, -40, -4, -62)
        ear.cubicTo(2, -68, 9, -60, 12, -44)
        ear.cubicTo(17, -22, 18, -2, 14, 14)
    else:
        ear.moveTo(-18, 14)
        ear.cubicTo(-26, -6, -24, -34, -10, -50)
        ear.cubicTo(-2, -58, 8, -48, 13, -32)
        ear.cubicTo(18, -16, 18, 0, 14, 14)
    ear.closeSubpath()
    g = QLinearGradient(0, -58, 0, 16)
    if shaded:
        g.setColorAt(0.0, QColor(b.coat).darker(112))
        g.setColorAt(1.0, QColor(b.coat_dark))
    else:
        g.setColorAt(0.0, QColor(b.coat).lighter(106))
        g.setColorAt(1.0, QColor(b.coat))
    p.setPen(QPen(outline, OUTLINE_W / es, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPath(ear)
    inner = QPainterPath()
    inner.moveTo(-6, 6)
    inner.cubicTo(-13, -10, -12, -30, -3, -42)
    inner.cubicTo(3, -47, 9, -38, 11, -24)
    inner.cubicTo(13, -12, 12, 0, 9, 6)
    inner.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.ear_inner))
    p.drawPath(inner)
    if b.ears == "semi":
        fold = QPainterPath()
        fold.moveTo(-13, -34)
        fold.quadTo(-2, -56, 12, -44)
        fold.cubicTo(14, -32, 4, -26, -6, -30)
        fold.closeSubpath()
        p.setPen(QPen(outline, 2.6 / es, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(_c(b.coat_dark))
        p.drawPath(fold)
    p.restore()


def _draw_side_head(p: QPainter, b: Breed, outline: QColor, pose: SidePose) -> None:
    """Head in profile, facing +x, origin at the head centre."""
    m = b.markings
    twitch = 1.0 + 0.07 * _clamp(pose.ear_twitch)

    # ---- ears behind the head ------------------------------------------------
    if b.ears in ("erect", "semi", "pointed"):
        _side_ear(p, b, outline, 10.0, -22.0, 0.82 * twitch, shaded=True)
        _side_ear(p, b, outline, -5.0, -20.0, twitch)
    elif b.ears == "curly" and m == "bichon":
        ear = _ellipse_path(-16, -4, 16, 18)
        ear = ear.united(_ellipse_path(-19, 11, 12, 12))
        eg = QRadialGradient(QPointF(-20, -10), 30)
        eg.setColorAt(0.0, QColor("#FFFFFF"))
        eg.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(eg)
        p.drawPath(ear)

    # ---- head silhouette ------------------------------------------------------
    head = _ellipse_path(0, 0, 33, 30)
    if b.head_shape in ("cloud", "puff"):
        for dx, dy, r in ((-20, -14, 13), (16, -16, 13), (-24, 4, 12), (24, 4, 12),
                          (-12, 18, 12), (14, 18, 12), (0, -22, 13)):
            head = head.united(_ellipse_path(dx, dy, r, r))
    elif b.head_shape in ("wedge", "sleek"):
        head = head.united(_ellipse_path(20, 8, 20, 17))
    g = QRadialGradient(QPointF(-8, -12), 70)
    g.setColorAt(0.0, QColor(b.coat).lighter(108))
    g.setColorAt(1.0, QColor(b.coat))
    p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(g)
    p.drawPath(head)

    # ---- markings clipped to the head -----------------------------------------
    p.save()
    p.setClipPath(head)
    p.setPen(Qt.PenStyle.NoPen)
    cream = _c(b.cream)
    if m == "husky":
        p.setBrush(cream)
        p.drawEllipse(QPointF(14, 14), 26, 18)
        _tilted_oval(p, 8, -19, 12, 6.5, -10)
    elif m == "shiba" or m == "dahuang":
        p.setBrush(cream)
        p.drawEllipse(QPointF(14, 15), 22, 15)
        _tilted_oval(p, 8, -17, 5.5, 3.2, -10)
    elif m == "corgi":
        p.setBrush(cream)
        p.drawEllipse(QPointF(18, -10), 9.5, 23)
        p.drawEllipse(QPointF(16, 15), 22, 15)
    elif m == "collie":
        p.setBrush(cream)
        p.drawEllipse(QPointF(18, -14), 8.0, 24)
        p.drawEllipse(QPointF(14, 14), 23, 17)
    elif m == "doberman":
        p.setBrush(_c("#D08B55"))
        _tilted_oval(p, 8, -19, 7.5, 4.4, -14)
        p.setBrush(_c(b.cream, 240))
        p.drawEllipse(QPointF(16, 14), 18, 14)
    if b.head_shape in ("cloud", "puff"):
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat_dark, 160), 2.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for pts in (((-22, -14), (-12, -22), (-2, -24)), ((-24, 8), (-18, 16), (-8, 20)),
                    ((14, 20), (22, 16), (28, 8))):
            fur = QPainterPath()
            fur.moveTo(*pts[0])
            fur.quadTo(pts[1][0], pts[1][1], pts[2][0], pts[2][1])
            p.drawPath(fur)
    p.restore()

    # ---- poodle top-knot -------------------------------------------------------
    if m == "poodle":
        knot = _ellipse_path(-2, -26, 15, 14)
        knot = knot.united(_ellipse_path(11, -24, 11, 11))
        knot = knot.united(_ellipse_path(-14, -20, 11, 11))
        kg = QRadialGradient(QPointF(-4, -30), 28)
        kg.setColorAt(0.0, QColor(b.coat).lighter(112))
        kg.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(kg)
        p.drawPath(knot)

    # ---- eye & stern brow --------------------------------------------------------
    ex, ey = 9.0, -4.5
    blink = _clamp(float(pose.blink or 0.0))
    bark = float(pose.bark)
    if bark > 0.58:
        path = QPainterPath()
        path.moveTo(ex - 8, ey - 6)
        path.quadTo(ex + 9, ey - 1, ex - 8, ey + 6)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2A211D"), 3.4, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    elif blink >= 0.82:
        path = QPainterPath()
        path.moveTo(ex - 7, ey + 1)
        path.quadTo(ex, ey + 5, ex + 7, ey + 1)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#2A211D"), 3.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawPath(path)
    else:
        ry = 8.6 * (1.0 - 0.82 * blink)
        if b.eye_style == "husky":
            p.setPen(QPen(QColor("#27384A"), 2.2))
            eg = QRadialGradient(QPointF(ex - 1.5, ey - 2), 11)
            eg.setColorAt(0.0, QColor("#D4F4FF"))
            eg.setColorAt(0.45, QColor(b.eye))
            eg.setColorAt(1.0, QColor("#2C7CB0"))
            p.setBrush(eg)
            p.drawEllipse(QPointF(ex, ey), 7.6, ry + 0.2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#131A24"))
            p.drawEllipse(QPointF(ex + 0.4, ey + 0.5), 3.6, max(1.0, ry * 0.6))
        else:
            p.setPen(QPen(QColor(b.eye).darker(135), 1.4))
            eg = QRadialGradient(QPointF(ex - 2, ey - 3), 12)
            if b.eye_style == "amber":
                eg.setColorAt(0.0, QColor("#E7B36B"))
                eg.setColorAt(0.5, QColor(b.eye))
                eg.setColorAt(1.0, QColor("#3F2612"))
            else:
                eg.setColorAt(0.0, QColor(b.eye).lighter(170))
                eg.setColorAt(0.55, QColor(b.eye))
                eg.setColorAt(1.0, QColor(b.eye).darker(160))
            p.setBrush(eg)
            p.drawEllipse(QPointF(ex, ey), 7.4, ry)
            if b.eye_style == "amber":
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#2A1709"))
                p.drawEllipse(QPointF(ex + 0.5, ey + 0.3), 3.3, max(1.0, ry * 0.58))
        k = ry / 8.6
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawEllipse(QPointF(ex - 2.2, ey - 3.2 * k), 2.5 * k + 0.3, 2.5 * k + 0.3)
        p.setBrush(QColor(255, 255, 255, 170))
        p.drawEllipse(QPointF(ex + 2.6, ey + 2.8 * k), 1.4, 1.4)

    frown = _clamp(pose.frown)
    if frown > 0.02:
        coat_c = QColor(b.coat_dark)
        lum = 0.299 * coat_c.red() + 0.587 * coat_c.green() + 0.114 * coat_c.blue()
        if lum < 95:
            brow_col = QColor(122, 56, 26, int(255 * (0.4 + 0.6 * frown)))
            if b.markings != "doberman":
                brow_col = QColor(240, 240, 240, int(220 * frown))
        else:
            brow_col = QColor(59, 43, 35, int(255 * (0.4 + 0.6 * frown)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(brow_col, 3.0 + 2.2 * frown, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(-5.0, -21.0), QPointF(22.0, -11.5))

    # ---- muzzle ------------------------------------------------------------------
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.coat_dark, 80))
    p.drawEllipse(QPointF(26.0, 18.0), 20.0, 5.0)
    p.setBrush(cream)
    p.drawEllipse(QPointF(18.0, 3.0), 17.0, 13.0)
    mg = QRadialGradient(QPointF(22, 2), 30)
    mg.setColorAt(0.0, QColor(b.cream).lighter(103))
    mg.setColorAt(1.0, QColor(b.cream).darker(103))
    p.setBrush(mg)
    p.drawEllipse(QPointF(27.0, 6.0), 18.0, 14.0)

    # nose
    ng = QLinearGradient(0, -6, 0, 6)
    ng.setColorAt(0.0, QColor(b.nose).lighter(132))
    ng.setColorAt(1.0, QColor(b.nose))
    nose = QPainterPath()
    nose.moveTo(35.0, -2.0)
    nose.cubicTo(39.0, -8.0, 48.0, -6.0, 48.0, 0.0)
    nose.cubicTo(48.0, 5.0, 41.0, 7.0, 35.0, 3.0)
    nose.closeSubpath()
    p.setPen(QPen(QColor(b.nose).darker(135), 1.5))
    p.setBrush(ng)
    p.drawPath(nose)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 125))
    p.drawEllipse(QPointF(40.0, -2.2), 2.3, 1.2)

    # lip line + open jaw / smile
    mo = _clamp(max(pose.mouth_open, 0.95 * bark))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#3B2B23"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    lip = QPainterPath()
    lip.moveTo(40.0, 5.0)
    lip.quadTo(32.0, 10.0, 23.0, 9.0)
    p.drawPath(lip)
    if mo > 0.05:
        jaw = QPainterPath()
        jaw.moveTo(23.0, 8.0)
        jaw.lineTo(40.5, 4.8)
        jaw.cubicTo(44.0, 9.0 + 12.0 * mo, 34.0, 15.0 + 19.0 * mo, 23.0, 12.0 + 6.0 * mo)
        jaw.closeSubpath()
        p.setPen(QPen(QColor("#3B2B23"), 2.4, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QColor("#5C2E2E"))
        p.drawPath(jaw)
        if b.tongue:
            p.save()
            p.translate(30.0, 11.0 + 8.0 * mo)
            p.rotate(24.0)
            tw = 10.0 * b.tongue_scale
            th = (5.5 + 3.5 * mo) * b.tongue_scale
            tg = QLinearGradient(0, -th, 0, th)
            tg.setColorAt(0.0, QColor("#FFA8BC"))
            tg.setColorAt(1.0, QColor("#FF7F9C"))
            p.setPen(QPen(QColor("#D96C86"), 1.8))
            p.setBrush(tg)
            p.drawRoundedRect(QRectF(-tw * 0.45, -th, tw * 0.9, th * 2.0), th, th)
            p.restore()
    else:
        p.setPen(QPen(QColor("#3B2B23"), 2.2, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        sm = QPainterPath()
        sm.moveTo(23.0, 9.0)
        sm.quadTo(32.0, 12.5, 39.0, 6.0)
        p.drawPath(sm)

    # whisker dots
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(b.nose, 88))
    for dx_, dy_ in ((27.0, 10.0), (32.0, 12.0), (23.0, 15.0)):
        p.drawEllipse(QPointF(dx_, dy_), 1.3, 1.3)

    # ---- floppy / poodle-curly ears hang over the side of the head ------------
    if b.ears == "floppy":
        L = b.ear_len
        ear = QPainterPath()
        ear.moveTo(-8, -18)
        ear.cubicTo(4, -14, 10, 0, 8, 22 * L)
        ear.cubicTo(6, 38 * L, -12, 42 * L, -18, 28 * L)
        ear.cubicTo(-22, 12, -18, -6, -8, -18)
        ear.closeSubpath()
        eg = QLinearGradient(0, -18, 0, 40 * L)
        eg.setColorAt(0.0, QColor(b.coat_dark).lighter(108))
        eg.setColorAt(1.0, QColor(b.coat_dark))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(eg)
        p.drawPath(ear)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat, 140), 2.0, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for k in (0.3, 0.55, 0.8):
            fp = QPainterPath()
            fp.moveTo(-14, 26 * L * k)
            fp.quadTo(-6, 30 * L * k, 2, 22 * L * k)
            p.drawPath(fp)
        if b.feathering:
            p.setPen(QPen(outline, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(_c(b.coat_dark))
            for tx, ty, rx_, ry_, rot in ((-11, 34, 5.5, 11, 10), (-3, 38, 5.5, 12, -4)):
                p.save()
                p.translate(tx, ty * L)
                p.rotate(rot)
                p.drawEllipse(QPointF(0, ry_ * 0.5), rx_, ry_)
                p.restore()
    elif b.ears == "curly" and m == "poodle":
        ear = QPainterPath()
        for cx_, cy_, rx_, ry_ in ((-10, -10, 12, 12), (-14, 2, 13, 13), (-16, 15, 12, 12),
                                   (-12, 26, 10, 10), (-6, 32, 8, 8)):
            ear = ear.united(_ellipse_path(cx_, cy_, rx_, ry_))
        eg = QLinearGradient(0, -20, 0, 40)
        eg.setColorAt(0.0, QColor(b.coat_dark).lighter(108))
        eg.setColorAt(1.0, QColor(b.coat_dark).darker(106))
        p.setPen(QPen(outline, OUTLINE_W, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(eg)
        p.drawPath(ear)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_c(b.coat, 150), 1.9, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        for sx, sy, mx_, my_, ex, ey in ((-13, -4, -6, 0, -12, 6),
                                         (-16, 10, -9, 16, -15, 20)):
            sw = QPainterPath()
            sw.moveTo(sx, sy)
            sw.quadTo(mx_, my_, ex, ey)
            p.drawPath(sw)