"""Datenmodell fuer das Pruefergebnis einer Datei."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# Reihenfolge der Kernangaben im Kopfbereich des Programms
FAKTEN_REIHENFOLGE = [
    "Programm",
    "Programmversion",
    "Ersteller",
    "Zuletzt gespeichert von",
    "Erstellt am",
    "Zuletzt gespeichert",
    "Rechner",
    "Betriebssystem",
    "Organisation",
    "Lizenz",
    "Einheiten",
    "Titel",
]


@dataclass
class Abschnitt:
    titel: str
    eintraege: list = field(default_factory=list)  # [(schluessel, wert)]
    eingeklappt: bool = False

    def add(self, schluessel, wert):
        if wert is None:
            return
        if isinstance(wert, str):
            wert = wert.strip()
            if not wert:
                return
        self.eintraege.append((str(schluessel), wert if isinstance(wert, str) else str(wert)))


@dataclass
class Tabelle:
    titel: str
    spalten: list
    zeilen: list = field(default_factory=list)


@dataclass
class Bild:
    titel: str
    daten: bytes
    typ: str = ""  # png/jpg/bmp


@dataclass
class Bericht:
    pfad: Path
    format_name: str = "Unbekanntes Format"
    format_kurz: str = "?"
    fakten: dict = field(default_factory=dict)
    fakten_quelle: dict = field(default_factory=dict)
    abschnitte: list = field(default_factory=list)
    tabellen: list = field(default_factory=list)
    bilder: list = field(default_factory=list)
    hinweise: list = field(default_factory=list)
    dauer_s: float = 0.0

    def abschnitt(self, titel: str, eingeklappt: bool = False) -> Abschnitt:
        for a in self.abschnitte:
            if a.titel == titel:
                return a
        a = Abschnitt(titel, eingeklappt=eingeklappt)
        self.abschnitte.append(a)
        return a

    def tabelle(self, titel: str, spalten: list) -> Tabelle:
        t = Tabelle(titel, list(spalten))
        self.tabellen.append(t)
        return t

    def fakt(self, schluessel: str, wert, quelle: str = "", ueberschreiben: bool = False):
        if wert is None:
            return
        wert = str(wert).strip()
        if not wert:
            return
        if schluessel in self.fakten and not ueberschreiben:
            return
        self.fakten[schluessel] = wert
        if quelle:
            self.fakten_quelle[schluessel] = quelle

    def bild(self, titel: str, daten: bytes):
        if not daten:
            return
        typ = bildtyp(daten)
        if not typ:
            return
        for b in self.bilder:
            if b.daten == daten:
                return
        self.bilder.append(Bild(titel, daten, typ))

    def hinweis(self, text: str):
        if text and text not in self.hinweise:
            self.hinweise.append(text)

    def fakten_sortiert(self):
        bekannt = [(k, self.fakten[k]) for k in FAKTEN_REIHENFOLGE if k in self.fakten]
        rest = [(k, v) for k, v in self.fakten.items() if k not in FAKTEN_REIHENFOLGE]
        return bekannt + rest


def bildtyp(daten: bytes) -> str:
    if daten[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if daten[:3] == b"\xff\xd8\xff":
        return "jpg"
    if daten[:2] == b"BM":
        return "bmp"
    if daten[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return ""
