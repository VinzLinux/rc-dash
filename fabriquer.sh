#!/bin/bash
# Fabrique « RC Dash » pour Windows depuis Linux (Wine) → dist/RC-Dash-Windows.zip
# Préfixe Wine : build/wine (Python 3.12 Windows + pyinstaller pillow numpy mss pefile,
# Tesseract UB Mannheim 5.4.0 installé dedans). Créé le 23/12/2026.
set -e
cd "$(dirname "$0")"
export WINEPREFIX="$PWD/build/wine" WINEDEBUG=-all
PY='C:\Python312\python.exe'
T="$WINEPREFIX/drive_c/Program Files/Tesseract-OCR"
rm -rf dist build/pyi
wine "$PY" -m PyInstaller --noconfirm --clean --windowed --onedir --name "RC Dash" \
    --workpath 'build\pyi' --distpath dist --specpath build rc_dash.py >/dev/null 2>&1
D="dist/RC Dash"
cp -r polices "$D/"
cp LISEZ-MOI.txt README-EN.txt "$D/"
mkdir -p "$D/tesseract/tessdata"
cp "$T/tesseract.exe" "$T"/*.dll "$D/tesseract/"
cp "$T/tessdata/eng.traineddata" "$D/tesseract/tessdata/"
cp outils/LICENSE-tesseract.txt "$D/tesseract/LICENSE.txt"
# seulement les DLL dont tesseract.exe a vraiment besoin
wine "$PY" outils/dependances.py "$D/tesseract" 2>/dev/null | tr -d '\r'
(cd dist && rm -f RC-Dash-Windows.zip && zip -qr9 RC-Dash-Windows.zip "RC Dash")
ls -la dist/RC-Dash-Windows.zip
