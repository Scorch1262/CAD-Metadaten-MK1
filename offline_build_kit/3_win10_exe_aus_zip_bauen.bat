@echo off
setlocal EnableExtensions EnableDelayedExpansion
rem ============================================================
rem  CAD-Metadaten-MK1 - Offline-Build-Kit v1.0.0
rem  Schritt 3 (Windows 10/11, OHNE Internet):
rem  Baut die exe - entweder aus einer Projekt-ZIP neben diesem
rem  Skript oder, wenn keine ZIP da ist, aus dem uebergeordneten
rem  Projektordner (Kit liegt im Repo).
rem  Ablauf wie im GitHub-Workflow: Selbsttest Quellcode,
rem  PyInstaller, Selbsttest der fertigen exe, Release-ZIP.
rem ============================================================
cd /d "%~dp0"
set "KIT=%~dp0"
set "NAME=CAD-Metadaten-MK1"
echo ============================================================
echo  CAD-Metadaten-MK1 - Offline-Build-Kit, Schritt 3
echo  exe bauen
echo ============================================================

if not exist "venv\Scripts\python.exe" (
    echo [FEHLER] Umgebung "venv" fehlt. Bitte zuerst Schritt 2 ausfuehren.
    goto :fehler
)
set "VPY=%KIT%venv\Scripts\python.exe"

rem ---- Projekt finden ----------------------------------------
set "PROJ="
set "ZIPDATEI="
for %%z in (*.zip) do if not defined ZIPDATEI set "ZIPDATEI=%%z"
if defined ZIPDATEI (
    echo Entpacke !ZIPDATEI! ...
    if exist "projekt" rmdir /s /q "projekt"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '!ZIPDATEI!' -DestinationPath 'projekt' -Force"
    if errorlevel 1 goto :fehler
    for /f "delims=" %%p in ('dir /s /b "projekt\version.py" 2^>nul') do (
        findstr /c:"%NAME%" "%%p" >nul 2>&1 && if not defined PROJ (
            for %%q in ("%%~dpp..") do set "PROJ=%%~fq"
        )
    )
) else (
    if exist "..\metadaten\version.py" (
        findstr /c:"%NAME%" "..\metadaten\version.py" >nul 2>&1 && for %%q in ("%KIT%..") do set "PROJ=%%~fq"
    )
)
if not defined PROJ (
    echo [FEHLER] Kein Projekt gefunden.
    echo          Entweder die Projekt-ZIP neben dieses Skript legen
    echo          oder das Kit im Projektordner lassen ^(offline_build_kit^).
    goto :fehler
)
if not exist "!PROJ!\main.py" (
    echo [FEHLER] main.py fehlt in !PROJ!
    goto :fehler
)
echo Projekt: !PROJ!

rem Lange Pfade machen PySide6 Probleme -> Warnung
set "PFADTEST=!PROJ!"
if not "!PFADTEST:~120,1!"=="" (
    echo [WARNUNG] Der Projektpfad ist sehr lang. Bei Fehlern das Kit naeher an C:\ verschieben.
)

"%VPY%" -c "import runpy,sys;print(runpy.run_path(sys.argv[1])['APP_VERSION'])" "%PROJ%\metadaten\version.py" > "%KIT%version.tmp"
set "VER="
set /p VER=<"%KIT%version.tmp"
del "%KIT%version.tmp" >nul 2>&1
if not defined VER (
    echo [FEHLER] Version konnte nicht gelesen werden.
    goto :fehler
)
echo Version: !VER!

rem ---- Selbsttest Quellcode ---------------------------------
echo.
echo Selbsttest des Quellcodes ...
set "QT_QPA_PLATFORM=offscreen"
pushd "!PROJ!"
"%VPY%" main.py --selbsttest --protokoll "%KIT%selbsttest_quelle.txt"
set "RC=!errorlevel!"
popd
set "QT_QPA_PLATFORM="
type "%KIT%selbsttest_quelle.txt"
if not "!RC!"=="0" (
    echo [FEHLER] Selbsttest des Quellcodes fehlgeschlagen.
    goto :fehler
)

rem ---- exe bauen ---------------------------------------------
echo.
echo Baue die exe mit PyInstaller ...
if exist "build_tmp" rmdir /s /q "build_tmp"
"%VPY%" -m PyInstaller --noconfirm --clean "!PROJ!\build\%NAME%.spec" --distpath "%KIT%build_tmp\dist" --workpath "%KIT%build_tmp\work"
if errorlevel 1 goto :fehler
if not exist "build_tmp\dist\%NAME%.exe" (
    echo [FEHLER] Die exe wurde nicht erzeugt.
    goto :fehler
)

rem ---- Selbsttest der fertigen exe ---------------------------
echo.
echo Selbsttest der fertigen exe ...
start "" /wait "build_tmp\dist\%NAME%.exe" --selbsttest --protokoll "%KIT%selbsttest_exe.txt"
set "RC=!errorlevel!"
type "%KIT%selbsttest_exe.txt"
if not "!RC!"=="0" (
    echo [FEHLER] Selbsttest der exe fehlgeschlagen.
    goto :fehler
)

rem ---- Ergebnis ablegen ------------------------------------
set "ZIEL=fertige_exe\%NAME%-v!VER!-windows"
if exist "!ZIEL!" rmdir /s /q "!ZIEL!"
mkdir "!ZIEL!"
copy /y "build_tmp\dist\%NAME%.exe" "!ZIEL!\%NAME%.exe" >nul
if exist "!PROJ!\README.md" copy /y "!PROJ!\README.md" "!ZIEL!\LIESMICH.md" >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path '!ZIEL!' -DestinationPath '!ZIEL!.zip' -Force"

echo.
echo ============================================================
echo  FERTIG.
echo  exe:  %KIT%!ZIEL!\%NAME%.exe
echo  ZIP:  %KIT%!ZIEL!.zip  (gleicher Aufbau wie das GitHub-Release)
echo ============================================================
pause
exit /b 0

:fehler
echo.
echo Abbruch. Hinweise zur Fehlersuche stehen in ANLEITUNG.md.
pause
exit /b 1
