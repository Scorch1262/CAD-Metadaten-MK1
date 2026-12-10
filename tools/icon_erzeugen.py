"""Erzeugt build/icon.ico aus dem gezeichneten Programmsymbol.
Aufruf (nur noetig, wenn sich das Symbol aendert): python tools/icon_erzeugen.py"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from metadaten.ui.symbol import bild  # noqa: E402


def png_bytes(groesse):
    ba = QByteArray()
    puffer = QBuffer(ba)
    puffer.open(QBuffer.WriteOnly)
    bild(groesse).save(puffer, "PNG")
    return bytes(ba)


def main():
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    groessen = [16, 24, 32, 48, 64, 128, 256]
    bilder = [png_bytes(g) for g in groessen]
    kopf = struct.pack("<HHH", 0, 1, len(groessen))
    eintraege = b""
    versatz = 6 + 16 * len(groessen)
    for g, daten in zip(groessen, bilder):
        eintraege += struct.pack("<BBBBHHII", g % 256, g % 256, 0, 0, 1, 32, len(daten), versatz)
        versatz += len(daten)
    ziel = os.path.join(os.path.dirname(__file__), "..", "build", "icon.ico")
    with open(ziel, "wb") as f:
        f.write(kopf + eintraege + b"".join(bilder))
    print("geschrieben:", os.path.abspath(ziel))


if __name__ == "__main__":
    main()
