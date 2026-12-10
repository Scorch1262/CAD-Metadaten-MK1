"""Programmsymbol: dunkle Kachel, Teal-Wuerfel mit Lupe, Amber-Punkt.
Wird zur Laufzeit gezeichnet (keine Bilddatei noetig) und beim Build als
build/icon.ico gespeichert (tools/icon_erzeugen.py)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF

from . import theme


def bild(groesse: int = 256) -> QImage:
    img = QImage(groesse, groesse, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    s = groesse / 256.0
    # Hintergrundkachel
    p.setPen(QPen(QColor(theme.LINIE), 6 * s))
    p.setBrush(QColor(theme.FENSTER))
    p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 52 * s, 52 * s)
    # HUD-Ecken
    p.setPen(QPen(QColor(theme.TEAL), 7 * s, Qt.SolidLine, Qt.RoundCap))
    for x, y, dx, dy in ((40, 40, 1, 1), (216, 40, -1, 1), (40, 216, 1, -1), (216, 216, -1, -1)):
        p.drawLine(QPointF(x * s, y * s), QPointF((x + 26 * dx) * s, y * s))
        p.drawLine(QPointF(x * s, y * s), QPointF(x * s, (y + 26 * dy) * s))
    # Wuerfel (isometrisch)
    mitte = QPointF(112 * s, 116 * s)
    r = 56 * s

    def pkt(dx, dy):
        return QPointF(mitte.x() + dx * r, mitte.y() + dy * r)

    oben = QPolygonF([pkt(0, -1), pkt(0.87, -0.5), pkt(0, 0), pkt(-0.87, -0.5)])
    links = QPolygonF([pkt(-0.87, -0.5), pkt(0, 0), pkt(0, 1), pkt(-0.87, 0.5)])
    rechts = QPolygonF([pkt(0, 0), pkt(0.87, -0.5), pkt(0.87, 0.5), pkt(0, 1)])
    p.setPen(QPen(QColor(theme.TEAL), 6 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("#2A8F80"))
    p.drawPolygon(oben)
    p.setBrush(QColor(theme.TEAL_DUNKEL))
    p.drawPolygon(links)
    p.setBrush(QColor("#256B61"))
    p.drawPolygon(rechts)
    # Lupe
    lupe = QPointF(168 * s, 168 * s)
    p.setPen(QPen(QColor(theme.FENSTER), 22 * s, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(186 * s, 186 * s), QPointF(214 * s, 214 * s))
    p.setPen(QPen(QColor(theme.AMBER), 12 * s, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(188 * s, 188 * s), QPointF(212 * s, 212 * s))
    p.setPen(QPen(QColor(theme.FENSTER), 16 * s))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(lupe, 30 * s, 30 * s)
    p.setPen(QPen(QColor(theme.AMBER), 8 * s))
    p.setBrush(QBrush(QColor(20, 23, 28, 170)))
    p.drawEllipse(lupe, 30 * s, 30 * s)
    p.end()
    return img


def icon() -> QIcon:
    ic = QIcon()
    for g in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(QPixmap.fromImage(bild(g)))
    return ic
