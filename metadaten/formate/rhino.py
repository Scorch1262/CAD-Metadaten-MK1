"""Rhinoceros 3D (.3dm, openNURBS).

Mit der Bibliothek rhino3dm werden Erstellt/Bearbeitet (Name und Zeit),
Revision, Anwendung, Notizen, Einheiten, Ebenen und Objekte gelesen.
Ohne rhino3dm (oder bei einem Fehler) wird nur der Textkommentar am
Dateianfang ausgewertet.
"""
from __future__ import annotations

import collections
import datetime as dt
import re
import struct

from ..hilfen import zeit_text

KENNUNG = b"3D Geometry File Format "

EINHEITEN = {
    "None": "keine", "Microns": "Mikrometer", "Millimeters": "Millimeter",
    "Centimeters": "Zentimeter", "Meters": "Meter", "Kilometers": "Kilometer",
    "Inches": "Zoll", "Feet": "Fuß", "Miles": "Meilen", "Yards": "Yards",
}


def _zeit(wert):
    if isinstance(wert, dt.datetime):
        if wert.year < 1971:
            return ""
        return zeit_text(wert)
    return str(wert or "")


def _kommentar(daten: bytes) -> str:
    """Erster Abschnitt (TCODE_COMMENTBLOCK) ist Klartext."""
    if len(daten) < 40:
        return ""
    version = daten[24:32].decode("latin-1").strip()
    p = 32
    try:
        typ = struct.unpack_from("<I", daten, p)[0]
        if typ != 1:
            return ""
        if version.isdigit() and int(version) >= 50:
            laenge = struct.unpack_from("<Q", daten, p + 4)[0]
            p += 12
        else:
            laenge = struct.unpack_from("<I", daten, p + 4)[0]
            p += 8
        roh = daten[p:p + min(laenge, 64 * 1024)]
        return roh.split(b"\x00")[0].decode("utf-8", "replace").strip()
    except struct.error:
        return ""


def auswerten(bericht, pfad: str, daten: bytes):
    bericht.format_name = "Rhinoceros 3D (.3dm)"
    bericht.format_kurz = "Rhino"
    version = daten[24:32].decode("latin-1").strip()
    a = bericht.abschnitt("Rhino-Dateikopf")
    a.add("3dm-Archivversion", version)
    kommentar = _kommentar(daten)
    if kommentar:
        a.add("Startkommentar", kommentar[:2000])
        m = re.search(r"(Rhinoceros|Rhino)\s*(\d+)?[^\n]*", kommentar)
        if m:
            bericht.fakt("Programm", m.group(0).strip()[:80], "3dm-Startkommentar")

    try:
        import rhino3dm  # noqa: WPS433
    except ImportError:
        bericht.hinweis("Die Bibliothek rhino3dm fehlt, deshalb wurde nur der Dateikopf gelesen.")
        return
    try:
        modell = rhino3dm.File3dm.Read(pfad)
    except Exception as fehler:  # noqa: BLE001
        bericht.hinweis("rhino3dm konnte die Datei nicht lesen: %s" % fehler)
        return
    if modell is None:
        bericht.hinweis("rhino3dm konnte die Datei nicht lesen.")
        return

    def holen(name, standard=None):
        try:
            return getattr(modell, name)
        except Exception:  # noqa: BLE001
            return standard

    r = bericht.abschnitt("Rhino-Dokument")
    r.add("Anwendung", holen("ApplicationName"))
    r.add("Anwendungs-URL", holen("ApplicationUrl"))
    r.add("Anwendungsdetails", holen("ApplicationDetails"))
    r.add("Archivversion (rhino3dm)", holen("ArchiveVersion"))
    r.add("Erstellt von", holen("CreatedBy"))
    r.add("Erstellt am", _zeit(holen("Created")))
    r.add("Zuletzt bearbeitet von", holen("LastEditedBy"))
    r.add("Zuletzt bearbeitet", _zeit(holen("LastEdited")))
    r.add("Revision", holen("Revision"))
    kommentare = holen("StartSectionComments")
    if kommentare and kommentare != kommentar:
        r.add("Startkommentar (rhino3dm)", kommentare[:2000])
    notizen = holen("Notes")
    if notizen is not None:
        text = getattr(notizen, "Notes", "") if not isinstance(notizen, str) else notizen
        r.add("Notizen", (text or "")[:4000])

    bericht.fakt("Programm", holen("ApplicationName"), "3dm-Eigenschaften", ueberschreiben=bool(holen("ApplicationName")))
    details = holen("ApplicationDetails") or ""
    m = re.search(r"(\d+(?:\.\d+)+)", details or "")
    if m:
        bericht.fakt("Programmversion", m.group(1), "3dm ApplicationDetails")
    elif version:
        bericht.fakt("Programmversion", "3dm-Version %s" % version, "3dm-Kopf")
    bericht.fakt("Ersteller", holen("CreatedBy"), "3dm CreatedBy")
    bericht.fakt("Zuletzt gespeichert von", holen("LastEditedBy"), "3dm LastEditedBy")
    bericht.fakt("Erstellt am", _zeit(holen("Created")), "3dm Created")
    bericht.fakt("Zuletzt gespeichert", _zeit(holen("LastEdited")), "3dm LastEdited")

    einstellungen = holen("Settings")
    if einstellungen is not None:
        e = bericht.abschnitt("Rhino-Einstellungen")
        try:
            einheit = str(einstellungen.ModelUnitSystem).split(".")[-1]
            e.add("Modelleinheit", EINHEITEN.get(einheit, einheit))
            bericht.fakt("Einheiten", EINHEITEN.get(einheit, einheit), "3dm ModelUnitSystem")
            e.add("Absolute Toleranz", einstellungen.ModelAbsoluteTolerance)
            e.add("Winkeltoleranz", einstellungen.ModelAngleToleranceDegrees)
            e.add("Modell-URL", getattr(einstellungen, "ModelUrl", ""))
        except Exception:  # noqa: BLE001
            pass

    s = bericht.abschnitt("Rhino-Inhalt")
    try:
        objekte = list(modell.Objects)
        s.add("Objekte", len(objekte))
        typen = collections.Counter(type(o.Geometry).__name__ for o in objekte)
        for typ, anzahl in typen.most_common(20):
            s.add("Objekttyp %s" % typ, anzahl)
    except Exception:  # noqa: BLE001
        pass
    try:
        ebenen = [l.FullPath or l.Name for l in modell.Layers]
        s.add("Ebenen", len(ebenen))
        if ebenen:
            s.add("Ebenennamen", ", ".join(ebenen[:100]))
    except Exception:  # noqa: BLE001
        pass
    for name, titel in (("Materials", "Materialien"), ("InstanceDefinitions", "Blockdefinitionen"),
                        ("Views", "Ansichten"), ("NamedViews", "Benannte Ansichten"),
                        ("Bitmaps", "Bilder"), ("Linetypes", "Linientypen")):
        try:
            s.add(titel, len(getattr(modell, name)))
        except Exception:  # noqa: BLE001
            pass
    try:
        texte = modell.Strings
        paare = []
        for i in range(min(texte.Count, 500)):
            schluessel = texte.GetKey(i)
            paare.append((schluessel, texte.GetValue(schluessel)))
        if paare:
            u = bericht.abschnitt("Rhino – Dokument-Benutzertexte")
            for k, v in paare:
                u.add(k, v)
    except Exception:  # noqa: BLE001
        pass

    # urspruenglicher Speicherpfad (UTF-16 in der Eigenschaftentabelle)
    for m in re.finditer(rb"(?:[\x20-\x7e]\x00){4,}", daten[:256 * 1024]):
        t = m.group().decode("utf-16-le")
        if re.search(r"\.3dm$", t, re.I) and ("\\" in t or "/" in t):
            r.add("Ursprünglicher Speicherpfad", t)
            break
