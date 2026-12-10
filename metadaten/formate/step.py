"""STEP (ISO 10303-21, .stp/.step/.p21).

Der Dateikopf (HEADER) enthaelt Name, Zeitstempel, Autor, Organisation,
Exportmodul, erzeugendes System und Freigabe. Aus dem Datenteil kommen
Produktnamen, Einheiten, Personen/Organisationen, Pruefwerte (Volumen,
Flaeche, Schwerpunkt) und eine Statistik der Elemente.
"""
from __future__ import annotations

import collections
import re

from ..hilfen import zahl

PROTOKOLLE = {
    "CONFIG_CONTROL_DESIGN": "AP203 (Konfigurationsgesteuertes 3D-Design)",
    "CONFIG_CONTROL_3D_DESIGN": "AP203 Ed. 2",
    "AUTOMOTIVE_DESIGN": "AP214 (Automobilbau)",
    "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING": "AP242 (modellbasiertes 3D-Engineering)",
    "AP203_CONFIGURATION_CONTROLLED_3D_DESIGN_OF_MECHANICAL_PARTS_AND_ASSEMBLIES_MIM_LF": "AP203 Ed. 2",
    "STRUCTURAL_FRAME_SCHEMA": "CIS/2 (Stahlbau)",
    "IFC2X3": "IFC 2x3 (BIM)", "IFC4": "IFC 4 (BIM)",
}

SYSTEME = [
    (r"SwSTEP|SOLIDWORKS|SolidWorks", "SOLIDWORKS"),
    (r"CREO|Pro/ENGINEER|PTC", "PTC Creo / Pro/ENGINEER"),
    (r"Autodesk Translation Framework|Fusion|Inventor", "Autodesk (Fusion 360 / Inventor)"),
    (r"Rhino|OpenNURBS", "Rhinoceros"),
    (r"CATIA|Dassault", "CATIA"),
    (r"NX|Unigraphics|Siemens", "Siemens NX"),
    (r"Solid ?Edge", "Solid Edge"),
    (r"Open CASCADE|OpenCascade|FreeCAD", "Open CASCADE / FreeCAD"),
    (r"Onshape|Parasolid", "Onshape / Parasolid"),
    (r"ST-DEVELOPER|STEP Tools", "STEP Tools"),
    (r"SpaceClaim", "SpaceClaim"),
    (r"ACIS|Spatial", "ACIS / Spatial InterOp"),
    (r"CADfix|ITI", "CADfix"),
    (r"Shapr3D", "Shapr3D"),
    (r"KeyCreator|Kubotek", "KeyCreator"),
]


def _text_dekodieren(s: str) -> str:
    """STEP-Zeichenkodierung (\\X2\\..\\X0\\, \\X\\hh, \\S\\c) aufloesen."""
    def x2(m):
        hexw = m.group(1)
        try:
            return bytes.fromhex(hexw).decode("utf-16-be")
        except ValueError:
            return m.group(0)

    def x4(m):
        try:
            return bytes.fromhex(m.group(1)).decode("utf-32-be")
        except ValueError:
            return m.group(0)

    s = re.sub(r"\\X2\\([0-9A-Fa-f]+)\\X0\\", x2, s)
    s = re.sub(r"\\X4\\([0-9A-Fa-f]+)\\X0\\", x4, s)
    s = re.sub(r"\\X\\([0-9A-Fa-f]{2})", lambda m: bytes.fromhex(m.group(1)).decode("latin-1"), s)
    s = re.sub(r"\\S\\(.)", lambda m: chr(ord(m.group(1)) + 128), s)
    return s.replace("''", "'")


def parameter_lesen(text: str):
    """Zerlegt eine STEP-Parameterliste '(...)' in verschachtelte Python-Listen."""
    pos = 0
    n = len(text)

    def wert():
        nonlocal pos
        while pos < n and text[pos] in " \r\n\t":
            pos += 1
        if pos >= n:
            return None
        c = text[pos]
        if c == "(":
            pos += 1
            liste = []
            while True:
                while pos < n and text[pos] in " \r\n\t,":
                    pos += 1
                if pos >= n:
                    return liste
                if text[pos] == ")":
                    pos += 1
                    return liste
                liste.append(wert())
        if c == "'":
            pos += 1
            teile = []
            while pos < n:
                if text[pos] == "'":
                    if pos + 1 < n and text[pos + 1] == "'":
                        teile.append("'")
                        pos += 2
                        continue
                    pos += 1
                    break
                teile.append(text[pos])
                pos += 1
            return _text_dekodieren("".join(teile))
        start = pos
        tiefe = 0
        while pos < n:
            ch = text[pos]
            if ch == "(":
                tiefe += 1
            elif ch == ")":
                if tiefe == 0:
                    break
                tiefe -= 1
            elif ch == "," and tiefe == 0:
                break
            pos += 1
        roh = text[start:pos].strip()
        return None if roh in ("$", "*") else roh

    return wert()


def _liste(v):
    if v is None:
        return []
    if isinstance(v, list):
        return [x for x in v if x not in (None, "")]
    return [v]


def _kopf_eintrag(kopf: str, name: str):
    m = re.search(name + r"\s*\(", kopf)
    if not m:
        return None
    return parameter_lesen(kopf[m.end() - 1:])


def _f(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _zeit(ts: str) -> str:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):?(\d{2})?(.*)", ts or "")
    if not m:
        return ts or ""
    j, mo, t, h, mi, s, rest = m.groups()
    return "%s.%s.%s %s:%s:%s%s" % (t, mo, j, h, mi, s or "00", (" " + rest.strip()) if rest.strip() else "")


def auswerten(bericht, pfad: str, fortschritt=None):
    with open(pfad, "rb") as f:
        daten = f.read()
    text = daten.decode("latin-1")
    bericht.format_name = "STEP (ISO 10303-21)"
    bericht.format_kurz = "STEP"

    k0 = text.find("HEADER;")
    k1 = text.find("ENDSEC;", k0)
    kopf = text[k0:k1] if k0 >= 0 and k1 > k0 else text[:20000]
    a = bericht.abschnitt("STEP-Dateikopf")

    fd = _kopf_eintrag(kopf, "FILE_DESCRIPTION")
    if isinstance(fd, list):
        beschreibung = "; ".join(str(x) for x in _liste(fd[0] if fd else None))
        a.add("Beschreibung", beschreibung)
        if len(fd) > 1:
            a.add("Implementierungsstufe", fd[1])

    fn = _kopf_eintrag(kopf, "FILE_NAME")
    if isinstance(fn, list):
        felder = (fn + [None] * 7)[:7]
        name, zeit, autoren, orgs, prepro, system, freigabe = felder
        autoren = [str(x) for x in _liste(autoren)]
        orgs = [str(x) for x in _liste(orgs)]
        a.add("Interner Dateiname", name)
        a.add("Zeitstempel", _zeit(zeit))
        a.add("Autor(en)", ", ".join(autoren))
        a.add("Organisation(en)", ", ".join(orgs))
        a.add("Exportmodul (preprocessor_version)", prepro)
        a.add("Erzeugendes System (originating_system)", system)
        a.add("Freigabe (authorization)", freigabe)
        bericht.fakt("Ersteller", ", ".join(autoren), "STEP FILE_NAME")
        bericht.fakt("Organisation", ", ".join(orgs), "STEP FILE_NAME")
        bericht.fakt("Erstellt am", _zeit(zeit), "STEP FILE_NAME (Exportzeit)")
        quelle = " ".join(str(x) for x in (system, prepro) if x)
        programm = ""
        for rx, name_sys in SYSTEME:
            if re.search(rx, quelle):
                programm = name_sys
                break
        bericht.fakt("Programm", system or prepro, "STEP FILE_NAME")
        if programm:
            a.add("Erkanntes CAD-System", programm)
        m = re.search(r"(\d{4,}|\d+(?:\.\d+)+)", str(system or ""))
        if m:
            bericht.fakt("Programmversion", m.group(1), "STEP FILE_NAME")
        if prepro:
            a.add("Hinweis", "Zeitstempel = Zeitpunkt des STEP-Exports, nicht der Modellerstellung")

    fs = _kopf_eintrag(kopf, "FILE_SCHEMA")
    if isinstance(fs, list):
        schemas = [str(x) for x in _liste(fs[0] if fs else None)]
        a.add("Schema", ", ".join(schemas))
        for s in schemas:
            basis = s.split()[0].upper()
            for k, v in PROTOKOLLE.items():
                if basis.startswith(k):
                    a.add("Anwendungsprotokoll", v)
                    break

    # -------------------------------------------------- Datenteil
    typen = collections.Counter()
    for m in re.finditer(r"#\d+\s*=\s*([A-Z_][A-Z0-9_]*)\s*\(", text):
        typen[m.group(1)] += 1
    typen["(komplexe Elemente)"] = len(re.findall(r"#\d+\s*=\s*\(", text))
    if typen["(komplexe Elemente)"] == 0:
        del typen["(komplexe Elemente)"]

    def eintraege(name):
        for m in re.finditer(r"#\d+\s*=\s*" + name + r"\s*(\([^;]*\))\s*;", text):
            yield parameter_lesen(m.group(1))

    d = bericht.abschnitt("STEP-Modellinhalt")
    produkte = []
    for p in eintraege("PRODUCT"):
        if isinstance(p, list) and len(p) >= 2:
            produkte.append(p)
    if produkte:
        d.add("Anzahl Produkte (Teile)", len(produkte))
        tab = bericht.tabelle("STEP – Produkte", ["ID", "Name", "Beschreibung"])
        for p in produkte[:500]:
            tab.zeilen.append([str(p[0] or ""), str(p[1] or ""), str(p[2] or "") if len(p) > 2 else ""])
        bericht.fakt("Titel", produkte[0][1] or produkte[0][0], "STEP PRODUCT")
    d.add("Baugruppenbeziehungen", typen.get("NEXT_ASSEMBLY_USAGE_OCCURRENCE", 0) or None)
    koerper = sum(typen.get(k, 0) for k in ("MANIFOLD_SOLID_BREP", "BREP_WITH_VOIDS", "FACETED_BREP"))
    d.add("Volumenkörper", koerper or None)
    d.add("Flächenmodelle", (typen.get("SHELL_BASED_SURFACE_MODEL", 0) + typen.get("GEOMETRIC_CURVE_SET", 0)) or None)
    d.add("Flächen (ADVANCED_FACE)", typen.get("ADVANCED_FACE", 0) or None)
    d.add("Farben (COLOUR_RGB)", typen.get("COLOUR_RGB", 0) or None)
    d.add("Elemente gesamt", sum(typen.values()))

    # Einheiten
    einheiten = []
    for m in re.finditer(r"SI_UNIT\s*\(\s*(\.[A-Z]+\.|\$)\s*,\s*\.([A-Z_]+)\.\s*\)", text):
        vor = m.group(1).strip(".") if m.group(1) != "$" else ""
        e = (vor + " " + m.group(2)).strip().lower()
        if e not in einheiten:
            einheiten.append(e)
    for m in re.finditer(r"CONVERSION_BASED_UNIT\s*\(\s*'([^']*)'", text):
        e = m.group(1).lower()
        if e not in einheiten:
            einheiten.append(e)
    if einheiten:
        d.add("Einheiten", ", ".join(einheiten))
        laenge = [e for e in einheiten if e.endswith("metre") or e in ("inch", "foot", "mm")]
        if laenge:
            bericht.fakt("Einheiten", laenge[0].replace("milli metre", "Millimeter")
                         .replace("centi metre", "Zentimeter").replace("metre", "Meter"), "STEP SI_UNIT")
    m = re.search(r"UNCERTAINTY_MEASURE_WITH_UNIT\s*\(\s*LENGTH_MEASURE\s*\(\s*([-0-9.E+]+)", text)
    if m:
        if _f(m.group(1)) is not None:
            d.add("Genauigkeit (Längentoleranz)", zahl(_f(m.group(1)), 6))

    # Pruefwerte (geometric validation properties)
    pruef = bericht.abschnitt("STEP – Prüfwerte des CAD-Systems")
    for m in re.finditer(r"MEASURE_REPRESENTATION_ITEM\s*\(\s*'([^']*)'\s*,\s*([A-Z_]+)\s*\(\s*([-0-9.E+]+)", text):
        art = {"volume measure": "Volumen", "surface area measure": "Oberfläche"}.get(m.group(1).lower(), m.group(1))
        wert = _f(m.group(3))
        if wert is not None and (art, zahl(wert, 3)) not in pruef.eintraege:
            pruef.add(art, zahl(wert, 3))
    for m in re.finditer(r"CARTESIAN_POINT\s*\(\s*'centre point'\s*,\s*\(([^)]*)\)", text, re.I):
        werte = " / ".join(zahl(_f(x), 3) for x in m.group(1).split(",") if _f(x) is not None)
        if ("Schwerpunkt", werte) not in pruef.eintraege:
            pruef.add("Schwerpunkt", werte)
    if not pruef.eintraege:
        bericht.abschnitte.remove(pruef)

    # Personen, Organisationen, Daten (AP203)
    pers = bericht.abschnitt("STEP – Personen und Freigaben")
    for p in eintraege("PERSON"):
        if isinstance(p, list):
            name = " ".join(str(x) for x in (p[2] if len(p) > 2 else None, p[1] if len(p) > 1 else None) if x)
            pers.add("Person", (name or str(p[0] or "")).strip())
    for o in eintraege("ORGANIZATION"):
        if isinstance(o, list) and len(o) > 1:
            pers.add("Organisation", str(o[1] or o[0] or ""))
    for m in re.finditer(r"CALENDAR_DATE\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", text):
        pers.add("Kalenderdatum", "%02d.%02d.%s" % (int(m.group(2)), int(m.group(3)), m.group(1)))
    for s in eintraege("SECURITY_CLASSIFICATION_LEVEL"):
        pers.add("Sicherheitsstufe", s[0] if isinstance(s, list) and s else s)
    for s in eintraege("APPROVAL_STATUS"):
        pers.add("Freigabestatus", s[0] if isinstance(s, list) and s else s)
    if not pers.eintraege:
        bericht.abschnitte.remove(pers)

    # Benutzerdefinierte Eigenschaften (AP242 / SolidWorks-Export)
    eig = bericht.abschnitt("STEP – Eigenschaften (DESCRIPTIVE_REPRESENTATION_ITEM)")
    for p in eintraege("DESCRIPTIVE_REPRESENTATION_ITEM"):
        if isinstance(p, list) and len(p) >= 2:
            eig.add(str(p[0] or "Eigenschaft"), str(p[1] or ""))
    if not eig.eintraege:
        bericht.abschnitte.remove(eig)

    # Begrenzungsrahmen aus den Eckpunkten der Kanten (Naeherung)
    punkte = {}
    for m in re.finditer(r"#(\d+)\s*=\s*CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-0-9.E+]+)\s*,"
                         r"\s*([-0-9.E+]+)\s*,\s*([-0-9.E+]+)", text):
        xyz = (_f(m.group(2)), _f(m.group(3)), _f(m.group(4)))
        if None not in xyz:
            punkte[m.group(1)] = xyz
    ecken = [punkte[m.group(1)] for m in re.finditer(r"VERTEX_POINT\s*\(\s*'[^']*'\s*,\s*#(\d+)", text)
             if m.group(1) in punkte]
    quelle = "den Eckpunkten der Kanten" if ecken else "allen Punkten"
    ecken = ecken or list(punkte.values())
    if ecken:
        g = bericht.abschnitt("STEP – Abmessungen (Näherung aus %s)" % quelle)
        for i, achse in enumerate("XYZ"):
            werte = [p[i] for p in ecken]
            g.add(achse, "%s … %s (Δ %s)" % (zahl(min(werte)), zahl(max(werte)), zahl(max(werte) - min(werte))))

    st = bericht.abschnitt("STEP – Elementstatistik", eingeklappt=True)
    for name, anz in typen.most_common(60):
        st.add(name, anz)
