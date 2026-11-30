#!/usr/bin/env bash
# Wrap the PyInstaller output (dist/MidiGronk) into an AppImage.
# Usage: packaging/linux/build_appimage.sh <version>
set -euo pipefail
VERSION="${1:-0.0.0}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APPDIR="$ROOT/build/AppDir"
TOOL="$ROOT/build/appimagetool-x86_64.AppImage"

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/512x512/apps"
cp -a "$ROOT/dist/MidiGronk/." "$APPDIR/usr/bin/"
cp "$ROOT/packaging/linux/midigronk.desktop" "$APPDIR/midigronk.desktop"
cp "$ROOT/packaging/linux/midigronk.desktop" "$APPDIR/usr/share/applications/"
cp "$ROOT/src/midigronk/resources/icon.png" "$APPDIR/midigronk.png"
cp "$ROOT/src/midigronk/resources/icon.png" "$APPDIR/usr/share/icons/hicolor/512x512/apps/midigronk.png"
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/MidiGronk" "$@"
RUN
chmod +x "$APPDIR/AppRun"

if [ ! -x "$TOOL" ]; then
  curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
mkdir -p "$ROOT/dist"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" "$ROOT/dist/MidiGronk-$VERSION-linux-x86_64.AppImage"
