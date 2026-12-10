"""Gemeinsame Hilfsfunktionen: Zeiten, Groessen, Textsuche, Property-Sets."""
from __future__ import annotations

import datetime as _dt
import re
import struct

UTC = _dt.timezone.utc


# ---------------------------------------------------------------- Zeiten
def zeit_text(dt: _dt.datetime | None) -> str:
    """Zeit als 'TT.MM.JJJJ HH:MM:SS' in Ortszeit, mit UTC-Versatz."""
    if dt is None:
        return ""
    if dt.tzinfo is None:
        return dt.strftime("%d.%m.%Y %H:%M:%S")
    lokal = dt.astimezone()
    versatz = lokal.strftime("%z")
    versatz = versatz[:3] + ":" + versatz[3:] if versatz else ""
    return lokal.strftime("%d.%m.%Y %H:%M:%S") + (" (UTC%s)" % versatz if versatz else "")


def aus_unixzeit(sekunden) -> _dt.datetime | None:
    try:
        s = float(sekunden)
        if s <= 0 or s > 4102444800:  # nach 2100 -> sicher kein Datum
            return None
        return _dt.datetime.fromtimestamp(s, UTC)
    except (OverflowError, OSError, ValueError, TypeError):
        return None


def aus_filetime(wert: int) -> _dt.datetime | None:
    """Windows-FILETIME (100-ns seit 1601) nach datetime."""
    try:
        if not wert or wert < 0:
            return None
        return _dt.datetime(1601, 1, 1, tzinfo=UTC) + _dt.timedelta(microseconds=wert // 10)
    except (OverflowError, ValueError):
        return None


def groesse_text(n: int) -> str:
    einheiten = ["Byte", "KB", "MB", "GB", "TB"]
    wert = float(n)
    for e in einheiten:
        if wert < 1024 or e == einheiten[-1]:
            if e == "Byte":
                return "%d Byte" % n
            return ("%.2f %s" % (wert, e)).replace(".", ",") + " (%s Byte)" % format(n, ",").replace(",", ".")
        wert /= 1024
    return str(n)


def zahl(wert, stellen: int = 3) -> str:
    """Zahl mit deutschem Dezimalkomma."""
    try:
        w = float(wert)
    except (TypeError, ValueError):
        return str(wert)
    if abs(w) < 0.5 * 10 ** -stellen:
        w = 0.0
    if w == int(w) and abs(w) < 1e15:
        return format(int(w), ",").replace(",", ".")
    t = ("%." + str(stellen) + "f") % w
    vor, _, nach = t.partition(".")
    neg = vor.startswith("-")
    vor = format(int(vor.lstrip("-") or "0"), ",").replace(",", ".")
    nach = nach.rstrip("0")
    return ("-" if neg else "") + vor + ("," + nach if nach else "")


# ---------------------------------------------------------------- Textsuche
_ASCII = re.compile(rb"[\x20-\x7e]{%d,}")
_UTF16 = re.compile(rb"(?:[\x20-\x7e]\x00){%d,}")
UTF8_LAUF = re.compile(
    rb"(?:[\x20-\x7e]|[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2}|[\xf0-\xf4][\x80-\xbf]{3})+"
)


def ascii_texte(daten: bytes, mindest: int = 6):
    rx = re.compile(_ASCII.pattern % mindest)
    for m in rx.finditer(daten):
        yield m.group().decode("ascii", "replace")


def utf16_texte(daten: bytes, mindest: int = 6):
    rx = re.compile(_UTF16.pattern % mindest)
    for m in rx.finditer(daten):
        yield m.group().decode("utf-16-le", "replace")


def utf8_texte(daten: bytes, mindest: int = 3):
    for m in UTF8_LAUF.finditer(daten):
        if len(m.group()) >= mindest:
            yield m.start(), m.group().decode("utf-8", "replace")


def ist_lesbar(text: str, anteil: float = 0.85) -> bool:
    if not text:
        return False
    gut = sum(1 for c in text if c.isprintable() or c in "\r\n\t")
    return gut / len(text) >= anteil


# ---------------------------------------------------------------- Bilder in Datenbloecken
def bilder_suchen(daten: bytes, maximal: int = 4):
    """Findet eingebettete PNG- und JPEG-Bilder in einem Datenblock."""
    gefunden = []
    pos = 0
    while len(gefunden) < maximal:
        i = daten.find(b"\x89PNG\r\n\x1a\n", pos)
        if i < 0:
            break
        j = daten.find(b"IEND", i)
        if j < 0:
            break
        gefunden.append(daten[i:j + 8])
        pos = j + 8
    pos = 0
    while len(gefunden) < maximal:
        i = daten.find(b"\xff\xd8\xff", pos)
        if i < 0:
            break
        j = daten.find(b"\xff\xd9", i + 3)
        if j < 0:
            break
        if j - i > 200:
            gefunden.append(daten[i:j + 2])
        pos = j + 2
    return gefunden


def dib_zu_bmp(dib: bytes) -> bytes:
    """Windows-DIB (ohne Dateikopf) in eine BMP-Datei umwandeln."""
    if len(dib) < 40:
        return b""
    kopf = struct.unpack_from("<I", dib, 0)[0]
    if kopf not in (40, 52, 56, 108, 124):
        return b""
    bitanzahl = struct.unpack_from("<H", dib, 14)[0]
    farben = struct.unpack_from("<I", dib, 32)[0]
    if bitanzahl <= 8 and farben == 0:
        farben = 1 << bitanzahl
    versatz = 14 + kopf + farben * 4
    return b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, versatz) + dib


# ---------------------------------------------------------------- OLE-Property-Sets
FMTID_SUMMARY = bytes.fromhex("e0859ff2f94f6810ab9108002b27b3d9")
FMTID_DOCSUMMARY = bytes.fromhex("02d5cdd59c2e1b10939708002b2cf9ae")
FMTID_BENUTZER = bytes.fromhex("05d5cdd59c2e1b10939708002b2cf9ae")

SUMMARY_NAMEN = {
    2: "Titel", 3: "Thema", 4: "Autor", 5: "Stichwörter", 6: "Kommentar",
    7: "Vorlage", 8: "Zuletzt gespeichert von", 9: "Revisionsnummer",
    10: "Bearbeitungszeit", 11: "Zuletzt gedruckt", 12: "Erstellt am",
    13: "Zuletzt gespeichert", 14: "Seitenzahl", 15: "Wortzahl",
    16: "Zeichenzahl", 18: "Erstellende Anwendung", 19: "Sicherheit",
}
DOCSUMMARY_NAMEN = {
    2: "Kategorie", 3: "Präsentationsformat", 14: "Manager", 15: "Firma",
    26: "Inhaltstyp", 27: "Inhaltsstatus", 28: "Sprache", 29: "Dokumentversion",
}


def _vt_wert(daten: bytes, pos: int, codepage: int):
    vt = struct.unpack_from("<H", daten, pos)[0]
    p = pos + 4
    if vt == 0x1E:  # LPSTR
        n = struct.unpack_from("<I", daten, p)[0]
        roh = daten[p + 4:p + 4 + n].split(b"\x00")[0]
        cp = {65001: "utf-8", 1252: "cp1252", 1200: "utf-16-le"}.get(codepage, "cp1252")
        try:
            return roh.decode(cp, "replace")
        except LookupError:
            return roh.decode("cp1252", "replace")
    if vt == 0x1F:  # LPWSTR
        n = struct.unpack_from("<I", daten, p)[0]
        return daten[p + 4:p + 4 + n * 2].decode("utf-16-le", "replace").split("\x00")[0]
    if vt == 0x40:  # FILETIME
        lo, hi = struct.unpack_from("<II", daten, p)
        wert = (hi << 32) | lo
        return aus_filetime(wert)
    if vt == 0x03:
        return struct.unpack_from("<i", daten, p)[0]
    if vt == 0x02:
        return struct.unpack_from("<h", daten, p)[0]
    if vt == 0x0B:
        return bool(struct.unpack_from("<H", daten, p)[0])
    if vt == 0x05:
        return struct.unpack_from("<d", daten, p)[0]
    if vt == 0x13:
        return struct.unpack_from("<I", daten, p)[0]
    return None


def property_set_lesen(daten: bytes) -> list:
    """Liest einen OLE-Property-Set-Strom (SummaryInformation u. a.).
    Ergebnis: Liste von (fmtid, {id: wert}, {id: name})."""
    ergebnis = []
    try:
        if len(daten) < 48 or daten[:2] != b"\xfe\xff":
            return ergebnis
        anzahl = struct.unpack_from("<I", daten, 24)[0]
        for k in range(min(anzahl, 4)):
            fmtid = daten[28 + k * 20:44 + k * 20]
            versatz = struct.unpack_from("<I", daten, 44 + k * 20)[0]
            groesse, n = struct.unpack_from("<II", daten, versatz)
            eintraege = []
            for i in range(min(n, 2000)):
                pid, pv = struct.unpack_from("<II", daten, versatz + 8 + i * 8)
                eintraege.append((pid, versatz + pv))
            codepage = 1252
            for pid, pos in eintraege:
                if pid == 1:
                    codepage = struct.unpack_from("<H", daten, pos + 4)[0]
            werte, namen = {}, {}
            for pid, pos in eintraege:
                if pid == 0:  # Woerterbuch (Namen benutzerdefinierter Eigenschaften)
                    m = struct.unpack_from("<I", daten, pos)[0]
                    p = pos + 4
                    for _ in range(min(m, 2000)):
                        nid, laenge = struct.unpack_from("<II", daten, p)
                        p += 8
                        if codepage == 1200:
                            name = daten[p:p + laenge * 2].decode("utf-16-le", "replace")
                            p += laenge * 2
                            p += (4 - p % 4) % 4
                        else:
                            name = daten[p:p + laenge].decode("cp1252", "replace")
                            p += laenge
                        namen[nid] = name.rstrip("\x00")
                    continue
                if pid == 1:
                    continue
                try:
                    werte[pid] = _vt_wert(daten, pos, codepage)
                except struct.error:
                    pass
            ergebnis.append((fmtid, werte, namen))
    except struct.error:
        pass
    return ergebnis


def property_sets_in_bericht(bericht, daten: bytes, titel: str):
    """Wertet einen Property-Set-Strom aus und uebertraegt Kernangaben."""
    for fmtid, werte, namen in property_set_lesen(daten):
        if fmtid == FMTID_SUMMARY:
            a = bericht.abschnitt(titel)
            for pid, wert in sorted(werte.items()):
                name = SUMMARY_NAMEN.get(pid, "Eigenschaft %d" % pid)
                if isinstance(wert, _dt.datetime):
                    if pid == 10:  # Bearbeitungszeit ist eine Dauer
                        continue
                    wert = zeit_text(wert)
                a.add(name, wert)
            bericht.fakt("Ersteller", werte.get(4), titel)
            bericht.fakt("Zuletzt gespeichert von", werte.get(8), titel)
            bericht.fakt("Titel", werte.get(2), titel)
            bericht.fakt("Programm", werte.get(18), titel)
            if isinstance(werte.get(12), _dt.datetime):
                bericht.fakt("Erstellt am", zeit_text(werte[12]), titel)
            if isinstance(werte.get(13), _dt.datetime):
                bericht.fakt("Zuletzt gespeichert", zeit_text(werte[13]), titel)
        elif fmtid == FMTID_DOCSUMMARY:
            a = bericht.abschnitt(titel)
            for pid, wert in sorted(werte.items()):
                if pid in DOCSUMMARY_NAMEN:
                    a.add(DOCSUMMARY_NAMEN[pid], wert)
            bericht.fakt("Organisation", werte.get(15), titel)
        elif fmtid == FMTID_BENUTZER or namen:
            a = bericht.abschnitt("Benutzerdefinierte Eigenschaften")
            for pid, wert in sorted(werte.items()):
                if isinstance(wert, _dt.datetime):
                    wert = zeit_text(wert)
                a.add(namen.get(pid, "Eigenschaft %d" % pid), wert)
