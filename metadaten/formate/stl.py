"""STL (binaer und ASCII).

STL kennt nur Dreiecke und einen 80-Byte-Kopf. Ausgewertet werden der
Kopftext (oft mit Hinweis auf das exportierende Programm), Anzahl der
Dreiecke, Abmessungen, Flaeche, Volumen, Farbangaben und ob das Netz
geschlossen ist.
"""
from __future__ import annotations

import os
import re

import numpy as np

from ..hilfen import zahl

# Kopfmuster -> Programm (nur eindeutige Merkmale)
KOPF_MUSTER = [
    (r"COLOR=.{4}.*MATERIAL=", "Materialise Magics / SOLIDWORKS (Farbkopf)"),
    (r"Exported from Blender[- ]?([\d\.]+)?", "Blender"),
    (r"numpy-stl", "numpy-stl (Python)"),
    (r"Autodesk|Inventor|Fusion", "Autodesk"),
    (r"Rhinoceros|Rhino", "Rhinoceros"),
    (r"MeshLab|VCG", "MeshLab"),
    (r"OpenSCAD", "OpenSCAD"),
    (r"FreeCAD|MESH-Exported by FreeCAD", "FreeCAD"),
    (r"Tinkercad", "Tinkercad"),
    (r"PrusaSlicer|Slic3r", "PrusaSlicer"),
    (r"Bambu", "Bambu Studio"),
    (r"Meshmixer", "Meshmixer"),
    (r"SketchUp", "SketchUp"),
    (r"Onshape", "Onshape"),
    (r"Shapr3D", "Shapr3D"),
    (r"VisCAM|SolidView", "VisCAM / SolidView"),
    (r"Materialise", "Materialise"),
    (r"CATIA", "CATIA"),
    (r"Geomagic", "Geomagic"),
    (r"3D Builder|Microsoft", "Microsoft 3D Builder"),
    (r"Cura", "Ultimaker Cura"),
    (r"Thingiverse", "Thingiverse"),
]

MAX_TOPOLOGIE = 15_000_000  # bis zu so vielen Dreiecken wird die Kantenpruefung gemacht


def _ist_binaer(pfad: str, kopf: bytes) -> bool:
    groesse = os.path.getsize(pfad)
    if groesse >= 84:
        n = int.from_bytes(kopf[80:84], "little")
        if 84 + 50 * n == groesse:
            return True
    if kopf[:5].lower() == b"solid" and b"facet" in kopf[:1024].lower():
        return False
    return groesse >= 84


def _ascii_lesen(pfad: str):
    with open(pfad, "rb") as f:
        text = f.read().decode("latin-1")
    namen = re.findall(r"^\s*solid[ \t]*(.*)$", text, re.M)
    zahlen = re.findall(r"vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", text)
    v = np.array(zahlen, dtype=np.float64).reshape(-1, 3, 3) if zahlen else np.zeros((0, 3, 3))
    kommentare = [z.strip() for z in re.findall(r"^\s*(?:#|;|//)(.*)$", text, re.M)][:20]
    return namen, v, kommentare


def _netzwerte(bericht, dreiecke: np.ndarray, titel: str):
    n = len(dreiecke)
    a = bericht.abschnitt(titel)
    a.add("Dreiecke", zahl(n))
    if n == 0:
        return
    pkt = dreiecke.reshape(-1, 3)
    mn, mx = pkt.min(axis=0), pkt.max(axis=0)
    groesse = mx - mn
    a.add("Abmessungen X × Y × Z", "%s × %s × %s" % (zahl(groesse[0]), zahl(groesse[1]), zahl(groesse[2])))
    a.add("Bereich X", "%s … %s" % (zahl(mn[0]), zahl(mx[0])))
    a.add("Bereich Y", "%s … %s" % (zahl(mn[1]), zahl(mx[1])))
    a.add("Bereich Z", "%s … %s" % (zahl(mn[2]), zahl(mx[2])))
    v0, v1, v2 = dreiecke[:, 0].astype(np.float64), dreiecke[:, 1].astype(np.float64), dreiecke[:, 2].astype(np.float64)
    kreuz = np.cross(v1 - v0, v2 - v0)
    flaechen = 0.5 * np.linalg.norm(kreuz, axis=1)
    a.add("Oberfläche", zahl(flaechen.sum(), 3))
    volumen = float(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0)
    a.add("Volumen (vorzeichenbehaftet)", zahl(volumen, 3))
    entartet = int((flaechen < 1e-12).sum())
    a.add("Entartete Dreiecke (Fläche 0)", zahl(entartet))
    if n <= MAX_TOPOLOGIE:
        gerundet = np.round(pkt.astype(np.float64), 6)
        _, idx = np.unique(gerundet, axis=0, return_inverse=True)
        idx = idx.reshape(-1, 3)
        a.add("Eckpunkte (eindeutig)", zahl(int(idx.max()) + 1))
        kanten = np.concatenate([idx[:, [0, 1]], idx[:, [1, 2]], idx[:, [2, 0]]])
        kanten.sort(axis=1)
        _, zaehl = np.unique(kanten, axis=0, return_counts=True)
        offen = int((zaehl == 1).sum())
        mehrfach = int((zaehl > 2).sum())
        a.add("Offene Kanten", zahl(offen))
        a.add("Kanten mit mehr als 2 Dreiecken", zahl(mehrfach))
        if offen == 0 and mehrfach == 0:
            a.add("Netz", "geschlossen (wasserdicht)")
        else:
            a.add("Netz", "nicht geschlossen oder nicht mannigfaltig")
        if offen == 0 and volumen < 0:
            a.add("Hinweis", "Volumen negativ: Dreiecke sind vermutlich falsch herum orientiert")
    else:
        a.add("Kantenprüfung", "übersprungen (mehr als %s Dreiecke)" % zahl(MAX_TOPOLOGIE))
    bericht.fakt("Einheiten", "keine (STL speichert keine Einheit)", "STL")


def auswerten(bericht, pfad: str, fortschritt=None):
    with open(pfad, "rb") as f:
        kopf = f.read(1024)
    if _ist_binaer(pfad, kopf):
        bericht.format_name = "STL (binär)"
        bericht.format_kurz = "STL"
        k = bericht.abschnitt("STL-Kopf")
        roh = kopf[:80]
        text = roh.split(b"\x00")[0].decode("latin-1").rstrip()
        k.add("Kopftext", text or "(leer)")
        k.add("Kopf als Hex", roh.rstrip(b"\x00 ").hex(" ") if roh.strip(b"\x00 ") else "(nur Nullen/Leerzeichen)")
        n = int.from_bytes(kopf[80:84], "little")
        k.add("Dreiecke laut Kopf", zahl(n))
        m = re.match(r"\s*solid\s+(\S.*)", text)
        if m:
            name = re.split(r"\s*(?:COLOR=|MATERIAL=)", m.group(1))[0]
            name = "".join(c for c in name if c.isprintable()).strip()
            if name:
                k.add("Name im Kopf", name)
                bericht.fakt("Titel", name, "STL-Kopf")
        for rx, prog in KOPF_MUSTER:
            if re.search(rx, text, re.I):
                k.add("Hinweis auf Programm", prog)
                bericht.fakt("Programm", prog, "STL-Kopf (Muster)")
                break
        if re.search(rb"COLOR=", roh):
            i = roh.find(b"COLOR=")
            r, g, b_, al = roh[i + 6:i + 10]
            k.add("Standardfarbe (COLOR=)", "RGB %d/%d/%d, Alpha %d" % (r, g, b_, al))
        groesse = os.path.getsize(pfad)
        erwartet = 84 + 50 * n
        if groesse != erwartet:
            k.add("Achtung", "Dateigröße passt nicht zur Dreieckszahl (%s statt %s Byte)" % (zahl(groesse), zahl(erwartet)))
            n = max(0, (groesse - 84) // 50)
        dtyp = np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attr", "<u2")])
        feld = np.fromfile(pfad, dtype=dtyp, count=n, offset=84)
        attr = feld["attr"]
        farbig = int((attr != 0).sum())
        if farbig:
            k.add("Dreiecke mit Attribut-/Farbwert", zahl(farbig))
            werte = np.unique(attr)
            k.add("Verschiedene Attributwerte", zahl(len(werte)))
            if bool((attr & 0x8000).any()):
                k.add("Farbkodierung", "VisCAM/SolidView-Bit gesetzt (RGB 5-5-5)")
        _netzwerte(bericht, feld["v"], "STL-Netz")
    else:
        bericht.format_name = "STL (ASCII)"
        bericht.format_kurz = "STL"
        namen, v, kommentare = _ascii_lesen(pfad)
        k = bericht.abschnitt("STL-Kopf")
        k.add("Körper (solid)", len(namen))
        for i, n in enumerate(namen[:20]):
            k.add("Name %d" % (i + 1), n.strip() or "(ohne Namen)")
            for rx, prog in KOPF_MUSTER:
                if re.search(rx, n, re.I):
                    k.add("Hinweis auf Programm", prog)
                    bericht.fakt("Programm", prog, "STL-Kopf (Muster)")
        if namen and namen[0].strip():
            bericht.fakt("Titel", namen[0].strip(), "STL solid-Name")
        for c in kommentare:
            k.add("Kommentar", c)
        _netzwerte(bericht, v, "STL-Netz")
    bericht.hinweis("STL enthält keine Angaben zu Ersteller, Datum oder Lizenz. Nur der 80-Byte-Kopf "
                    "kann Text des exportierenden Programms enthalten.")
