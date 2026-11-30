"""Application entry point: ``python -m midigronk`` or the ``midigronk`` command."""

from __future__ import annotations

import sys
from pathlib import Path


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    candidate = base / "midigronk" / "resources" / name
    if candidate.exists():
        return candidate
    return Path(__file__).parent / "resources" / name


def main() -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from . import __version__
    from .gui.main_window import MainWindow

    if sys.platform == "win32":
        try:  # own taskbar icon instead of python.exe's
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MidiGronk.MidiGronk")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setOrganizationName("MidiGronk")
    app.setApplicationName("MidiGronk")
    app.setApplicationVersion(__version__)
    icon = resource_path("icon.png")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
