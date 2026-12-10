"""PTC Creo Parametric / Pro/ENGINEER (.prt, .asm, .drw, ... auch mit .N-Endung).

Aufbau einer Creo-Datei:
  * Textkopf "#UGC:2 PART ..." mit Zeilen "#- KEY wert" und einer Copyright-Zeile
    mit der Programmversion
  * Inhaltsverzeichnisse "#UGC_TOC" mit Abschnittsname, Versatz, Laengen
  * Abschnitte "#Name\\n...", teils mit Unix-compress (LZW) gepackt
Ausgewertet werden u. a. der Speicherverlauf (PDMTrail), das Aenderungs-
protokoll (MdlStatus), Parameter, Einheiten und das Vorschaubild.
"""
from __future__ import annotations

import datetime as dt
import re

from .. import lzw
from ..hilfen import UTC, UTF8_LAUF, aus_unixzeit, zeit_text

KENNUNG = b"#UGC"

TYPEN = {
    "PART": "Bauteil", "ASSEMBLY": "Baugruppe", "DRAWING": "Zeichnung",
    "LAYOUT": "Layout", "FORMAT": "Zeichnungsformat", "SECTION": "Skizze",
    "MANUFACTURE": "Fertigung", "DIAGRAM": "Schema", "MARKUP": "Markup",
    "REPORT": "Bericht",
}

_TOC_ZEILE = re.compile(
    rb"^([^\s#]+) ([0-9a-f]+) ([0-9a-f]+) ([0-9a-f]+) (\d+) ([0-9a-f]+) (-?\d+)", re.M)
_FELDNAME = re.compile(r"^[a-z_][a-z0-9_]*(\([^)]*\))?(\[\d+\])?$")
_VERSION = re.compile(r"(Version\s+[A-Z]-\d+-\d+|Creo(?: Parametric)?\s+\d+(?:\.\d+)+|"
                      r"Pro/ENGINEER[^\x00]{0,40}|Wildfire\s*\d+(?:\.\d+)*)")
_RECHNER = re.compile(r"(Hostname|Rechnername|Computername|Nom d'h\S+|Host)\s*:\s*'([^']*)'")
_MODELL = re.compile(r"([A-Za-z0-9_\-\.\$]+\.(?:PRT|ASM|DRW|FRM|LAY|MFG|SEC|DGM|MRK|NOT|prt|asm|drw|frm|lay|mfg|sec))\b")


# ------------------------------------------------------------------ Token-Kodierung
def _int(buf: bytes, i: int):
    """Liest eine Zahl in Creos kompakter Kodierung. Rueckgabe (wert, neues_i)."""
    b = buf[i]
    if b < 0x80:
        return b, i + 1
    if b < 0xC0:
        return ((b & 0x3F) << 8) | buf[i + 1], i + 2
    if b < 0xE0:
        return ((b & 0x1F) << 16) | (buf[i + 1] << 8) | buf[i + 2], i + 3
    if b == 0xEB:
        return int.from_bytes(buf[i + 1:i + 5], "big", signed=True), i + 5
    if b == 0xF5:  # Vorsatz-Kennung, eigentlicher Wert folgt
        return _int(buf, i + 1)
    if b == 0xF6:
        return -1, i + 1
    return None, i + 1


def psb_lesen(sec: bytes):
    """Liest die Listen 'int_har' und 'string_xar' eines PSB-Abschnitts."""
    zahlen, texte = [], []
    i = sec.find(b"int_har\x00")
    if i >= 0:
        i += 8
        if sec[i] == 0xF8:
            anzahl, i = _int(sec, i + 1)
            for _ in range(anzahl or 0):
                if i >= len(sec):
                    break
                wert, i = _int(sec, i)
                zahlen.append(wert)
    j = sec.find(b"string_xar\x00")
    if j >= 0:
        j += 11
        if sec[j] == 0xF8:
            anzahl, j = _int(sec, j + 1)
            for _ in range(anzahl or 0):
                k = sec.find(b"\x00", j)
                if k < 0:
                    break
                texte.append(sec[j:k].decode("utf-8", "replace"))
                j = k + 1
    return zahlen, texte


# ------------------------------------------------------------------ Datei zerlegen
def _kopf(daten: bytes):
    kopf = {}
    ende = daten.find(b"#-END_OF_UGC_HEADER")
    block = daten[:ende if ende > 0 else 2048].decode("latin-1")
    zeilen = block.splitlines()
    if zeilen:
        teile = zeilen[0].rstrip("\\ ").split()
        kopf["_erste"] = teile
    for z in zeilen[1:]:
        z = z.rstrip("\\ ").rstrip()
        if z.startswith("#- "):
            teile = z[3:].split(None, 1)
            if teile:
                kopf[teile[0]] = teile[1].strip() if len(teile) > 1 else ""
    # Copyright-Zeile mit der Programmversion
    rest = daten[ende:ende + 600].decode("latin-1") if ende > 0 else ""
    for z in rest.splitlines()[1:3]:
        if z.startswith("#") and ("TM" in z or "(c)" in z.lower()):
            kopf["_programm"] = z.lstrip("#").strip()
            break
    return kopf


def _abschnitte(daten: bytes, basis: int) -> dict:
    """Alle Abschnitte laut Inhaltsverzeichnis, entpackt."""
    roh = {}
    for m in re.finditer(rb"#UGC_TOC[^\n]*\n", daten):
        block = daten[m.end():m.end() + 81 * 200]
        for z in _TOC_ZEILE.finditer(block):
            name = z.group(1).decode("latin-1")
            if name == "NEXT_TOC_ENTRY":
                continue
            start = int(z.group(2), 16) + basis
            laenge = int(z.group(3), 16)
            roh[name] = daten[start:start + laenge]
            if not block[z.end():z.end() + 81].strip(b"#\n "):
                break
    ergebnis = {}
    for name, stueck in roh.items():
        nl = stueck.find(b"\n")
        inhalt = stueck[nl + 1:] if stueck.startswith(b"#") and 0 <= nl < 120 else stueck
        if inhalt[:2] == lzw.MAGIC:
            try:
                inhalt = lzw.entpacken(inhalt)
            except ValueError:
                inhalt = b""
        ergebnis[name] = inhalt
    if not ergebnis:  # Notweg: Abschnittsmarken direkt suchen
        marken = list(re.finditer(rb"\n#([A-Za-z][\w:#]{2,40})\n", daten))
        for k, m in enumerate(marken):
            ende = marken[k + 1].start() if k + 1 < len(marken) else len(daten)
            inhalt = daten[m.end():ende]
            if inhalt[:2] == lzw.MAGIC:
                try:
                    inhalt = lzw.entpacken(inhalt)
                except ValueError:
                    inhalt = b""
            ergebnis[m.group(1).decode("latin-1")] = inhalt
    return ergebnis


# ------------------------------------------------------------------ PDM-Spur
def _pdm_spur(sec: bytes):
    zahlen, texte = psb_lesen(sec)
    if not zahlen or not texte:
        return []
    idx = {}
    for i, t in enumerate(texte):
        idx.setdefault(t, i)
    eintraege = []
    aktuell = None
    schluessel = {"Time", "RevString", "UserName", "Comment", "Action",
                  "Name", "ApplicationInstanceId", "StoredInMTM", "OwnerIdx", "LastSaveIdx"}
    k_start = idx.get("ApplicationId")
    rueck = {v: k for k, v in idx.items() if k in schluessel}
    i = 0
    while i < len(zahlen):
        t = zahlen[i]
        if t == k_start:
            aktuell = {}
            eintraege.append(aktuell)
            i += 1
            continue
        if aktuell is not None and t in rueck and i + 1 < len(zahlen):
            wert = zahlen[i + 1]
            name = rueck[t]
            if name in ("RevString", "UserName", "Comment"):
                wert = texte[wert] if isinstance(wert, int) and 0 <= wert < len(texte) else ""
            aktuell.setdefault(name, wert)
            i += 2
            continue
        i += 1
    return [e for e in eintraege if "Time" in e]


# ------------------------------------------------------------------ Aenderungsprotokoll
def _zeit_ab(sec: bytes, p: int):
    """Liest sechs Zahlen (sec, min, std, tag, monat, jahr-1900) ab p."""
    werte = []
    try:
        for _ in range(6):
            w, p = _int(sec, p)
            if w is None:
                return None, p
            werte.append(w)
    except IndexError:
        return None, p
    s, mi, h, tag, mon, jahr = werte
    if not (0 <= s < 61 and 0 <= mi < 60 and 0 <= h < 24 and 1 <= tag <= 31
            and 0 <= mon < 12 and 70 <= jahr <= 300):
        return None, p
    try:
        return dt.datetime(1900 + jahr, mon + 1, tag, h, mi, min(s, 59), tzinfo=UTC), p
    except ValueError:
        return None, p


def _text_davor(sec: bytes, ende: int) -> str:
    fenster = sec[max(0, ende - 96):ende]
    m = None
    for m in UTF8_LAUF.finditer(fenster):
        pass
    if m and m.end() == len(fenster):
        t = m.group().decode("utf-8", "replace")
        return t
    return ""


def _protokoll(sec: bytes):
    """Sucht Eintraege 'Benutzer + Zeitstempel' im Abschnitt MdlStatus."""
    funde = []
    # erster Eintrag mit ausgeschriebenen Feldnamen
    m = re.search(rb"user_name\x00([^\x00]{1,64})\x00.{0,40}?tm_sec\x00", sec, re.S)
    if m:
        werte = []
        p = m.end()
        for feld in (b"", b"tm_min\x00", b"tm_hour\x00", b"tm_mday\x00", b"tm_mon\x00", b"tm_year\x00"):
            if feld:
                q = sec.find(feld, p, p + 40)
                if q < 0:
                    werte = []
                    break
                p = q + len(feld)
            w, p = _int(sec, p)
            werte.append(w)
        if len(werte) == 6:
            s, mi, h, tag, mon, jahr = werte
            try:
                zeit = dt.datetime(1900 + jahr, mon + 1, tag, h, mi, s, tzinfo=UTC)
                funde.append((m.start(), p, m.group(1).decode("utf-8", "replace"), zeit))
            except (ValueError, TypeError):
                pass
    # kompakte Eintraege: Benutzer\0 E2 sek min std tag mon jahr
    for m in re.finditer(rb"\x00\xe2", sec):
        zeit, p = _zeit_ab(sec, m.end())
        if not zeit:
            continue
        benutzer = _text_davor(sec, m.start()).strip()
        if not benutzer or len(benutzer) > 64 or not re.search(r"[A-Za-zÄÖÜäöüß]", benutzer):
            continue
        if _FELDNAME.match(benutzer):
            continue
        funde.append((m.start() - len(benutzer.encode("utf-8")), p, benutzer, zeit))
    funde.sort()
    eintraege = []
    for k, (start, p, benutzer, zeit) in enumerate(funde):
        ende = funde[k + 1][0] if k + 1 < len(funde) else len(sec)
        objekt = ""
        m = UTF8_LAUF.match(sec, p)
        if m and sec[m.end():m.end() + 1] == b"\x00":
            objekt = m.group().decode("utf-8", "replace")
        texte = []
        for t in UTF8_LAUF.finditer(sec, p, ende):
            s = t.group().decode("utf-8", "replace").strip()
            if len(s) >= 2 and not _FELDNAME.match(s):
                texte.append(s)
        eintraege.append({"zeit": zeit, "benutzer": benutzer, "objekt": objekt, "texte": texte})
    return eintraege


def _speichervorgang(e):
    """Erkennt in einem Protokolleintrag einen Speichervorgang."""
    rechner = version = ""
    modelle = []
    revision = ""
    for t in e["texte"]:
        m = _RECHNER.search(t)
        if m and not rechner:
            rechner = m.group(2)
            continue
        m = _VERSION.search(t)
        if m and not version:
            version = m.group(1)
            continue
        for mm in _MODELL.finditer(t):
            if mm.group(1) not in modelle:
                modelle.append(mm.group(1))
        if not revision and re.fullmatch(r"\D?(\d{2,5})", t) and not rechner:
            revision = re.sub(r"\D", "", t)
    if not (rechner or version):
        return None
    # Namen mit vorangestelltem Steuerzeichen (z. B. '(VORLAGE.PRT') bereinigen
    sauber = []
    for name in modelle:
        if any(name != n and name.endswith(n) for n in modelle):
            continue
        sauber.append(name)
    return {"rechner": rechner, "version": version, "modelle": sauber, "revision": revision}


# ------------------------------------------------------------------ Parameter
_PARAM_KOMPAKT = re.compile(rb"\xe3([A-Z][A-Z0-9_]{1,63})\x00\xe2\x33([^\x00]{0,255})\x00")
_PARAM_LANG = re.compile(
    rb"name\x00([A-Z][A-Z0-9_]{1,63})\x00\xe0\x00value\x00\xe2\xe0\x01type\x00\x33"
    rb"\xe0\nvalue\(s_val\)\x00([^\x00]{0,255})\x00")


def _parameter(daten: bytes) -> dict:
    werte = {}
    for rx in (_PARAM_LANG, _PARAM_KOMPAKT):
        for m in rx.finditer(daten):
            name = m.group(1).decode("latin-1")
            wert = m.group(2).decode("utf-8", "replace")
            wert = "".join(c for c in wert if c.isprintable() and c != "\ufffd").strip()
            werte.setdefault(name, wert)
    return werte


# ------------------------------------------------------------------ Auswertung
def auswerten(bericht, pfad: str, daten: bytes):
    kopf = _kopf(daten)
    erste = kopf.get("_erste", [])
    typ = erste[1] if len(erste) > 1 else ""
    bericht.format_name = "PTC Creo Parametric – %s" % TYPEN.get(typ, typ.title() or "Modell")
    bericht.format_kurz = "Creo"

    a = bericht.abschnitt("Creo-Dateikopf")
    a.add("Modelltyp", "%s (%s)" % (TYPEN.get(typ, typ), typ) if typ else "")
    programm = kopf.get("_programm", "")
    if programm:
        a.add("Copyright-Zeile", re.sub(r"\s+", " ", programm))
    version_voll = ""
    m = re.search(r"(\d+\.\d+\.\d+\.\d+)\s*$", programm)
    if m:
        version_voll = m.group(1)
    m2 = re.match(r"(.+?)\s+TM\s+(\S+)", programm)
    produkt = (m2.group(1).strip() if m2 else "") or "Creo"
    if produkt.lower().startswith("creo"):
        produkt = "PTC Creo Parametric"
    datecode = erste[9] if len(erste) > 9 and erste[9].isdigit() else ""
    if len(erste) > 7:
        a.add("Dateiversion (Speicherzähler)", erste[7])
    a.add("Build-Datecode", datecode)
    a.add("Programmversion", version_voll or (m2.group(2) if m2 else ""))
    a.add("Plattform (MACH)", kopf.get("MACH", "").lstrip("_"))
    a.add("Interner Name (CMNM)", kopf.get("CMNM", "")[3:] if kopf.get("CMNM", "").startswith("00") else kopf.get("CMNM", ""))
    uobj = kopf.get("UOBJ_ID", "").split()
    if len(uobj) == 3 and all(x.lstrip("-").isdigit() for x in uobj):
        entstehung = aus_unixzeit(int(uobj[0]))
        a.add("Objekt-ID (UOBJ_ID)", " ".join(uobj))
        if entstehung:
            a.add("Entstehung des Objekts (aus UOBJ_ID)", zeit_text(entstehung))
        a.add("Host-ID (aus UOBJ_ID)", "%08X" % (int(uobj[2]) & 0xFFFFFFFF))
    for k in ("VERS", "REVS", "RELL", "HOST", "LINK", "DBID"):
        if kopf.get(k, "").strip(" 0,"):
            a.add("Kopf %s" % k, kopf[k])

    bericht.fakt("Programm", produkt, "Creo-Dateikopf")
    if version_voll or datecode:
        bericht.fakt("Programmversion", (version_voll + (" (Datecode %s)" % datecode if datecode else "")).strip(),
                     "Creo-Dateikopf")
    if kopf.get("MACH"):
        bericht.fakt("Betriebssystem", kopf["MACH"].lstrip("_"), "Creo-Dateikopf")

    basis = int(erste[-1], 16) if erste and re.fullmatch(r"[0-9a-fA-F]{6,10}", erste[-1]) else 0
    abschnitte = _abschnitte(daten, basis)
    if abschnitte:
        t = bericht.abschnitt("Creo-Abschnitte", eingeklappt=True)
        t.add("Anzahl", len(abschnitte))
        t.add("Namen", ", ".join(abschnitte.keys()))

    # Modellname aus dem Modellkopf
    for name, sec in abschnitte.items():
        if name.startswith("ND:0:Model"):
            zahlen, texte = psb_lesen(sec)
            for k in ("Name", "Type"):
                if k in texte and texte.index(k) + 1 < len(texte):
                    wert = texte[texte.index(k) + 1]
                    a.add("Modellname" if k == "Name" else "Modellart", wert)

    # Speicherverlauf aus der PDM-Spur
    pdm = []
    for name, sec in abschnitte.items():
        if "PDMTrail" in name:
            pdm = _pdm_spur(sec)
    if pdm:
        tab = bericht.tabelle("Creo – Speicherverlauf (PDM-Spur)",
                              ["Zeit", "Benutzer", "Rechner / Kommentar", "Revision", "Aktion (Code)"])
        for e in pdm:
            zeit = aus_unixzeit(e.get("Time"))
            tab.zeilen.append([zeit_text(zeit), e.get("UserName", ""), e.get("Comment", ""),
                               e.get("RevString", ""), str(e.get("Action", ""))])

    # Aenderungsprotokoll
    status = abschnitte.get("MdlStatus", b"")
    protokoll = _protokoll(status) if status else []
    speichern = []
    objekte = []
    for e in protokoll:
        sv = _speichervorgang(e)
        if sv:
            speichern.append((e, sv))
        elif e["objekt"] and not _FELDNAME.match(e["objekt"]):
            objekte.append(e)
    if speichern:
        tab = bericht.tabelle("Creo – Speichervorgänge (Modellstatus)",
                              ["Zeit", "Benutzer", "Rechner", "Programmversion", "Modell(e)", "Revision"])
        for e, sv in speichern:
            zeile = [zeit_text(e["zeit"]), e["benutzer"], sv["rechner"], sv["version"],
                     " → ".join(sv["modelle"]), sv["revision"]]
            if not tab.zeilen or tab.zeilen[-1] != zeile:
                tab.zeilen.append(zeile)
    if objekte:
        tab = bericht.tabelle("Creo – Änderungsprotokoll (Features und Objekte)",
                              ["Zeit", "Benutzer", "Objekt"])
        letzte = None
        for e in objekte:
            zeile = [zeit_text(e["zeit"]), e["benutzer"], e["objekt"]]
            if zeile != letzte:
                tab.zeilen.append(zeile)
            letzte = zeile

    # Kernangaben aus den Verlaeufen ableiten
    eigener = (kopf.get("CMNM", "")[3:] or "").upper()
    erstellung = None
    for e, sv in speichern:
        if any(mm.upper() == eigener for mm in sv["modelle"]):
            erstellung = (e, sv)
            break
    vorlagen = []
    for e, sv in speichern:
        for mm in sv["modelle"]:
            if mm.upper() != eigener and mm not in vorlagen:
                vorlagen.append(mm)
    if vorlagen:
        a.add("Vorlage / frühere Modellnamen", ", ".join(vorlagen))
    if erstellung:
        e, sv = erstellung
        bericht.fakt("Ersteller", e["benutzer"], "Creo-Modellstatus")
        bericht.fakt("Erstellt am", zeit_text(e["zeit"]), "Creo-Modellstatus")
    elif pdm:
        bericht.fakt("Ersteller", pdm[0].get("UserName"), "Creo-PDM-Spur")
    if speichern:
        e, sv = speichern[-1]
        bericht.fakt("Zuletzt gespeichert von", e["benutzer"], "Creo-Modellstatus")
        bericht.fakt("Zuletzt gespeichert", zeit_text(e["zeit"]), "Creo-Modellstatus")
        bericht.fakt("Rechner", sv["rechner"], "Creo-Modellstatus")
        if sv["version"] and "Programmversion" not in bericht.fakten:
            bericht.fakt("Programmversion", sv["version"], "Creo-Modellstatus")
    elif pdm:
        bericht.fakt("Zuletzt gespeichert von", pdm[-1].get("UserName"), "Creo-PDM-Spur")
        bericht.fakt("Zuletzt gespeichert", zeit_text(aus_unixzeit(pdm[-1].get("Time"))), "Creo-PDM-Spur")
        m = _RECHNER.search(pdm[-1].get("Comment", ""))
        if m:
            bericht.fakt("Rechner", m.group(2), "Creo-PDM-Spur")
    alle_benutzer = []
    alle_rechner = []
    for e in pdm:
        if e.get("UserName") and e["UserName"] not in alle_benutzer:
            alle_benutzer.append(e["UserName"])
        m = _RECHNER.search(e.get("Comment", ""))
        if m and m.group(2) not in alle_rechner:
            alle_rechner.append(m.group(2))
    for e, sv in speichern:
        if e["benutzer"] not in alle_benutzer:
            alle_benutzer.append(e["benutzer"])
        if sv["rechner"] and sv["rechner"] not in alle_rechner:
            alle_rechner.append(sv["rechner"])
    v = bericht.abschnitt("Creo – Beteiligte")
    v.add("Benutzer im Verlauf", ", ".join(alle_benutzer))
    v.add("Rechner im Verlauf", ", ".join(alle_rechner))
    versionen = []
    for e, sv in speichern:
        if sv["version"] and sv["version"] not in versionen:
            versionen.append(sv["version"])
    v.add("Programmversionen im Verlauf", ", ".join(versionen))
    if objekte:
        v.add("Einträge im Änderungsprotokoll", len(objekte))

    # Parameter, Material, Einheiten
    unkomprimiert = b"".join(s for n, s in abschnitte.items()) or daten
    params = _parameter(unkomprimiert)
    if params:
        p = bericht.abschnitt("Creo – Parameter")
        for name, wert in params.items():
            if name.startswith("PTC_UNITS_"):
                continue
            if name in ("PTC_MASTER_MATERIAL", "PTC_ASSIGNED_MATERIAL") and wert in ("PTC_SYSTEM_MTRL_PROPS", "PTC_MASTER_MATERIAL"):
                wert = "%s (kein Material zugewiesen)" % wert
            p.add(name, wert if wert != "" else "(leer)")
        if params.get("DESCRIPTION"):
            bericht.fakt("Titel", params["DESCRIPTION"], "Creo-Parameter DESCRIPTION")
        if params.get("MODELED_BY"):
            bericht.fakt("Ersteller", params["MODELED_BY"], "Creo-Parameter MODELED_BY")
        einheiten = {k[10:].title(): v for k, v in params.items() if k.startswith("PTC_UNITS_") and v}
        if einheiten:
            e = bericht.abschnitt("Creo – Einheiten")
            namen = {"Length": "Länge", "Mass": "Masse", "Force": "Kraft", "Time": "Zeit",
                     "Temperature": "Temperatur", "System_Type": "Systemtyp"}
            for k, w in einheiten.items():
                e.add(namen.get(k, k), w)
    m = re.search(rb"principal_sys_units\x00\xf2([^\x00]{3,80})\x00", unkomprimiert)
    if m:
        system = m.group(1).decode("utf-8", "replace")
        bericht.abschnitt("Creo – Einheiten").add("Einheitensystem", system)
        bericht.fakt("Einheiten", system, "Creo-Einheitensystem")

    # Erwaehnte Modelldateien (Baugruppen-Komponenten, Vorlagen, Zeichnungsmodelle)
    namen = []
    for mm in re.finditer(rb"([A-Za-z0-9_\-\$]{2,60}\.(?:PRT|ASM|DRW|prt|asm|drw))\x00", unkomprimiert):
        n = mm.group(1).decode("latin-1")
        if eigener and n.upper().endswith(eigener):
            continue
        if n not in namen:
            namen.append(n)
    namen = [n for n in namen if not any(n != k and n.endswith(k) and not n[:-len(k)].endswith("_")
                                         for k in namen)]
    if namen:
        bericht.abschnitt("Creo – Erwähnte Modelldateien").add("Namen", ", ".join(namen[:200]))

    # Vorschaubild
    for name in ("THMB_IMG_MAIN", "THMB_IMG"):
        bild = abschnitte.get(name, b"")
        if bild[:3] == b"\xff\xd8\xff":
            bericht.bild("Creo-Vorschaubild", bild[:bild.rfind(b"\xff\xd9") + 2])
        elif bild[:4] == b"\x89PNG":
            bericht.bild("Creo-Vorschaubild", bild)
    if not bericht.bilder:
        i = daten.find(b"#THMB_IMG_MAIN\n")
        if i >= 0 and daten[i + 15:i + 18] == b"\xff\xd8\xff":
            j = daten.find(b"\xff\xd9", i)
            bericht.bild("Creo-Vorschaubild", daten[i + 15:j + 2])

    bericht.hinweis("Creo speichert keine Lizenzart in Klartext. Angezeigt wird, was in der Datei "
                    "lesbar ist; das Änderungsprotokoll wird heuristisch aus dem Modellstatus gelesen.")
