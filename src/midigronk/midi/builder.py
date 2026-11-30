"""Construct outgoing MIDI messages."""

from __future__ import annotations

from .messages import parse_hex


def _ch(channel: int) -> int:
    if not 1 <= channel <= 16:
        raise ValueError("Channel must be 1-16")
    return channel - 1


def _d(value: int, name: str = "value") -> int:
    if not 0 <= value <= 127:
        raise ValueError(f"{name} must be 0-127")
    return value


def note_on(channel: int, note: int, velocity: int) -> bytes:
    return bytes([0x90 | _ch(channel), _d(note, "note"), _d(velocity, "velocity")])


def note_off(channel: int, note: int, velocity: int = 0) -> bytes:
    return bytes([0x80 | _ch(channel), _d(note, "note"), _d(velocity, "velocity")])


def control_change(channel: int, cc: int, value: int) -> bytes:
    return bytes([0xB0 | _ch(channel), _d(cc, "controller"), _d(value)])


def program_change(channel: int, program: int) -> bytes:
    return bytes([0xC0 | _ch(channel), _d(program, "program")])


def pitch_bend(channel: int, value: int) -> bytes:
    """``value`` in -8192..8191 (0 = centre)."""
    if not -8192 <= value <= 8191:
        raise ValueError("Pitch bend must be -8192..8191")
    v = value + 8192
    return bytes([0xE0 | _ch(channel), v & 0x7F, v >> 7])


def channel_pressure(channel: int, value: int) -> bytes:
    return bytes([0xD0 | _ch(channel), _d(value)])


def poly_aftertouch(channel: int, note: int, value: int) -> bytes:
    return bytes([0xA0 | _ch(channel), _d(note, "note"), _d(value)])


def sysex(text: str) -> bytes:
    """Build a SysEx message from hex. Adds F0/F7 if missing."""
    data = parse_hex(text)
    if not data:
        raise ValueError("SysEx is empty")
    if data[0] != 0xF0:
        data = b"\xF0" + data
    if data[-1] != 0xF7:
        data = data + b"\xF7"
    if any(b > 0x7F for b in data[1:-1]):
        raise ValueError("SysEx data bytes must be 00-7F")
    return data


def raw(text: str) -> bytes:
    data = parse_hex(text)
    if not data:
        raise ValueError("Message is empty")
    if data[0] < 0x80:
        raise ValueError("First byte must be a status byte (80-FF)")
    return data


REALTIME = {
    "Clock (F8)": b"\xF8",
    "Start (FA)": b"\xFA",
    "Continue (FB)": b"\xFB",
    "Stop (FC)": b"\xFC",
    "Active Sensing (FE)": b"\xFE",
    "System Reset (FF)": b"\xFF",
    "Tune Request (F6)": b"\xF6",
}

SYSEX_PRESETS = {
    "Identity Request (all devices)": "F0 7E 7F 06 01 F7",
    "GM System On": "F0 7E 7F 09 01 F7",
    "GM System Off": "F0 7E 7F 09 02 F7",
    "Master Volume max": "F0 7F 7F 04 01 7F 7F F7",
}


def panic() -> list[bytes]:
    """All Sound Off + All Notes Off + Reset Controllers on all channels."""
    msgs = []
    for ch in range(1, 17):
        msgs.append(control_change(ch, 120, 0))
        msgs.append(control_change(ch, 123, 0))
        msgs.append(control_change(ch, 121, 0))
    return msgs
