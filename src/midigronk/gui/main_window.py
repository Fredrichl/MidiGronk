"""MidiGronk main window."""

from __future__ import annotations

import queue
import time
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QFontDatabase, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDockWidget,
    QFileDialog,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QTableView,
    QWidget,
)

from .. import __version__
from ..export import AutoLogger, write_csv
from ..midi.messages import MidiEvent, hexdump
from ..midi.ports import InputManager, MidiError, list_input_ports
from ..session import Session
from .colors import ColorScheme
from .dialogs import ColorDialog
from .event_model import EventTableModel
from .panels import DevicePanel, FilterPanel
from .send_panel import SendPanel

DRAIN_INTERVAL_MS = 30
PORT_POLL_MS = 3000


class MainWindow(QMainWindow):
    def __init__(self, inputs: InputManager | None = None, poll_ports: bool = True) -> None:
        super().__init__()
        self.setWindowTitle("MidiGronk")
        self.resize(1280, 760)
        self.settings = QSettings()

        self.inputs = inputs or InputManager()
        self.session = Session()
        self.colors = ColorScheme()
        self.autolog: AutoLogger | None = None
        self.autolog_filtered = False
        self._known_ports: list[str] = []
        self._rate_count = 0
        self._rate = 0.0

        # Central table
        self.model = EventTableModel(self.colors, self)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        vh = self.table.verticalHeader()
        vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vh.setDefaultSectionSize(self.table.fontMetrics().height() + 6)
        hh = self.table.horizontalHeader()
        hh.setStretchLastSection(True)
        for col, width in enumerate((60, 95, 70, 150, 32, 125, 55, 55)):
            self.table.setColumnWidth(col, width)
        self.table.doubleClicked.connect(self._on_double_click)
        self.table.selectionModel().currentRowChanged.connect(self._show_details)
        self.table.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.setCentralWidget(self.table)
        self._follow = True

        # Docks
        self.device_panel = DevicePanel()
        self.device_panel.toggled.connect(self._toggle_port)
        self.device_panel.refresh_requested.connect(lambda: self.refresh_ports(force=True))
        self.filter_panel = FilterPanel()
        self.filter_panel.changed.connect(self.apply_filter)
        self.send_panel = SendPanel()
        self.send_panel.sent.connect(self._on_sent)
        self.send_panel.error.connect(lambda msg: self.statusBar().showMessage(msg, 6000))
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.details.setPlaceholderText("Select a message to see all its bytes.")

        self.devices_dock = self._dock("MIDI inputs", self.device_panel, Qt.DockWidgetArea.LeftDockWidgetArea)
        scroll = QScrollArea()
        scroll.setWidget(self.filter_panel)
        scroll.setWidgetResizable(True)
        self.filters_dock = self._dock("Filters", scroll, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.send_dock = self._dock("Send MIDI", self.send_panel, Qt.DockWidgetArea.RightDockWidgetArea)
        self.details_dock = self._dock("Message details", self.details, Qt.DockWidgetArea.BottomDockWidgetArea)

        self._build_actions()
        self._build_status()

        # Timers
        self.drain_timer = QTimer(self)
        self.drain_timer.timeout.connect(self.drain)
        self.drain_timer.start(DRAIN_INTERVAL_MS)
        self.rate_timer = QTimer(self)
        self.rate_timer.timeout.connect(self._update_rate)
        self.rate_timer.start(1000)
        self.port_timer = QTimer(self)
        self.port_timer.timeout.connect(self.refresh_ports)
        if poll_ports:
            self.port_timer.start(PORT_POLL_MS)

        self._restore()
        self.refresh_ports(force=True, reopen=self._saved_ports())
        self.apply_filter()

    # -- construction ---------------------------------------------------------
    def _dock(self, title: str, widget: QWidget, area) -> QDockWidget:
        dock = QDockWidget(title, self)
        dock.setObjectName(title.replace(" ", "_"))
        dock.setWidget(widget)
        self.addDockWidget(area, dock)
        return dock

    def _action(self, text, slot=None, shortcut=None, checkable=False, checked=False, tip=None) -> QAction:
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if checkable:
            a.setCheckable(True)
            a.setChecked(checked)
            if slot:
                a.toggled.connect(slot)
        elif slot:
            a.triggered.connect(slot)
        if tip:
            a.setToolTip(tip)
            a.setStatusTip(tip)
        return a

    def _build_actions(self) -> None:
        self.pause_action = self._action("Pause", self.toggle_pause, "Space", tip="Pause/resume scrolling (messages keep being captured)")
        self.pause_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.clear_action = self._action("Clear", self.clear, "Ctrl+L", tip="Clear all captured messages")
        self.save_action = self._action("Save CSV…", self.save_filtered, QKeySequence.StandardKey.Save, tip="Save all messages matching the current filter")
        self.save_sel_action = self._action("Save selected…", self.save_selected, "Ctrl+Shift+S")
        self.autolog_action = self._action("Auto-log", self.toggle_autolog, checkable=True, tip="Continuously append incoming messages to a CSV file")
        self.autolog_filter_action = self._action(
            "Auto-log uses current filter",
            lambda on: setattr(self, "autolog_filtered", on),
            checkable=True,
            tip="When off, auto-log writes every message regardless of filter",
        )
        self.hex_action = self._action("Hex", self.model.set_hex_mode, "Ctrl+H", checkable=True, tip="Toggle decoded / raw hex display")
        self.expand_action = self._action("Expand SysEx", self.model.set_expand_all_sysex, "Ctrl+E", checkable=True, tip="Show all SysEx bytes (double-click a row to expand just that one)")
        self.noise_action = self._action("Hide Clock && Sensing", self.filter_panel.set_hide_noise, "Ctrl+K", checkable=True, tip="Hide MIDI Clock and Active Sensing")
        self.follow_action = self._action("Auto-scroll", self._set_follow, checkable=True, checked=True)
        self.colors_action = self._action("Message colours…", self.edit_colors)
        quit_action = self._action("Quit", self.close, QKeySequence.StandardKey.Quit)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search…  (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(260)
        self.search.textChanged.connect(self.filter_panel.set_text)
        focus_search = self._action("Find", lambda: self.search.setFocus(), QKeySequence.StandardKey.Find)
        self.addAction(focus_search)

        tb = self.addToolBar("Main")
        tb.setObjectName("main_toolbar")
        for a in (self.pause_action, self.clear_action, None, self.save_action, self.autolog_action, None,
                  self.hex_action, self.expand_action, self.noise_action, self.follow_action, None):
            tb.addSeparator() if a is None else tb.addAction(a)
        tb.addWidget(self.search)

        mb = self.menuBar()
        file_menu = mb.addMenu("&File")
        for a in (self.save_action, self.save_sel_action, None, self.autolog_action, self.autolog_filter_action, None, quit_action):
            file_menu.addSeparator() if a is None else file_menu.addAction(a)
        capture = mb.addMenu("&Capture")
        capture.addAction(self.pause_action)
        capture.addAction(self.clear_action)
        view = mb.addMenu("&View")
        for a in (self.hex_action, self.expand_action, self.noise_action, self.follow_action, None, self.colors_action, None):
            view.addSeparator() if a is None else view.addAction(a)
        for dock in (self.devices_dock, self.filters_dock, self.send_dock, self.details_dock):
            view.addAction(dock.toggleViewAction())
        help_menu = mb.addMenu("&Help")
        help_menu.addAction(self._action("About MidiGronk", self.about))

    def _build_status(self) -> None:
        self.status_counts = QLabel()
        self.status_rate = QLabel()
        self.status_state = QLabel()
        sb = self.statusBar()
        sb.addPermanentWidget(self.status_state)
        sb.addPermanentWidget(self.status_rate)
        sb.addPermanentWidget(self.status_counts)
        self._update_status()

    # -- ports ----------------------------------------------------------------
    def _saved_ports(self) -> set[str]:
        value = self.settings.value("inputs/open", [])
        if isinstance(value, str):
            value = [value] if value else []
        return set(value or [])

    def _save_ports(self) -> None:
        self.settings.setValue("inputs/open", self.inputs.open_ports)

    def refresh_ports(self, force: bool = False, reopen: set[str] | None = None) -> None:
        ports = list_input_ports()
        if ports == self._known_ports and not force and not reopen:
            return
        self._known_ports = ports
        # Close ports that disappeared (unplugged devices).
        for name in self.inputs.open_ports:
            if name not in ports:
                self.inputs.close(name)
                self.statusBar().showMessage(f"'{name}' disconnected", 5000)
        for name in reopen or ():
            if name in ports:
                self._open_port(name)
        self.device_panel.set_ports(ports, set(self.inputs.open_ports))

    def _open_port(self, name: str) -> bool:
        try:
            self.inputs.open(name)
            return True
        except MidiError as exc:
            self.statusBar().showMessage(str(exc), 8000)
            return False

    def _toggle_port(self, name: str, checked: bool) -> None:
        if checked:
            if not self._open_port(name):
                self.device_panel.set_checked(name, False)
                QMessageBox.warning(self, "MidiGronk", f"Could not open '{name}'.\n\nOn Windows a MIDI port can usually only be used by one program at a time.")
        else:
            self.inputs.close(name)
        self._save_ports()

    # -- capture --------------------------------------------------------------
    def drain(self) -> None:
        captured: list[MidiEvent] = []
        q = self.inputs.queue
        while True:
            try:
                msg = q.get_nowait()
            except queue.Empty:
                break
            captured.append(self.session.add(msg.port, msg.data, msg.timestamp))
        if captured:
            self._after_capture(captured)

    def _on_sent(self, port: str, data: bytes) -> None:
        ev = self.session.add(port, data, time.time(), direction="out")
        self._after_capture([ev])

    def _after_capture(self, captured: list[MidiEvent]) -> None:
        self._rate_count += len(captured)
        if self.autolog is not None:
            f = self.session.filter
            self.autolog.write([e for e in captured if f.matches(e)] if self.autolog_filtered else captured)
        if self.session.trim():
            self.model.set_rows(self.session.visible())
        new = self.session.take_new_visible()
        if new:
            self.model.append(new)
            if self._follow:
                self.table.scrollToBottom()
        self._update_status()

    def _update_rate(self) -> None:
        self._rate = self._rate_count
        self._rate_count = 0
        self.status_rate.setText(f"{self._rate:.0f} msg/s")

    def _update_status(self) -> None:
        s = self.session
        self.status_counts.setText(f"Shown {len(self.model.rows):,} / captured {len(s.events):,}")
        parts = []
        if s.paused:
            parts.append(f"<b>PAUSED</b> – {s.buffered:,} buffered")
        if self.autolog is not None:
            parts.append(f"Auto-log: {self.autolog.path.name} ({self.autolog.count:,})")
        self.status_state.setText("  |  ".join(parts))

    # -- actions --------------------------------------------------------------
    def toggle_pause(self) -> None:
        if self.session.paused:
            new = self.session.resume()
            self.model.append(new)
            if self._follow:
                self.table.scrollToBottom()
            self.pause_action.setText("Pause")
        else:
            self.session.pause()
            self.pause_action.setText("Resume")
        self._update_status()

    def clear(self) -> None:
        self.session.clear()
        self.model.clear()
        self.details.clear()
        self._update_status()

    def apply_filter(self) -> None:
        self.session.filter = self.filter_panel.current_filter()
        self.model.set_rows(self.session.visible())
        if self.noise_action.isChecked() != self.filter_panel.noise_hidden():
            self.noise_action.blockSignals(True)
            self.noise_action.setChecked(self.filter_panel.noise_hidden())
            self.noise_action.blockSignals(False)
        if self._follow:
            self.table.scrollToBottom()
        self._update_status()

    def _set_follow(self, on: bool) -> None:
        self._follow = on
        if on:
            self.table.scrollToBottom()

    def _on_scroll(self, value: int) -> None:
        # Scrolling up stops auto-scroll, scrolling back to the bottom restarts it.
        bar = self.table.verticalScrollBar()
        at_bottom = value >= bar.maximum() - 1
        if at_bottom != self._follow and bar.maximum() > 0:
            self.follow_action.setChecked(at_bottom)

    def _on_double_click(self, index) -> None:
        self.model.toggle_expanded(index.row())

    def _show_details(self, current, _previous=None) -> None:
        ev = self.model.event_at(current.row())
        if ev is None:
            self.details.clear()
            return
        lines = [
            f"#{ev.index}   {ev.iso_time}   +{ev.relative:.6f} s",
            f"{'Sent to' if ev.direction == 'out' else 'Port'}: {ev.port}",
            f"Type: {ev.kind.label}" + (f"   Channel: {ev.channel}" if ev.channel else ""),
            f"Decoded: {ev.description}",
            f"Length: {len(ev.raw)} bytes",
            "",
            hexdump(ev.raw),
        ]
        self.details.setPlainText("\n".join(lines))

    def _ask_csv_path(self, title: str) -> str | None:
        last_dir = self.settings.value("export/dir", str(Path.home()))
        default = str(Path(last_dir) / time.strftime("midigronk-%Y%m%d-%H%M%S.csv"))
        path, _ = QFileDialog.getSaveFileName(self, title, default, "CSV files (*.csv);;All files (*)")
        if not path:
            return None
        if not path.lower().endswith(".csv"):
            path += ".csv"
        self.settings.setValue("export/dir", str(Path(path).parent))
        return path

    def _write(self, events: list[MidiEvent], title: str) -> None:
        if not events:
            QMessageBox.information(self, "MidiGronk", "There are no messages to save.")
            return
        path = self._ask_csv_path(title)
        if not path:
            return
        try:
            n = write_csv(path, events)
        except OSError as exc:
            QMessageBox.critical(self, "MidiGronk", f"Could not save:\n{exc}")
            return
        self.statusBar().showMessage(f"Saved {n:,} messages to {path}", 8000)

    def save_filtered(self) -> None:
        # Includes messages buffered during pause, using the current filter.
        self._write(self.session.filtered(), "Save messages (current filter)")

    def save_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
        self._write([self.model.rows[r] for r in rows], "Save selected messages")

    def toggle_autolog(self, on: bool) -> None:
        if on:
            path = self._ask_csv_path("Auto-log to CSV file (appends)")
            if not path:
                self.autolog_action.setChecked(False)
                return
            try:
                self.autolog = AutoLogger(path)
            except OSError as exc:
                QMessageBox.critical(self, "MidiGronk", f"Could not open log file:\n{exc}")
                self.autolog_action.setChecked(False)
                return
        elif self.autolog is not None:
            self.autolog.close()
            self.statusBar().showMessage(f"Auto-log stopped: {self.autolog.count:,} messages written", 6000)
            self.autolog = None
        self._update_status()

    def edit_colors(self) -> None:
        if ColorDialog(self.colors, self).exec():
            self.model.layoutChanged.emit()

    def about(self) -> None:
        QMessageBox.about(
            self,
            "About MidiGronk",
            f"<h3>MidiGronk {__version__}</h3>"
            "<p>MIDI monitor, logger and sender.</p>"
            "<p>Licensed under the MIT License.</p>",
        )

    # -- persistence ------------------------------------------------------------
    def _restore(self) -> None:
        geo = self.settings.value("window/geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        state = self.settings.value("window/state")
        if state is not None:
            self.restoreState(state)
        self.hex_action.setChecked(self.settings.value("view/hex", False, type=bool))
        self.noise_action.setChecked(self.settings.value("view/hide_noise", False, type=bool))
        self.autolog_filter_action.setChecked(self.settings.value("autolog/filtered", False, type=bool))

    def closeEvent(self, event) -> None:  # noqa: N802
        s = self.settings
        s.setValue("window/geometry", self.saveGeometry())
        s.setValue("window/state", self.saveState())
        s.setValue("view/hex", self.hex_action.isChecked())
        s.setValue("view/hide_noise", self.noise_action.isChecked())
        s.setValue("autolog/filtered", self.autolog_filter_action.isChecked())
        self._save_ports()
        self.drain_timer.stop()
        self.port_timer.stop()
        if self.autolog is not None:
            self.autolog.close()
        self.inputs.close_all()
        self.send_panel.shutdown()
        super().closeEvent(event)

