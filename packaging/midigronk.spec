# PyInstaller spec for MidiGronk (Windows, Linux and macOS).
# Build from the repository root:  pyinstaller packaging/midigronk.spec
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))
from midigronk import __version__  # noqa: E402

ICON_PNG = str(ROOT / "src" / "midigronk" / "resources" / "icon.png")

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    datas=[(str(ROOT / "src" / "midigronk" / "resources"), "midigronk/resources")],
    hiddenimports=["rtmidi"],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MidiGronk",
    console=False,
    icon=ICON_PNG,  # converted to .ico / .icns by PyInstaller (needs Pillow)
    upx=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="MidiGronk", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="MidiGronk.app",
        icon=ICON_PNG,
        bundle_identifier="io.github.midigronk",
        version=__version__,
        info_plist={
            "CFBundleShortVersionString": __version__,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
        },
    )
