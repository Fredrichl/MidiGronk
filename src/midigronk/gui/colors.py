"""Per-message-type colours, persisted in QSettings."""

from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor

from ..midi.messages import Kind

DEFAULT_COLORS: dict[Kind, str] = {
    Kind.NOTE_ON: "#9be29b",
    Kind.NOTE_OFF: "#d3ecd3",
    Kind.CONTROL_CHANGE: "#9cc8f5",
    Kind.PROGRAM_CHANGE: "#f7c779",
    Kind.PITCH_BEND: "#d4b0f2",
    Kind.CHANNEL_PRESSURE: "#f2b6d8",
    Kind.POLY_AFTERTOUCH: "#f5a3b5",
    Kind.SYSEX: "#f5e66e",
    Kind.CLOCK: "#d9d9d9",
    Kind.TRANSPORT: "#f39a7a",
    Kind.ACTIVE_SENSING: "#e6e6e6",
    Kind.SYSTEM_COMMON: "#a8e3dc",
    Kind.RESET: "#ff7070",
    Kind.OTHER: "#c8c8b4",
}


def _key(kind: Kind) -> str:
    return f"colors/{kind.name}"


def contrast_text(bg: QColor) -> QColor:
    # Relative luminance (sRGB approximation) decides black or white text.
    lum = 0.2126 * bg.redF() + 0.7152 * bg.greenF() + 0.0722 * bg.blueF()
    return QColor("#111111") if lum > 0.5 else QColor("#ffffff")


class ColorScheme:
    def __init__(self) -> None:
        self.background: dict[Kind, QColor] = {}
        self.foreground: dict[Kind, QColor] = {}
        self.load()

    def set(self, kind: Kind, color: QColor) -> None:
        self.background[kind] = QColor(color)
        self.foreground[kind] = contrast_text(color)

    def load(self) -> None:
        s = QSettings()
        for kind, default in DEFAULT_COLORS.items():
            value = s.value(_key(kind), default)
            color = QColor(str(value))
            self.set(kind, color if color.isValid() else QColor(default))

    def save(self) -> None:
        s = QSettings()
        for kind, color in self.background.items():
            s.setValue(_key(kind), color.name())

    def reset(self) -> None:
        for kind, default in DEFAULT_COLORS.items():
            self.set(kind, QColor(default))
