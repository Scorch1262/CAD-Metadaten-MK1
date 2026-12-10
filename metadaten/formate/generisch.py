"""Formatunabhaengige Suche nach Text im Dateiinhalt.

Findet Pfade (und daraus Benutzerkonten), E-Mail-Adressen, Programm-
erwaehnungen mit Version, Adressen im Netz und Hinweise auf die Lizenzart.
"""
from __future__ import annotations

import os
import re

from ..hilfen import ascii_texte, utf16_texte

PROGRAMME = re.compile(
    r"\b(SOLIDWORKS|SolidWorks|Creo(?: Parametric)?|Pro/ENGINEER|Rhinoceros|Rhino ?\d|Fusion ?360|"
    r"Autodesk [A-Z][\w]+|Inventor|AutoCAD|CATIA|Siemens NX|Unigraphics|NX \d+|Solid ?Edge|Parasolid|"
    r"ACIS|Onshape|FreeCAD|Blender|PrusaSlicer|Bambu ?Studio|OrcaSlicer|Ultimaker Cura|Cura|SpaceClaim|"
    r"KeyShot|Alibre|Shapr3D|SketchUp|OpenSCAD|Open CASCADE|OpenNURBS|Mastercam|hyperMILL|SolidCAM|"
    r"Windows (?:NT|10|11)|Microsoft Windows|macOS|Mac OS X)"
    r"[ _/\-]?((?:V|v|Version |R)?\d{1,4}(?:[\.\-]\d+){0,3}(?: ?SP ?\d+(?:\.\d+)?)?)?")

LIZENZ = re.compile(
    r"(Educational(?: Edition| Version| License| Product)?|Education Edition|Student(?: Edition| Version| License)?|"
    r"Studenten(?:version|lizenz)|Schulversion|Trial(?: Version| License)?|Testversion|Evaluation(?: License| Copy)?|"
    r"Non[- ]?Commercial|Nicht[- ]?kommerziell|Personal Use|Hobbyist|Maker Edition|Startup(?: License)?|"
    r"Commercial License|Research License|Home Use|Learning Edition|EDU License)", re.I)

PFAD = re.compile(r"^(?:[A-Za-z]:\\[^\x00-\x1f<>\"|?*]{2,}|\\\\[\w\.\-$]+\\[^\x00-\x1f<>\"|?*]+|"
                  r"/(?:Users|home|Volumes|mnt|media)/[^\x00-\x1f<>\"|?*]+)")
EMAIL = re.compile(r"\b[\w\.\-+]{1,64}@[\w\-]+(?:\.[\w\-]+)*\.[A-Za-z]{2,10}\b")
URL = re.compile(r"\bhttps?://[^\s\"'<>]{4,200}")
KONTO = re.compile(r"[\\/](?:Users|Benutzer|Documents and Settings|home)[\\/]([^\\/]{1,64})", re.I)
UNWICHTIGE_KONTEN = {"public", "default", "all users", "default user", "administrator", "öffentlich"}
UNWICHTIGE_URLS = ("schemas.openxmlformats.org", "www.w3.org", "schemas.microsoft.com", "purl.org",
                   "ns.adobe.com", "schemas.bambulab", "schemas.slic3r", "www.solidworks.com/sw2003")


def _daten_lesen(pfad: str, kopf_mb: int = 32, ende_mb: int = 4) -> bytes:
    groesse = os.path.getsize(pfad)
    with open(pfad, "rb") as f:
        if groesse <= (kopf_mb + ende_mb) * 1024 * 1024:
            return f.read()
        anfang = f.read(kopf_mb * 1024 * 1024)
        f.seek(groesse - ende_mb * 1024 * 1024)
        return anfang + b"\x00" + f.read()


def auswerten(bericht, pfad: str, nur_anfang: int = 0):
    daten = _daten_lesen(pfad)
    if nur_anfang:
        daten = daten[:nur_anfang]
    texte = list(ascii_texte(daten, 5)) + list(utf16_texte(daten, 5))
    pfade, mails, urls, programme, lizenzen = [], [], [], [], []
    for t in texte:
        for teil in re.split(r"[\x00\t\r\n|;]", t):
            teil = teil.strip(" \"'")
            if PFAD.match(teil) and teil not in pfade and len(pfade) < 300:
                pfade.append(teil[:400])
        for m in EMAIL.finditer(t):
            if m.group() not in mails and len(mails) < 50 and not m.group().lower().endswith((".png", ".jpg")):
                mails.append(m.group())
        for m in URL.finditer(t):
            u = m.group().rstrip(".,);")
            if u not in urls and len(urls) < 50 and not any(x in u for x in UNWICHTIGE_URLS):
                urls.append(u)
        for m in PROGRAMME.finditer(t):
            treffer = m.group().strip()
            if treffer not in programme and len(programme) < 40:
                programme.append(treffer)
        for m in LIZENZ.finditer(t):
            umfeld = t[max(0, m.start() - 40):m.end() + 40].strip()
            if umfeld not in lizenzen and len(lizenzen) < 20:
                lizenzen.append(umfeld)

    konten = []
    for p in pfade:
        m = KONTO.search(p)
        if m and m.group(1).lower() not in UNWICHTIGE_KONTEN and m.group(1) not in konten:
            konten.append(m.group(1))

    a = bericht.abschnitt("Textfunde im Dateiinhalt")
    a.add("Benutzerkonten (aus Pfaden)", ", ".join(konten))
    a.add("E-Mail-Adressen", ", ".join(mails))
    a.add("Erwähnte Programme/Systeme", ", ".join(programme))
    for l in lizenzen:
        a.add("Lizenzhinweis", l)
    for u in urls[:20]:
        a.add("Adresse (URL)", u)
    if pfade:
        bekannt = {z[0] for t in bericht.tabellen for z in t.zeilen if t.spalten == ["Pfad"]}
        neu = [p for p in pfade if p not in bekannt]
        if neu:
            tab = bericht.tabelle("Pfade im Dateiinhalt", ["Pfad"])
            for p in neu:
                tab.zeilen.append([p])
    if konten:
        bericht.fakt("Benutzerkonto (aus Pfad)", ", ".join(konten), "Pfade im Dateiinhalt")
    if lizenzen and "Lizenz" not in bericht.fakten:
        bericht.fakt("Lizenz", "Hinweis im Inhalt: " + LIZENZ.search(lizenzen[0]).group(), "Textfund im Inhalt")
