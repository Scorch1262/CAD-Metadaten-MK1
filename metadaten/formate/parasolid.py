"""Parasolid (.x_t, .x_b, .xmt_txt, .xmt_bin, .p_t, .p_b).

Der Kopf ist in Text- und Binaerdateien gleich aufgebaut:
  **PART1;MC=..;MC_MODEL=..;OS=..;APPL=..;SITE=..;USER=..;DATE=..;
  **PART2;SCH=SCH_3500179_35001_13006;USFLD_SIZE=0;
  **PART3;
  **END_OF_HEADER
Danach folgt "T51 : TRANSMIT FILE created by modeller version 3500179".
"""
from __future__ import annotations

import re

KENNUNG = b"**ABCDEFGHIJKLMNOPQRSTUVWXYZ"

NAMEN = {
    "MC": "Rechnerarchitektur", "MC_MODEL": "Rechnermodell", "MC_ID": "Rechner-ID",
    "OS": "Betriebssystem", "OS_RELEASE": "Betriebssystem-Version",
    "FRU": "Einbindung (Frustrum)", "APPL": "Anwendung", "SITE": "Standort",
    "USER": "Benutzer", "FORMAT": "Format", "GUISE": "Art", "KEY": "Schlüssel",
    "FILE": "Dateiname", "DATE": "Datum", "SCH": "Schema", "USFLD_SIZE": "Benutzerfeldgröße",
    "PART": "Teil",
}


def _version(nummer: str) -> str:
    """3500179 -> 35.0.179"""
    if nummer.isdigit() and len(nummer) >= 5:
        haupt = int(nummer[:-5]) if len(nummer) > 5 else 0
        neben = int(nummer[-5:-3])
        build = int(nummer[-3:])
        return "%d.%d.%d" % (haupt, neben, build)
    return nummer


def auswerten(bericht, pfad: str, daten: bytes):
    binaer = not daten[:2] == b"**"
    bericht.format_name = "Parasolid (%s)" % ("binär" if binaer else "Text")
    bericht.format_kurz = "Parasolid"
    text = daten[:64 * 1024].decode("latin-1")
    start = text.find("**PART1;")
    ende = text.find("**END_OF_HEADER", start)
    kopf = text[start:ende] if start >= 0 else ""
    # Zeilenumbrueche im Kopf gehoeren nicht zum Inhalt; '**' leitet Zeilen ein
    flach = re.sub(r"\r?\n\*?\*?", "", kopf) if kopf else ""
    a = bericht.abschnitt("Parasolid-Dateikopf")
    werte = {}
    for teil in re.split(r"\*\*PART\d;", flach):
        for feld in teil.split(";"):
            if "=" in feld:
                k, v = feld.split("=", 1)
                k = k.strip(" *")
                v = v.strip()
                if k and k not in werte:
                    werte[k] = v
    for k, v in werte.items():
        a.add(NAMEN.get(k, k), v)
    m = re.search(r"SCH_(\d+)_(\d+)", werte.get("SCH", ""))
    if m:
        a.add("Parasolid-Version (Schema)", _version(m.group(1)))
    m = re.search(r"modeller version (\d+)", text)
    if m:
        a.add("Modellierkern-Version", _version(m.group(1)))
        bericht.abschnitt("Parasolid-Dateikopf").add("Kennzeile", text[m.start() - 40:m.end()].split("\n")[-1].strip())

    appl = werte.get("APPL", "")
    if appl and appl.lower() not in ("unknown", ""):
        bericht.fakt("Programm", appl, "Parasolid APPL")
        mm = re.search(r"(\d{2,4}(?:\.\d+)*)", appl)
        if mm:
            bericht.fakt("Programmversion", mm.group(1), "Parasolid APPL")
    elif werte.get("FRU"):
        bericht.fakt("Programm", werte["FRU"], "Parasolid FRU")
    if werte.get("USER") and werte["USER"].lower() != "unknown":
        bericht.fakt("Ersteller", werte["USER"], "Parasolid USER")
    if werte.get("SITE") and werte["SITE"].lower() != "unknown":
        bericht.fakt("Organisation", werte["SITE"], "Parasolid SITE")
    if werte.get("DATE") and werte["DATE"].lower() != "unknown":
        bericht.fakt("Erstellt am", werte["DATE"], "Parasolid DATE (Exportzeit)")
    if werte.get("OS"):
        bericht.fakt("Betriebssystem", (werte["OS"] + " " + werte.get("OS_RELEASE", "")).strip(), "Parasolid OS")
    rechner = werte.get("MC_ID") or werte.get("MC_MODEL")
    if rechner and rechner.lower() != "unknown":
        bericht.fakt("Rechner", rechner, "Parasolid MC_ID/MC_MODEL")
    if werte.get("FILE"):
        bericht.fakt("Titel", werte["FILE"], "Parasolid FILE")

    # Grobe Inhaltsangabe in Textdateien
    if not binaer:
        rest = daten.decode("latin-1", "replace")
        anzahl = len(re.findall(r"^\s*\d+\s+\d+\s+\d+\s+\d+\s+[A-Z]", rest, re.M))
        if anzahl:
            bericht.abschnitt("Parasolid-Inhalt").add("Datenzeilen", anzahl)
    bericht.hinweis("Parasolid-Dateien sind meist Exporte. DATE ist die Exportzeit; USER und SITE "
                    "füllen nicht alle Programme aus.")
