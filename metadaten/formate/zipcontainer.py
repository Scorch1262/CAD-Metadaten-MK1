"""ZIP-basierte Formate: 3MF, Autodesk Fusion 360 (.f3d/.f3z) und sonstige.

3MF: Metadaten des Modells (Title, Designer, Application, CreationDate ...),
Objekte und Netze, Vorschaubilder sowie Slicer-Projektdaten von Bambu Studio,
OrcaSlicer, PrusaSlicer und Cura.
Fusion 360: Die Datei ist ein ZIP-Archiv; alle lesbaren Eintraege (JSON,
XML, Text, Zeichenketten in Binaerdaten) werden nach Metadaten durchsucht.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

from ..hilfen import ascii_texte, groesse_text, ist_lesbar, utf16_texte, zahl

INTERESSANT = re.compile(
    r"(author|creator|creat|modif|user|owner|e-?mail|version|application|software|generator|producer|"
    r"designer|licen[cs]e|lizenz|copyright|company|organi[sz]ation|title|units?$|date|time|host|machine|"
    r"computer|platform|printer|filament|nozzle|layer_height|slicer|origin|description|profile)", re.I)

TMF_METADATEN = {
    "Title": "Titel", "Designer": "Designer", "Description": "Beschreibung", "Copyright": "Copyright",
    "LicenseTerms": "Lizenzbedingungen", "License": "Lizenz", "Rating": "Bewertung",
    "CreationDate": "Erstellt am", "ModificationDate": "Geändert am", "Application": "Anwendung",
    "DesignerUserId": "Designer-ID", "DesignerCover": "Designer-Titelbild", "Origin": "Herkunft",
    "ProfileTitle": "Profil", "ProfileDescription": "Profilbeschreibung", "ProfileUserId": "Profil-Benutzer-ID",
    "ProfileUserName": "Profil-Benutzername", "BambuStudio:3mfVersion": "Bambu-3MF-Version",
    "slic3rpe:Version3mf": "PrusaSlicer-3MF-Version",
}

WICHTIGE_EINSTELLUNGEN = [
    "printer_model", "printer_settings_id", "printer_variant", "print_settings_id", "filament_settings_id",
    "filament_type", "filament_vendor", "filament_colour", "nozzle_diameter", "layer_height",
    "default_print_profile", "print_compatible_printers", "inherits", "version", "from", "name",
    "sparse_infill_density", "fill_density", "wall_loops", "perimeters", "support_type", "support_material",
    "enable_support", "curr_bed_type", "bed_temperature", "nozzle_temperature", "temperature",
]


def _zip_zeit(info: zipfile.ZipInfo) -> str:
    try:
        return dt.datetime(*info.date_time).strftime("%d.%m.%Y %H:%M:%S")
    except ValueError:
        return ""


def _flach_json(obj, pfad="", ergebnis=None, nur_interessant=True):
    if ergebnis is None:
        ergebnis = []
    if len(ergebnis) > 400:
        return ergebnis
    if isinstance(obj, dict):
        for k, v in obj.items():
            _flach_json(v, (pfad + "." + str(k)) if pfad else str(k), ergebnis, nur_interessant)
    elif isinstance(obj, list):
        if all(not isinstance(x, (dict, list)) for x in obj) and obj:
            wert = ", ".join(str(x) for x in obj[:20])
            if not nur_interessant or INTERESSANT.search(pfad.rsplit(".", 1)[-1]):
                ergebnis.append((pfad, wert))
        else:
            for i, v in enumerate(obj[:50]):
                _flach_json(v, "%s[%d]" % (pfad, i), ergebnis, nur_interessant)
    else:
        if obj not in (None, "") and (not nur_interessant or INTERESSANT.search(pfad.rsplit(".", 1)[-1])):
            ergebnis.append((pfad, str(obj)[:500]))
    return ergebnis


def _flach_xml(root, ergebnis=None):
    if ergebnis is None:
        ergebnis = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if el.attrib.get("key") is not None and el.attrib.get("value") is not None:
            ergebnis.append((el.attrib["key"], el.attrib["value"]))
            continue
        if el.attrib.get("name") is not None and el.attrib.get("value") is not None:
            ergebnis.append((el.attrib["name"], el.attrib["value"]))
            continue
        for k, v in el.attrib.items():
            k = k.rsplit("}", 1)[-1]
            if INTERESSANT.search(k) and v:
                ergebnis.append(("%s@%s" % (tag, k), v))
        if el.text and el.text.strip() and INTERESSANT.search(tag) and len(el) == 0:
            ergebnis.append((tag, el.text.strip()[:500]))
        if len(ergebnis) > 400:
            break
    return ergebnis


def _ini(text: str):
    werte = []
    for zeile in text.splitlines():
        m = re.match(r"\s*;?\s*([A-Za-z0-9_\-\.\[\] ]{1,80}?)\s*=\s*(.*)$", zeile)
        if m:
            werte.append((m.group(1).strip(), m.group(2).strip()))
    return werte


def _eintrag_auswerten(bericht, name: str, roh: bytes, titel_praefix: str):
    """Allgemeine Auswertung eines Archiv-Eintrags."""
    klein = name.lower()
    if klein.endswith((".png", ".jpg", ".jpeg", ".bmp", ".gif")):
        bericht.bild("%s: %s" % (titel_praefix, name), roh)
        return
    text = None
    for kod in ("utf-8", "utf-16"):
        try:
            t = roh.decode(kod)
            if ist_lesbar(t[:4000], 0.95):
                text = t
                break
        except UnicodeDecodeError:
            continue
    werte = []
    if text is not None:
        s = text.lstrip("﻿").strip()
        if s.startswith(("{", "[")):
            try:
                werte = _flach_json(json.loads(s))
            except ValueError:
                pass
        if not werte and s.startswith("<"):
            try:
                werte = _flach_xml(ET.fromstring(s))
            except ET.ParseError:
                pass
        if not werte:
            werte = [(k, v) for k, v in _ini(s) if INTERESSANT.search(k)]
    else:
        funde = []
        for t in list(ascii_texte(roh[:8 * 1024 * 1024], 6)) + list(utf16_texte(roh[:8 * 1024 * 1024], 6)):
            if re.search(r"(Fusion|Autodesk|Inventor|version\s*\d|@[\w\-]+\.\w{2,}|[A-Za-z]:\\|/Users/|"
                         r"\d{4}-\d{2}-\d{2}|licen[cs]e|Education|Student|Personal|Startup|Commercial)", t, re.I):
                if t not in funde:
                    funde.append(t[:300])
            if len(funde) >= 40:
                break
        werte = [("Text", f) for f in funde]
    if werte:
        a = bericht.abschnitt("%s: %s" % (titel_praefix, name), eingeklappt=len(werte) > 25)
        for k, v in werte[:300]:
            a.add(k, v)


# ------------------------------------------------------------------ 3MF
def _netz_statistik(xml_roh: bytes):
    """Liest Objekte, Metadaten und Netzgroessen aus einer .model-Datei (stromweise)."""
    metadaten = []
    objekte = []
    einheit = ""
    sprache = ""
    erweiterungen = ""
    namensraeume = []
    build = 0
    aktuelles = None
    punkte = []
    dreiecke = []
    for ereignis, el in ET.iterparse(io.BytesIO(xml_roh), events=("start", "end", "start-ns")):
        if ereignis == "start-ns":
            namensraeume.append(el[1])
            continue
        tag = el.tag.rsplit("}", 1)[-1]
        if ereignis == "start":
            if tag == "model":
                einheit = el.get("unit", "millimeter")
                sprache = el.get("{http://www.w3.org/XML/1998/namespace}lang", "")
                erweiterungen = el.get("requiredextensions", "")
            elif tag == "object":
                aktuelles = {"id": el.get("id", ""), "name": el.get("name", ""), "typ": el.get("type", "model"),
                             "punkte": 0, "dreiecke": 0, "komponenten": 0, "volumen": 0.0}
                punkte = []
                dreiecke = []
            continue
        if tag == "metadata" and aktuelles is None:
            metadaten.append((el.get("name", ""), (el.text or "").strip()))
        elif tag == "vertex" and aktuelles is not None:
            punkte.append((float(el.get("x", 0)), float(el.get("y", 0)), float(el.get("z", 0))))
            el.clear()
        elif tag == "triangle" and aktuelles is not None:
            dreiecke.append((int(el.get("v1", 0)), int(el.get("v2", 0)), int(el.get("v3", 0))))
            el.clear()
        elif tag == "component" and aktuelles is not None:
            aktuelles["komponenten"] += 1
        elif tag == "item":
            build += 1
        elif tag == "object" and aktuelles is not None:
            aktuelles["punkte"] = len(punkte)
            aktuelles["dreiecke"] = len(dreiecke)
            if punkte and dreiecke:
                p = np.asarray(punkte, dtype=np.float64)
                t = np.asarray(dreiecke, dtype=np.int64)
                if t.max() < len(p):
                    v0, v1, v2 = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
                    aktuelles["volumen"] = float(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0)
                    aktuelles["min"] = p.min(axis=0)
                    aktuelles["max"] = p.max(axis=0)
            objekte.append(aktuelles)
            aktuelles = None
            punkte, dreiecke = [], []
            el.clear()
    return {"metadaten": metadaten, "objekte": objekte, "einheit": einheit, "sprache": sprache,
            "erweiterungen": erweiterungen, "namensraeume": namensraeume, "build": build}


def _tmf(bericht, z: zipfile.ZipFile, namen: list):
    bericht.format_name = "3MF (3D Manufacturing Format)"
    bericht.format_kurz = "3MF"
    modelle = [n for n in namen if n.lower().endswith(".model")]
    haupt = "3D/3dmodel.model" if "3D/3dmodel.model" in namen else (modelle[0] if modelle else "")
    try:
        rels = ET.fromstring(z.read("_rels/.rels"))
        for r in rels:
            ziel = r.get("Target", "").lstrip("/")
            if r.get("Type", "").endswith("/3dmodel") and ziel in namen:
                haupt = ziel
            if r.get("Type", "").endswith("/thumbnail") and ziel in namen:
                bericht.bild("3MF-Vorschaubild", z.read(ziel))
    except (KeyError, ET.ParseError):
        pass
    m = bericht.abschnitt("3MF-Modell")
    m.add("Modelldatei", haupt)
    alle_objekte = []
    for name in ([haupt] + [n for n in modelle if n != haupt])[:50]:
        if not name:
            continue
        info = z.getinfo(name)
        if info.file_size > 1024 * 1024 * 1024:
            m.add("Hinweis", "%s ist größer als 1 GB und wurde übersprungen" % name)
            continue
        try:
            st = _netz_statistik(z.read(name))
        except ET.ParseError as fehler:
            m.add("Fehler in %s" % name, str(fehler))
            continue
        if name == haupt:
            m.add("Einheit", st["einheit"])
            bericht.fakt("Einheiten", st["einheit"], "3MF unit")
            m.add("Sprache", st["sprache"])
            m.add("Benötigte Erweiterungen", st["erweiterungen"])
            m.add("Druckelemente (build items)", st["build"])
            herst = []
            for ns in st["namensraeume"]:
                if "bambulab" in ns:
                    herst.append("Bambu Lab")
                elif "slic3r" in ns:
                    herst.append("PrusaSlicer/Slic3r")
                elif "ultimaker" in ns or "cura" in ns:
                    herst.append("Ultimaker Cura")
                elif "microsoft" in ns and "3dmanufacturing" in ns:
                    continue
            if herst:
                m.add("Herstellererweiterungen", ", ".join(dict.fromkeys(herst)))
            a = bericht.abschnitt("3MF-Metadaten")
            for k, v in st["metadaten"]:
                a.add(TMF_METADATEN.get(k, k), v)
                if k == "Designer":
                    bericht.fakt("Ersteller", v, "3MF Designer")
                elif k == "Title":
                    bericht.fakt("Titel", v, "3MF Title")
                elif k == "Application":
                    bericht.fakt("Programm", v, "3MF Application")
                    mm = re.search(r"(\d+(?:\.\d+)+)", v)
                    if mm:
                        bericht.fakt("Programmversion", mm.group(1), "3MF Application")
                elif k == "CreationDate":
                    bericht.fakt("Erstellt am", v, "3MF CreationDate")
                elif k == "ModificationDate":
                    bericht.fakt("Zuletzt gespeichert", v, "3MF ModificationDate")
                elif k in ("License", "LicenseTerms"):
                    bericht.fakt("Lizenz", v, "3MF %s" % k)
                elif k == "Copyright":
                    bericht.fakt("Lizenz", "Copyright: " + v, "3MF Copyright")
        alle_objekte += st["objekte"]
    if alle_objekte:
        tab = bericht.tabelle("3MF – Objekte", ["ID", "Name", "Typ", "Eckpunkte", "Dreiecke",
                                               "Komponenten", "Volumen", "Abmessungen X × Y × Z"])
        for o in alle_objekte[:500]:
            groesse = ""
            if "min" in o:
                d = o["max"] - o["min"]
                groesse = "%s × %s × %s" % (zahl(d[0]), zahl(d[1]), zahl(d[2]))
            tab.zeilen.append([o["id"], o["name"], o["typ"], zahl(o["punkte"]), zahl(o["dreiecke"]),
                               str(o["komponenten"]), zahl(o["volumen"], 3) if o["volumen"] else "", groesse])
        m.add("Objekte", len(alle_objekte))
        m.add("Dreiecke gesamt", zahl(sum(o["dreiecke"] for o in alle_objekte)))

    # Slicer-Projektdaten
    for name in namen:
        klein = name.lower()
        if not klein.startswith("metadata/") and "cura/" not in klein:
            continue
        if klein.endswith((".png", ".jpg", ".jpeg")):
            bericht.bild("3MF: %s" % name, z.read(name))
            continue
        info = z.getinfo(name)
        if info.file_size > 32 * 1024 * 1024:
            continue
        roh = z.read(name)
        if klein.endswith("slice_info.config"):
            _slice_info(bericht, roh)
        elif klein.endswith(("project_settings.config", "slic3r_pe.config")) or klein.endswith((".inst.cfg", ".def.json")):
            _slicer_einstellungen(bericht, name, roh)
        else:
            _eintrag_auswerten(bericht, name, roh, "3MF")


def _slice_info(bericht, roh: bytes):
    try:
        root = ET.fromstring(roh)
    except ET.ParseError:
        return
    a = bericht.abschnitt("3MF – Slice-Info (Bambu Studio / OrcaSlicer)")
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("header_item", "metadata") and el.get("key"):
            a.add(el.get("key"), el.get("value", ""))
            if el.get("key") == "X-BBL-Client-Version":
                bericht.fakt("Programmversion", el.get("value", ""), "slice_info X-BBL-Client-Version")
            if el.get("key") == "X-BBL-Client-Type":
                bericht.fakt("Programm", el.get("value", ""), "slice_info X-BBL-Client-Type")
        elif tag == "filament":
            a.add("Filament %s" % el.get("id", ""), ", ".join("%s=%s" % kv for kv in el.attrib.items()))
        elif tag == "plate":
            pass


def _slicer_einstellungen(bericht, name: str, roh: bytes):
    text = roh.decode("utf-8", "replace")
    werte = []
    s = text.strip()
    if s.startswith("{"):
        try:
            werte = _flach_json(json.loads(s), nur_interessant=False)
        except ValueError:
            werte = []
    if not werte:
        werte = _ini(text)
    if not werte:
        return
    wichtig = bericht.abschnitt("3MF – Slicer-Einstellungen (Auswahl)")
    nach_name = {}
    for k, v in werte:
        nach_name.setdefault(k, v)
    for k in WICHTIGE_EINSTELLUNGEN:
        if k in nach_name:
            wichtig.add(k, nach_name[k])
    alle = bericht.abschnitt("3MF – %s (%d Einträge)" % (name, len(werte)), eingeklappt=True)
    for k, v in werte[:2000]:
        alle.add(k, v)
    m = re.search(r"generated by (\S+) ([\d\.]+\S*)", text)
    if m:
        bericht.fakt("Programm", m.group(1), name)
        bericht.fakt("Programmversion", m.group(2), name)


# ------------------------------------------------------------------ Hauptfunktion
def auswerten(bericht, pfad: str, endung: str):
    if endung == "3mf":
        bericht.format_name, bericht.format_kurz = "3MF (3D Manufacturing Format)", "3MF"
    elif endung in ("f3d", "f3z"):
        bericht.format_name, bericht.format_kurz = "Autodesk Fusion 360", "Fusion 360"
    with zipfile.ZipFile(pfad) as z:
        infos = z.infolist()
        namen = [i.filename for i in infos]
        if z.comment:
            bericht.abschnitt("ZIP-Archiv").add("Archivkommentar", z.comment.decode("utf-8", "replace"))
        if "3D/3dmodel.model" in namen or endung == "3mf" or any(n.lower().endswith(".model") for n in namen):
            _tmf(bericht, z, namen)
        else:
            if endung in ("f3d", "f3z"):
                bericht.format_name = "Autodesk Fusion 360 (%s)" % ("Archiv" if endung == "f3z" else "Design")
                bericht.format_kurz = "Fusion 360"
                bericht.fakt("Programm", "Autodesk Fusion 360", "Dateiendung")
            else:
                bericht.format_name = "ZIP-Archiv (%s)" % endung.upper()
                bericht.format_kurz = endung.upper() or "ZIP"
            for info in infos:
                if info.is_dir() or info.file_size > 64 * 1024 * 1024:
                    continue
                roh = z.read(info.filename)
                if info.filename.lower().endswith((".f3d", ".zip")) and roh[:2] == b"PK":
                    try:
                        with zipfile.ZipFile(io.BytesIO(roh)) as inner:
                            for ii in inner.infolist()[:200]:
                                if not ii.is_dir() and ii.file_size < 16 * 1024 * 1024:
                                    _eintrag_auswerten(bericht, ii.filename, inner.read(ii.filename),
                                                       info.filename)
                    except zipfile.BadZipFile:
                        pass
                    continue
                _eintrag_auswerten(bericht, info.filename, roh, "Eintrag")
            _fusion_fakten(bericht)

        tab = bericht.tabelle("Archivinhalt", ["Eintrag", "Größe", "Gepackt", "Zeitstempel im Archiv"])
        for info in infos[:1000]:
            tab.zeilen.append([info.filename, groesse_text(info.file_size).split(" (")[0],
                               groesse_text(info.compress_size).split(" (")[0], _zip_zeit(info)])
        zeiten = sorted(dt.datetime(*i.date_time) for i in infos if i.date_time[0] >= 1981)
        if zeiten:
            a = bericht.abschnitt("ZIP-Archiv")
            a.add("Einträge", len(infos))
            a.add("Ältester Zeitstempel", zeiten[0].strftime("%d.%m.%Y %H:%M:%S"))
            a.add("Jüngster Zeitstempel", zeiten[-1].strftime("%d.%m.%Y %H:%M:%S"))
            a.add("Hinweis", "ZIP-Zeitstempel sind Ortszeit des schreibenden Rechners")
            bericht.fakt("Zuletzt gespeichert", zeiten[-1].strftime("%d.%m.%Y %H:%M:%S"), "jüngster ZIP-Zeitstempel")


def _fusion_fakten(bericht):
    """Kernangaben aus den allgemein gefundenen Werten ableiten."""
    for a in bericht.abschnitte:
        for k, v in a.eintraege:
            kk = k.lower()
            if not v or len(v) > 200:
                continue
            if re.search(r"(^|\.)(author|creator|createdby|created_by|owner)$", kk):
                bericht.fakt("Ersteller", v, "%s (%s)" % (a.titel, k))
            elif re.search(r"(lastmodifiedby|modifiedby|lastupdatedby|last_modified_by)$", kk):
                bericht.fakt("Zuletzt gespeichert von", v, "%s (%s)" % (a.titel, k))
            elif re.search(r"(appversion|application_version|productversion|version)$", kk) and re.search(r"\d", v):
                bericht.fakt("Programmversion", v, "%s (%s)" % (a.titel, k))
            elif re.search(r"(created|creationdate|createdate|created_at)$", kk):
                bericht.fakt("Erstellt am", v, "%s (%s)" % (a.titel, k))
            elif re.search(r"licen[cs]e", kk):
                bericht.fakt("Lizenz", v, "%s (%s)" % (a.titel, k))
