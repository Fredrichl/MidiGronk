"""Decoding of raw MIDI bytes into structured, display-ready events."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime

from .names import cc_name, note_name


class Kind(str, enum.Enum):
    """Message categories. Each category has its own colour in the UI."""

    NOTE_ON = "Note On"
    NOTE_OFF = "Note Off"
    CONTROL_CHANGE = "Control Change"
    PROGRAM_CHANGE = "Program Change"
    PITCH_BEND = "Pitch Bend"
    CHANNEL_PRESSURE = "Channel Pressure"
    POLY_AFTERTOUCH = "Poly Aftertouch"
    SYSEX = "SysEx"
    CLOCK = "Clock"
    TRANSPORT = "Start/Stop/Continue"
    ACTIVE_SENSING = "Active Sensing"
    SYSTEM_COMMON = "System Common"
    RESET = "System Reset"
    OTHER = "Other"

    @property
    def label(self) -> str:
        return self.value


#: Kinds that typically flood the log and that "Hide clock & sensing" removes.
NOISE_KINDS = frozenset({Kind.CLOCK, Kind.ACTIVE_SENSING})

#: Kinds that carry a MIDI channel.
CHANNEL_KINDS = frozenset(
    {
        Kind.NOTE_ON,
        Kind.NOTE_OFF,
        Kind.CONTROL_CHANGE,
        Kind.PROGRAM_CHANGE,
        Kind.PITCH_BEND,
        Kind.CHANNEL_PRESSURE,
        Kind.POLY_AFTERTOUCH,
    }
)

SYSEX_PREVIEW_BYTES = 12

_SYSTEM_NAMES = {
    0xF1: "MTC Quarter Frame",
    0xF2: "Song Position",
    0xF3: "Song Select",
    0xF4: "Undefined (F4)",
    0xF5: "Undefined (F5)",
    0xF6: "Tune Request",
    0xF8: "Timing Clock",
    0xF9: "Undefined (F9)",
    0xFA: "Start",
    0xFB: "Continue",
    0xFC: "Stop",
    0xFD: "Undefined (FD)",
    0xFE: "Active Sensing",
    0xFF: "System Reset",
}


def to_hex(data: bytes | list[int], limit: int | None = None) -> str:
    """Format bytes as space separated upper-case hex, optionally shortened."""
    data = bytes(data)
    if limit is not None and len(data) > limit:
        head = " ".join(f"{b:02X}" for b in data[: limit - 1])
        return f"{head} … {data[-1]:02X}"
    return " ".join(f"{b:02X}" for b in data)


def parse_hex(text: str) -> bytes:
    """Parse user-entered hex like ``F0 7E 7F 06 01 F7`` or ``f07e7f0601f7``.

    Accepts spaces, commas, ``0x`` prefixes and ``$`` prefixes.
    Raises ``ValueError`` on invalid input.
    """
    cleaned = text.replace(",", " ").replace("0x", " ").replace("0X", " ").replace("$", " ")
    tokens = cleaned.split()
    if len(tokens) == 1 and len(tokens[0]) > 2:
        token = tokens[0]
        if len(token) % 2:
            raise ValueError("Odd number of hex digits")
        tokens = [token[i : i + 2] for i in range(0, len(token), 2)]
    out = bytearray()
    for tok in tokens:
        if len(tok) > 2:
            raise ValueError(f"Invalid byte '{tok}'")
        value = int(tok, 16)  # raises ValueError
        out.append(value)
    return bytes(out)


def hexdump(data: bytes, width: int = 16) -> str:
    """Multi-line hex dump with offsets and an ASCII column."""
    lines = []
    for off in range(0, len(data), width):
        chunk = data[off : off + width]
        hex_part = " ".join(f"{b:02X}" for b in chunk).ljust(width * 3 - 1)
        ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{off:04X}  {hex_part}  {ascii_part}")
    return "\n".join(lines)


@dataclass(slots=True)
class MidiEvent:
    """One received (or sent) MIDI message."""

    index: int
    timestamp: float  # wall clock, seconds since epoch
    relative: float  # seconds since session start
    port: str
    raw: bytes
    kind: Kind = field(init=False)
    channel: int | None = field(init=False)  # 1-16
    data1: int | None = field(init=False)
    data2: int | None = field(init=False)
    description: str = field(init=False)
    direction: str = "in"  # "in" or "out"

    def __post_init__(self) -> None:
        self.kind, self.channel, self.data1, self.data2, self.description = decode(self.raw)

    # -- formatting helpers -------------------------------------------------
    @property
    def hex(self) -> str:
        return to_hex(self.raw)

    @property
    def hex_short(self) -> str:
        if self.kind is Kind.SYSEX and len(self.raw) > SYSEX_PREVIEW_BYTES:
            return f"{to_hex(self.raw, SYSEX_PREVIEW_BYTES)}  ({len(self.raw)} bytes)"
        return self.hex

    @property
    def iso_time(self) -> str:
        return datetime.fromtimestamp(self.timestamp).isoformat(timespec="milliseconds")

    @property
    def clock_time(self) -> str:
        return datetime.fromtimestamp(self.timestamp).strftime("%H:%M:%S.%f")[:-3]

    @property
    def is_note(self) -> bool:
        return self.kind in (Kind.NOTE_ON, Kind.NOTE_OFF, Kind.POLY_AFTERTOUCH)


def _sysex_description(raw: bytes) -> str:
    n = len(raw)
    if n >= 2:
        manu = raw[1]
        if manu == 0x7E:
            sub = "Universal Non-Realtime"
            if n >= 5 and raw[3] == 0x06 and raw[4] == 0x01:
                sub += ", Identity Request"
            elif n >= 5 and raw[3] == 0x06 and raw[4] == 0x02:
                sub += ", Identity Reply"
        elif manu == 0x7F:
            sub = "Universal Realtime"
        elif manu == 0x00 and n >= 4:
            sub = f"Manufacturer 00 {raw[2]:02X} {raw[3]:02X}"
        else:
            sub = f"Manufacturer {manu:02X}"
    else:
        sub = "empty"
    complete = "" if raw.endswith(b"\xF7") else ", no F7"
    return f"SysEx {n} bytes ({sub}{complete})"


def decode(raw: bytes) -> tuple[Kind, int | None, int | None, int | None, str]:
    """Return (kind, channel 1-16, data1, data2, description) for raw bytes."""
    if not raw:
        return Kind.OTHER, None, None, None, "Empty message"
    status = raw[0]
    d1 = raw[1] if len(raw) > 1 else None
    d2 = raw[2] if len(raw) > 2 else None

    if status < 0x80:
        return Kind.OTHER, None, d1, d2, "Data bytes without status"

    if status < 0xF0:
        hi = status & 0xF0
        ch = (status & 0x0F) + 1
        if hi == 0x90:
            if d2 == 0:
                return Kind.NOTE_OFF, ch, d1, d2, f"Note Off {note_name(d1)} ({d1}) vel 0 [Note On]"
            return Kind.NOTE_ON, ch, d1, d2, f"Note On {note_name(d1)} ({d1}) vel {d2}"
        if hi == 0x80:
            return Kind.NOTE_OFF, ch, d1, d2, f"Note Off {note_name(d1)} ({d1}) vel {d2}"
        if hi == 0xB0:
            return Kind.CONTROL_CHANGE, ch, d1, d2, f"CC {d1} {cc_name(d1)} = {d2}"
        if hi == 0xC0:
            prog = "?" if d1 is None else d1 + 1
            return Kind.PROGRAM_CHANGE, ch, d1, None, f"Program {d1} (#{prog})"
        if hi == 0xE0:
            value = ((d2 or 0) << 7 | (d1 or 0)) - 8192
            return Kind.PITCH_BEND, ch, d1, d2, f"Pitch Bend {value:+d}"
        if hi == 0xD0:
            return Kind.CHANNEL_PRESSURE, ch, d1, None, f"Channel Pressure {d1}"
        if hi == 0xA0:
            return Kind.POLY_AFTERTOUCH, ch, d1, d2, f"Poly Aftertouch {note_name(d1)} ({d1}) = {d2}"

    if status == 0xF0:
        return Kind.SYSEX, None, None, None, _sysex_description(raw)

    name = _SYSTEM_NAMES.get(status, f"Status {status:02X}")
    if status == 0xF8:
        return Kind.CLOCK, None, None, None, name
    if status in (0xFA, 0xFB, 0xFC):
        return Kind.TRANSPORT, None, None, None, name
    if status == 0xFE:
        return Kind.ACTIVE_SENSING, None, None, None, name
    if status == 0xFF:
        return Kind.RESET, None, None, None, name
    if status == 0xF2 and d1 is not None and d2 is not None:
        beats = d2 << 7 | d1
        return Kind.SYSTEM_COMMON, None, d1, d2, f"{name} {beats} (16ths)"
    if status == 0xF1 and d1 is not None:
        return Kind.SYSTEM_COMMON, None, d1, None, f"{name} type {d1 >> 4} value {d1 & 0x0F}"
    if status == 0xF3 and d1 is not None:
        return Kind.SYSTEM_COMMON, None, d1, None, f"{name} {d1}"
    if status in (0xF1, 0xF2, 0xF3, 0xF6):
        return Kind.SYSTEM_COMMON, None, d1, d2, name
    return Kind.OTHER, None, d1, d2, name
