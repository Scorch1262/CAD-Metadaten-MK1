"""SOLIDWORKS (.sldprt, .sldasm, .slddrw und Vorlagen).

Ab SOLIDWORKS 2015 ist die Datei ein eigener Container: jeder Strom beginnt
mit der Marke 14 00 06 00 08 00, danach folgen Pruefwert, gepackte und
entpackte Groesse, Namenslaenge und der Name (Nibbles vertauscht); die Daten
sind Deflate-gepackt. Aeltere Dateien sind OLE-Verbunddateien.
Ausgewertet werden u. a. docProps (Autor, Bearbeiter, Daten), die
Biografie (Bearbeitungssitzungen mit Version und Pfaden), benutzerdefinierte
Eigenschaften, Feature-Liste, Material und das Vorschaubild.
"""
from __future__ import annotations

import datetime as dt
import re
import struct
import xml.etree.ElementTree as ET
import zlib

from ..hilfen import UTC, aus_filetime, aus_unixzeit, dib_zu_bmp, property_sets_in_bericht, zeit_text

MARKE = b"\x14\x00\x06\x00\x08\x00"


def _tausch(b: bytes) -> bytes:
    return bytes(((x >> 4) | (x << 4)) & 0xFF for x in b)


def container_lesen(daten: bytes) -> dict:
    """Alle Stroeme des SOLIDWORKS-Containers (ab 2015)."""
    stroeme = {}
    i = 0
    while True:
        i = daten.find(MARKE, i)
        if i < 0:
            break
        p = i + 6
        if p + 20 > len(daten):
            break
        _pruef, _x, gepackt, entpackt, laenge = struct.unpack_from("<IIIII", daten, p)
        if 0 < laenge < 512 and 0 < gepackt <= len(daten) and entpackt < 512 * 1024 * 1024:
            name = _tausch(daten[p + 20:p + 20 + laenge])
            if all(32 <= c < 127 for c in name):
                start = p + 20 + laenge
                try:
                    roh = zlib.decompressobj(-15).decompress(daten[start:start + gepackt])
                    if len(roh) == entpackt:
                        stroeme.setdefault(name.decode("ascii"), roh)
                        i = start + gepackt
                        continue
                except zlib.error:
                    pass
        i += 6
    return stroeme


def ole_lesen(pfad: str, bericht) -> dict:
    """Stroeme einer aelteren OLE-basierten SOLIDWORKS-Datei."""
    import olefile

    stroeme = {}
    with olefile.OleFileIO(pfad) as ole:
        for eintrag in ole.listdir(streams=True, storages=False):
            name = "/".join(eintrag)
            try:
                if ole.get_size(name) < 64 * 1024 * 1024:
                    stroeme[name] = ole.openstream(eintrag).read()
            except OSError:
                pass
    for name in ("\x05SummaryInformation", "\x05DocumentSummaryInformation"):
        if name in stroeme:
            property_sets_in_bericht(bericht, stroeme[name], "Dokumenteigenschaften (OLE)")
    return stroeme


# ------------------------------------------------------------------ Hilfen
def sw_jahr(intern: int) -> str:
    """Interne Versionsnummer (_MO_VERSION_xxxx) -> Release-Jahr."""
    if intern and intern % 1000 == 0 and 1000 <= intern <= 60000:
        return str(2007 + intern // 1000)
    return ""


def datecode_text(dc: int) -> str:
    jahr, tag = divmod(dc, 1000)
    try:
        datum = dt.date(jahr, 1, 1) + dt.timedelta(days=tag - 1)
        return "%d/%03d (%s)" % (jahr, tag, datum.strftime("%d.%m.%Y"))
    except (ValueError, OverflowError):
        return str(dc)


def cstrings(daten: bytes, mindest: int = 1):
    """SOLIDWORKS-Zeichenketten: FF FE FF, Laenge, UTF-16LE."""
    ergebnis = []
    for m in re.finditer(rb"\xff\xfe\xff", daten):
        p = m.end()
        if p >= len(daten):
            break
        n = daten[p]
        p += 1
        if n == 0xFF and p + 2 <= len(daten):
            n = struct.unpack_from("<H", daten, p)[0]
            p += 2
        if n < mindest or p + 2 * n > len(daten):
            continue
        try:
            t = daten[p:p + 2 * n].decode("utf-16-le")
        except UnicodeDecodeError:
            continue
        if t.isprintable():
            ergebnis.append((m.start(), t))
    return ergebnis


def _xml(daten: bytes):
    i = daten.find(b"<")
    if i < 0:
        return None
    try:
        return ET.fromstring(daten[i:].decode("utf-8", "replace"))
    except ET.ParseError:
        return None


def _lokal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _eigenschaften(root) -> list:
    """<property name=.. pid=..><vt:..>wert</vt:..></property> -> [(name, wert)]"""
    werte = []
    if root is None:
        return werte
    for el in root.iter():
        if _lokal(el.tag) == "property":
            name = el.get("name", "")
            wert = ""
            for kind in el:
                wert = (kind.text or "").strip()
            if name:
                werte.append((name, wert))
    return werte


def _iso_zeit(t: str) -> str:
    try:
        return zeit_text(dt.datetime.fromisoformat(t.replace("Z", "+00:00")))
    except ValueError:
        return t


# ------------------------------------------------------------------ Auswertung
def auswerten(bericht, pfad: str, daten: bytes):
    endung = pfad.lower().rsplit(".", 1)[-1]
    arten = {"sldprt": "Bauteil", "sldasm": "Baugruppe", "slddrw": "Zeichnung",
             "prtdot": "Bauteilvorlage", "asmdot": "Baugruppenvorlage", "drwdot": "Zeichnungsvorlage",
             "sldlfp": "Bibliotheks-Feature", "sldblk": "Block"}
    bericht.format_name = "SOLIDWORKS – %s" % arten.get(endung, "Dokument")
    bericht.format_kurz = "SOLIDWORKS"
    bericht.fakt("Programm", "SOLIDWORKS", "Dateiformat")

    if daten[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        stroeme = ole_lesen(pfad, bericht)
        bericht.abschnitt("SOLIDWORKS-Container").add("Aufbau", "OLE-Verbunddatei (vor SOLIDWORKS 2015)")
    else:
        stroeme = container_lesen(daten)
        bericht.abschnitt("SOLIDWORKS-Container").add("Aufbau", "SOLIDWORKS-Container (ab 2015)")
    c = bericht.abschnitt("SOLIDWORKS-Container")
    c.add("Datenströme", len(stroeme))
    c.add("Namen", ", ".join(sorted(stroeme))[:4000])
    if not stroeme:
        bericht.hinweis("Es wurden keine lesbaren SOLIDWORKS-Datenströme gefunden.")
        return

    # ---------------------------------------------- docProps (Office-Eigenschaften)
    d = bericht.abschnitt("SOLIDWORKS – Dokumenteigenschaften")
    core = _xml(stroeme.get("docProps/core.xml", b""))
    if core is not None:
        namen = {"creator": "Autor", "lastModifiedBy": "Zuletzt gespeichert von", "created": "Erstellt am",
                 "modified": "Zuletzt gespeichert", "title": "Titel", "subject": "Thema",
                 "keywords": "Stichwörter", "description": "Kommentar", "category": "Kategorie",
                 "revision": "Revision", "lastPrinted": "Zuletzt gedruckt"}
        for el in core:
            k = _lokal(el.tag)
            wert = (el.text or "").strip()
            if k in ("created", "modified", "lastPrinted"):
                wert = _iso_zeit(wert)
            d.add(namen.get(k, k), wert)
            if k == "creator":
                bericht.fakt("Ersteller", wert, "docProps/core.xml")
            elif k == "lastModifiedBy":
                bericht.fakt("Zuletzt gespeichert von", wert, "docProps/core.xml")
            elif k == "created":
                bericht.fakt("Erstellt am", wert, "docProps/core.xml")
            elif k == "modified":
                bericht.fakt("Zuletzt gespeichert", wert, "docProps/core.xml")
            elif k == "title":
                bericht.fakt("Titel", wert, "docProps/core.xml")
    app = _xml(stroeme.get("docProps/app.xml", b""))
    if app is not None:
        namen = {"Application": "Anwendung", "AppVersion": "Anwendungsversion (docProps)",
                 "Company": "Firma (docProps)", "TotalTime": "Bearbeitungszeit (docProps)",
                 "Template": "Vorlage (docProps)"}
        for el in app:
            k = _lokal(el.tag)
            if k in namen:
                d.add(namen[k], (el.text or "").strip())

    info = dict(_eigenschaften(_xml(stroeme.get("docProps/ISolidWorksInformation.xml", b""))))
    if info:
        s = bericht.abschnitt("SOLIDWORKS – Systemeigenschaften (SW-…)")
        for k, v in info.items():
            if k.startswith("SW-") or not k.startswith("SW_Units"):
                s.add(k, v)
        e = bericht.abschnitt("SOLIDWORKS – Einheiten-Einstellungen", eingeklappt=True)
        for k, v in info.items():
            if k.startswith("SW_Units") or k == "SW_UnitSystem":
                e.add(k, v)
        bericht.fakt("Ersteller", info.get("SW-Author"), "SW-Author")
        bericht.fakt("Zuletzt gespeichert von", info.get("SW-Last Saved By"), "SW-Last Saved By")
        bericht.fakt("Titel", info.get("SW-Title"), "SW-Title")
        einheit = {"1": "MKS (Meter, Kilogramm, Sekunde)", "2": "CGS (Zentimeter, Gramm, Sekunde)",
                   "3": "MMGS (Millimeter, Gramm, Sekunde)", "4": "IPS (Zoll, Pfund, Sekunde)",
                   "5": "Benutzerdefiniert"}.get(info.get("SW_UnitSystem", ""))
        if einheit:
            bericht.fakt("Einheiten", einheit, "SW_UnitSystem")
        if info.get("SW-Folder Name"):
            d.add("Speicherordner (SW-Folder Name)", info["SW-Folder Name"])

    for name in sorted(stroeme):
        if re.fullmatch(r"docProps/(custom\.xml|Config-\d+-Properties\.xml)", name):
            werte = [(k, v) for k, v in _eigenschaften(_xml(stroeme[name])) if k]
            if werte:
                titel = "Benutzerdefinierte Eigenschaften"
                m = re.match(r"docProps/Config-(\d+)-Properties", name)
                if m:
                    titel += " (Konfiguration %s)" % m.group(1)
                a = bericht.abschnitt(titel)
                for k, v in werte:
                    a.add(k, v if v != "" else "(leer)")
        elif name.startswith("docProps/Config-") and name.endswith("Cutlist-Properties.xml"):
            werte = [(k, v) for k, v in _eigenschaften(_xml(stroeme[name])) if k]
            if werte:
                a = bericht.abschnitt("Zuschnittslisten-Eigenschaften")
                for k, v in werte:
                    a.add(k, v)

    offen = _xml(stroeme.get("docProps/OpenTime.xml", b""))
    if offen is not None:
        o = bericht.abschnitt("SOLIDWORKS – Öffnungsstatistik")
        namen = {"count": "Anzahl Öffnungen", "TotalFileOpenTime": "Ladezeit gesamt (s)",
                 "FileOpenTime": "Letzte Ladezeit", "LWcount": "Öffnungen (vereinfacht)"}
        for el in offen:
            k = _lokal(el.tag)
            if k in namen:
                o.add(namen[k], (el.text or "").strip())

    # ---------------------------------------------- Versionen
    versionen = sorted({int(m.group(1)) for n in stroeme for m in [re.match(r"_MO_VERSION_(\d+)", n)] if m})
    v = bericht.abschnitt("SOLIDWORKS – Version")
    if versionen:
        letzte = versionen[-1]
        v.add("Zuletzt gespeichert mit", "SOLIDWORKS %s (interne Version %d)" % (sw_jahr(letzte), letzte))
        bericht.fakt("Programmversion", "SOLIDWORKS %s" % sw_jahr(letzte), "_MO_VERSION_%d" % letzte)
    for name, roh in stroeme.items():
        if name.endswith("/History") and b"moDateCodeHistory_c" in roh:
            j = roh.find(b"moDateCodeHistory_c") + 19
            try:
                anzahl = struct.unpack_from("<I", roh, j)[0]
                codes = [struct.unpack_from("<I", roh, j + 4 + 4 * k)[0] for k in range(min(anzahl, 50))]
                v.add("Datecodes", ", ".join(datecode_text(x) for x in codes if 1990001 <= x <= 2099366))
            except struct.error:
                pass
            for m in re.finditer(rb"moVersionHistory_c", roh):
                try:
                    zeit = aus_unixzeit(struct.unpack_from("<I", roh, m.end() + 10)[0])
                    if zeit:
                        v.add("Zeitstempel der Versionshistorie", zeit_text(zeit))
                except struct.error:
                    pass
    lic = stroeme.get("Contents/eModelLic", b"")
    if len(lic) >= 4:
        kennung = struct.unpack_from("<I", lic, 0)[0]
        v.add("Lizenzkennung (Contents/eModelLic)", "%d (Bedeutung von SOLIDWORKS nicht dokumentiert)" % kennung)
    for name, roh in stroeme.items():
        if "Educational" in name or "EDU" in name.upper().split("/")[-1][:4]:
            v.add("Hinweis Lizenz", "Strom '%s' deutet auf eine Ausbildungsversion hin" % name)

    # ---------------------------------------------- Biografie (Bearbeitungssitzungen)
    bio = next((roh for n, roh in stroeme.items() if n.endswith("/Biography")), b"")
    pfade_alle = []
    if bio:
        paare = []
        for i in range(0, len(bio) - 8):
            ver, dc = struct.unpack_from("<II", bio, i)
            if ver % 1000 == 0 and 1000 <= ver <= 60000 and 1990001 <= dc <= 2099366 and 1 <= dc % 1000 <= 366:
                paare.append((i, ver, dc))
        zeiten = []
        jetzt = dt.datetime.now(UTC) + dt.timedelta(days=366)
        obergrenze = int((jetzt - dt.datetime(1601, 1, 1, tzinfo=UTC)).total_seconds() * 10_000_000)
        for i in range(0, len(bio) - 8):
            w = struct.unpack_from("<Q", bio, i)[0]
            if 125_000_000_000_000_000 < w < obergrenze:
                zeiten.append((i, aus_filetime(w)))
        texte = cstrings(bio)
        if paare:
            tab = bericht.tabelle("SOLIDWORKS – Biografie (Bearbeitungssitzungen)",
                                  ["Nr.", "Version", "Datecode", "Zeit (Beginn)", "Benutzerkonto", "Details"])
            for k, (pos, ver, dc) in enumerate(paare):
                ende = paare[k + 1][0] if k + 1 < len(paare) else len(bio)
                zs = [z for p, z in zeiten if pos <= p < ende and z]
                ts = [t for p, t in texte if pos <= p < ende]
                konto = ""
                for t in ts:
                    m = re.search(r"[A-Za-z]:\\(?:Users|Dokumente und Einstellungen|Documents and Settings)\\([^\\]+)", t)
                    if m:
                        konto = m.group(1)
                        break
                details = [t for t in ts if t not in ("*",)]
                tab.zeilen.append([str(k + 1), "SOLIDWORKS %s (%d)" % (sw_jahr(ver), ver), datecode_text(dc),
                                   zeit_text(zs[0]) if zs else "", konto, " | ".join(dict.fromkeys(details))[:600]])
            erste = paare[0]
            if tab.zeilen and tab.zeilen[0][4]:
                bericht.fakt("Ersteller", tab.zeilen[0][4], "Biografie, Benutzerkonto der ersten Sitzung")
            v.add("Ursprünglich erstellt mit", "SOLIDWORKS %s (Datecode %s)" % (sw_jahr(erste[1]), datecode_text(erste[2])))
        pfade_alle += [t for p, t in texte]

    # ---------------------------------------------- Weitere Zeichenketten (Pfade, Material, Konfigurationen)
    for name in ("SwDocContentMgr/SwDocContentMgrInfo", "Header2", "Contents/Config-0-ModelHeader"):
        if name in stroeme:
            pfade_alle += [t for p, t in cstrings(stroeme[name])]
    pfade = []
    for t in pfade_alle:
        if re.match(r"^([A-Za-z]:\\|\\\\)", t) and t not in pfade:
            pfade.append(t)
    if pfade:
        tab = bericht.tabelle("SOLIDWORKS – Pfade in der Datei", ["Pfad"])
        for p in pfade[:300]:
            tab.zeilen.append([p])
        konten = []
        for p in pfade:
            m = re.search(r"\\(?:Users|Benutzer|Documents and Settings)\\([^\\]+)", p, re.I)
            if m and m.group(1).lower() not in ("public", "default", "all users") and m.group(1) not in konten:
                konten.append(m.group(1))
        if konten:
            bericht.abschnitt("SOLIDWORKS – Beteiligte").add("Benutzerkonten (aus Pfaden)", ", ".join(konten))
        installationen = sorted({m.group(0) for p in pfade for m in [re.search(r"SOLIDWORKS \d{4}", p, re.I)] if m})
        if installationen:
            bericht.abschnitt("SOLIDWORKS – Beteiligte").add("Installationen (aus Pfaden)", ", ".join(installationen))

    # ---------------------------------------------- Features, Material, Komponenten
    kw = _xml(stroeme.get("swXmlContents/KeyWords", b""))
    if kw is not None:
        tab = bericht.tabelle("SOLIDWORKS – Feature-Baum", ["ID", "Name", "Typ"])
        materialien = []
        for el in kw.iter():
            if _lokal(el.tag) == "Feature":
                tab.zeilen.append([el.get("id", ""), el.get("Name", ""), el.get("Type", "")])
            elif _lokal(el.tag) == "Configuration":
                bericht.abschnitt("SOLIDWORKS – Konfigurationen").add(
                    "Konfiguration %s" % el.get("id", ""), el.get("Name", ""))
                if el.get("Material") and el.get("Material") not in materialien:
                    materialien.append(el.get("Material"))
        if materialien:
            bericht.abschnitt("SOLIDWORKS – Konfigurationen").add("Material", ", ".join(materialien))
        if kw.get("Name"):
            bericht.abschnitt("SOLIDWORKS – Konfigurationen").add("Modellname (intern)", kw.get("Name"))
    komp = _xml(stroeme.get("swXmlContents/COMPINSTANCETREE", b""))
    if komp is not None:
        dateien = [el for el in komp.iter() if _lokal(el.tag) == "swFile"]
        if dateien:
            tab = bericht.tabelle("SOLIDWORKS – Referenzierte Dateien", ["Typ", "Angelegt", "Pfad"])
            for el in dateien:
                zeit = aus_unixzeit(el.get("swCreationTime", "0") or 0)
                tab.zeilen.append([el.get("swDocType", ""), zeit_text(zeit), el.get("swPath", "")])
        refs = [el for el in komp.iter() if _lokal(el.tag) == "swReference"]
        if refs:
            tab = bericht.tabelle("SOLIDWORKS – Komponenten", ["Name", "Konfiguration", "Virtuell", "Unterdrückt", "Ausgeblendet"])
            for el in refs:
                tab.zeilen.append([el.get("swName", ""), el.get("swConfigurationName", ""),
                                   el.get("swIsVirtualComponent", ""), el.get("swSuppressed", ""),
                                   el.get("swHidden", "")])

    # ---------------------------------------------- Vorschaubild
    png = stroeme.get("PreviewPNG", b"")
    if png[:4] == b"\x89PNG":
        bericht.bild("SOLIDWORKS-Vorschau (PNG)", png)
    vorschau = stroeme.get("Preview", b"")
    if not bericht.bilder and vorschau:
        bmp = dib_zu_bmp(vorschau[4:]) or dib_zu_bmp(vorschau)
        if bmp:
            bericht.bild("SOLIDWORKS-Vorschau (Bitmap)", bmp)

    bericht.hinweis("SOLIDWORKS-Versionen werden aus der internen Nummer abgeleitet "
                    "(_MO_VERSION_12000 = SOLIDWORKS 2019; die Zuordnung ist durch Vorlagenpfade in "
                    "Beispieldateien belegt, aber nicht offiziell dokumentiert).")
