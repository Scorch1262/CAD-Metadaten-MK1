#!/usr/bin/env bash
# ============================================================
#  CAD-Metadaten-MK1 - Offline-Build-Kit v1.0.0
#  Schritt 1 (Mac oder Linux, MIT Internet):
#  Laedt alle Pakete als Windows-Wheels (64 Bit, Python 3.11)
#  sowie den Python-3.11-Installer fuer Windows herunter.
#  Auf diesem Rechner wird nichts installiert.
# ============================================================
set -euo pipefail
cd "$(dirname "$0")"

PY_VER="3.11"
PY_TAG="311"
PY_INSTALLER_VER="3.11.9"
MARKER="CAD-Metadaten-MK1"
DEFAULT_REQS="PySide6-Essentials==6.12.1
numpy==2.4.6
olefile==0.47
rhino3dm==9.2.0"
DEFAULT_PYINSTALLER="pyinstaller==6.22.3"

echo "============================================================"
echo " CAD-Metadaten-MK1 - Offline-Build-Kit, Schritt 1"
echo " Pakete fuer Windows 64 Bit / Python ${PY_VER} herunterladen"
echo "============================================================"

PYTHON=""
for kandidat in python3 python; do
    if command -v "$kandidat" >/dev/null 2>&1; then
        PYTHON="$kandidat"
        break
    fi
done
if [ -z "$PYTHON" ]; then
    echo "[FEHLER] Kein Python gefunden. Bitte Python 3 installieren (python.org oder Homebrew)."
    exit 1
fi
echo "Verwende: $($PYTHON --version 2>&1)"

# ---- Paketliste bestimmen ----------------------------------
PROJ_REQS=""
BUILD_REQS=""
for z in *.zip; do
    [ -e "$z" ] || continue
    # Projekt-ZIP: requirements.txt des Projekts verwenden
    liste=$(unzip -Z1 "$z" 2>/dev/null || true)
    req=$(echo "$liste" | grep -E '(^|/)requirements\.txt$' | grep -v 'build/' | head -n1 || true)
    breq=$(echo "$liste" | grep -E '(^|/)build/requirements-build\.txt$' | head -n1 || true)
    ver=$(echo "$liste" | grep -E '(^|/)metadaten/version\.py$' | head -n1 || true)
    if [ -n "$req" ] && [ -n "$ver" ] && unzip -p "$z" "$ver" | grep -q "$MARKER"; then
        PROJ_REQS=$(unzip -p "$z" "$req" | tr -d '\r' | sed 's/#.*//' | grep -v '^[[:space:]]*$' || true)
        [ -n "$breq" ] && BUILD_REQS=$(unzip -p "$z" "$breq" | tr -d '\r' | sed 's/#.*//' | grep -v '^[[:space:]]*$' || true)
        echo "Projekt-Archiv gefunden: $z  -> nutze dessen requirements.txt"
        break
    fi
done
if [ -z "$PROJ_REQS" ] && [ -f "../requirements.txt" ] && [ -f "../metadaten/version.py" ] \
        && grep -q "$MARKER" "../metadaten/version.py"; then
    PROJ_REQS=$(tr -d '\r' < ../requirements.txt | sed 's/#.*//' | grep -v '^[[:space:]]*$' || true)
    if [ -f "../build/requirements-build.txt" ]; then
        BUILD_REQS=$(tr -d '\r' < ../build/requirements-build.txt | sed 's/#.*//' | grep -v '^[[:space:]]*$' || true)
    fi
    echo "Kit liegt im Projektordner -> nutze ../requirements.txt"
fi
if [ -z "$PROJ_REQS" ]; then
    PROJ_REQS="$DEFAULT_REQS"
    echo "Keine requirements.txt des Projekts gefunden - nutze Standardliste"
fi
[ -z "$BUILD_REQS" ] && BUILD_REQS="$DEFAULT_PYINSTALLER"

REQ_FILE="paketliste.txt"
{
    echo "$PROJ_REQS"
    echo "$BUILD_REQS"
} > "$REQ_FILE"
echo "Paketliste ($REQ_FILE):"
sed 's/^/   /' "$REQ_FILE"

rm -rf offline_pakete
mkdir -p offline_pakete
echo "$PY_VER" > offline_pakete/python_version.txt

echo
echo "Aktualisiere pip (falls moeglich)..."
"$PYTHON" -m pip install --upgrade pip --quiet 2>/dev/null \
    || echo "   (pip-Aktualisierung uebersprungen - kein Problem)"

# WICHTIG: "pip download --platform win_amd64" waehlt Windows-Wheels aus,
# wertet bedingte Abhaengigkeiten (z. B. "sys_platform == 'win32'") aber
# anhand DIESES Rechners aus. PyInstaller braucht unter Windows "pefile"
# und "pywin32-ctypes" - deshalb werden sie hier ausdruecklich ergaenzt.
# PySide6/shiboken6 liegen als "abi3"-Wheels vor, deshalb --abi abi3.
cp "$REQ_FILE" offline_pakete_reqs_wheel.txt
{
    echo "pefile>=2022.5.30"
    echo "pywin32-ctypes>=0.2.0"
} >> offline_pakete_reqs_wheel.txt

echo
echo "Lade fertige Wheels herunter (Ziel: Windows 64-Bit, Python ${PY_VER})..."
"$PYTHON" -m pip download -r offline_pakete_reqs_wheel.txt -d offline_pakete \
    --platform win_amd64 --python-version "$PY_TAG" --implementation cp \
    --abi "cp$PY_TAG" --abi abi3 --abi none --only-binary=:all:
rm -f offline_pakete_reqs_wheel.txt

# Kontrolle: die wichtigsten Pakete muessen dabei sein
for pkg in pyside6_essentials shiboken6 numpy olefile rhino3dm pyinstaller pefile pywin32_ctypes; do
    if ! ls offline_pakete/ | grep -iq "^${pkg}-.*\.whl$"; then
        echo "[FEHLER] Kein Wheel fuer '${pkg}' heruntergeladen."
        exit 1
    fi
done

# Python-Installer fuer Windows (falls dort noch kein Python 3.11 installiert ist)
INSTALLER="python-${PY_INSTALLER_VER}-amd64.exe"
echo
echo "Lade den Python-${PY_INSTALLER_VER}-Installer fuer Windows..."
if command -v curl >/dev/null 2>&1; then
    curl -fL --retry 3 -o "offline_pakete/$INSTALLER" \
        "https://www.python.org/ftp/python/${PY_INSTALLER_VER}/${INSTALLER}" \
        || { echo "   (Installer nicht geladen - nur noetig, wenn Windows noch kein Python 3.11 hat)"; rm -f "offline_pakete/$INSTALLER"; }
else
    echo "   (curl fehlt - Installer bitte bei Bedarf selbst von python.org laden)"
fi

# Pruefsummen fuer die Kontrolle auf dem Windows-PC
( cd offline_pakete && { shasum -a 256 *.whl > SHA256SUMS.txt 2>/dev/null \
    || sha256sum *.whl > SHA256SUMS.txt; } )

echo
echo "Heruntergeladen:"
ls -1 offline_pakete | sed 's/^/   /'
echo "Gesamtgroesse: $(du -sh offline_pakete | cut -f1)"

echo
echo "============================================================"
echo " FERTIG. Der Ordner 'offline_pakete' enthaelt jetzt alle"
echo " benoetigten Dateien fuer Windows/Python ${PY_VER}."
echo
echo " Naechster Schritt: den kompletten Ordner"
echo "   $(pwd)"
echo " (inkl. offline_pakete/, paketliste.txt und den .bat-Dateien)"
echo " auf den Windows-10-PC kopieren, z. B. per USB-Stick."
echo " Liegt das Kit im Projektordner, einfach den ganzen"
echo " Projektordner kopieren. Sonst die Projekt-ZIP daneben legen."
echo "============================================================"
