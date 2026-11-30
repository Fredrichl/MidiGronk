"""CSV export and continuous auto-logging."""

from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path
from typing import TextIO

from .midi.messages import MidiEvent

CSV_COLUMNS = [
    "index",
    "timestamp",
    "relative_s",
    "direction",
    "port",
    "channel",
    "type",
    "data1",
    "data2",
    "description",
    "raw_hex",
]


def _blank(v: int | None) -> str | int:
    return "" if v is None else v


def event_row(ev: MidiEvent) -> list:
    return [
        ev.index,
        ev.iso_time,
        f"{ev.relative:.6f}",
        ev.direction,
        ev.port,
        _blank(ev.channel),
        ev.kind.label,
        _blank(ev.data1),
        _blank(ev.data2),
        ev.description,
        ev.hex,
    ]


def write_csv(path: str | Path, events: Iterable[MidiEvent]) -> int:
    """Write events to ``path``. Returns the number of rows written."""
    count = 0
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_COLUMNS)
        for ev in events:
            writer.writerow(event_row(ev))
            count += 1
    return count


class AutoLogger:
    """Appends events to a CSV file as they arrive."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        new_file = not self.path.exists() or self.path.stat().st_size == 0
        self._fh: TextIO | None = open(self.path, "a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._fh)
        if new_file:
            self._writer.writerow(CSV_COLUMNS)
        self.count = 0

    def write(self, events: Iterable[MidiEvent]) -> None:
        if self._fh is None:
            return
        for ev in events:
            self._writer.writerow(event_row(ev))
            self.count += 1
        self._fh.flush()

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None
