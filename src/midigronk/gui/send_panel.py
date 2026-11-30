"""Panel for sending MIDI messages to an output port."""

from __future__ import annotations

from PySide6.QtCore import QSettings, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..midi import builder
from ..midi.messages import to_hex
from ..midi.names import CC_NAMES, note_name
from ..midi.ports import MidiError, Output, list_output_ports

TYPES = [
    "Note On",
    "Note Off",
    "Note (On + Off)",
    "Control Change",
    "Program Change",
    "Pitch Bend",
    "Channel Pressure",
    "Poly Aftertouch",
    "SysEx",
    "Realtime / System",
    "Raw hex",
]


class SendPanel(QWidget):
    """Emits sent(port, data) after each successful send, error(text) on failure."""

    sent = Signal(str, bytes)
    error = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.output = Output()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        port_row = QHBoxLayout()
        self.port_combo = QComboBox()
        self.port_combo.setMinimumContentsLength(14)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.port_combo, 1)
        port_row.addWidget(refresh)
        layout.addWidget(QLabel("Output port"))
        layout.addLayout(port_row)

        form = QFormLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItems(TYPES)
        self.type_combo.currentTextChanged.connect(self._update_fields)
        form.addRow("Type", self.type_combo)

        self.channel = QSpinBox()
        self.channel.setRange(1, 16)
        self.d1_label = QLabel("Note")
        self.d1 = QSpinBox()
        self.d1.setRange(0, 127)
        self.d1.setValue(60)
        self.d1.valueChanged.connect(self._update_hint)
        self.d2_label = QLabel("Velocity")
        self.d2 = QSpinBox()
        self.d2.setRange(0, 127)
        self.d2.setValue(100)
        self.duration_label = QLabel("Length (ms)")
        self.duration = QSpinBox()
        self.duration.setRange(1, 60000)
        self.duration.setValue(500)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.ch_label = QLabel("Channel")
        form.addRow(self.ch_label, self.channel)
        form.addRow(self.d1_label, self.d1)
        form.addRow(self.d2_label, self.d2)
        form.addRow(self.duration_label, self.duration)
        form.addRow("", self.hint)

        self.preset_label = QLabel("Preset")
        self.preset_combo = QComboBox()
        self.preset_combo.addItem("(custom)")
        self.preset_combo.addItems(list(builder.SYSEX_PRESETS))
        self.preset_combo.currentTextChanged.connect(self._apply_preset)
        form.addRow(self.preset_label, self.preset_combo)

        self.rt_label = QLabel("Message")
        self.rt_combo = QComboBox()
        self.rt_combo.addItems(list(builder.REALTIME))
        form.addRow(self.rt_label, self.rt_combo)
        layout.addLayout(form)

        self.hex_label = QLabel("Hex bytes")
        self.hex_edit = QPlainTextEdit()
        self.hex_edit.setPlaceholderText("F0 7E 7F 06 01 F7")
        self.hex_edit.setMaximumHeight(90)
        layout.addWidget(self.hex_label)
        layout.addWidget(self.hex_edit)

        self.preview = QLabel()
        self.preview.setWordWrap(True)
        layout.addWidget(self.preview)

        buttons = QHBoxLayout()
        self.send_btn = QPushButton("Send")
        self.send_btn.setDefault(True)
        self.send_btn.clicked.connect(self.send_current)
        panic = QPushButton("Panic")
        panic.setToolTip("All Sound Off, All Notes Off and Reset Controllers on all 16 channels")
        panic.clicked.connect(self.send_panic)
        buttons.addWidget(self.send_btn, 1)
        buttons.addWidget(panic)
        layout.addLayout(buttons)

        self.echo = QCheckBox("Show sent messages in log")
        self.echo.setChecked(True)
        layout.addWidget(self.echo)
        layout.addStretch(1)

        self.refresh_ports()
        last = QSettings().value("send/port", "")
        if last:
            i = self.port_combo.findText(str(last))
            if i >= 0:
                self.port_combo.setCurrentIndex(i)
        self._update_fields(self.type_combo.currentText())

    # -- UI state ----------------------------------------------------------------
    def refresh_ports(self) -> None:
        current = self.port_combo.currentText()
        self.port_combo.clear()
        self.port_combo.addItems(list_output_ports())
        i = self.port_combo.findText(current)
        if i >= 0:
            self.port_combo.setCurrentIndex(i)

    def _show(self, widgets, visible: bool) -> None:
        for w in widgets:
            w.setVisible(visible)

    def _update_fields(self, kind: str) -> None:
        channel_types = TYPES[:8]
        self._show((self.ch_label, self.channel), kind in channel_types)
        one = {"Program Change": "Program", "Channel Pressure": "Pressure", "Pitch Bend": "Bend"}
        two = {
            "Note On": ("Note", "Velocity"),
            "Note Off": ("Note", "Velocity"),
            "Note (On + Off)": ("Note", "Velocity"),
            "Control Change": ("Controller", "Value"),
            "Poly Aftertouch": ("Note", "Pressure"),
        }
        self._show((self.d1_label, self.d1), kind in one or kind in two)
        self._show((self.d2_label, self.d2), kind in two)
        self._show((self.duration_label, self.duration), kind == "Note (On + Off)")
        if kind == "Pitch Bend":
            self.d1.setRange(-8192, 8191)
            self.d1.setValue(0)
        else:
            if self.d1.minimum() < 0:
                self.d1.setRange(0, 127)
                self.d1.setValue(60 if kind in two else 0)
        if kind in two:
            self.d1_label.setText(two[kind][0])
            self.d2_label.setText(two[kind][1])
        elif kind in one:
            self.d1_label.setText(one[kind])
        self._show((self.preset_label, self.preset_combo), kind == "SysEx")
        self._show((self.rt_label, self.rt_combo), kind == "Realtime / System")
        self._show((self.hex_label, self.hex_edit), kind in ("SysEx", "Raw hex"))
        self.hex_edit.setPlaceholderText("F0 7E 7F 06 01 F7" if kind == "SysEx" else "B0 07 64")
        self._update_hint()

    def _update_hint(self) -> None:
        kind = self.type_combo.currentText()
        v = self.d1.value()
        if kind in ("Note On", "Note Off", "Note (On + Off)", "Poly Aftertouch"):
            self.hint.setText(note_name(v))
        elif kind == "Control Change":
            self.hint.setText(CC_NAMES.get(v, ""))
        elif kind == "Program Change":
            self.hint.setText(f"Program #{v + 1} (1-based)")
        else:
            self.hint.setText("")
        self.hint.setVisible(bool(self.hint.text()))

    def _apply_preset(self, name: str) -> None:
        if name in builder.SYSEX_PRESETS:
            self.hex_edit.setPlainText(builder.SYSEX_PRESETS[name])

    # -- sending -----------------------------------------------------------------
    def build(self) -> list[bytes]:
        kind = self.type_combo.currentText()
        ch, a, b = self.channel.value(), self.d1.value(), self.d2.value()
        if kind == "Note On":
            return [builder.note_on(ch, a, b)]
        if kind == "Note Off":
            return [builder.note_off(ch, a, b)]
        if kind == "Note (On + Off)":
            return [builder.note_on(ch, a, b)]  # note off is scheduled separately
        if kind == "Control Change":
            return [builder.control_change(ch, a, b)]
        if kind == "Program Change":
            return [builder.program_change(ch, a)]
        if kind == "Pitch Bend":
            return [builder.pitch_bend(ch, a)]
        if kind == "Channel Pressure":
            return [builder.channel_pressure(ch, a)]
        if kind == "Poly Aftertouch":
            return [builder.poly_aftertouch(ch, a, b)]
        if kind == "SysEx":
            return [builder.sysex(self.hex_edit.toPlainText())]
        if kind == "Realtime / System":
            return [builder.REALTIME[self.rt_combo.currentText()]]
        return [builder.raw(self.hex_edit.toPlainText())]

    def _ensure_open(self) -> bool:
        name = self.port_combo.currentText()
        if not name:
            self.error.emit("No MIDI output port selected")
            return False
        try:
            self.output.open(name)
        except MidiError as exc:
            self.error.emit(str(exc))
            return False
        QSettings().setValue("send/port", name)
        return True

    def _send(self, data: bytes) -> None:
        try:
            self.output.send(data)
        except Exception as exc:  # rtmidi raises various errors
            self.error.emit(f"Send failed: {exc}")
            return
        self.preview.setText(f"Sent: {to_hex(data, 24)}")
        if self.echo.isChecked():
            self.sent.emit(self.output.name or "", data)

    def send_current(self) -> None:
        try:
            messages = self.build()
        except ValueError as exc:
            self.error.emit(str(exc))
            self.preview.setText(f"<span style='color:#d33'>{exc}</span>")
            return
        if not self._ensure_open():
            return
        for data in messages:
            self._send(data)
        if self.type_combo.currentText() == "Note (On + Off)":
            off = builder.note_off(self.channel.value(), self.d1.value(), 0)
            QTimer.singleShot(self.duration.value(), lambda: self._send(off))

    def send_panic(self) -> None:
        if not self._ensure_open():
            return
        for data in builder.panic():
            self._send(data)

    def shutdown(self) -> None:
        self.output.close()
