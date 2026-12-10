@echo off
setlocal EnableExtensions EnableDelayedExpansion
rem ============================================================
rem  CAD-Metadaten-MK1 - Offline-Build-Kit v1.0.0
rem  Schritt 2 (Windows 10/11, OHNE Internet):
rem  Prueft die Pakete und installiert sie in eine eigene
rem  Python-Umgebung (Ordner "venv" neben diesem Skript).
rem ============================================================
cd /d "%~dp0"
echo ============================================================
echo  CAD-Metadaten-MK1 - Offline-Build-Kit, Schritt 2
echo  Pakete offline installieren
echo ============================================================

if not exist "offline_pakete\SHA256SUMS.txt" (
    echo [FEHLER] Ordner "offline_pakete" fehlt oder ist unvollstaendig.
    echo          Bitte zuerst Schritt 1 auf dem Mac ausfuehren.
    goto :fehler
)
if not exist "paketliste.txt" (
    echo [FEHLER] paketliste.txt fehlt. Bitte Schritt 1 wiederholen.
    goto :fehler
)

rem ---- Python 3.11 suchen ------------------------------------
set "PY="
py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
if not defined PY (
    for /f "tokens=2" %%v in ('python --version 2^>nul') do set "PVER=%%v"
    if "!PVER:~0,5!"=="3.11." set "PY=python"
)
if not defined PY (
    for %%i in (offline_pakete\python-3.11*-amd64.exe) do set "INSTALLER=%%i"
    if defined INSTALLER (
        echo Python 3.11 nicht gefunden. Installiere es aus !INSTALLER! fuer den aktuellen Benutzer ...
        "!INSTALLER!" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
        py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11"
    )
)
if not defined PY (
    echo [FEHLER] Python 3.11 wurde nicht gefunden.
    echo          Bitte Python 3.11 ^(64 Bit^) installieren und das Skript erneut starten.
    goto :fehler
)
echo Verwende: %PY%
%PY% --version

rem ---- Pruefsummen kontrollieren ----------------------------
echo.
echo Pruefe die heruntergeladenen Pakete (SHA256) ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok=$true; Get-Content 'offline_pakete\SHA256SUMS.txt' | Where-Object { $_.Trim() } | ForEach-Object { $teile = $_ -split '\s+', 2; $soll = $teile[0].ToLower(); $datei = $teile[1].TrimStart('*').Trim(); $pfad = Join-Path 'offline_pakete' $datei; if (-not (Test-Path $pfad)) { Write-Host ('[FEHLER] fehlt: ' + $datei); $ok=$false } else { $ist = (Get-FileHash -Algorithm SHA256 $pfad).Hash.ToLower(); if ($ist -ne $soll) { Write-Host ('[FEHLER] Pruefsumme falsch: ' + $datei); $ok=$false } } }; if (-not $ok) { exit 1 }; Write-Host 'Alle Pruefsummen in Ordnung.'"
if errorlevel 1 goto :fehler

rem ---- Umgebung anlegen und Pakete installieren -------------
echo.
if exist "venv\Scripts\python.exe" (
    echo Vorhandene Umgebung "venv" wird weiterverwendet.
) else (
    echo Lege Umgebung "venv" an ...
    %PY% -m venv venv
    if errorlevel 1 goto :fehler
)
echo Installiere Pakete ohne Internet ...
"venv\Scripts\python.exe" -m pip install --no-index --find-links offline_pakete -r paketliste.txt pefile pywin32-ctypes
if errorlevel 1 goto :fehler

"venv\Scripts\python.exe" -c "import PySide6, numpy, olefile, rhino3dm, PyInstaller; print('Pakete geladen: PySide6', PySide6.__version__, '/ numpy', numpy.__version__, '/ rhino3dm', rhino3dm.__version__, '/ PyInstaller', PyInstaller.__version__)"
if errorlevel 1 goto :fehler

echo.
echo ============================================================
echo  FERTIG. Naechster Schritt: 3_win10_exe_aus_zip_bauen.bat
echo ============================================================
pause
exit /b 0

:fehler
echo.
echo Abbruch. Hinweise zur Fehlersuche stehen in ANLEITUNG.md.
pause
exit /b 1
