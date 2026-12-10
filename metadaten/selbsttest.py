"""Selbsttest: erzeugt Testdateien aller Formate, prueft die Auswertung und
(optional) die Oberflaeche. Aufruf: CAD-Metadaten-MK1.exe --selbsttest [--protokoll datei.txt]
Rueckgabe 0 = alles in Ordnung."""
from __future__ import annotations

import os
import random
import shutil
import sys
import tempfile
import traceback

from . import export, lzw, testdaten
from .analyse import analysieren
from .version import APP_NAME, APP_VERSION

# erwartete Kernangaben je Testdatei
ERWARTET = {
    "test.prt.3": {"Ersteller": "MUSTER", "Rechner": "PC-01", "Titel": "Testwinkel", "_format": "Creo",
                   "_bilder": 1, "_tabellen": 3},
    "test.stp": {"Ersteller": "Max Muster", "Organisation": "Musterfirma", "Programm": "SolidWorks 2024",
                 "Titel": "Testteil über", "_format": "STEP"},
    "test_binaer.stl": {"Titel": "Test", "_format": "STL", "_enthaelt": "geschlossen (wasserdicht)"},
    "test_ascii.stl": {"Titel": "Testkoerper", "_format": "STL", "_enthaelt": "166,667"},
    "test.3mf": {"Ersteller": "Max Muster", "Titel": "Testteil", "Lizenz": "CC BY 4.0",
                 "Programmversion": "01.10.00.00", "_format": "3MF", "_bilder": 1},
    "test.f3d": {"Ersteller": "Max Muster", "Programmversion": "2.0.20000", "_format": "Fusion 360", "_bilder": 1},
    "test.x_t": {"Programm": "SOLIDWORKS 2024", "Ersteller": "mmuster", "Rechner": "PC-01",
                 "_format": "Parasolid", "_enthaelt": "36.0.181"},
    "test.gcode": {"Programm": "PrusaSlicer", "Programmversion": "2.8.1+win64", "_format": "NC", "_bilder": 1},
    "test.nc": {"Programm": "Autodesk Fusion CAM", "Titel": "TESTTEIL", "_format": "NC",
                "_enthaelt": "Musterwerk"},
    "test.sldprt": {"Ersteller": "Max Muster", "Zuletzt gespeichert von": "mmuster",
                    "Programmversion": "SOLIDWORKS 2024", "_format": "SOLIDWORKS", "_bilder": 1,
                    "_enthaelt": "S235"},
    "test.3dm": {"Programm": "Testanwendung", "Programmversion": "8.1.2", "Einheiten": "Millimeter",
                 "_format": "Rhino", "_enthaelt": "Selbsttest"},
    "test.xyz": {"Benutzerkonto (aus Pfad)": "mmuster", "_enthaelt": "Educational Edition"},
}


def _pruefe_bericht(name, b, fehler):
    erw = ERWARTET.get(name, {})
    for k, v in erw.items():
        if k == "_format":
            if b.format_kurz != v:
                fehler.append("%s: Format %r statt %r" % (name, b.format_kurz, v))
        elif k == "_bilder":
            if len(b.bilder) < v:
                fehler.append("%s: %d Bilder statt mindestens %d" % (name, len(b.bilder), v))
        elif k == "_tabellen":
            if len(b.tabellen) < v:
                fehler.append("%s: %d Tabellen statt mindestens %d" % (name, len(b.tabellen), v))
        elif k == "_enthaelt":
            if v not in export.als_text(b):
                fehler.append("%s: Bericht enthält %r nicht" % (name, v))
        elif b.fakten.get(k) != v:
            fehler.append("%s: %s = %r statt %r" % (name, k, b.fakten.get(k), v))
    if any(h.startswith("Fehler beim Auswerten") for h in b.hinweise):
        fehler.append("%s: %s" % (name, "; ".join(b.hinweise)))


def _oberflaeche(berichte, log):
    if not os.environ.get("QT_QPA_PLATFORM") and not sys.platform.startswith(("win", "darwin")) \
            and not os.environ.get("DISPLAY"):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication

    from .ui import theme
    from .ui.fenster import Hauptfenster

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(theme.STIL)
    fenster = Hauptfenster()
    fenster.show()
    for b in berichte:
        fenster.berichte.append(b)
        fenster.anzeigen(b)
        app.processEvents()
    bild = fenster.grab()
    fenster.close()
    app.processEvents()
    if bild.isNull() or bild.width() < 200:
        return "Fensterbild leer"
    log("Oberfläche: %d Berichte angezeigt, Fensterbild %dx%d" % (len(berichte), bild.width(), bild.height()))
    return ""


def ausfuehren(protokoll: str | None = None, oberflaeche: bool = True) -> int:
    zeilen = []

    def log(t):
        zeilen.append(t)
        try:
            print(t)
        except (OSError, ValueError, UnicodeEncodeError):
            pass

    fehler = []
    log("%s v%s – Selbsttest" % (APP_NAME, APP_VERSION))
    # LZW hin und zurueck
    zufall = random.Random(1262)
    for n in (0, 1, 2, 300, 5000, 70000):
        daten = bytes(zufall.choice(b"abcdef\x00\xff") for _ in range(n))
        if lzw.entpacken(lzw.packen(daten)) != daten:
            fehler.append("LZW: Rundweg mit %d Byte fehlerhaft" % n)
    log("LZW-Entpacker geprüft")

    ordner = tempfile.mkdtemp(prefix="cadmeta_test_")
    berichte = []
    try:
        for name, erzeuger in testdaten.ALLE:
            pfad = os.path.join(ordner, name)
            try:
                if erzeuger(pfad) is False:
                    log("übersprungen: %s (Bibliothek fehlt)" % name)
                    fehler.append("%s: Testdatei konnte nicht erzeugt werden" % name)
                    continue
                b = analysieren(pfad)
                berichte.append(b)
                vorher = len(fehler)
                _pruefe_bericht(name, b, fehler)
                export.als_html(b)
                export.als_json(b)
                log("%-18s %-40s %s" % (name, b.format_name[:40], "OK" if len(fehler) == vorher else "FEHLER"))
            except Exception:  # noqa: BLE001
                fehler.append("%s: Ausnahme\n%s" % (name, traceback.format_exc()))
        if oberflaeche:
            try:
                meldung = _oberflaeche(berichte, log)
                if meldung:
                    fehler.append("Oberfläche: " + meldung)
            except Exception:  # noqa: BLE001
                fehler.append("Oberfläche: Ausnahme\n%s" % traceback.format_exc())
    finally:
        shutil.rmtree(ordner, ignore_errors=True)

    for f in fehler:
        log("FEHLER: " + f)
    log("ERGEBNIS: %s" % ("BESTANDEN" if not fehler else "%d FEHLER" % len(fehler)))
    if protokoll:
        with open(protokoll, "w", encoding="utf-8") as f:
            f.write("\n".join(zeilen) + "\n")
    return 0 if not fehler else 1
