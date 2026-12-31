#!/usr/bin/env bash
# Construit l'archive portable Windows de PilotDeck depuis Linux/macOS (sans machine Windows).
#   - Python 3.12 embarqué (zip officiel python.org)
#   - wheels win_amd64 cp312 téléchargées par pip (mediapipe, PySide6-Essentials, numpy, ...)
#   - code de l'app + assets + pont NPClient
# Sortie : dist/PilotDeck-v<version>-windows-x64-portable.zip
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/pilotdeck/__init__.py")"
PY_VER="3.12.10"
WORK="${TMPDIR:-/tmp}/pilotdeck-portable-build"
OUT="$ROOT/dist"
NAME="PilotDeck-v$VERSION-windows-x64-portable"

rm -rf "$WORK" && mkdir -p "$WORK/wheels" "$OUT"

echo "== Python embarqué $PY_VER"
curl -fsSL -o "$WORK/py.zip" \
  "https://www.python.org/ftp/python/$PY_VER/python-$PY_VER-embed-amd64.zip"

echo "== Wheels win_amd64 (cp312)"
PYTHON="${PYTHON:-python3}"   # doit avoir pip (ex. PYTHON=/usr/bin/python3)
"$PYTHON" -m pip download --dest "$WORK/wheels" \
  --platform win_amd64 --python-version 3.12 --implementation cp --abi cp312 \
  --only-binary=:all: mediapipe PySide6-Essentials pyserial >/dev/null

echo "== Assemblage"
STAGE="$WORK/$NAME"
mkdir -p "$STAGE/Lib/site-packages"
(cd "$STAGE" && unzip -q "$WORK/py.zip")
for w in "$WORK"/wheels/*.whl; do (cd "$STAGE/Lib/site-packages" && unzip -q -o "$w"); done

mkdir -p "$STAGE/app"
cp -r "$ROOT/pilotdeck" "$STAGE/app/pilotdeck"
cp -r "$ROOT/assets" "$STAGE/app/assets"
find "$STAGE/app" -name '__pycache__' -type d -prune -exec rm -rf {} +

cat > "$STAGE/python312._pth" <<'EOF'
python312.zip
.
Lib\site-packages
app
import site
EOF

cat > "$STAGE/PilotDeck.bat" <<'EOF'
@echo off
cd /d "%~dp0"
start "" "%~dp0pythonw.exe" -m pilotdeck
EOF

cat > "$STAGE/PilotDeck-tools.bat" <<'EOF'
@echo off
cd /d "%~dp0"
"%~dp0python.exe" -m pilotdeck %*
EOF

cat > "$STAGE/LISEZMOI.txt" <<'EOF'
PilotDeck (version portable) - Python embarque, rien a installer.

1. Double-cliquez PilotDeck.bat
2. L'assistant s'ouvre : camera -> eclairage -> position de vol
3. Lancez PilotDeck AVANT MSFS, puis dans MSFS :
   Settings > Controls > chercher "Head Tracking" > binder EYE/HEAD TRACKING TOGGLE
4. F9 = recentrer, F10 = pause/reprise

Diagnostic : double-cliquez PilotDeck-tools.bat (ajoutez --self-test pour l'auto-test)
EOF

echo "== Archive"
(cd "$WORK" && rm -f "$OUT/$NAME.zip" && zip -q -r -9 "$OUT/$NAME.zip" "$NAME")
(cd "$OUT" && sha256sum "$NAME.zip" > "$NAME.zip.sha256")
ls -la "$OUT/$NAME.zip"
