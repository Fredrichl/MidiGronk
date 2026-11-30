"""Session state: every captured event plus pause/filter bookkeeping.

Kept free of Qt so it can be unit tested.
"""

from __future__ import annotations

import time

from .filters import EventFilter
from .midi.messages import MidiEvent

DEFAULT_MAX_EVENTS = 1_000_000


class Session:
    """Stores all captured events.

    While paused, events keep being captured (buffered) but are not handed to
    the view; :meth:`resume` returns the buffered events that pass the filter.
    """

    def __init__(self, max_events: int = DEFAULT_MAX_EVENTS) -> None:
        self.max_events = max_events
        self.events: list[MidiEvent] = []
        self.filter = EventFilter()
        self.paused = False
        self.start_time = time.time()
        self._next_index = 1
        self._view_upto = 0  # events[:_view_upto] have been offered to the view

    # -- capture ---------------------------------------------------------------
    def add(self, port: str, raw: bytes, timestamp: float, direction: str = "in") -> MidiEvent:
        ev = MidiEvent(self._next_index, timestamp, timestamp - self.start_time, port, raw)
        ev.direction = direction
        self._next_index += 1
        self.events.append(ev)
        return ev

    def take_new_visible(self) -> list[MidiEvent]:
        """Return events not yet shown that match the filter (empty when paused)."""
        if self.paused:
            return []
        new = self.events[self._view_upto :]
        self._view_upto = len(self.events)
        return [e for e in new if self.filter.matches(e)]

    @property
    def buffered(self) -> int:
        """Number of events captured while paused and not yet shown."""
        return len(self.events) - self._view_upto

    # -- view helpers ----------------------------------------------------------
    def visible(self) -> list[MidiEvent]:
        """All events currently eligible for the view, given pause and filter."""
        f = self.filter
        return [e for e in self.events[: self._view_upto] if f.matches(e)]

    def filtered(self) -> list[MidiEvent]:
        """All captured events (including buffered) that pass the filter."""
        f = self.filter
        return [e for e in self.events if f.matches(e)]

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> list[MidiEvent]:
        self.paused = False
        return self.take_new_visible()

    def clear(self) -> None:
        self.events.clear()
        self._view_upto = 0
        self._next_index = 1
        self.start_time = time.time()

    def trim(self) -> bool:
        """Drop the oldest events when above ``max_events``. Returns True if trimmed."""
        excess = len(self.events) - self.max_events
        if excess <= 0:
            return False
        # Drop an extra 10% so trimming does not happen on every batch.
        drop = excess + self.max_events // 10
        del self.events[:drop]
        self._view_upto = max(0, self._view_upto - drop)
        return True
