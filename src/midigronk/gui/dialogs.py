"""Colour settings dialog."""

from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ..midi.messages import Kind
from .colors import DEFAULT_COLORS, ColorScheme, contrast_text


class ColorDialog(QDialog):
    def __init__(self, scheme: ColorScheme, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Message colours")
        self.scheme = scheme
        self.colors: dict[Kind, QColor] = {k: QColor(c) for k, c in scheme.background.items()}
        self.buttons: dict[Kind, QPushButton] = {}

        layout = QVBoxLayout(self)
        grid = QGridLayout()
        for row, kind in enumerate(Kind):
            grid.addWidget(QLabel(kind.label), row, 0)
            btn = QPushButton()
            btn.setMinimumWidth(140)
            btn.clicked.connect(lambda _=False, k=kind: self._pick(k))
            self.buttons[kind] = btn
            grid.addWidget(btn, row, 1)
            self._paint(kind)
        layout.addLayout(grid)

        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.RestoreDefaults
        )
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        box.button(QDialogButtonBox.StandardButton.RestoreDefaults).clicked.connect(self._defaults)
        layout.addWidget(box)

    def _paint(self, kind: Kind) -> None:
        c = self.colors[kind]
        fg = contrast_text(c)
        btn = self.buttons[kind]
        btn.setText(c.name())
        btn.setStyleSheet(f"background-color: {c.name()}; color: {fg.name()};")

    def _pick(self, kind: Kind) -> None:
        c = QColorDialog.getColor(self.colors[kind], self, f"Colour for {kind.label}")
        if c.isValid():
            self.colors[kind] = c
            self._paint(kind)

    def _defaults(self) -> None:
        for kind, default in DEFAULT_COLORS.items():
            self.colors[kind] = QColor(default)
            self._paint(kind)

    def accept(self) -> None:
        for kind, c in self.colors.items():
            self.scheme.set(kind, c)
        self.scheme.save()
        super().accept()
