"""Small settings dialog: choose the dog, name it, toggle bubbles / sync."""
from __future__ import annotations

from typing import Any, Dict

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from .breeds import BREEDS


class SettingsDialog(QDialog):
    def __init__(self, cfg: Dict[str, Any], current_breed_id: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bark Bark 设置")
        self.setMinimumWidth(320)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.combo = QComboBox(self)
        for b in BREEDS:
            self.combo.addItem(f"{b.name} · {b.temperament}", b.id)
        idx = max(0, self.combo.findData(current_breed_id))
        self.combo.setCurrentIndex(idx)
        form.addRow("当前狗狗", self.combo)

        self.name_edit = QLineEdit(self)
        names = cfg.get("names") or {}
        self.name_edit.setText(str(names.get(current_breed_id, "")))
        self.name_edit.setPlaceholderText("留空则使用品种名")
        self.name_edit.setMaxLength(12)
        form.addRow("昵称", self.name_edit)

        self.bubbles_cb = QCheckBox("在键盘上方显示按键气泡", self)
        self.bubbles_cb.setChecked(bool(cfg.get("show_bubbles", True)))
        form.addRow(self.bubbles_cb)

        self.sync_cb = QCheckBox("响应全局键盘与鼠标", self)
        self.sync_cb.setChecked(bool(cfg.get("sync_enabled", True)))
        form.addRow(self.sync_cb)

        layout.addLayout(form)
        hint = QLabel("换狗后，新狗狗会从左边跑进来，和老狗狗隔着键盘叫几声换班。", self)
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #667085;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def result_data(self) -> Dict[str, Any]:
        return {
            "breed": self.combo.currentData(),
            "name": self.name_edit.text().strip(),
            "show_bubbles": self.bubbles_cb.isChecked(),
            "sync_enabled": self.sync_cb.isChecked(),
        }