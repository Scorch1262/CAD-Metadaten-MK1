"""Erzeugt kuenstliche Testdateien fuer den Selbsttest.

Alle Namen sind erfunden ("Max Muster", "PC-01"). Die Dateien bilden den
Aufbau der echten Formate so weit nach, wie die Auswertung ihn nutzt.
"""
from __future__ import annotations

import base64
import os
import struct
import zipfile
import zlib

from . import lzw
from .testbilder import JPG_B64, PNG_B64

PNG = base64.b64decode("".join(PNG_B64))
JPG = base64.b64decode("".join(JPG_B64))

# Tetraeder (geschlossen, Volumen 1/6 * 10^3)
ECKEN = [(0, 0, 0), (10, 0, 0), (0, 10, 0), (0, 0, 10)]
FLAECHEN = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]


# ------------------------------------------------------------------ Creo
def _psb_int(v: int) -> bytes:
    if v == -1:
        return b"\xf6"
    if 0 <= v < 0x80:
        return bytes([v])
    if 0 <= v < 0x4000:
        return bytes([0x80 | (v >> 8), v & 0xFF])
    return b"\xeb" + v.to_bytes(4, "big", signed=True)


def creo(pfad: str):
    texte = ["pdmtrail_l03::PDMTrail_L03", "Records", "pdmtrail_proe_l03::PDMTRecord_ProE_L03",
             "ApplicationId", "nd_application_j03::Application_J03", "Name", "ApplicationInstanceId",
             "Time", "RevString", "UserName", "PTC", "Comment", "Hostname: 'PTC'", "Action",
             "StoredInMTM", "100", "MUSTER", "Rechnername: 'PC-01'", "OwnerIdx", "LastSaveIdx"]
    eintraege = [(1558864298, -1, 10, 12), (1796503278, 15, 16, 17), (1796503496, 15, 16, 17)]
    zahlen = [0, 1, len(eintraege)]
    tokens = [_psb_int(z) for z in zahlen]
    for zeit, rev, benutzer, kommentar in eintraege:
        for z in (2, 3, 4, 5, 1, 6):
            tokens.append(_psb_int(z))
        tokens.append(b"\xf5\xeb\x80\x00\x00\x00")
        for z in (7,):
            tokens.append(_psb_int(z))
        tokens.append(_psb_int(zeit))
        tokens += [_psb_int(8), _psb_int(rev), _psb_int(9), _psb_int(benutzer), _psb_int(11),
                   _psb_int(kommentar), _psb_int(13), _psb_int(1000), _psb_int(14), _psb_int(1)]
    tokens += [_psb_int(18), b"\xf6", _psb_int(19), b"\xf6"]
    psb = (b"\xe0\x00PSB_Tokens\x00\xe2\xe0\x01format\x00\x00\xe0\x01int_har\x00\xf8" + _psb_int(len(tokens))
           + b"".join(tokens) + b"\xe0\x03string_xar\x00\xf8" + _psb_int(len(texte))
           + b"".join(t.encode() + b"\x00" for t in texte) + b"\xf1")

    def zeit(sek, minute, stunde, tag, monat, jahr):
        return bytes([sek, minute, stunde, tag, monat, jahr])

    status = b"\xe0\x00Sld_MdlStatus\x00\xe3"
    status += b"\xe1MUSTER\x00\xe2" + zeit(18, 41, 20, 5, 11, 126) + b"\xe3100\x00" \
        + b"Rechnername: 'PC-01'\x00Creo 11.0.0.0\x00(START_PART.PRT\x00TEST.PRT\x00"
    status += b"\xe1MUSTER\x00\xe2" + zeit(37, 41, 20, 5, 11, 126) + "Skizze 1".encode() + b"\x00\xe2"
    status += b"\xe1MUSTER\x00\xe2" + zeit(31, 42, 20, 5, 11, 126) + "Körper ID 50".encode() + b"\x00\xe2"
    status += b"\xe1MUSTER\x00\xe2" + zeit(56, 44, 20, 5, 11, 126) + b"\xe3101\x00" \
        + b"Rechnername: 'PC-01'\x00Creo 11.0.0.0\x00TEST.PRT\x00"
    neutral = (b"\xe0\x00Sld_NeutPart\x00\xe3\xe3DESCRIPTION\x00\xe23Testwinkel\x00\xf6\x02"
               b"\xe3PTC_UNITS_LENGTH\x00\xe23mm\x00\xf6\x02"
               b"\xe0\nprincipal_sys_units\x00\xf2millimeter Kilogram Sec (mmKs)\x00")
    abschnitte = [("ND:0:PDMTrail_L03:1", b"#ND:0:PDMTrail_L03:1\n" + lzw.packen(psb), len(psb)),
                  ("MdlStatus", b"#MdlStatus\n" + status, len(status)),
                  ("NeuPrtSld", b"#NeuPrtSld\n" + neutral, len(neutral)),
                  ("THMB_IMG_MAIN", b"#THMB_IMG_MAIN\n" + JPG, len(JPG))]
    kopf = ("#UGC:2 PART 2330 1960 803 1 1 15 4200 2024063 00000000 \\\n"
            "#- VERS 0 0 \\\n#- MACH _Windows \\\n#- CMNM 00atest.prt \\\n"
            "#- UOBJ_ID 1796503278 1521641304 1566479010 \\\n#-END_OF_UGC_HEADER\n"
            "#Creo  TM  11.0  (c) 2026 by PTC Inc.  All Rights Reserved. 11.0.0.0\n").encode()
    toc_kopf = b"#UGC_TOC 2 32 81 17".ljust(80, b"#") + b"\n"
    toc_laenge = 81 * (len(abschnitte) + 1)
    pos = len(kopf) + len(toc_kopf) + toc_laenge
    zeilen = []
    for name, daten, unlen in abschnitte:
        zeilen.append(("%s %x %x %x 2330 a 1 0000 0000" % (name, pos, len(daten), unlen)).encode().ljust(80, b"#") + b"\n")
        pos += len(daten)
    zeilen.append(b"NEXT_TOC_ENTRY 0 0 0 2330 1 -1 0000 0000".ljust(80, b"#") + b"\n")
    with open(pfad, "wb") as f:
        f.write(kopf + toc_kopf + b"".join(zeilen) + b"".join(d for _, d, _ in abschnitte))


# ------------------------------------------------------------------ STEP
def step(pfad: str):
    punkte = []
    nr = 10
    for x, y, z in ECKEN:
        punkte.append("#%d=CARTESIAN_POINT('',(%s,%s,%s));\n#%d=VERTEX_POINT('',#%d);\n" % (nr, x, y, z, nr + 1, nr))
        nr += 2
    text = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('Testteil'),'2;1');\n"
            "FILE_NAME('TEST','2026-01-02T03:04:05',('Max Muster'),('Musterfirma'),\n"
            "'SwSTEP 2.0','SolidWorks 2024','');\n"
            "FILE_SCHEMA(('AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF { 1 0 10303 442 1 1 4 }'));\n"
            "ENDSEC;\nDATA;\n#1=PRODUCT('TEST','Testteil \\X2\\00FC\\X0\\ber','',(#2));\n"
            "#3=(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.));\n"
            "#4=MANIFOLD_SOLID_BREP('',#5);\n"
            "#6=MEASURE_REPRESENTATION_ITEM('volume measure',VOLUME_MEASURE(166.6667),#3);\n"
            "#7=PERSON('MM','Muster','Max',$,$,$);\n" + "".join(punkte) + "ENDSEC;\nEND-ISO-10303-21;\n")
    with open(pfad, "w", encoding="latin-1", newline="\n") as f:
        f.write(text)


# ------------------------------------------------------------------ STL
def stl_binaer(pfad: str):
    kopf = b"solid Test COLOR=\x10\x20\x30\xff MATERIAL=".ljust(80, b" ")
    daten = bytearray(kopf + struct.pack("<I", len(FLAECHEN)))
    for a, b, c in FLAECHEN:
        daten += struct.pack("<3f", 0, 0, 0)
        for i in (a, b, c):
            daten += struct.pack("<3f", *ECKEN[i])
        daten += b"\x00\x00"
    with open(pfad, "wb") as f:
        f.write(daten)


def stl_ascii(pfad: str):
    z = ["solid Testkoerper"]
    for a, b, c in FLAECHEN:
        z.append(" facet normal 0 0 0\n  outer loop")
        for i in (a, b, c):
            z.append("   vertex %s %s %s" % ECKEN[i])
        z.append("  endloop\n endfacet")
    z.append("endsolid Testkoerper")
    with open(pfad, "w", newline="\n") as f:
        f.write("\n".join(z) + "\n")


# ------------------------------------------------------------------ 3MF
def dreimf(pfad: str):
    ecken = "".join('<vertex x="%s" y="%s" z="%s"/>' % e for e in ECKEN)
    flaechen = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % f for f in FLAECHEN)
    modell = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="de-DE" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
              'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021">'
              '<metadata name="Title">Testteil</metadata><metadata name="Designer">Max Muster</metadata>'
              '<metadata name="Application">BambuStudio-01.10.00.00</metadata>'
              '<metadata name="CreationDate">2026-01-02</metadata><metadata name="License">CC BY 4.0</metadata>'
              '<resources><object id="1" name="Tetraeder" type="model"><mesh><vertices>%s</vertices>'
              '<triangles>%s</triangles></mesh></object></resources><build><item objectid="1"/></build></model>'
              % (ecken, flaechen))
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/'
            'package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/><Relationship '
            'Target="/Metadata/thumbnail.png" Id="rel1" Type="http://schemas.openxmlformats.org/package/'
            '2006/relationships/metadata/thumbnail"/></Relationships>')
    info = ('<?xml version="1.0" encoding="UTF-8"?><config><header><header_item key="X-BBL-Client-Type" '
            'value="slicer"/><header_item key="X-BBL-Client-Version" value="01.10.00.00"/></header>'
            '<plate><metadata key="printer_model_id" value="C12"/></plate></config>')
    with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types/>')
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", modell)
        z.writestr("Metadata/thumbnail.png", PNG)
        z.writestr("Metadata/slice_info.config", info)
        z.writestr("Metadata/project_settings.config", '{"printer_model": "Bambu Lab P1S", "layer_height": "0.2"}')


# ------------------------------------------------------------------ Fusion 360 (ZIP)
def fusion(pfad: str):
    with zipfile.ZipFile(pfad, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Manifest.dat", '{"author": "Max Muster", "appVersion": "2.0.20000", "created": "2026-01-02"}')
        z.writestr("FusionAssetName[Active]/Previews/vorschau.png", PNG)


# ------------------------------------------------------------------ Parasolid
def parasolid(pfad: str):
    kopf = ("**ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz**************************\n"
            "**PARASOLID !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~0123456789**************************\n"
            "**PART1;\nMC=x86-64;MC_MODEL=Intel64 Family 6;MC_ID=PC-01;OS=Windows NT;OS_RELEASE=10.0;\n"
            "FRU=sdl_parasolid_customer_support;APPL=SOLIDWORKS 2024;SITE=Musterfirma;USER=mmuster;\n"
            "FORMAT=text;GUISE=transmit;KEY=Teil1;FILE=Teil1.x_t;DATE=2-jan-2026;\n"
            "**PART2;\nSCH=SCH_3600181_36001;USFLD_SIZE=0;\n**PART3;\n"
            "**END_OF_HEADER*****************************************************************\n"
            "T51 : TRANSMIT FILE created by modeller version 3600181\n")
    with open(pfad, "w", newline="\n") as f:
        f.write(kopf)


# ------------------------------------------------------------------ NC
def gcode(pfad: str):
    b64 = base64.b64encode(PNG).decode()
    text = ("; generated by PrusaSlicer 2.8.1+win64 on 2026-01-02 at 03:04:05 UTC\n;\n"
            "; thumbnail begin 24x24 %d\n; %s\n; thumbnail end\n;\nG21\nG90\nM104 S215\n"
            "G1 X10 Y10 Z0.2 F1500\nG1 X100 Y80 E2\n; filament_type = PETG\n; printer_model = MK4S\n"
            "; layer_height = 0.2\n" % (len(b64), b64))
    with open(pfad, "w", newline="\n") as f:
        f.write(text)


def cnc(pfad: str):
    text = ("%\nO1001 (TESTTEIL)\n(Fusion 360 CAM 2.0.20000)\n(T1 D=6. CR=0. - FLAT END MILL)\n"
            "(MACHINE)\n(  vendor: Musterwerk)\n(  model: VM-1)\nN10 G90 G94 G17\nN15 G21\nN20 T1 M6\n"
            "S12000 M3\nG0 X-5 Y-5\nZ5\nG1 Z-5 F300\nG1 X50 F1200\nM30\n%\n")
    with open(pfad, "w", newline="\n") as f:
        f.write(text)


# ------------------------------------------------------------------ SOLIDWORKS (Container ab 2015)
def _sw_strom(name: str, roh: bytes) -> bytes:
    k = zlib.compressobj(9, zlib.DEFLATED, -15)
    gepackt = k.compress(roh) + k.flush()
    getauscht = bytes(((c >> 4) | (c << 4)) & 0xFF for c in name.encode())
    return (b"\x14\x00\x06\x00\x08\x00" + struct.pack("<IIIII", 0, 0, len(gepackt), len(roh), len(getauscht))
            + getauscht + gepackt)


def solidworks(pfad: str):
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/">'
            '<dc:creator>Max Muster</dc:creator><dc:lastModifiedBy>mmuster</dc:lastModifiedBy>'
            '<dcterms:created>2026-01-02T03:04:05Z</dcterms:created>'
            '<dcterms:modified>2026-01-03T03:04:05Z</dcterms:modified></cp:coreProperties>')
    info = ('<?xml version="1.0"?><Properties><propertySection name="UserDefinedProperties">'
            '<property name="SW-Author" pid="9"><vt:lpstr xmlns:vt="x">Max Muster</vt:lpstr></property>'
            '<property name="SW_UnitSystem" pid="17"><vt:i4 xmlns:vt="x">3</vt:i4></property>'
            '</propertySection></Properties>')
    custom = ('<?xml version="1.0"?><Properties><propertySection><property name="Werkstoff" pid="2">'
              '<vt:lpwstr xmlns:vt="x">S235</vt:lpwstr></property></propertySection></Properties>')

    def cstr(t):
        return b"\xff\xfe\xff" + bytes([len(t)]) + t.encode("utf-16-le")

    filetime = int((1767323045 + 11644473600) * 10_000_000)
    bio = (b"\xff\xff\x01\x00\r\x00moBiography_c\x01\x00\x00\x00" + struct.pack("<II", 17000, 2023300)
           + struct.pack("<Q", filetime) + cstr("C:\\Users\\mmuster\\AppData\\Local\\Temp\\")
           + cstr("C:\\ProgramData\\SolidWorks\\SOLIDWORKS 2024\\templates\\Part.prtdot"))
    kw = '<?xml version="1.0"?><Keywords Name="Teil1"><Configuration id="0" Name="Standard" Material="S235"/>' \
         '<Feature id="5" Name="Boss-Extrude1" Type="Extrusion"/></Keywords>'
    daten = (b"\xa2\x25\x75\x2e\x00\x00\x00\x04" + _sw_strom("docProps/core.xml", core.encode())
             + _sw_strom("docProps/ISolidWorksInformation.xml", info.encode())
             + _sw_strom("docProps/custom.xml", custom.encode())
             + _sw_strom("_MO_VERSION_17000/Biography", bio)
             + _sw_strom("swXmlContents/KeyWords", b"\x86" + kw.encode())
             + _sw_strom("Contents/eModelLic", b"\x02\x00\x00\x00")
             + _sw_strom("PreviewPNG", PNG))
    with open(pfad, "wb") as f:
        f.write(daten)


# ------------------------------------------------------------------ Rhino
def rhino(pfad: str) -> bool:
    try:
        import rhino3dm
    except ImportError:
        return False
    modell = rhino3dm.File3dm()
    modell.Objects.AddSphere(rhino3dm.Sphere(rhino3dm.Point3d(0, 0, 0), 5))
    ebene = rhino3dm.Layer()
    ebene.Name = "Bauteile"
    modell.Layers.Add(ebene)
    modell.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Millimeters
    modell.ApplicationName = "Testanwendung"
    modell.ApplicationDetails = "Version 8.1.2"
    modell.Strings.SetString("Projekt", "Selbsttest")
    return bool(modell.Write(pfad, 8))


# ------------------------------------------------------------------ Unbekannt
def unbekannt(pfad: str):
    with open(pfad, "wb") as f:
        f.write(os.urandom(512) + "C:\\Users\\mmuster\\Desktop\\geheim.dat".encode("utf-16-le")
                + b"\x00\x00 Educational Edition \x00" + os.urandom(256))


ALLE = [
    ("test.prt.3", creo), ("test.stp", step), ("test_binaer.stl", stl_binaer), ("test_ascii.stl", stl_ascii),
    ("test.3mf", dreimf), ("test.f3d", fusion), ("test.x_t", parasolid), ("test.gcode", gcode),
    ("test.nc", cnc), ("test.sldprt", solidworks), ("test.3dm", rhino), ("test.xyz", unbekannt),
]
