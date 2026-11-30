import pytest

from midigronk.midi import builder
from midigronk.midi.messages import Kind, MidiEvent, decode, hexdump, parse_hex, to_hex
from midigronk.midi.names import note_name


def ev(raw: bytes) -> MidiEvent:
    return MidiEvent(1, 0.0, 0.0, "port", raw)


@pytest.mark.parametrize(
    "raw, kind, channel",
    [
        (b"\x90\x3c\x64", Kind.NOTE_ON, 1),
        (b"\x9f\x3c\x00", Kind.NOTE_OFF, 16),
        (b"\x80\x3c\x40", Kind.NOTE_OFF, 1),
        (b"\xb2\x4a\x7f", Kind.CONTROL_CHANGE, 3),
        (b"\xc0\x05", Kind.PROGRAM_CHANGE, 1),
        (b"\xe0\x00\x40", Kind.PITCH_BEND, 1),
        (b"\xd1\x22", Kind.CHANNEL_PRESSURE, 2),
        (b"\xa0\x3c\x10", Kind.POLY_AFTERTOUCH, 1),
        (b"\xf0\x7e\x7f\x06\x01\xf7", Kind.SYSEX, None),
        (b"\xf8", Kind.CLOCK, None),
        (b"\xfa", Kind.TRANSPORT, None),
        (b"\xfc", Kind.TRANSPORT, None),
        (b"\xfe", Kind.ACTIVE_SENSING, None),
        (b"\xff", Kind.RESET, None),
        (b"\xf2\x10\x00", Kind.SYSTEM_COMMON, None),
        (b"", Kind.OTHER, None),
        (b"\x10\x20", Kind.OTHER, None),
    ],
)
def test_decode_kinds(raw, kind, channel):
    k, ch, _a, _b, desc = decode(raw)
    assert k is kind
    assert ch == channel
    assert desc


def test_decode_fields():
    assert decode(b"\xb2\x4a\x7f")[2:4] == (74, 127)
    assert "Cutoff" in decode(b"\xb0\x4a\x7f")[4]
    assert "C4" in decode(b"\x90\x3c\x64")[4]
    assert "+0" in decode(b"\xe0\x00\x40")[4]
    assert "-8192" in decode(b"\xe0\x00\x00")[4]
    assert "+8191" in decode(b"\xe0\x7f\x7f")[4]
    assert "Identity Request" in decode(b"\xf0\x7e\x7f\x06\x01\xf7")[4]


def test_note_names():
    assert note_name(60) == "C4"
    assert note_name(0) == "C-1"
    assert note_name(127) == "G9"
    assert note_name(None) == "?"


def test_hex_roundtrip():
    assert to_hex(b"\xf0\x01\xf7") == "F0 01 F7"
    assert parse_hex("F0 01 f7") == b"\xf0\x01\xf7"
    assert parse_hex("f001f7") == b"\xf0\x01\xf7"
    assert parse_hex("0xF0, 0x01, 0xF7") == b"\xf0\x01\xf7"
    with pytest.raises(ValueError):
        parse_hex("F0 1G")
    with pytest.raises(ValueError):
        parse_hex("F01")


def test_sysex_short_display():
    raw = bytes([0xF0] + list(range(40)) + [0xF7])
    e = ev(raw)
    assert "…" in e.hex_short
    assert e.hex_short.endswith("(42 bytes)")
    assert len(e.hex.split()) == 42
    assert "0010" in hexdump(raw)


def test_builder():
    assert builder.note_on(1, 60, 100) == b"\x90\x3c\x64"
    assert builder.note_off(16, 60) == b"\x8f\x3c\x00"
    assert builder.control_change(2, 7, 100) == b"\xb1\x07\x64"
    assert builder.program_change(1, 0) == b"\xc0\x00"
    assert builder.pitch_bend(1, 0) == b"\xe0\x00\x40"
    assert builder.pitch_bend(1, -8192) == b"\xe0\x00\x00"
    assert builder.pitch_bend(1, 8191) == b"\xe0\x7f\x7f"
    assert builder.sysex("7E 7F 06 01") == b"\xf0\x7e\x7f\x06\x01\xf7"
    assert builder.sysex("F0 7E 7F 06 01 F7") == b"\xf0\x7e\x7f\x06\x01\xf7"
    assert len(builder.panic()) == 48
    with pytest.raises(ValueError):
        builder.note_on(0, 60, 100)
    with pytest.raises(ValueError):
        builder.control_change(1, 128, 0)
    with pytest.raises(ValueError):
        builder.sysex("F0 80 F7")
    with pytest.raises(ValueError):
        builder.raw("01 02")


def test_builder_roundtrip_decode():
    assert decode(builder.note_on(5, 64, 1))[:4] == (Kind.NOTE_ON, 5, 64, 1)
    assert decode(builder.control_change(10, 1, 2))[:4] == (Kind.CONTROL_CHANGE, 10, 1, 2)
    assert "+1234" in decode(builder.pitch_bend(3, 1234))[4]
