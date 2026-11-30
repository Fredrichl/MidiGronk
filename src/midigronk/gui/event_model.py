"""Table model showing the (filtered) event list."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QFont, QFontDatabase

from ..midi.messages import Kind, MidiEvent, to_hex
from .colors import ColorScheme

COLUMNS = ["#", "Time", "Rel (s)", "Port", "Ch", "Type", "Data 1", "Data 2", "Message"]
COL_MESSAGE = len(COLUMNS) - 1
TOOLTIP_MAX_BYTES = 512


class EventTableModel(QAbstractTableModel):
    def __init__(self, colors: ColorScheme, parent=None) -> None:
        super().__init__(parent)
        self.rows: list[MidiEvent] = []
        self.colors = colors
        self.hex_mode = False
        self.expand_all_sysex = False
        self.expanded: set[int] = set()  # event indices with inline-expanded SysEx
        self._mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)

    # -- data management ----------------------------------------------------
    def append(self, events: list[MidiEvent]) -> None:
        if not events:
            return
        first = len(self.rows)
        self.beginInsertRows(QModelIndex(), first, first + len(events) - 1)
        self.rows.extend(events)
        self.endInsertRows()

    def set_rows(self, events: list[MidiEvent]) -> None:
        self.beginResetModel()
        self.rows = events
        self.endResetModel()

    def clear(self) -> None:
        self.expanded.clear()
        self.set_rows([])

    def event_at(self, row: int) -> MidiEvent | None:
        return self.rows[row] if 0 <= row < len(self.rows) else None

    def set_hex_mode(self, on: bool) -> None:
        self.hex_mode = on
        self._refresh_all()

    def set_expand_all_sysex(self, on: bool) -> None:
        self.expand_all_sysex = on
        self._refresh_all()

    def toggle_expanded(self, row: int) -> None:
        ev = self.event_at(row)
        if ev is None or ev.kind is not Kind.SYSEX:
            return
        self.expanded.symmetric_difference_update({ev.index})
        idx = self.index(row, COL_MESSAGE)
        self.dataChanged.emit(idx, idx)

    def _refresh_all(self) -> None:
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, len(COLUMNS) - 1))

    # -- Qt model API -------------------------------------------------------
    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return COLUMNS[section]
        return None

    def _num(self, v: int | None) -> str:
        if v is None:
            return ""
        return f"{v:02X}" if self.hex_mode else str(v)

    def _message_text(self, ev: MidiEvent) -> str:
        if self.hex_mode:
            if ev.kind is Kind.SYSEX and (self.expand_all_sysex or ev.index in self.expanded):
                return ev.hex
            return ev.hex_short
        if ev.kind is Kind.SYSEX:
            if self.expand_all_sysex or ev.index in self.expanded:
                return f"{ev.description}: {ev.hex}"
            return f"{ev.description}: {ev.hex_short}"
        return ev.description

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        ev = self.rows[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return str(ev.index)
            if col == 1:
                return ev.clock_time
            if col == 2:
                return f"{ev.relative:.3f}"
            if col == 3:
                return ev.port if ev.direction == "in" else f"→ {ev.port}"
            if col == 4:
                return "" if ev.channel is None else str(ev.channel)
            if col == 5:
                return ev.kind.label
            if col == 6:
                return self._num(ev.data1)
            if col == 7:
                return self._num(ev.data2)
            if col == COL_MESSAGE:
                return self._message_text(ev)
        elif role == Qt.ItemDataRole.BackgroundRole:
            return self.colors.background.get(ev.kind)
        elif role == Qt.ItemDataRole.ForegroundRole:
            return self.colors.foreground.get(ev.kind)
        elif role == Qt.ItemDataRole.FontRole:
            if col == COL_MESSAGE and self.hex_mode or col in (6, 7) and self.hex_mode:
                return self._mono
            if ev.direction == "out":
                f = QFont()
                f.setItalic(True)
                return f
        elif role == Qt.ItemDataRole.ToolTipRole and col == COL_MESSAGE:
            if ev.kind is Kind.SYSEX:
                tail = " …" if len(ev.raw) > TOOLTIP_MAX_BYTES else ""
                return f"{ev.description}\n{to_hex(ev.raw[:TOOLTIP_MAX_BYTES])}{tail}\n(double-click to expand)"
            return ev.hex
        elif role == Qt.ItemDataRole.TextAlignmentRole and col in (0, 2, 4, 6, 7):
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None
