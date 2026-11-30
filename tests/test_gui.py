"""Smoke tests for the GUI using a fake MIDI backend."""

import queue

import pytest

pytest.importorskip("pytestqt")

from midigronk.midi.ports import RawMessage  # noqa: E402


class FakeInputs:
    def __init__(self):
        self.queue = queue.SimpleQueue()
        self.open_ports = []

    def open(self, name):
        self.open_ports.append(name)

    def close(self, name):
        if name in self.open_ports:
            self.open_ports.remove(name)

    def close_all(self):
        self.open_ports.clear()


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QCoreApplication, QSettings

    QCoreApplication.setOrganizationName("MidiGronkTest")
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    from midigronk.gui import main_window, send_panel

    monkeypatch.setattr(main_window, "list_input_ports", lambda: ["Fake In"])
    monkeypatch.setattr(send_panel, "list_output_ports", lambda: [])
    w = main_window.MainWindow(inputs=FakeInputs(), poll_ports=False)
    qtbot.addWidget(w)
    return w


def feed(w, *msgs):
    for m in msgs:
        w.inputs.queue.put(RawMessage("Fake In", m, 1000.0))
    w.drain()


def test_capture_pause_filter(window):
    w = window
    feed(w, b"\x90\x3c\x64", b"\xf8", b"\xb0\x07\x10")
    assert w.model.rowCount() == 3
    w.toggle_pause()
    feed(w, b"\xfe", b"\xc0\x01")
    assert w.model.rowCount() == 3
    assert w.session.buffered == 2
    w.toggle_pause()
    assert w.model.rowCount() == 5
    w.noise_action.setChecked(True)
    assert w.model.rowCount() == 3
    w.hex_action.setChecked(True)
    assert w.model.data(w.model.index(0, 8)) == "90 3C 64"
    w.search.setText("program")
    assert w.model.rowCount() == 1
    w.clear()
    assert w.model.rowCount() == 0


def test_sysex_expand(window):
    w = window
    feed(w, bytes([0xF0] + [0x01] * 40 + [0xF7]))
    assert "…" in w.model.data(w.model.index(0, 8))
    w.model.toggle_expanded(0)
    assert "…" not in w.model.data(w.model.index(0, 8))


def test_device_toggle(window):
    w = window
    w._toggle_port("Fake In", True)
    assert w.inputs.open_ports == ["Fake In"]
    w._toggle_port("Fake In", False)
    assert w.inputs.open_ports == []


def test_sent_messages_are_logged(window):
    w = window
    w._on_sent("Fake Out", b"\x90\x3c\x64")
    ev = w.model.rows[-1]
    assert ev.direction == "out"
    assert w.model.data(w.model.index(0, 3)) == "→ Fake Out"
