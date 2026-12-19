"""The transparent always-on-top desktop pet window and its animation logic."""
from __future__ import annotations

import math
import random
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
    QWidget,
)

from . import __version__
from . import config as cfgmod
from .breeds import BREEDS, BREED_MAP, Breed, get_breed
from .keymap import key_label
from .painter import (
    Bubble,
    CX,
    DogPose,
    H,
    SidePose,
    W,
    bubble_width,
    draw_desk,
    draw_scene,
    draw_side_scene,
    draw_tray_icon,
)

# ---------------------------------------------------------------------------
# Animation constants (seconds)
# ---------------------------------------------------------------------------
PAW_DUR = 0.28
KEY_DUR = 0.26
BLINK_DUR = 0.20
EAR_DUR = 0.38

# Shift-handover timeline: newcomer trots in -> nose-to-nose barking exchange
# -> old dog spins around and runs off -> newcomer settles at the desk.
ENTER = 1.0
FACE = 3.1
LEAVE = 1.15
SETTLE = 0.6
SWITCH_TOTAL = ENTER + FACE + LEAVE + SETTLE

SIDE_HALF = 96.0          # origin offset of each standing dog from the centre
SIDE_START = -300.0       # off-screen start position of the newcomer
SIDE_OLD_START = 26.0     # where the old dog stands up from (masked by the poof)
SIDE_EXIT = 314.0         # off-screen exit position of the old dog

# (time after FACE starts, who barks, which line)
BARKS: Tuple[Tuple[float, str, str], ...] = (
    (0.20, "old", "main"),
    (0.82, "new", "peak"),
    (1.44, "old", "peak"),
    (2.06, "new", "main"),
    (2.64, "both", "peak"),
)
BARK_ATTACK = 0.05
BARK_HOLD = 0.13
BARK_RELEASE = 0.30


# ---------------------------------------------------------------------------
# Tiny math helpers
# ---------------------------------------------------------------------------
def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def _smooth(x: float) -> float:
    x = _clamp(x)
    return x * x * (3.0 - 2.0 * x)


def _tri_pulse(x: float) -> float:
    x = _clamp(x)
    return math.sin(math.pi * x)


def _bump(x: float, center: float, width: float) -> float:
    if width <= 0.0:
        return 0.0
    return _tri_pulse((x - center + width / 2.0) / width)


def _bark_env(x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x < BARK_ATTACK:
        return _smooth(x / BARK_ATTACK)
    if x < BARK_ATTACK + BARK_HOLD:
        return 1.0
    rel = x - BARK_ATTACK - BARK_HOLD
    if rel < BARK_RELEASE:
        return 1.0 - _smooth(rel / BARK_RELEASE)
    return 0.0


# ---------------------------------------------------------------------------
# Global keyboard / mouse listener (pynput)
# ---------------------------------------------------------------------------
class InputBridge:
    """Forwards global key presses and relative mouse motion to the window.

    Listeners are started on daemon threads and are completely optional: if
    pynput is missing or fails (e.g. restricted environments), the pet still
    runs, it simply doesn't react to input until restarted.
    """

    def __init__(self, on_key_press, on_key_release, on_mouse) -> None:
        self._on_key_press = on_key_press
        self._on_key_release = on_key_release
        self._on_mouse = on_mouse
        self._kb_listener = None
        self._mouse_listener = None
        self._pressed = set()
        self._lock = threading.Lock()
        self._last_pos: Optional[Tuple[int, int]] = None
        self.active = False

    def start(self) -> bool:
        try:
            from pynput import keyboard, mouse  # type: ignore
        except Exception:
            return False

        def _press(key):
            try:
                label = key_label(key)
                if not label:
                    return
                k = getattr(key, "vk", None) or label
                with self._lock:
                    if k in self._pressed:
                        return          # auto-repeat: ignore
                    self._pressed.add(k)
                self._on_key_press(label, k)
            except Exception:
                pass

        def _release(key):
            try:
                k = getattr(key, "vk", None) or key_label(key)
                with self._lock:
                    self._pressed.discard(k)
                label = key_label(key)
                if label:
                    self._on_key_release(label, k)
            except Exception:
                pass

        def _move(x, y):
            try:
                with self._lock:
                    last = self._last_pos
                    self._last_pos = (x, y)
                if last is None:
                    return
                dx, dy = x - last[0], y - last[1]
                if dx or dy:
                    self._on_mouse(dx, dy)
            except Exception:
                pass

        try:
            self._kb_listener = keyboard.Listener(on_press=_press, on_release=_release)
            self._mouse_listener = mouse.Listener(on_move=_move)
            self._kb_listener.daemon = True
            self._mouse_listener.daemon = True
            self._kb_listener.start()
            self._mouse_listener.start()
            self.active = True
            return True
        except Exception:
            self.active = False
            return False

    def stop(self) -> None:
        for listener in (self._kb_listener, self._mouse_listener):
            try:
                if listener is not None:
                    listener.stop()
            except Exception:
                pass
        self._kb_listener = None
        self._mouse_listener = None
        self.active = False


# ---------------------------------------------------------------------------
# The pet window
# ---------------------------------------------------------------------------
class PetWindow(QWidget):
    def __init__(self, cfg: Dict[str, Any], start_listeners: bool = True,
                 enable_tray: bool = True) -> None:
        super().__init__()
        self.cfg = cfg
        if self.cfg.get("breed") not in BREED_MAP:
            self.cfg["breed"] = BREEDS[0].id
        self.breed_id: str = self.cfg["breed"]

        self.setWindowTitle("Bark Bark")
        self.setFixedSize(W, H)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        now = time.monotonic()
        self._last_tick = now
        self._frame: Optional[QImage] = None
        self._menu = QMenu(self)
        self._settings_dialog = None
        self._tray: Optional[QSystemTrayIcon] = None
        self._listeners: Optional[InputBridge] = None

        # input-driven state
        self.left_up_until = 0.0
        self.right_up_until = 0.0
        self._last_paw = "right"   # first key press raises the left paw
        self.active_key: Optional[str] = None
        self.active_key_until = 0.0
        self.mode = "keyboard"
        self.mouse_target_x = 0.0
        self.mouse_target_y = 0.0
        self.dmx = 0.0
        self.dmy = 0.0
        self.mouse_blend = 0.0
        self.pant_start = 0.0
        self.pant_until = 0.0

        # idle state
        energy = get_breed(self.breed_id).energy
        self.blink_until = 0.0
        self.next_blink = now + random.uniform(1.2, 2.6)
        self.ear_until = 0.0
        self.next_ear = now + random.uniform(1.6, 3.4)
        self.next_pant = now + random.uniform(3.0, 6.0)

        # bubbles & switching
        self.bubbles: List[Bubble] = []
        self.switch: Optional[Dict[str, Any]] = None
        self.pending_switch: Optional[str] = None
        self._pressed: set = set()

        self._restore_position()

        # timer (~60 fps)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

        if enable_tray:
            self._setup_tray()

        if start_listeners:
            self._listeners = InputBridge(self._on_key_press, self._on_key_release,
                                          self._on_mouse_delta)
            self._listeners.start()

        self._update_tooltip()

        if not self.cfg.get("greeted"):
            self.cfg["greeted"] = True
            cfgmod.save_config(self.cfg)
            name = self.display_name(self.breed_id)
            self.bubbles.append(Bubble(f"汪！我是{name}", time.monotonic(), dx=0.0,
                                       size=13, life=2.2, y0=86.0))

    # ------------------------------------------------------------------ tray
    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self._make_tray_icon(), self)
        tray.setContextMenu(self._menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray

    def _make_tray_icon(self) -> QIcon:
        breed = get_breed(self.breed_id)
        pix = QPixmap(64, 64)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        draw_tray_icon(p, breed, 64)
        p.end()
        return QIcon(pix)

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_visible()

    def toggle_visible(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()

    def _update_tooltip(self) -> None:
        if self._tray is not None:
            b = get_breed(self.breed_id)
            self._tray.setToolTip(f"Bark Bark · {b.name}（{b.temperament}）\n"
                                  "左键拖动 · 右键菜单")

    # -------------------------------------------------------------- menu / ui
    def _populate_menu(self, menu: QMenu) -> None:
        menu.clear()
        title = QAction(f"Bark Bark v{__version__}", self)
        title.setEnabled(False)
        menu.addAction(title)
        menu.addSeparator()

        sub = menu.addMenu("换一只狗狗")
        current = self.breed_id if self.switch is None else self.switch["new_id"]
        for b in BREEDS:
            act = QAction(f"{b.name} · {b.temperament}", self)
            act.setCheckable(True)
            act.setChecked(b.id == current)
            act.triggered.connect(lambda checked=False, bid=b.id: self.request_switch(bid))
            sub.addAction(act)

        act_b = QAction("显示按键气泡", self)
        act_b.setCheckable(True)
        act_b.setChecked(bool(self.cfg.get("show_bubbles", True)))
        act_b.triggered.connect(self._toggle_bubbles)
        menu.addAction(act_b)

        act_s = QAction("键鼠同步", self)
        act_s.setCheckable(True)
        act_s.setChecked(bool(self.cfg.get("sync_enabled", True)))
        act_s.triggered.connect(self._toggle_sync)
        menu.addAction(act_s)

        act_n = QAction("给当前狗狗改名…", self)
        act_n.triggered.connect(self._rename_current)
        menu.addAction(act_n)
        menu.addSeparator()

        act_set = QAction("设置…", self)
        act_set.triggered.connect(self.open_settings)
        menu.addAction(act_set)

        act_about = QAction("关于 Bark Bark…", self)
        act_about.triggered.connect(self._show_about)
        menu.addAction(act_about)

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self.quit_app)
        menu.addAction(act_quit)

    def _toggle_bubbles(self, checked: bool) -> None:
        self.cfg["show_bubbles"] = bool(checked)
        cfgmod.save_config(self.cfg)

    def _toggle_sync(self, checked: bool) -> None:
        self.cfg["sync_enabled"] = bool(checked)
        cfgmod.save_config(self.cfg)

    def open_settings(self) -> None:
        from .settings_dialog import SettingsDialog
        dlg = SettingsDialog(self.cfg, self.breed_id, self)
        if dlg.exec():
            data = dlg.result_data()
            self.cfg["show_bubbles"] = data["show_bubbles"]
            self.cfg["sync_enabled"] = data["sync_enabled"]
            if data["name"]:
                self.cfg.setdefault("names", {})[self.breed_id] = data["name"]
            else:
                self.cfg.setdefault("names", {}).pop(self.breed_id, None)
            cfgmod.save_config(self.cfg)
            self._update_tooltip()
            if data["breed"] != self.breed_id:
                self.request_switch(data["breed"])

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "关于 Bark Bark",
            f"<b>Bark Bark v{__version__}</b><br>"
            "十一只常见狗狗的键鼠同步桌面宠物。<br><br>"
            "在键盘上敲字，狗狗会抬起爪子、按下按键并冒出气泡；"
            "移动鼠标，狗狗会用爪子去追鼠标。<br>"
            "右键菜单「换一只狗狗」可以换班：新来的狗狗小跑进场，"
            "两只狗隔着键盘面对面叫几声，老员工转身跑开，新狗狗坐下上岗。<br><br>"
            "按键只在本机内存里用于显示对应的键帽与气泡，不保存、不上传。<br>"
            f"开源协议 MIT · <a href='{cfgmod.REPO_URL}'>{cfgmod.REPO_URL}</a>",
        )

    def quit_app(self) -> None:
        try:
            if self._listeners is not None:
                self._listeners.stop()
        except Exception:
            pass
        self._save_position()
        self._timer.stop()
        if self._tray is not None:
            self._tray.hide()
        QApplication.quit()

    # ------------------------------------------------------------- input glue
    def _on_key_press(self, label: str, vk: Any) -> None:
        if self.switch is not None or not self.cfg.get("sync_enabled", True):
            return
        now = time.monotonic()
        if self._last_paw == "left":
            self.right_up_until = now + PAW_DUR
            self._last_paw = "right"
        else:
            self.left_up_until = now + PAW_DUR
            self._last_paw = "left"
        self.active_key = label
        self.active_key_until = now + KEY_DUR
        self.mode = "keyboard"
        if self.cfg.get("show_bubbles", True):
            size = 15 if len(label) <= 2 else 12
            while len(self.bubbles) >= 5:
                self.bubbles.pop(0)
            dx = self._pick_bubble_dx(label, size)
            self.bubbles.append(Bubble(label, now, dx=dx, life=1.15, size=size, y0=92.0))
        self._set_pant(now, 1.1)

    def _on_key_release(self, label: str, vk: Any) -> None:
        pass

    def _on_key(self, label: str, vk: Any = None) -> None:
        """Test hook mirroring a raw key press."""
        self._on_key_press(label, vk)

    def _pick_bubble_dx(self, text: str, size: int) -> float:
        w = bubble_width(text, size)
        now = time.monotonic()
        live = [b for b in self.bubbles if now - b.t0 <= b.life]
        limit = CX - 14.0
        for dx in (0.0, 74.0, -74.0, 138.0, -138.0, 37.0, -37.0, 108.0, -108.0):
            if abs(dx) + w / 2.0 > limit:
                continue
            ok = True
            for b in live:
                if abs(dx - b.dx) < (w + bubble_width(b.text, b.size)) / 2.0 + 6.0:
                    ok = False
                    break
            if ok:
                return dx
        # fall back: farthest available slot, clamped so the bubble stays on canvas
        return max(-(limit - w / 2.0), min(limit - w / 2.0, -74.0 if not live else live[-1].dx - 30.0))

    def _on_mouse_delta(self, dx: float, dy: float) -> None:
        if self.switch is not None or not self.cfg.get("sync_enabled", True):
            return
        now = time.monotonic()
        self.mode = "mouse"
        self._last_mouse_time = now
        self.mouse_target_x = _clamp(self.mouse_target_x + dx * 1.15, -40.0, 40.0)
        self.mouse_target_y = _clamp(self.mouse_target_y + dy * 1.15, -20.0, 16.0)
        self._set_pant(now, 1.0)

    def _on_mouse(self, dx: float, dy: float) -> None:
        """Test hook mirroring raw mouse movement."""
        self._on_mouse_delta(dx, dy)

    def _set_pant(self, now: float, dur: float) -> None:
        if now >= self.pant_until:
            self.pant_start = now
            self.pant_until = now + dur
        else:
            self.pant_until = max(self.pant_until, now + dur * 0.75)

    # --------------------------------------------------------------- envelopes
    def _pant_env(self, now: float) -> float:
        if now <= self.pant_start or now >= self.pant_until:
            return 0.0
        total = self.pant_until - self.pant_start
        rin = _smooth((now - self.pant_start) / 0.16)
        rout = _clamp((self.pant_until - now) / min(0.45, total * 0.5))
        return min(rin, _smooth(rout))

    def _paw_amt(self, now: float, until: float) -> float:
        t0 = until - PAW_DUR
        if now <= t0 or now >= until:
            return 0.0
        x = (now - t0) / PAW_DUR
        return math.sin(math.pi * x) ** 0.9

    def _key_amt(self, now: float) -> float:
        t0 = self.active_key_until - KEY_DUR
        if now <= t0 or now >= self.active_key_until:
            return 0.0
        x = (now - t0) / KEY_DUR
        return (1.0 - x) ** 2

    def _blink_amt(self, now: float) -> float:
        t0 = self.blink_until - BLINK_DUR
        if now <= t0 or now >= self.blink_until:
            return 0.0
        x = (now - t0) / BLINK_DUR
        return round(math.sin(math.pi * x), 3)

    def _ear_amt(self, now: float) -> float:
        t0 = self.ear_until - EAR_DUR
        if now <= t0 or now >= self.ear_until:
            return 0.0
        x = (now - t0) / EAR_DUR
        return math.sin(math.pi * x) ** 2

    # ------------------------------------------------------------------ ticks
    def _tick(self) -> None:
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now
        if dt <= 0.0 or dt > 0.25:
            dt = 0.016

        energy = get_breed(self.breed_id).energy
        if now >= self.next_blink:
            self.blink_until = now + BLINK_DUR
            self.next_blink = now + random.uniform(3.6 - 1.0 * energy, 6.4 - 1.2 * energy)
        if now >= self.next_ear:
            self.ear_until = now + EAR_DUR
            self.next_ear = now + random.uniform(6.0 - 2.2 * energy, 11.0 - 3.0 * energy)
        if now >= self.next_pant:
            if self.switch is None:
                self._set_pant(now, 1.0 + 0.5 * energy)
            self.next_pant = now + random.uniform(7.0 - 2.5 * energy, 12.0 - 3.0 * energy)

        # smooth mouse-following paw
        k_follow = 1.0 - math.exp(-dt * 17.0)
        self.dmx += (self.mouse_target_x - self.dmx) * k_follow
        self.dmy += (self.mouse_target_y - self.dmy) * k_follow
        k_decay = math.exp(-dt * 7.5)
        self.mouse_target_x *= k_decay
        self.mouse_target_y *= k_decay
        if self.mode == "mouse" and now - getattr(self, "_last_mouse_time", 0.0) > 1.4:
            self.mode = "keyboard"
        target_blend = 1.0 if self.mode == "mouse" else 0.0
        self.mouse_blend += (target_blend - self.mouse_blend) * (1.0 - math.exp(-dt * 22.0))

        self.bubbles = [b for b in self.bubbles if now - b.t0 <= b.life + 0.05]

        if self.switch is not None:
            self._step_switch(now)

        self.update()

    # -------------------------------------------------------- switch animation
    def _bark_levels(self, f: float) -> Tuple[float, float]:
        old_e = 0.0
        new_e = 0.0
        for bt, who, _kind in BARKS:
            e = _bark_env(f - bt)
            if who in ("old", "both"):
                old_e = max(old_e, e)
            if who in ("new", "both"):
                new_e = max(new_e, e)
        return old_e, new_e

    def _bark_size(self, breed: Breed) -> int:
        if breed.frown >= 0.6:
            return 19          # the boss barks loud
        if breed.energy >= 0.75:
            return 17
        return 16

    def _spawn_bark(self, sw: Dict[str, Any], who: str, kind: str, now: float) -> None:
        targets = []
        if who in ("old", "both"):
            targets.append((sw["old"], SIDE_HALF, kind))
        if who in ("new", "both"):
            targets.append((sw["new"], -SIDE_HALF, kind))
        for breed, dx, kd in targets:
            text = breed.bark_peak if kd == "peak" else breed.bark_main
            size = self._bark_size(breed)
            if who == "both":
                dx = dx * 1.06
            self.bubbles.append(Bubble(text, now, dx=dx, life=0.92, size=size, y0=88.0))

    def _step_switch(self, now: float) -> None:
        sw = self.switch
        if sw is None:
            return
        elapsed = now - sw["t0"]
        f = elapsed - ENTER
        s = elapsed - ENTER - FACE - LEAVE

        # bark exchange while the two dogs face each other
        if f >= 0.0:
            for i, (bt, who, kind) in enumerate(BARKS):
                if i >= sw["barks_done"] and f >= bt:
                    sw["barks_done"] = i + 1
                    self._spawn_bark(sw, who, kind, now)

        # the newcomer announces its name once the old dog has left
        if not sw["named"] and s >= 0.02:
            sw["named"] = True
            self.bubbles.clear()
            if self.cfg.get("show_bubbles", True):
                name = self.display_name(sw["new_id"])
                self.bubbles.append(Bubble(f"我是{name}！", now, dx=0.0, size=14, y0=96.0,
                                           life=1.9))

        if elapsed >= SWITCH_TOTAL:
            self._finish_switch(now)

    def _finish_switch(self, now: float) -> None:
        sw = self.switch
        self.switch = None
        if sw is None:
            return
        self.breed_id = sw["new_id"]
        self.cfg["breed"] = self.breed_id
        cfgmod.save_config(self.cfg)
        if self._tray is not None:
            self._tray.setIcon(self._make_tray_icon())
        self._update_tooltip()
        self.mode = "keyboard"
        self.mouse_blend = 0.0
        self.dmx = self.dmy = 0.0
        self.mouse_target_x = self.mouse_target_y = 0.0
        # reset idle timers for the newcomer's personality
        energy = get_breed(self.breed_id).energy
        self.next_blink = now + random.uniform(1.4, 3.0)
        self.next_ear = now + random.uniform(2.0 - 0.8 * energy, 5.0 - 1.5 * energy)
        self.next_pant = now + random.uniform(2.6 - 1.0 * energy, 6.0 - 2.0 * energy)
        if self.pending_switch and self.pending_switch != self.breed_id:
            nxt = self.pending_switch
            self.pending_switch = None
            self.request_switch(nxt)
        else:
            self.pending_switch = None

    # --------------------------------------------------------------- painting
    def _idle_pose(self, breed: Breed, now: float, x: float = 0.0,
                   phase: float = 0.0, turn: float = 0.0) -> DogPose:
        """Resting pose whose liveliness follows the breed's personality."""
        e = breed.energy
        breath = math.sin(now * 2.0 * math.pi / (3.6 - 0.5 * e) + phase) * (1.6 + 1.3 * e)
        wag_rate = 1.5 + 1.9 * e
        wag_amp = 0.55 + 0.45 * e
        wag = math.sin(now * 2.0 * math.pi * wag_rate + phase) * wag_amp
        # resting mouth: cute breeds keep their tongue out, the boss keeps it shut
        mouth = breed.idle_mouth * (0.82 + 0.18 * math.sin(now * 2.9 + phase)) \
            if breed.idle_mouth > 0 else 0.0
        pant = self._pant_env(now)
        if pant > 0.0:
            pant_mouth = (0.52 + 0.24 * math.sin(now * 8.5 + phase)) * pant
            mouth = max(mouth, pant_mouth)
        return DogPose(
            breed=breed,
            x=x,
            y=breath,
            turn=turn,
            blink=self._blink_amt(now),
            ear_twitch=self._ear_amt(now),
            frown=breed.frown,
            wag=wag,
            mouth_open=mouth,
        )

    def _paint_scene(self, p: QPainter, now: float) -> None:
        if self.switch is not None:
            self._paint_switch(p, now)
            return

        breed = get_breed(self.breed_id)
        pose = self._idle_pose(breed, now)
        if self.cfg.get("sync_enabled", True):
            pose.left_paw_lift = self._paw_amt(now, self.left_up_until)
            pose.right_paw_lift = self._paw_amt(now, self.right_up_until)
            pose.mouse_blend = self.mouse_blend
            pose.mouse_dx = self.dmx
            pose.mouse_dy = self.dmy
            if self.active_key and self.active_key_until > now:
                pose.active_key = self.active_key
                pose.key_glow = self._key_amt(now)
        show = bool(self.cfg.get("show_bubbles", True))
        draw_scene(p, [pose], self.bubbles if show else [], now)

    def _neutral_pose(self, breed: Breed) -> DogPose:
        """Zero pose used only to dress the shared keyboard during the handover."""
        return DogPose(breed=breed)

    def _paint_switch(self, p: QPainter, now: float) -> None:
        """Side-view handover: two dogs stand nose to nose over the keyboard."""
        sw = self.switch
        old: Breed = sw["old"]
        new: Breed = sw["new"]
        e = now - sw["t0"]
        f = e - ENTER
        l = e - ENTER - FACE
        s = e - ENTER - FACE - LEAVE
        neutral = self._neutral_pose(old)
        show = bool(self.cfg.get("show_bubbles", True))
        bubbles = self.bubbles if show else []

        if e < ENTER:
            # ---- 1) poof: old dog stands back up in profile, newcomer trots in
            u = _clamp(e / ENTER)
            draw_desk(p, CX, neutral, 1.0)

            k = 1.0 - (1.0 - u) ** 2          # ease-out: brisk trot, soft arrival
            nx = SIDE_START + (-SIDE_HALF - SIDE_START) * k
            stride_new = _smooth(u / 0.10) * (1.0 - _smooth((u - 0.84) / 0.16))
            ph_new = e * 2.0 * math.pi * 3.1
            bob_new = -4.5 * stride_new * (0.5 - 0.5 * math.cos(ph_new))
            new_pose = SidePose(
                breed=new, x=nx, y=bob_new, facing=1.0,
                frown=max(0.35, new.frown),
                walk=stride_new, walk_phase=ph_new,
                wag=math.sin(now * 2.0 * math.pi * (2.2 + 1.4 * new.energy) + 1.9)
                * (0.7 + 0.3 * new.energy),
                mouth_open=new.idle_mouth * 0.6,
                ear_twitch=max(self._ear_amt(now), 0.5 * stride_new),
                head_tilt=2.0 * stride_new * math.sin(ph_new + 0.5),
                blink=self._blink_amt(now),
            )

            old_u = _smooth(u / 0.85)
            ox = SIDE_OLD_START + (SIDE_HALF - SIDE_OLD_START) * old_u
            stride_old = _smooth(u / 0.14) * (1.0 - _smooth((u - 0.62) / 0.28))
            ph_old = e * 2.0 * math.pi * 3.0 + 1.2
            bob_old = -3.5 * stride_old * (0.5 - 0.5 * math.cos(ph_old))
            old_pose = SidePose(
                breed=old, x=ox, y=bob_old, facing=-1.0,
                frown=max(0.5, old.frown),
                walk=stride_old, walk_phase=ph_old,
                wag=math.sin(now * 2.0 * math.pi * (2.2 + 1.3 * old.energy) + 7.3)
                * (0.8 + 0.2 * old.energy),
                mouth_open=old.idle_mouth * 0.6,
                ear_twitch=max(self._ear_amt(now), _bump(u, 0.72, 0.22)),
                blink=self._blink_amt(now),
            )
            puffs = [(CX, 198.0, e / 0.30)] if e < 0.30 else None
            draw_side_scene(p, [old_pose, new_pose], bubbles, now, puffs=puffs)
            return

        if l < 0.0:
            # ---- 2) nose to nose: barking in turns, each lunge nudging the other
            ff = max(0.0, f)
            old_e, new_e = self._bark_levels(ff)
            draw_desk(p, CX, neutral, 1.0)
            lunge_old = (7.5 if old.frown >= 0.6 else 6.0) * old_e
            lunge_new = (7.5 if new.frown >= 0.6 else 6.0) * new_e

            old_pose = SidePose(
                breed=old, x=SIDE_HALF - lunge_old + 2.0 * new_e,
                y=0.7 * math.sin(now * 2.0 * math.pi / (3.6 - 0.5 * old.energy) + 7.3)
                - 2.4 * old_e * (0.6 + 0.4 * old.energy),
                facing=-1.0,
                frown=_clamp(max(0.45, old.frown) + 0.35 * old_e + 0.15 * new_e),
                bark=old_e,
                wag=math.sin(now * 2.0 * math.pi * (2.0 + 1.8 * old.energy))
                * (0.65 + 0.35 * max(old_e, new_e)),
                mouth_open=max(old.idle_mouth * 0.5, 0.9 * old_e),
                ear_twitch=max(self._ear_amt(now), 0.5 * old_e, 0.85 * new_e),
                head_tilt=-3.5 * old_e,
                blink=self._blink_amt(now),
            )
            new_pose = SidePose(
                breed=new, x=-SIDE_HALF + lunge_new - 2.0 * old_e,
                y=0.7 * math.sin(now * 2.0 * math.pi / (3.6 - 0.5 * new.energy) + 1.9)
                - 2.4 * new_e * (0.6 + 0.4 * new.energy),
                facing=1.0,
                frown=_clamp(max(0.45, new.frown) + 0.35 * new_e + 0.15 * old_e),
                bark=new_e,
                wag=math.sin(now * 2.0 * math.pi * (2.0 + 1.8 * new.energy) + 1.9)
                * (0.65 + 0.35 * max(old_e, new_e)),
                mouth_open=max(new.idle_mouth * 0.5, 0.9 * new_e),
                ear_twitch=max(self._ear_amt(now), 0.5 * new_e, 0.85 * old_e),
                head_tilt=-3.5 * new_e,
                blink=self._blink_amt(now),
            )
            draw_side_scene(p, [old_pose, new_pose], bubbles, now)
            return

        if s < 0.0:
            # ---- 3) old dog spins around and runs off, newcomer walks up
            ll = max(0.0, l)
            draw_desk(p, CX, neutral, 1.0)

            turn_u = _smooth(ll / 0.20)
            facing_old = -1.0 + 2.0 * turn_u
            walk_start = 0.12
            u_old = _clamp((ll - walk_start) / (LEAVE - walk_start - 0.05))
            k_old = _smooth(u_old)
            ox = SIDE_HALF + (SIDE_EXIT - SIDE_HALF) * k_old
            stride_old = _smooth(u_old / 0.10) * (1.0 - _smooth((u_old - 0.88) / 0.12))
            ph_old = max(0.0, ll - walk_start) * 2.0 * math.pi * 3.4
            bob_old = -5.0 * stride_old * (0.5 - 0.5 * math.cos(ph_old)) \
                - 3.5 * math.sin(math.pi * turn_u)
            old_pose = SidePose(
                breed=old, x=ox, y=bob_old, facing=facing_old,
                frown=max(0.25, old.frown * (1.0 - 0.6 * u_old)),
                walk=stride_old, walk_phase=ph_old,
                wag=math.sin(now * 2.0 * math.pi * (2.4 + 1.5 * old.energy) + 7.3) * 0.8,
                mouth_open=max(old.idle_mouth * 0.5,
                               0.22 + 0.10 * math.sin(now * 8.0)),
                ear_twitch=max(self._ear_amt(now), 0.5 * stride_old),
                head_tilt=2.0 * stride_old * math.sin(ph_old + 0.4),
                blink=self._blink_amt(now),
            )

            delay = 0.18
            u_new = _clamp((ll - delay) / (LEAVE - delay - 0.08))
            k_new = _smooth(u_new)
            nx = -SIDE_HALF * (1.0 - k_new)
            stride_new = _smooth(u_new / 0.16) * (1.0 - _smooth((u_new - 0.82) / 0.18))
            ph_new = max(0.0, ll - delay) * 2.0 * math.pi * 3.2
            bob_new = -3.8 * stride_new * (0.5 - 0.5 * math.cos(ph_new))
            new_pose = SidePose(
                breed=new, x=nx, y=bob_new, facing=1.0,
                frown=_clamp(max(0.35, new.frown) - 0.15 * k_new),
                walk=stride_new, walk_phase=ph_new,
                wag=math.sin(now * 2.0 * math.pi * (2.2 + 1.5 * new.energy) + 1.9)
                * (0.7 + 0.3 * new.energy),
                mouth_open=max(new.idle_mouth * 0.6, 0.16),
                ear_twitch=max(self._ear_amt(now), 0.45 * stride_new),
                head_tilt=1.8 * stride_new * math.sin(ph_new + 0.4),
                blink=self._blink_amt(now),
            )
            draw_side_scene(p, [old_pose, new_pose], bubbles, now)
            return

        # ---- 4) settle: a second poof, and the newcomer sits down at the desk
        ss = max(0.0, s)
        poses = self._settle_poses(now, ss)
        puffs = [(CX, 196.0, 0.05 + ss / 0.34)] if ss < 0.30 else None
        draw_scene(p, poses, bubbles, now, puffs=puffs)

    def _settle_poses(self, now: float, ss: float) -> List[DogPose]:
        sw = self.switch
        new: Breed = sw["new"]
        turn_new = 0.55 * (1.0 - _smooth(ss / 0.40))
        land_u = _clamp(ss / 0.26)
        land = math.sin(math.pi * land_u) if ss < 0.26 else 0.0
        pose = self._idle_pose(new, now, 0.0, 1.9, turn_new)
        pose.y += -4.5 * land
        pose.wag = math.sin(now * 2.0 * math.pi * (2.2 + 1.5 * new.energy) + 1.9) \
            * (0.7 + 0.3 * new.energy)
        pose.mouth_open = max(pose.mouth_open, 0.24 + 0.18 * land)
        pose.ear_twitch = max(pose.ear_twitch, land)
        pose.desk = 1.0
        return [pose]

    # -------------------------------------------------------------- rendering
    def render_frame_image(self, now: Optional[float] = None) -> QImage:
        """Render the scene into an offscreen buffer and return it."""
        if now is None:
            now = time.monotonic()
        img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self._paint_scene(p, now)
        p.end()
        self._frame = img
        return img

    def paintEvent(self, event) -> None:  # noqa: N802
        img = self.render_frame_image()
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, img)
        p.end()

    # ------------------------------------------------------------ mouse input
    def _hit_test(self, pt: QPointF) -> bool:
        img = self._frame
        if img is None:
            return True
        x, y = int(pt.x()), int(pt.y())
        if x < 0 or y < 0 or x >= img.width() or y >= img.height():
            return False
        return img.pixelColor(x, y).alpha() > 12

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._populate_menu(self._menu)
            self._menu.popup(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if getattr(self, "dragging", False):
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and getattr(self, "dragging", False):
            self.dragging = False
            self._save_position()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            now = time.monotonic()
            if self.switch is None and self.cfg.get("show_bubbles", True):
                self.bubbles.append(Bubble("汪汪！", now, dx=0.0, size=17))
                self._set_pant(now, 1.3)
            event.accept()

    # --------------------------------------------------------------- position
    def _restore_position(self) -> None:
        pos = self.cfg.get("position")
        screens = QGuiApplication.screens()
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            try:
                x, y = int(pos[0]), int(pos[1])
                for screen in screens:
                    g = screen.availableGeometry()
                    if g.adjusted(-W // 3, -H // 3, W // 3, H // 3).contains(QPoint(x, y)):
                        self.move(x, y)
                        return
            except Exception:
                pass
        if QGuiApplication.primaryScreen() is not None:
            g = QGuiApplication.primaryScreen().availableGeometry()
            self.move(g.x() + g.width() - W - 10, g.y() + g.height() - H - 2)

    def _save_position(self) -> None:
        self.cfg["position"] = [self.x(), self.y()]
        cfgmod.save_config(self.cfg)

    # ------------------------------------------------------------- switching
    def display_name(self, breed_id: str) -> str:
        name = (self.cfg.get("names") or {}).get(breed_id)
        if isinstance(name, str) and name.strip():
            return name.strip()
        return BREED_MAP.get(breed_id, BREEDS[0]).name

    def request_switch(self, breed_id: str) -> None:
        breed_id = get_breed(breed_id).id
        if self.switch is not None:
            self.pending_switch = breed_id
            return
        if breed_id == self.breed_id:
            return
        old = get_breed(self.breed_id)
        new = get_breed(breed_id)
        now = time.monotonic()
        self.switch = {
            "old": old,
            "new": new,
            "new_id": new.id,
            "t0": now,
            "barks_done": 0,
            "named": False,
        }
        self.mode = "keyboard"
        self.left_up_until = self.right_up_until = 0.0
        self.active_key = None
        self.active_key_until = 0.0
        self.bubbles = []

    def _rename_current(self) -> None:
        if self.switch is not None:
            return
        breed = get_breed(self.breed_id)
        current = (self.cfg.get("names") or {}).get(self.breed_id, "")
        text, ok = QInputDialog.getText(
            self, "给狗狗改名", f"给这只「{breed.name}」起个新名字（留空恢复默认）：", text=current
        )
        if not ok:
            return
        text = text.strip()[:12]
        names = self.cfg.setdefault("names", {})
        if text:
            names[self.breed_id] = text
        else:
            names.pop(self.breed_id, None)
        cfgmod.save_config(self.cfg)
        self._update_tooltip()
        now = time.monotonic()
        if self.cfg.get("show_bubbles", True):
            self.bubbles.append(Bubble(f"我是{self.display_name(self.breed_id)}！", now,
                                       dx=0.0, size=14, life=1.7))

    # ------------------------------------------------------------- lifecycle
    def closeEvent(self, event) -> None:  # noqa: N802
        self._save_position()
        if self._listeners is not None:
            self._listeners.stop()
        super().closeEvent(event)