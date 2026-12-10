# Offline-Build-Kit für CAD-Metadaten-MK1

**Kit-Version 1.0.0** – passend zu CAD-Metadaten-MK1 v1.0.1

Mit diesem Kit baust du die `CAD-Metadaten-MK1.exe` auf einem Windows-10/11-PC **ohne Internet**.
Ein Mac (oder Linux-Rechner) mit Internet lädt vorher alle Pakete herunter.

## Ablauf

| Schritt | Wo | Skript | Was passiert |
|---|---|---|---|
| 1 | Mac, mit Internet | `1_mac_pakete_herunterladen.sh` | lädt alle Pakete als Windows-Wheels (Python 3.11, 64 Bit) und den Python-3.11-Installer |
| 2 | Windows, offline | `2_win10_pakete_installieren.bat` | prüft die Pakete per SHA256 und installiert sie in den Ordner `venv` |
| 3 | Windows, offline | `3_win10_exe_aus_zip_bauen.bat` | Selbsttest, Bau der exe, Selbsttest der exe, Release-ZIP |

### Schritt 1 – auf dem Mac

```bash
cd offline_build_kit
chmod +x 1_mac_pakete_herunterladen.sh
./1_mac_pakete_herunterladen.sh
```

Es entstehen der Ordner `offline_pakete/` (ca. 120 MB inkl. Python-Installer) und `paketliste.txt`.
Auf dem Mac wird nichts installiert.

Die Paketliste kommt automatisch aus dem Projekt:

- **Kit im Projektordner** (Normalfall, so liegt es im Repo): `../requirements.txt` und `../build/requirements-build.txt`
- **Kit allein mit Projekt-ZIP daneben**: die `requirements.txt` aus der ZIP
- sonst eine eingebaute Standardliste

### Schritt 2 – auf dem Windows-PC

Den ganzen Projektordner (bzw. Kit-Ordner samt Projekt-ZIP) auf den Windows-PC kopieren,
z. B. per USB-Stick. Dann `2_win10_pakete_installieren.bat` doppelklicken.

- Gesucht wird Python 3.11 (`py -3.11` oder `python`).
- Fehlt es, wird der mitgeladene Installer `python-3.11.9-amd64.exe` still für den aktuellen Benutzer installiert.
- Alle Pakete werden per SHA256 geprüft und dann ohne Internet in `venv` installiert.

### Schritt 3 – exe bauen

`3_win10_exe_aus_zip_bauen.bat` doppelklicken.

- Liegt eine Projekt-ZIP neben dem Skript, wird sie entpackt und gebaut.
- Sonst wird der übergeordnete Projektordner gebaut.
- Ablauf wie auf GitHub: Selbsttest des Quellcodes → PyInstaller → Selbsttest der fertigen exe.

Ergebnis:

```
fertige_exe\CAD-Metadaten-MK1-v1.0.1-windows\CAD-Metadaten-MK1.exe
fertige_exe\CAD-Metadaten-MK1-v1.0.1-windows.zip
```

Die exe ist eine einzelne Datei und braucht keine Installation.

## Fehlerbehebung

| Meldung | Ursache / Lösung |
|---|---|
| `Kein Wheel für '…' heruntergeladen` | Paketversion für Python 3.11 / Windows nicht verfügbar. Versionen in `requirements.txt` prüfen. |
| `Prüfsumme falsch` | Datei beim Kopieren beschädigt. Ordner `offline_pakete` neu kopieren oder Schritt 1 wiederholen. |
| `Python 3.11 wurde nicht gefunden` | Python 3.11 (64 Bit) installieren, Haken bei „Add to PATH“ und „py launcher“. |
| `No matching distribution found` in Schritt 2 | Schritt 1 lief mit einer anderen Paketliste. Schritt 1 erneut ausführen und alles neu kopieren. |
| Selbsttest schlägt fehl | Die Datei `selbsttest_quelle.txt` bzw. `selbsttest_exe.txt` im Kit-Ordner zeigt, welches Format betroffen ist. |
| Seltsame Fehler beim Bauen (Dateien nicht gefunden) | Sehr langer Pfad. Kit-Ordner näher an `C:\` legen, z. B. `C:\build\`. |
| Virenscanner meldet die exe | PyInstaller-Dateien werden manchmal fälschlich gemeldet. Ordner `build_tmp` und `fertige_exe` als Ausnahme eintragen. |

## Änderungen

- **1.0.0** – erste Fassung: PySide6-Essentials, numpy, olefile, rhino3dm, PyInstaller; Python-Installer optional;
  Bau aus Projekt-ZIP oder direkt aus dem Projektordner; Selbsttest vor und nach dem Bau.
