# CAD-Metadaten-MK1

**Version 1.0.1**

Windows-Programm, das alle lesbaren Metadaten aus CAD-, CAM- und 3D-Dateien anzeigt: Ersteller, letzter Bearbeiter,
Programm und Version, Zeitpunkte, Rechnername, Pfade und Benutzerkonten, Lizenzhinweise, Einheiten, Verläufe,
Feature-Listen, Abmessungen und Vorschaubilder. Die Datei wird einfach auf das Feld im Programmfenster gezogen
und sofort geprüft.

Das Programm arbeitet **komplett offline**, ist keine Web-App und verändert die geprüften Dateien nicht.

![Programmfenster](docs/screenshot.png)

## Unterstützte Formate

| Format | Endungen | Was gelesen wird |
|---|---|---|
| **PTC Creo / Pro/ENGINEER** | `.prt` `.asm` `.drw` … auch mit Versionsendung `.prt.15` | Programmversion und Datecode, Plattform, Speicherverlauf mit Benutzer, Rechnername und Revision, Speichervorgänge mit Creo-Version, Startvorlage, Änderungsprotokoll der Features (Zeit, Benutzer, Objekt), Parameter, Material, Einheitensystem, Host-ID, Vorschaubild |
| **SOLIDWORKS** | `.sldprt` `.sldasm` `.slddrw` und Vorlagen | Autor, zuletzt gespeichert von, Erstell-/Speicherdatum, SOLIDWORKS-Version, Biografie aller Bearbeitungssitzungen (Version, Datecode, Zeit, Benutzerkonto, Installations- und Vorlagenpfade), Speicherordner, benutzerdefinierte Eigenschaften, Feature-Baum, Konfigurationen, Material, Komponenten, Lizenzkennung, Vorschaubild. Alte OLE-Dateien (vor 2015) werden ebenfalls gelesen |
| **Rhino** | `.3dm` | Erstellt/bearbeitet von und am, Revision, Anwendung und Version, Notizen, Einheiten, Toleranzen, Ebenen, Objekttypen, Dokument-Benutzertexte, ursprünglicher Speicherpfad |
| **Autodesk Fusion 360** | `.f3d` `.f3z` | ZIP-Inhalt; alle lesbaren Einträge (JSON, XML, Text, Zeichenketten) werden nach Autor, Version, Datum, Lizenz usw. durchsucht, Vorschaubilder |
| **Parasolid** | `.x_t` `.x_b` `.xmt_txt` `.xmt_bin` | Anwendung, Benutzer, Standort, Rechner, Betriebssystem, Datum, Dateiname, Parasolid-Version |
| **NC-Programme / G-Code** | `.nc` `.ngc` `.tap` `.gcode` `.cnc` `.mpf` `.h` … | CAM-System bzw. Slicer mit Version, Datum, Programmname, Maschine, Material, Werkzeuge, Maßeinheit, Verfahrbereich, Vorschub/Drehzahl, Slicer-Einstellungen, eingebettete Vorschaubilder |
| **STL** | `.stl` (binär und ASCII) | Kopftext und Hinweis auf das Programm, Farbangaben, Dreiecke, Abmessungen, Oberfläche, Volumen, Prüfung auf geschlossenes Netz |
| **3MF** | `.3mf` | Titel, Designer, Lizenz, Copyright, Anwendung, Datum, Objekte mit Volumen und Abmessungen, Slicer-Projektdaten (Bambu Studio, OrcaSlicer, PrusaSlicer, Cura), Vorschaubilder, Zeitstempel im Archiv |
| **STEP** | `.stp` `.step` `.p21` | Autor, Organisation, Zeitstempel, Exportmodul, erzeugendes System, Freigabe, Anwendungsprotokoll, Produkte, Einheiten, Prüfwerte (Volumen, Oberfläche, Schwerpunkt), Personen und Freigaben, Eigenschaften, Abmessungen, Elementstatistik |
| **Inventor / Solid Edge** | `.ipt` `.iam` `.par` `.psm` … | Dokumenteigenschaften der OLE-Datei, benutzerdefinierte Eigenschaften, Vorschaubild |

Für **jede** Datei kommen hinzu:

- Dateisystem: Größe, Zeitpunkte, Attribute, Besitzer (NTFS), MD5 und SHA-256
- Herkunft heruntergeladener Dateien (Windows-Kennzeichen „Zone.Identifier“ mit Download-Adresse)
- Textfunde im Inhalt: Pfade und daraus Benutzerkonten, E-Mail-Adressen, erwähnte Programme, Lizenzhinweise
  (z. B. „Educational Edition“), Adressen im Netz

## Bedienung

1. `CAD-Metadaten-MK1.exe` starten (keine Installation nötig).
2. Datei auf das Feld links ziehen – oder auf das Feld klicken und eine Datei wählen.
   Mehrere Dateien oder ganze Ordner gehen auch, sie werden nacheinander geprüft.
3. Oben stehen die Kernangaben als Kacheln. Unter jedem Wert steht, aus welcher Stelle der Datei er stammt.
4. Reiter:
   - **Alle Angaben** – alles nach Abschnitten, mit Filterfeld; Rechtsklick kopiert Werte
   - **Verläufe und Listen** – z. B. Creo-Speicherverlauf, SOLIDWORKS-Biografie, Feature-Listen, Pfade
   - **Vorschaubilder** – Klick vergrößert
   - **Hinweise** – Grenzen der Auswertung für dieses Format
5. **Bericht kopieren** oder **Bericht speichern** als Text, HTML oder JSON.

Dateien lassen sich auch direkt auf das Programmsymbol ziehen.

### Kommandozeile

```
CAD-Metadaten-MK1.exe --bericht teil.sldprt --ausgabe bericht.txt
CAD-Metadaten-MK1.exe --bericht teil.prt.3 andere.stp --json --ausgabe bericht.json
CAD-Metadaten-MK1.exe --selbsttest --protokoll selbsttest.txt
```

## exe bauen

### Mit GitHub Actions

Den Inhalt dieser ZIP in das Repository kopieren und hochladen. Wichtig: der versteckte Ordner `.github` muss mit.

Bei jedem Push auf `main`/`master` (oder manuell über *Actions → Windows-exe bauen → Run workflow*):

1. Pakete installieren (Python 3.11, Versionen aus `requirements.txt` und `build/requirements-build.txt`)
2. Selbsttest des Quellcodes
3. exe bauen (`build/CAD-Metadaten-MK1.spec`, eine einzelne Datei ohne Konsole, mit Symbol und Versionsangaben)
4. Selbsttest der fertigen exe
5. Release `v<Version>` anlegen bzw. aktualisieren mit
   - `CAD-Metadaten-MK1-v1.0.1-windows.zip` (exe + Anleitung)
   - `CAD-Metadaten-MK1-offline-build-kit-v1.0.1.zip`

Die Version steht in `metadaten/version.py`.

### Offline (ohne Internet auf dem Windows-PC)

Siehe [`offline_build_kit/ANLEITUNG.md`](offline_build_kit/ANLEITUNG.md): Der Mac lädt die Pakete, Windows 10/11
installiert sie offline und baut die exe.

## Grenzen

- **Lizenz:** Creo und SOLIDWORKS speichern die Lizenzart nicht dokumentiert. Angezeigt werden Lizenzfelder, wo es
  sie gibt (3MF, SOLIDWORKS-Lizenzkennung als Rohwert), und Textfunde wie „Educational“ oder „Student“.
- **Creo:** Das Format ist nicht offengelegt. Speicherverlauf und Dateikopf werden direkt gelesen, das Änderungsprotokoll
  der Features heuristisch aus dem Modellstatus.
- **SOLIDWORKS:** Die Jahreszahl wird aus der internen Versionsnummer abgeleitet (`_MO_VERSION_12000` = 2019).
- **Fusion 360:** Der Inhalt von `.f3d` ist nicht dokumentiert; ausgewertet wird, was lesbar ist.
- **STEP/Parasolid:** Datum und Autor beziehen sich auf den Export, nicht auf die ursprüngliche Konstruktion.
- **STL:** enthält außer dem 80-Byte-Kopf keine Metadaten.
- Zeiten werden in Ortszeit mit UTC-Versatz angezeigt, wenn die Datei eine Zeitzone kennt.

## Projektaufbau

```
main.py                         Programmstart
metadaten/
  analyse.py                    Formaterkennung und Ablauf
  bericht.py                    Datenmodell des Ergebnisses
  export.py                     Text-, HTML- und JSON-Bericht
  hilfen.py                     Zeiten, Textsuche, OLE-Eigenschaften
  lzw.py                        Entpacker für Creo-Abschnitte (Unix-compress)
  formate/                      ein Modul je Format
  ui/                           Oberfläche (PySide6), Design, Symbol
  selbsttest.py, testdaten.py   Selbsttest mit erzeugten Testdateien
build/                          PyInstaller-Bauplan, Symbol, Build-Pakete
tools/icon_erzeugen.py          erzeugt build/icon.ico neu
offline_build_kit/              Offline-Build-Kit
.github/workflows/build-exe.yml GitHub-Workflow
```

## Änderungen

- **1.0.1** – Testdaten des Selbsttests und Screenshot vollständig mit erfundenen Werten
- **1.0.0** – erste Version
