"""Thin wrapper around python-rtmidi for listening on many inputs and sending."""

from __future__ import annotations

import queue
import re
import sys
import time
from dataclasses import dataclass

try:  # rtmidi may be missing or broken on CI machines without MIDI support
    import rtmidi
except Exception:  # pragma: no cover - environment dependent
    rtmidi = None  # type: ignore[assignment]


_WIN_SUFFIX = re.compile(r" \d+$")


def display_name(port_name: str) -> str:
    """Strip the port index Windows MME appends to every port name."""
    if sys.platform == "win32":
        return _WIN_SUFFIX.sub("", port_name)
    return port_name


@dataclass(slots=True)
class RawMessage:
    port: str
    data: bytes
    timestamp: float


class MidiError(RuntimeError):
    pass


def _check_backend() -> None:
    if rtmidi is None:
        raise MidiError("python-rtmidi is not available on this system")


def _new_in():
    _check_backend()
    return rtmidi.MidiIn(queue_size_limit=4096)


def list_input_ports() -> list[str]:
    try:
        m = _new_in()
    except Exception:
        return []
    try:
        return [display_name(p) for p in m.get_ports()]
    finally:
        m.delete()


def list_output_ports() -> list[str]:
    try:
        _check_backend()
        m = rtmidi.MidiOut()
    except Exception:
        return []
    try:
        return [display_name(p) for p in m.get_ports()]
    finally:
        m.delete()


def _find_port(ports: list[str], name: str) -> int:
    for i, p in enumerate(ports):
        if display_name(p) == name:
            return i
    raise MidiError(f"MIDI port '{name}' not found")


class InputManager:
    """Keeps a set of open MIDI inputs and funnels messages into one queue.

    rtmidi invokes the callback on its own thread; the GUI drains
    :attr:`queue` from a timer on the main thread.
    """

    def __init__(self) -> None:
        self.queue: queue.SimpleQueue[RawMessage] = queue.SimpleQueue()
        self._open: dict[str, object] = {}

    @property
    def open_ports(self) -> list[str]:
        return list(self._open)

    def is_open(self, name: str) -> bool:
        return name in self._open

    def open(self, name: str) -> None:
        if name in self._open:
            return
        midi_in = _new_in()
        try:
            index = _find_port(midi_in.get_ports(), name)
            midi_in.open_port(index, name=f"MidiGronk in {name}")
        except MidiError:
            midi_in.delete()
            raise
        except Exception as exc:
            midi_in.delete()
            raise MidiError(f"Could not open '{name}': {exc}") from exc
        # Receive everything: SysEx, clock and active sensing are ignored by default.
        midi_in.ignore_types(sysex=False, timing=False, active_sense=False)
        q = self.queue

        def callback(event, _data=None, _port=name):
            message, _delta = event
            q.put(RawMessage(_port, bytes(message), time.time()))

        midi_in.set_callback(callback)
        self._open[name] = midi_in

    def close(self, name: str) -> None:
        midi_in = self._open.pop(name, None)
        if midi_in is not None:
            try:
                midi_in.cancel_callback()
                midi_in.close_port()
            finally:
                midi_in.delete()

    def close_all(self) -> None:
        for name in list(self._open):
            self.close(name)


class Output:
    """A lazily opened MIDI output port."""

    def __init__(self) -> None:
        self._out = None
        self._name: str | None = None

    @property
    def name(self) -> str | None:
        return self._name

    def open(self, name: str) -> None:
        if self._name == name and self._out is not None:
            return
        self.close()
        _check_backend()
        out = rtmidi.MidiOut()
        try:
            index = _find_port(out.get_ports(), name)
            out.open_port(index, name="MidiGronk out")
        except MidiError:
            out.delete()
            raise
        except Exception as exc:
            out.delete()
            raise MidiError(f"Could not open '{name}': {exc}") from exc
        self._out, self._name = out, name

    def send(self, data: bytes) -> None:
        if self._out is None:
            raise MidiError("No output port selected")
        self._out.send_message(list(data))

    def close(self) -> None:
        if self._out is not None:
            try:
                self._out.close_port()
            finally:
                self._out.delete()
        self._out, self._name = None, None
