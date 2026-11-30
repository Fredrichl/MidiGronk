"""Event filtering. The same filter drives the live view and exports."""

from __future__ import annotations

from dataclasses import dataclass, field

from .midi.messages import Kind, MidiEvent


def parse_number_set(text: str, lo: int, hi: int) -> frozenset[int] | None:
    """Parse ``"1, 7, 10-20"`` into a set of ints within [lo, hi].

    An empty string means "no restriction" and returns ``None``.
    Raises ``ValueError`` on malformed input.
    """
    text = text.strip()
    if not text:
        return None
    out: set[int] = set()
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = (s.strip() for s in part.split("-", 1))
            start, end = int(a), int(b)
            if start > end:
                start, end = end, start
        else:
            start = end = int(part)
        if start < lo or end > hi:
            raise ValueError(f"{part} is outside {lo}-{hi}")
        out.update(range(start, end + 1))
    return frozenset(out)


@dataclass
class EventFilter:
    """Criteria an event must meet to be shown/exported.

    ``None`` for a set means "allow everything".
    """

    kinds: frozenset[Kind] = field(default_factory=lambda: frozenset(Kind))
    channels: frozenset[int] | None = None  # 1-16
    cc_numbers: frozenset[int] | None = None  # 0-127, only applies to CC messages
    note_low: int = 0
    note_high: int = 127  # only applies to note-type messages
    text: str = ""
    ports: frozenset[str] | None = None

    def is_passthrough(self) -> bool:
        return (
            self.kinds == frozenset(Kind)
            and self.channels is None
            and self.cc_numbers is None
            and self.note_low == 0
            and self.note_high == 127
            and not self.text.strip()
            and self.ports is None
        )

    def matches(self, ev: MidiEvent) -> bool:
        if ev.kind not in self.kinds:
            return False
        if self.ports is not None and ev.port not in self.ports:
            return False
        if self.channels is not None and ev.channel is not None and ev.channel not in self.channels:
            return False
        if self.cc_numbers is not None and ev.kind is Kind.CONTROL_CHANGE and ev.data1 not in self.cc_numbers:
            return False
        if ev.is_note and ev.data1 is not None and not self.note_low <= ev.data1 <= self.note_high:
            return False
        needle = self.text.strip().lower()
        if needle:
            haystack = f"{ev.port} {ev.kind.label} {ev.description} {ev.hex}".lower()
            if needle not in haystack:
                return False
        return True
