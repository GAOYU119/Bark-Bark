"""Translate pynput key objects into the short labels shown on bubbles/keys."""
from __future__ import annotations

from typing import Any, Optional

_SPECIAL = {
    "enter": "Enter",
    "space": "空格",
    "backspace": "Backspace",
    "tab": "Tab",
    "esc": "Esc",
    "caps_lock": "CapsLock",
    "shift": "Shift",
    "shift_l": "Shift",
    "shift_r": "Shift",
    "ctrl": "Ctrl",
    "ctrl_l": "Ctrl",
    "ctrl_r": "Ctrl",
    "alt": "Alt",
    "alt_l": "Alt",
    "alt_r": "Alt",
    "alt_gr": "Alt",
    "cmd": "Win",
    "cmd_l": "Win",
    "cmd_r": "Win",
    "delete": "Delete",
    "up": "↑",
    "down": "↓",
    "left": "←",
    "right": "→",
}

_IGNORED = {"shift", "shift_l", "shift_r", "ctrl", "ctrl_l", "ctrl_r", "alt", "alt_l",
            "alt_r", "alt_gr", "cmd", "cmd_l", "cmd_r", "caps_lock"}


def key_label(key: Any) -> Optional[str]:
    """Return a display label for a pynput key, or None for modifier-only keys."""
    char = getattr(key, "char", None)
    if isinstance(char, str) and char:
        if char == " ":
            return "空格"
        if char == "\r":
            return "Enter"
        if char == "\t":
            return "Tab"
        if char == "\x08":
            return "Backspace"
        if char == "\x1b":
            return "Esc"
        if char.isprintable():
            return char.upper()
        return None
    name = getattr(key, "name", None)
    if not isinstance(name, str):
        # KeyCode without char (e.g. dead keys): fall back to vk
        vk = getattr(key, "vk", None)
        if isinstance(vk, int) and 65 <= vk <= 90:
            return chr(vk)
        if isinstance(vk, int) and 48 <= vk <= 57:
            return chr(vk)
        return None
    if name in _IGNORED:
        return None
    return _SPECIAL.get(name, name[:1].upper() + name[1:])


def is_modifier(key: Any) -> bool:
    name = getattr(key, "name", None)
    return isinstance(name, str) and name in _IGNORED