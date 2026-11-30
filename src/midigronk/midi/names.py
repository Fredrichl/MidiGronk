"""Human readable names for MIDI notes and controller numbers."""

from __future__ import annotations

_NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

#: Octave numbering: middle C (60) is C4 by default. Some vendors (Yamaha) use C3.
MIDDLE_C_OCTAVE = 4


def note_name(note: int | None) -> str:
    if note is None or not 0 <= note <= 127:
        return "?"
    octave = note // 12 + (MIDDLE_C_OCTAVE - 5)
    return f"{_NOTE_NAMES[note % 12]}{octave}"


CC_NAMES: dict[int, str] = {
    0: "Bank Select MSB",
    1: "Modulation",
    2: "Breath",
    4: "Foot Controller",
    5: "Portamento Time",
    6: "Data Entry MSB",
    7: "Volume",
    8: "Balance",
    10: "Pan",
    11: "Expression",
    12: "Effect Control 1",
    13: "Effect Control 2",
    16: "General Purpose 1",
    17: "General Purpose 2",
    18: "General Purpose 3",
    19: "General Purpose 4",
    32: "Bank Select LSB",
    33: "Modulation LSB",
    34: "Breath LSB",
    36: "Foot Controller LSB",
    37: "Portamento Time LSB",
    38: "Data Entry LSB",
    39: "Volume LSB",
    40: "Balance LSB",
    42: "Pan LSB",
    43: "Expression LSB",
    64: "Sustain",
    65: "Portamento",
    66: "Sostenuto",
    67: "Soft Pedal",
    68: "Legato",
    69: "Hold 2",
    70: "Sound Variation",
    71: "Resonance",
    72: "Release Time",
    73: "Attack Time",
    74: "Cutoff",
    75: "Decay Time",
    76: "Vibrato Rate",
    77: "Vibrato Depth",
    78: "Vibrato Delay",
    79: "Sound Controller 10",
    80: "General Purpose 5",
    81: "General Purpose 6",
    82: "General Purpose 7",
    83: "General Purpose 8",
    84: "Portamento Control",
    88: "High Resolution Velocity Prefix",
    91: "Reverb Send",
    92: "Tremolo Depth",
    93: "Chorus Send",
    94: "Celeste Depth",
    95: "Phaser Depth",
    96: "Data Increment",
    97: "Data Decrement",
    98: "NRPN LSB",
    99: "NRPN MSB",
    100: "RPN LSB",
    101: "RPN MSB",
    120: "All Sound Off",
    121: "Reset All Controllers",
    122: "Local Control",
    123: "All Notes Off",
    124: "Omni Off",
    125: "Omni On",
    126: "Mono On",
    127: "Poly On",
}


def cc_name(cc: int | None) -> str:
    if cc is None:
        return ""
    name = CC_NAMES.get(cc)
    return f"({name})" if name else ""
