"""Side panels: input devices and filters."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..filters import EventFilter, parse_number_set
from ..midi.messages import NOISE_KINDS, Kind
from ..midi.names import note_name


class DevicePanel(QWidget):
    """Checkable list of MIDI inputs. Emits toggled(name, checked)."""

    toggled = Signal(str, bool)
    refresh_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        self.list = QListWidget()
        self.list.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.list)
        row = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_requested)
        all_btn = QPushButton("All")
        all_btn.clicked.connect(lambda: self._set_all(True))
        none_btn = QPushButton("None")
        none_btn.clicked.connect(lambda: self._set_all(False))
        for b in (refresh, all_btn, none_btn):
            row.addWidget(b)
        layout.addLayout(row)
        self._updating = False

    def set_ports(self, ports: list[str], checked: set[str]) -> None:
        self._updating = True
        try:
            self.list.clear()
            for name in ports:
                item = QListWidgetItem(name)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if name in checked else Qt.CheckState.Unchecked)
                self.list.addItem(item)
            if not ports:
                item = QListWidgetItem("(no MIDI inputs found)")
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                self.list.addItem(item)
        finally:
            self._updating = False

    def set_checked(self, name: str, checked: bool) -> None:
        self._updating = True
        try:
            for i in range(self.list.count()):
                item = self.list.item(i)
                if item.text() == name:
                    item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        finally:
            self._updating = False

    def _set_all(self, on: bool) -> None:
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                item.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)

    def _on_item_changed(self, item: QListWidgetItem) -> None:
        if not self._updating:
            self.toggled.emit(item.text(), item.checkState() == Qt.CheckState.Checked)


class FilterPanel(QWidget):
    """Filter controls. Emits changed() whenever a valid filter is set."""

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        # Message types
        types_box = QGroupBox("Message types")
        grid = QGridLayout(types_box)
        self.kind_boxes: dict[Kind, QCheckBox] = {}
        for i, kind in enumerate(Kind):
            cb = QCheckBox(kind.label)
            cb.setChecked(True)
            cb.toggled.connect(self._emit)
            self.kind_boxes[kind] = cb
            grid.addWidget(cb, i // 2, i % 2)
        btns = QHBoxLayout()
        for text, on in (("All", True), ("None", False)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, on=on: self._set_kinds(on))
            btns.addWidget(b)
        grid.addLayout(btns, (len(Kind) + 1) // 2, 0, 1, 2)
        layout.addWidget(types_box)

        # Channels
        ch_box = QGroupBox("Channels")
        ch_grid = QGridLayout(ch_box)
        ch_grid.setSpacing(2)
        self.channel_buttons: list[QToolButton] = []
        for ch in range(1, 17):
            b = QToolButton()
            b.setText(str(ch))
            b.setCheckable(True)
            b.setChecked(True)
            b.setMinimumWidth(28)
            b.toggled.connect(self._emit)
            self.channel_buttons.append(b)
            ch_grid.addWidget(b, (ch - 1) // 8, (ch - 1) % 8)
        ch_btns = QHBoxLayout()
        for text, on in (("All", True), ("None", False)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, on=on: self._set_channels(on))
            ch_btns.addWidget(b)
        ch_grid.addLayout(ch_btns, 2, 0, 1, 8)
        layout.addWidget(ch_box)

        # CC numbers
        cc_box = QGroupBox("CC numbers")
        cc_layout = QVBoxLayout(cc_box)
        self.cc_edit = QLineEdit()
        self.cc_edit.setPlaceholderText("all  (e.g. 1, 7, 70-79)")
        self.cc_edit.setClearButtonEnabled(True)
        self.cc_edit.textChanged.connect(self._emit)
        cc_layout.addWidget(self.cc_edit)
        layout.addWidget(cc_box)

        # Note range
        note_box = QGroupBox("Note range")
        note_layout = QHBoxLayout(note_box)
        self.note_low = QSpinBox()
        self.note_high = QSpinBox()
        for sb, val in ((self.note_low, 0), (self.note_high, 127)):
            sb.setRange(0, 127)
            sb.setValue(val)
            sb.valueChanged.connect(self._emit)
        self.note_label = QLabel()
        note_layout.addWidget(self.note_low)
        note_layout.addWidget(QLabel("–"))
        note_layout.addWidget(self.note_high)
        note_layout.addWidget(self.note_label, 1)
        layout.addWidget(note_box)

        reset = QPushButton("Reset all filters")
        reset.clicked.connect(self.reset)
        layout.addWidget(reset)
        layout.addStretch(1)

        self.text = ""  # set from the toolbar search box
        self._suspend = False
        self._update_note_label()

    # -- helpers ----------------------------------------------------------------
    def _set_kinds(self, on: bool) -> None:
        self._bulk(lambda: [cb.setChecked(on) for cb in self.kind_boxes.values()])

    def _set_channels(self, on: bool) -> None:
        self._bulk(lambda: [b.setChecked(on) for b in self.channel_buttons])

    def _bulk(self, fn) -> None:
        self._suspend = True
        try:
            fn()
        finally:
            self._suspend = False
        self._emit()

    def set_hide_noise(self, hide: bool) -> None:
        self._bulk(lambda: [self.kind_boxes[k].setChecked(not hide) for k in NOISE_KINDS])

    def noise_hidden(self) -> bool:
        return all(not self.kind_boxes[k].isChecked() for k in NOISE_KINDS)

    def set_text(self, text: str) -> None:
        self.text = text
        self._emit()

    def reset(self) -> None:
        def do():
            for cb in self.kind_boxes.values():
                cb.setChecked(True)
            for b in self.channel_buttons:
                b.setChecked(True)
            self.cc_edit.clear()
            self.note_low.setValue(0)
            self.note_high.setValue(127)

        self._bulk(do)

    def _update_note_label(self) -> None:
        self.note_label.setText(f"{note_name(self.note_low.value())} – {note_name(self.note_high.value())}")

    def _emit(self, *_args) -> None:
        self._update_note_label()
        if not self._suspend:
            self.changed.emit()

    def current_filter(self) -> EventFilter:
        """Build the filter. Invalid CC text is flagged and treated as "all"."""
        try:
            cc = parse_number_set(self.cc_edit.text(), 0, 127)
            self.cc_edit.setStyleSheet("")
            self.cc_edit.setToolTip("")
        except ValueError as exc:
            cc = None
            self.cc_edit.setStyleSheet("QLineEdit { border: 1px solid #d33; }")
            self.cc_edit.setToolTip(f"Ignored: {exc}")
        channels = {i + 1 for i, b in enumerate(self.channel_buttons) if b.isChecked()}
        low, high = sorted((self.note_low.value(), self.note_high.value()))
        return EventFilter(
            kinds=frozenset(k for k, cb in self.kind_boxes.items() if cb.isChecked()),
            channels=None if len(channels) == 16 else frozenset(channels),
            cc_numbers=cc,
            note_low=low,
            note_high=high,
            text=self.text,
        )
