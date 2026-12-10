"""Wiederverwendbare Oberflaechen-Bausteine im Dashboard-Design."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from . import theme


class HudKarte(QFrame):
    """Karte mit Teal-Eckklammern wie in den Dashboards."""

    def __init__(self, parent=None, ecken: bool = True):
        super().__init__(parent)
        self.setObjectName("karte")
        self._ecken = ecken

    def paintEvent(self, ereignis):
        super().paintEvent(ereignis)
        if not self._ecken:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(theme.TEAL), 2, Qt.SolidLine, Qt.RoundCap))
        r = self.rect().adjusted(5, 5, -6, -6)
        laenge = 12
        for x, y, dx, dy in ((r.left(), r.top(), 1, 1), (r.right(), r.top(), -1, 1),
                             (r.left(), r.bottom(), 1, -1), (r.right(), r.bottom(), -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + laenge * dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + laenge * dy))
        p.end()


def ueberschrift(text: str) -> QWidget:
    """Abschnittstitel mit Teal-Statuspunkt."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(2, 0, 0, 0)
    lay.setSpacing(8)
    punkt = QLabel()
    punkt.setFixedSize(8, 8)
    punkt.setStyleSheet("background:%s;border-radius:4px;" % theme.TEAL)
    lay.addWidget(punkt)
    t = QLabel(text.upper())
    t.setObjectName("abschnitt")
    lay.addWidget(t)
    lay.addStretch(1)
    return w


class Ablagefeld(QFrame):
    """Feld, auf das Dateien gezogen werden. Klick oeffnet den Dateidialog."""

    dateien_abgelegt = Signal(list)
    angeklickt = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(210)
        self._aktiv = False
        self._beschaeftigt = False
        self._text = "Datei hierher ziehen"
        self._untertext = "oder klicken, um eine Datei zu wählen"
        self.setToolTip("Creo, SOLIDWORKS, Rhino, Fusion 360, Parasolid, NC/G-Code, STL, 3MF, STEP")

    def beschaeftigt(self, an: bool, text: str = ""):
        self._beschaeftigt = an
        self._text = text or ("Wird geprüft …" if an else "Datei hierher ziehen")
        self._untertext = "" if an else "oder klicken, um eine Datei zu wählen"
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self._beschaeftigt:
            self.angeklickt.emit()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            self._aktiv = True
            self.update()
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self._aktiv = False
        self.update()

    def dropEvent(self, e):
        self._aktiv = False
        self.update()
        pfade = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if pfade:
            self.dateien_abgelegt.emit(pfade)
            e.acceptProposedAction()

    def paintEvent(self, ereignis):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        farbe = QColor(theme.TEAL if (self._aktiv or self._beschaeftigt) else theme.LINIE)
        p.setBrush(QColor(theme.TEAL_DUNKEL if self._aktiv else theme.FELD))
        stift = QPen(farbe, 2, Qt.DashLine)
        stift.setDashPattern([5, 4])
        p.setPen(stift)
        p.drawRoundedRect(r, 12, 12)
        # Ecken
        p.setPen(QPen(QColor(theme.TEAL), 2.5, Qt.SolidLine, Qt.RoundCap))
        a = r.adjusted(8, 8, -8, -8)
        for x, y, dx, dy in ((a.left(), a.top(), 1, 1), (a.right(), a.top(), -1, 1),
                             (a.left(), a.bottom(), 1, -1), (a.right(), a.bottom(), -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + 16 * dx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + 16 * dy))
        # Pfeil-Symbol
        m = QPointF(r.center().x(), r.center().y() - 26)
        p.setPen(QPen(QColor(theme.TEAL if not self._beschaeftigt else theme.AMBER), 3,
                      Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(QPointF(m.x(), m.y() - 18), QPointF(m.x(), m.y() + 10))
        p.drawLine(QPointF(m.x() - 11, m.y() - 1), QPointF(m.x(), m.y() + 10))
        p.drawLine(QPointF(m.x() + 11, m.y() - 1), QPointF(m.x(), m.y() + 10))
        p.drawLine(QPointF(m.x() - 20, m.y() + 20), QPointF(m.x() + 20, m.y() + 20))
        # Texte
        p.setPen(QColor(theme.TEXT))
        f = p.font()
        f.setPointSizeF(12)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(r.left(), m.y() + 34, r.width(), 26), Qt.AlignCenter, self._text)
        f.setPointSizeF(9)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(theme.TEXT_GEDAEMPFT))
        p.drawText(QRectF(r.left(), m.y() + 60, r.width(), 22), Qt.AlignCenter, self._untertext)
        p.end()


class FaktKachel(QFrame):
    def __init__(self, name: str, wert: str, quelle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("kachel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(3)
        n = QLabel(name.upper())
        n.setObjectName("kachelName")
        w = QLabel(wert)
        w.setObjectName("kachelWert")
        w.setWordWrap(True)
        w.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(n)
        lay.addWidget(w)
        if quelle:
            q = QLabel(quelle)
            q.setObjectName("kachelQuelle")
            q.setWordWrap(True)
            lay.addWidget(q)
        lay.addStretch(1)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.setToolTip("Quelle: %s" % quelle if quelle else "")


class Vorschau(QLabel):
    """Klickbares Vorschaubild."""

    def __init__(self, pixmap: QPixmap, titel: str, kante: int = 150, parent=None):
        super().__init__(parent)
        self._pixmap = pixmap
        self._titel = titel
        self.setFixedSize(kante, kante)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("background:%s;border:1px solid %s;border-radius:8px;" % (theme.FELD, theme.LINIE))
        self.setPixmap(pixmap.scaled(kante - 8, kante - 8, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("%s – %d × %d Pixel (Klick zum Vergrößern)" % (titel, pixmap.width(), pixmap.height()))

    def mousePressEvent(self, e):
        dlg = QDialog(self.window())
        dlg.setWindowTitle(self._titel)
        lay = QVBoxLayout(dlg)
        flaeche = QScrollArea()
        lbl = QLabel()
        groesse = self._pixmap
        if groesse.width() < 400:
            groesse = groesse.scaled(groesse.width() * 3, groesse.height() * 3, Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation)
        lbl.setPixmap(groesse)
        lbl.setAlignment(Qt.AlignCenter)
        flaeche.setWidget(lbl)
        flaeche.setWidgetResizable(True)
        lay.addWidget(flaeche)
        dlg.resize(min(groesse.width() + 60, 1200), min(groesse.height() + 60, 900))
        dlg.exec()
