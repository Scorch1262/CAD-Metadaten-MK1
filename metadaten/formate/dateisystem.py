"""Angaben des Dateisystems: Groesse, Zeiten, Besitzer, Herkunft, Pruefsummen."""
from __future__ import annotations

import datetime as dt
import hashlib
import os
import sys

from ..hilfen import UTC, groesse_text, zeit_text


def _besitzer_windows(pfad: str) -> str:
    """Besitzer der Datei (NTFS) ueber die Windows-API, ohne Zusatzpakete."""
    import ctypes
    from ctypes import wintypes

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psid = ctypes.c_void_p()
    psd = ctypes.c_void_p()
    SE_FILE_OBJECT = 1
    OWNER_SECURITY_INFORMATION = 1
    advapi.GetNamedSecurityInfoW.argtypes = [
        wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    rc = advapi.GetNamedSecurityInfoW(pfad, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION,
                                      ctypes.byref(psid), None, None, None, ctypes.byref(psd))
    if rc != 0:
        return ""
    try:
        name = ctypes.create_unicode_buffer(256)
        domaene = ctypes.create_unicode_buffer(256)
        n1 = wintypes.DWORD(256)
        n2 = wintypes.DWORD(256)
        art = wintypes.DWORD()
        advapi.LookupAccountSidW.argtypes = [
            wintypes.LPCWSTR, ctypes.c_void_p, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
            wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
        if advapi.LookupAccountSidW(None, psid, name, ctypes.byref(n1), domaene,
                                    ctypes.byref(n2), ctypes.byref(art)):
            return (domaene.value + "\\" + name.value) if domaene.value else name.value
        return ""
    finally:
        kernel.LocalFree(psd)


def _herkunft_windows(pfad: str) -> dict:
    """Liest den Datenstrom 'Zone.Identifier' (Herkunft heruntergeladener Dateien)."""
    werte = {}
    try:
        with open(pfad + ":Zone.Identifier", "r", encoding="utf-8", errors="replace") as f:
            for zeile in f:
                if "=" in zeile:
                    k, v = zeile.strip().split("=", 1)
                    werte[k] = v
    except OSError:
        pass
    return werte


ZONEN = {"0": "Lokaler Rechner", "1": "Intranet", "2": "Vertrauenswürdige Seiten",
         "3": "Internet", "4": "Eingeschränkte Seiten"}


def pruefsummen(pfad: str, fortschritt=None) -> tuple:
    md5 = hashlib.md5()
    sha = hashlib.sha256()
    groesse = os.path.getsize(pfad)
    gelesen = 0
    with open(pfad, "rb") as f:
        while True:
            block = f.read(4 * 1024 * 1024)
            if not block:
                break
            md5.update(block)
            sha.update(block)
            gelesen += len(block)
            if fortschritt and groesse:
                fortschritt(gelesen / groesse)
    return md5.hexdigest(), sha.hexdigest()


def auswerten(bericht, pfad: str, fortschritt=None):
    st = os.stat(pfad)
    a = bericht.abschnitt("Datei")
    a.add("Name", os.path.basename(pfad))
    a.add("Ordner", os.path.dirname(os.path.abspath(pfad)))
    a.add("Größe", groesse_text(st.st_size))
    geaendert = dt.datetime.fromtimestamp(st.st_mtime, UTC)
    zugriff = dt.datetime.fromtimestamp(st.st_atime, UTC)
    if sys.platform.startswith("win"):
        erstellt = dt.datetime.fromtimestamp(st.st_ctime, UTC)
    else:
        geburt = getattr(st, "st_birthtime", None)
        erstellt = dt.datetime.fromtimestamp(geburt, UTC) if geburt else None
    if erstellt:
        a.add("Im Dateisystem angelegt", zeit_text(erstellt))
    a.add("Im Dateisystem geändert", zeit_text(geaendert))
    a.add("Letzter Zugriff", zeit_text(zugriff))

    if sys.platform.startswith("win"):
        attr = getattr(st, "st_file_attributes", 0)
        merkmale = []
        for bit, name in ((0x1, "schreibgeschützt"), (0x2, "versteckt"), (0x4, "Systemdatei"),
                          (0x20, "Archiv"), (0x800, "komprimiert"), (0x4000, "verschlüsselt"),
                          (0x400000, "nur online (Cloud)"), (0x1000, "offline")):
            if attr & bit:
                merkmale.append(name)
        a.add("Dateiattribute", ", ".join(merkmale) or "keine")
        try:
            a.add("Besitzer (NTFS)", _besitzer_windows(os.path.abspath(pfad)))
        except Exception:  # noqa: BLE001 - Windows-API kann je nach Laufwerk scheitern
            pass
        herkunft = _herkunft_windows(os.path.abspath(pfad))
        if herkunft:
            h = bericht.abschnitt("Herkunft (Download-Kennzeichen)")
            zone = herkunft.get("ZoneId", "")
            h.add("Zone", "%s (%s)" % (ZONEN.get(zone, "unbekannt"), zone) if zone else "")
            h.add("Heruntergeladen von", herkunft.get("HostUrl", ""))
            h.add("Verweisende Seite", herkunft.get("ReferrerUrl", ""))
            for k, v in herkunft.items():
                if k not in ("ZoneId", "HostUrl", "ReferrerUrl"):
                    h.add(k, v)

    md5, sha = pruefsummen(pfad, fortschritt)
    p = bericht.abschnitt("Prüfsummen", eingeklappt=True)
    p.add("MD5", md5)
    p.add("SHA-256", sha)
