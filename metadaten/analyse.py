"""Formaterkennung und Ablauf der Pruefung einer Datei."""
from __future__ import annotations

import os
import re
import time
import traceback
from pathlib import Path

from .bericht import Bericht
from .formate import (creo, dateisystem, generisch, nc, ole, parasolid, rhino, solidworks, step, stl,
                      zipcontainer)

SW_ENDUNGEN = {"sldprt", "sldasm", "slddrw", "prtdot", "asmdot", "drwdot", "sldlfp", "sldblk"}
CREO_ENDUNGEN = {"prt", "asm", "drw", "frm", "lay", "mfg", "sec", "dgm", "mrk", "neu"}
PARASOLID_ENDUNGEN = {"x_t", "x_b", "xmt_txt", "xmt_bin", "p_t", "p_b", "xmp_txt", "xmp_bin"}
OLE_KENNUNG = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

UNTERSTUETZT = ("PTC Creo, SOLIDWORKS, Rhino, Fusion 360, Parasolid, NC/G-Code, STL, 3MF, STEP "
                "sowie Inventor/Solid Edge (OLE)")


def endung_von(pfad: str) -> str:
    """Endung ohne Creo-Versionsnummer: 'teil.prt.15' -> 'prt'."""
    teile = os.path.basename(pfad).lower().split(".")
    if len(teile) >= 3 and teile[-1].isdigit():
        return teile[-2]
    return teile[-1] if len(teile) > 1 else ""


def _sieht_nach_gcode_aus(kopf: bytes) -> bool:
    try:
        text = kopf.decode("utf-8")
    except UnicodeDecodeError:
        return False
    zeilen = [z.strip() for z in text.splitlines()[:200] if z.strip()]
    if not zeilen:
        return False
    treffer = sum(1 for z in zeilen if re.match(r"^(N\d+\s*)?([GMT]\d+|[XYZ]-?\d|;|\(|%|O\d+)", z, re.I))
    return treffer / len(zeilen) > 0.6


def format_erkennen(pfad: str, kopf: bytes) -> str:
    endung = endung_von(pfad)
    if kopf.startswith(b"#UGC"):
        return "creo"
    if b"ISO-10303-21" in kopf[:256]:
        return "step"
    if kopf[:4] == b"PK\x03\x04":
        return "zip"
    if kopf[:8] == OLE_KENNUNG:
        return "solidworks" if endung in SW_ENDUNGEN else "ole"
    if kopf.startswith(b"3D Geometry File Format"):
        return "rhino"
    if parasolid.KENNUNG in kopf[:1024] or b"**PARASOLID" in kopf[:1024] or (
            endung in PARASOLID_ENDUNGEN and b"PS" in kopf[:8]):
        return "parasolid"
    if endung in SW_ENDUNGEN or solidworks.MARKE in kopf[:64]:
        return "solidworks"
    if endung == "stl" or (kopf[:5].lower() == b"solid" and b"facet" in kopf[:2048].lower()):
        return "stl"
    if endung in nc.ENDUNGEN and endung != "txt":
        return "nc"
    if _sieht_nach_gcode_aus(kopf):
        return "nc"
    if os.path.getsize(pfad) >= 84 and endung == "":
        n = int.from_bytes(kopf[80:84], "little")
        if 84 + 50 * n == os.path.getsize(pfad):
            return "stl"
    return "unbekannt"


def analysieren(pfad: str, fortschritt=None) -> Bericht:
    start = time.time()
    pfad = str(pfad)
    bericht = Bericht(Path(pfad))
    with open(pfad, "rb") as f:
        kopf = f.read(64 * 1024)
    art = format_erkennen(pfad, kopf)
    endung = endung_von(pfad)

    def melden(text, anteil):
        if fortschritt:
            fortschritt(text, anteil)

    melden("Lese Format …", 0.05)
    try:
        if art == "creo":
            creo.auswerten(bericht, pfad, open(pfad, "rb").read())
        elif art == "step":
            step.auswerten(bericht, pfad)
        elif art == "zip":
            zipcontainer.auswerten(bericht, pfad, endung)
        elif art == "solidworks":
            solidworks.auswerten(bericht, pfad, open(pfad, "rb").read())
        elif art == "ole":
            ole.auswerten(bericht, pfad, endung)
        elif art == "rhino":
            rhino.auswerten(bericht, pfad, open(pfad, "rb").read())
        elif art == "parasolid":
            parasolid.auswerten(bericht, pfad, open(pfad, "rb").read())
        elif art == "stl":
            stl.auswerten(bericht, pfad)
        elif art == "nc":
            nc.auswerten(bericht, pfad)
        else:
            bericht.format_name = "Unbekanntes Format (.%s)" % endung if endung else "Unbekanntes Format"
            bericht.format_kurz = endung.upper() or "?"
            if endung in CREO_ENDUNGEN:
                bericht.hinweis("Die Endung passt zu Creo, der Dateikopf '#UGC' fehlt aber. "
                                "Möglicherweise stammt die Datei aus einem anderen System (z. B. Siemens NX).")
            bericht.hinweis("Das Format wurde nicht erkannt. Unterstützt werden: %s. "
                            "Angezeigt werden Dateisystem-Angaben und Textfunde." % UNTERSTUETZT)
    except Exception as fehler:  # noqa: BLE001 - Pruefung soll nie abbrechen
        bericht.hinweis("Fehler beim Auswerten des Formats: %s" % fehler)
        bericht.abschnitt("Fehlerdetails", eingeklappt=True).add("Ablauf", traceback.format_exc()[-3000:])

    melden("Lese Dateisystem und Prüfsummen …", 0.6)
    try:
        dateisystem.auswerten(bericht, pfad, lambda a: melden("Berechne Prüfsummen …", 0.6 + 0.3 * a))
    except OSError as fehler:
        bericht.hinweis("Dateisystem-Angaben nicht lesbar: %s" % fehler)

    melden("Suche Text im Inhalt …", 0.92)
    if art != "stl":
        try:
            generisch.auswerten(bericht, pfad)
        except Exception as fehler:  # noqa: BLE001
            bericht.hinweis("Textsuche fehlgeschlagen: %s" % fehler)

    # leere Abschnitte und Tabellen entfernen, Dateiabschnitt nach vorne
    bericht.abschnitte = [a for a in bericht.abschnitte if a.eintraege]
    bericht.tabellen = [t for t in bericht.tabellen if t.zeilen]
    datei = [a for a in bericht.abschnitte if a.titel in ("Datei", "Herkunft (Download-Kennzeichen)")]
    bericht.abschnitte = datei + [a for a in bericht.abschnitte if a not in datei]
    bericht.dauer_s = time.time() - start
    melden("Fertig", 1.0)
    return bericht
