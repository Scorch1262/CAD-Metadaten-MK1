"""OLE-Verbunddateien (z. B. Autodesk Inventor .ipt/.iam/.idw, Solid Edge
.par/.psm/.asm/.dft, alte SOLIDWORKS-Dateien, NX/Unigraphics-Altdateien).

Liest die Dokumenteigenschaften (SummaryInformation), benutzerdefinierte
Eigenschaften, die Stromliste und Vorschaubilder.
"""
from __future__ import annotations

import re

from ..hilfen import bilder_suchen, dib_zu_bmp, property_sets_in_bericht

ARTEN = {
    "ipt": "Autodesk Inventor – Bauteil", "iam": "Autodesk Inventor – Baugruppe",
    "idw": "Autodesk Inventor – Zeichnung", "ipn": "Autodesk Inventor – Präsentation",
    "par": "Solid Edge – Bauteil", "psm": "Solid Edge – Blechteil", "asm": "Solid Edge – Baugruppe",
    "dft": "Solid Edge – Zeichnung", "pwd": "Solid Edge – Schweißbaugruppe",
    "sldprt": "SOLIDWORKS – Bauteil (alt)", "sldasm": "SOLIDWORKS – Baugruppe (alt)",
    "slddrw": "SOLIDWORKS – Zeichnung (alt)", "prt": "OLE-Bauteil (z. B. NX)",
}


def auswerten(bericht, pfad: str, endung: str):
    import olefile

    bericht.format_name = ARTEN.get(endung, "OLE-Verbunddatei (.%s)" % endung)
    bericht.format_kurz = bericht.format_name.split(" –")[0]
    with olefile.OleFileIO(pfad) as ole:
        stroeme = ["/".join(e) for e in ole.listdir(streams=True, storages=False)]
        a = bericht.abschnitt("OLE-Container")
        a.add("Datenströme", len(stroeme))
        a.add("Namen", ", ".join(s.replace("\x05", "") for s in stroeme[:300]))
        try:
            wurzel = ole.root
            if wurzel and wurzel.clsid:
                a.add("Klassen-ID (CLSID)", wurzel.clsid)
            for zeit, titel in ((wurzel.getctime(), "Container angelegt"), (wurzel.getmtime(), "Container geändert")):
                if zeit:
                    a.add(titel, zeit.strftime("%d.%m.%Y %H:%M:%S"))
        except Exception:  # noqa: BLE001
            pass
        for name in stroeme:
            kurz = name.split("/")[-1]
            if kurz in ("\x05SummaryInformation", "\x05DocumentSummaryInformation") or kurz.startswith("\x05"):
                try:
                    property_sets_in_bericht(bericht, ole.openstream(name).read(), "Dokumenteigenschaften (OLE)")
                except OSError:
                    pass
        for name in stroeme:
            if re.search(r"(thumbnail|preview|vorschau|RSeEmbedding)", name, re.I):
                try:
                    roh = ole.openstream(name).read(16 * 1024 * 1024)
                except OSError:
                    continue
                for bild in bilder_suchen(roh, 2):
                    bericht.bild("Vorschau (%s)" % name, bild)
                if not bericht.bilder:
                    bmp = dib_zu_bmp(roh) or dib_zu_bmp(roh[4:]) or dib_zu_bmp(roh[8:])
                    if bmp:
                        bericht.bild("Vorschau (%s)" % name, bmp)
        if endung in ("ipt", "iam", "idw", "ipn"):
            bericht.fakt("Programm", "Autodesk Inventor", "Dateiformat")
        elif endung in ("par", "psm", "asm", "dft", "pwd"):
            bericht.fakt("Programm", "Solid Edge", "Dateiformat")
