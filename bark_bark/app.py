"""Application entry point."""
from __future__ import annotations

import sys

from PySide6.QtCore import QSharedMemory
from PySide6.QtWidgets import QApplication, QMessageBox

from . import __version__
from . import config as cfgmod
from .pet_window import PetWindow

SINGLE_INSTANCE_KEY = "GAOYU119.BarkBark.SingleInstance"


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Bark Bark")
    app.setApplicationDisplayName("Bark Bark")
    app.setQuitOnLastWindowClosed(False)

    shared = QSharedMemory(SINGLE_INSTANCE_KEY)
    if shared.attach():
        shared.detach()
        QMessageBox.information(None, "Bark Bark", "Bark Bark 已经在运行啦，看看屏幕右下角～")
        return 0
    if not shared.create(1):
        # Could not create the lock (rare); keep going rather than refuse to start.
        pass

    cfg = cfgmod.load_config()
    win = PetWindow(cfg)
    win.show()
    win._single_instance = shared
    code = app.exec()
    try:
        shared.detach()
    except Exception:
        pass
    return code


if __name__ == "__main__":
    raise SystemExit(main())