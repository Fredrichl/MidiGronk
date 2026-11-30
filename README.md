# MidiGronk

A cross-platform MIDI monitor, logger and sender for Windows, macOS and Linux.

![MidiGronk icon](src/midigronk/resources/icon.png)

## Features

- **Listen to several MIDI inputs at once.** Tick and untick devices in the *MIDI inputs* panel. The list refreshes itself when devices are plugged in or out, and the ports you had open are reopened at the next start.
- **Colour-coded live log.** Each message type has its own colour: Note On/Off, Control Change, Program Change, Pitch Bend, Channel Pressure, Poly Aftertouch, SysEx, Clock, Start/Stop/Continue, Active Sensing, System Common, System Reset and Other. You can change the colours under *View → Message colours…*.
- **Pause and resume.** Press **Space** to pause. While paused, the view stands still but messages are still captured into a buffer, so nothing is lost. When you resume, the buffered messages appear.
- **Decoded or hex view.** Press **Ctrl+H** to switch. CC numbers are shown with their names (for example `CC 74 (Cutoff)`), and notes are shown by name (middle C = C4 = 60).
- **SysEx shown in short form.** Long SysEx messages are shortened. Double-click a row to expand it, or press **Ctrl+E** to expand all of them. The *Message details* panel shows a full hex dump of the selected message.
- **Filters**: by message type, channel, CC number (for example `1, 7, 70-79`), note range and free-text search (**Ctrl+F**). **Ctrl+K** hides Clock and Active Sensing.
- **CSV export.** *Save CSV…* (**Ctrl+S**) saves every captured message that matches the current filter, including messages buffered during a pause. So if you filter and then save, the file is filtered too. *Save selected…* saves only the selected rows.
- **Auto-log.** Appends messages to a CSV file as they arrive. By default it logs everything. Turn on *File → Auto-log uses current filter* to log only what matches the filter.
- **Send MIDI**: Note On/Off (including timed note on+off), CC, Program Change, Pitch Bend, Channel Pressure, Poly Aftertouch, SysEx (with presets such as Identity Request), realtime/system messages and raw hex. There is also a **Panic** button. Sent messages show up in the log in italics, marked `→ port`.

### CSV columns

| column | meaning |
|---|---|
| `index` | running message number |
| `timestamp` | absolute local time, ISO 8601 with milliseconds |
| `relative_s` | seconds since capture started or since the last Clear |
| `direction` | `in` or `out` |
| `port` | MIDI port name |
| `channel` | 1–16, empty for system messages |
| `type` | message type |
| `data1`, `data2` | data bytes (decimal) |
| `description` | decoded text |
| `raw_hex` | complete message as hex |

## Install

### Ready-made builds

The [Releases](../../releases) page has:

- **Windows**: `MidiGronk-x.y.z-windows-setup.exe` (installer) or `…-windows-portable.zip`
- **Linux**: `MidiGronk-x.y.z-linux-x86_64.AppImage` (`chmod +x` it and run it), or a tarball
- **macOS**: `MidiGronk-x.y.z-macos-arm64.dmg` (Apple Silicon) or `…-macos-x86_64.dmg` (Intel)

The builds are not code-signed yet. On Windows, SmartScreen may warn you: click *More info → Run anyway*. On macOS, right-click the app and choose *Open* the first time, or run `xattr -dr com.apple.quarantine /Applications/MidiGronk.app`.

### From source (pip)

Requires Python 3.10 or newer.

```sh
pip install git+https://github.com/Fredrichl/MidiGronk.git
midigronk
```

or, from a clone:

```sh
python -m venv .venv
.venv/Scripts/activate        # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -e ".[dev]"
midigronk                      # or: python -m midigronk
```

On Linux you need ALSA (`libasound2`). On a minimal desktop you may also need the Qt xcb libraries, for example `libxcb-cursor0`.

## Platform notes

- **Windows**: a MIDI port can usually be opened by only one program at a time. If MidiGronk can't open a port, close the DAW or the other program that is using it. Windows has no built-in virtual MIDI ports. Use a tool such as loopMIDI if you need them.
- **macOS**: uses CoreMIDI. No special permissions are needed.
- **Linux**: uses ALSA sequencer ports.

## Development

```sh
pytest                     # unit and GUI smoke tests (headless: QT_QPA_PLATFORM=offscreen)
pyinstaller packaging/midigronk.spec   # local build into dist/MidiGronk
```

- `src/midigronk/midi/`: decoding, names, message builder, and the rtmidi port wrapper
- `src/midigronk/session.py`, `filters.py`, `export.py`: capture, pause buffer, filtering and CSV (no Qt)
- `src/midigronk/gui/`: the PySide6 user interface

### Releasing

1. Bump `__version__` in `src/midigronk/__init__.py`.
2. Commit, then tag and push: `git tag v0.2.0 && git push --tags`.
3. The *Build & release* workflow builds the Windows installer and portable zip, the Linux AppImage, and the macOS DMGs (arm64 and x86_64), then attaches them to a GitHub release. You can also run the workflow manually to get the builds as artifacts without making a release.

## License

MIT. See [LICENSE](LICENSE).
