"""App metadata and JSON config persistence."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

from .breeds import BREED_MAP, DEFAULT_BREED_ID

APP_NAME = "BarkBark"
VERSION = "0.2.0"
REPO_URL = "https://github.com/GAOYU119/Bark-Bark"

DEFAULTS: Dict[str, Any] = {
    "version": VERSION,
    "breed": DEFAULT_BREED_ID,
    "names": {},
    "show_bubbles": True,
    "sync_enabled": True,
    "position": None,
    "greeted": False,
}


def config_dir() -> Path:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_NAME


def config_path() -> Path:
    return config_dir() / "config.json"


def load_config() -> Dict[str, Any]:
    cfg: Dict[str, Any] = json.loads(json.dumps(DEFAULTS))  # deep copy
    path = config_path()
    try:
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key in DEFAULTS:
                    if key in raw:
                        cfg[key] = raw[key]
    except Exception:
        pass
    if cfg.get("breed") not in BREED_MAP:
        cfg["breed"] = DEFAULT_BREED_ID
    if not isinstance(cfg.get("names"), dict):
        cfg["names"] = {}
    cfg["version"] = VERSION
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    try:
        folder = config_dir()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "config.json"
        tmp = folder / "config.json.tmp"
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        pass