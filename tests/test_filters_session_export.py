import csv

import pytest

from midigronk.export import CSV_COLUMNS, AutoLogger, write_csv
from midigronk.filters import EventFilter, parse_number_set
from midigronk.midi.messages import NOISE_KINDS, Kind
from midigronk.session import Session


def make_session():
    s = Session()
    t = s.start_time
    s.add("A", b"\x90\x3c\x64", t + 0.1)  # 1 note on ch1 C4
    s.add("A", b"\xb0\x07\x64", t + 0.2)  # 2 cc7 ch1
    s.add("B", b"\xb9\x4a\x10", t + 0.3)  # 3 cc74 ch10
    s.add("B", b"\xf8", t + 0.4)  # 4 clock
    s.add("B", b"\xfe", t + 0.5)  # 5 active sensing
    s.add("A", b"\xf0\x7e\x7f\x06\x01\xf7", t + 0.6)  # 6 sysex
    s.add("A", b"\x90\x24\x64", t + 0.7)  # 7 note on C2 (36)
    return s


def test_parse_number_set():
    assert parse_number_set("", 0, 127) is None
    assert parse_number_set("1, 7, 10-12", 0, 127) == {1, 7, 10, 11, 12}
    assert parse_number_set("12-10", 0, 127) == {10, 11, 12}
    with pytest.raises(ValueError):
        parse_number_set("200", 0, 127)
    with pytest.raises(ValueError):
        parse_number_set("abc", 0, 127)


def test_default_filter_passes_everything():
    s = make_session()
    assert EventFilter().is_passthrough()
    assert len(s.take_new_visible()) == 7


def test_filters():
    s = make_session()
    s.filter = EventFilter(kinds=frozenset(Kind) - NOISE_KINDS)
    assert len(s.filtered()) == 5
    s.filter = EventFilter(channels=frozenset({10}))
    # channel filter keeps channel-less messages (sysex, clock, ...)
    assert [e.index for e in s.filtered()] == [3, 4, 5, 6]
    s.filter = EventFilter(cc_numbers=frozenset({74}))
    idx = [e.index for e in s.filtered()]
    assert 2 not in idx and 3 in idx and 1 in idx
    s.filter = EventFilter(note_low=48, note_high=72)
    idx = [e.index for e in s.filtered()]
    assert 1 in idx and 7 not in idx and 2 in idx
    s.filter = EventFilter(text="identity")
    assert [e.index for e in s.filtered()] == [6]
    s.filter = EventFilter(text="cutoff")
    assert [e.index for e in s.filtered()] == [3]


def test_pause_buffers_and_resume_releases():
    s = Session()
    s.add("A", b"\xf8", s.start_time)
    assert len(s.take_new_visible()) == 1
    s.pause()
    for _ in range(5):
        s.add("A", b"\x90\x3c\x64", s.start_time)
    assert s.take_new_visible() == []
    assert s.buffered == 5
    assert len(s.visible()) == 1  # view frozen
    assert len(s.filtered()) == 6  # export includes buffered
    assert len(s.resume()) == 5
    assert s.buffered == 0


def test_trim():
    s = Session(max_events=100)
    for _ in range(150):
        s.add("A", b"\xf8", s.start_time)
    s.take_new_visible()
    assert s.trim()
    assert len(s.events) == 90
    assert s.events[0].index == 61


def test_csv_export(tmp_path):
    s = make_session()
    s.filter = EventFilter(kinds=frozenset({Kind.CONTROL_CHANGE}))
    path = tmp_path / "out.csv"
    assert write_csv(path, s.filtered()) == 2
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == CSV_COLUMNS
    assert rows[1][CSV_COLUMNS.index("type")] == "Control Change"
    assert rows[1][CSV_COLUMNS.index("raw_hex")] == "B0 07 64"
    assert rows[2][CSV_COLUMNS.index("channel")] == "10"


def test_autologger_appends(tmp_path):
    s = make_session()
    path = tmp_path / "log.csv"
    log = AutoLogger(path)
    log.write(s.events[:3])
    log.close()
    log = AutoLogger(path)
    log.write(s.events[3:])
    log.close()
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == CSV_COLUMNS
    assert len(rows) == 8  # header written once
