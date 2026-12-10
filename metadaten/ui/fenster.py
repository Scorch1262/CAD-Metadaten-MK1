"""Hauptfenster."""
from __future__ import annotations

import os
import subprocess
import sys

from PySide6.QtCore import QObject, QSettings, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QColor, QGuiApplication, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QApplication, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QMenu, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSplitter,
                               QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import export
from ..analyse import UNTERSTUETZT, analysieren
from ..version import APP_NAME, APP_TITEL, APP_VERSION
from . import symbol, theme
from .bausteine import Ablagefeld, FaktKachel, HudKarte, Vorschau, ueberschrift


class Arbeiter(QObject):
    fortschritt = Signal(str, float)
    fertig = Signal(object)
    fehler = Signal(str, str)

    @Slot(str)
    def pruefen(self, pfad: str):
        try:
            bericht = analysieren(pfad, lambda t, a: self.fortschritt.emit(t, a))
            self.fertig.emit(bericht)
        except Exception as e:  # noqa: BLE001
            self.fehler.emit(pfad, str(e))


class Hauptfenster(QMainWindow):
    pruefung_anstossen = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s v%s" % (APP_NAME, APP_VERSION))
        self.setWindowIcon(symbol.icon())
        self.resize(1360, 880)
        self.setMinimumSize(1000, 640)
        self.setAcceptDrops(True)
        self.einstellungen = QSettings("Scorch1262", APP_NAME)
        self.berichte = []
        self.warteschlange = []
        self.aktiv = False
        self.aktueller = None

        self.thread = QThread(self)
        self.arbeiter = Arbeiter()
        self.arbeiter.moveToThread(self.thread)
        self.pruefung_anstossen.connect(self.arbeiter.pruefen)
        self.arbeiter.fortschritt.connect(self._fortschritt)
        self.arbeiter.fertig.connect(self._fertig)
        self.arbeiter.fehler.connect(self._fehler)
        self.thread.start()

        self._aufbauen()
        self._dunkle_titelleiste()
        app = QApplication.instance()
        if app:
            app.aboutToQuit.connect(self._thread_beenden)

    def _thread_beenden(self):
        if self.thread.isRunning():
            self.thread.quit()
            self.thread.wait(3000)

    # ------------------------------------------------------------- Aufbau
    def _aufbauen(self):
        zentrum = QWidget()
        haupt = QVBoxLayout(zentrum)
        haupt.setContentsMargins(18, 14, 18, 8)
        haupt.setSpacing(12)

        # Kopfleiste
        kopf = QHBoxLayout()
        punkt = QLabel()
        punkt.setFixedSize(11, 11)
        punkt.setStyleSheet("background:%s;border-radius:5px;" % theme.TEAL)
        kopf.addWidget(punkt)
        titel = QLabel(APP_TITEL)
        titel.setObjectName("titel")
        kopf.addWidget(titel)
        unter = QLabel("MK1  ·  METADATEN AUS CAD-, CAM- UND 3D-DATEIEN  ·  OFFLINE")
        unter.setObjectName("untertitel")
        kopf.addWidget(unter)
        kopf.addStretch(1)
        ver = QLabel("v" + APP_VERSION)
        ver.setObjectName("version")
        kopf.addWidget(ver)
        haupt.addLayout(kopf)

        teiler = QSplitter(Qt.Horizontal)
        teiler.setChildrenCollapsible(False)

        # linke Spalte
        links = QWidget()
        ll = QVBoxLayout(links)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(10)
        self.ablage = Ablagefeld()
        self.ablage.dateien_abgelegt.connect(self.dateien_pruefen)
        self.ablage.angeklickt.connect(self.datei_waehlen)
        ll.addWidget(self.ablage)
        knopf = QPushButton("Datei wählen …")
        knopf.setObjectName("primaer")
        knopf.clicked.connect(self.datei_waehlen)
        ll.addWidget(knopf)
        ll.addSpacing(6)
        ll.addWidget(ueberschrift("Geprüfte Dateien"))
        self.liste = QListWidget()
        self.liste.currentRowChanged.connect(self._liste_gewaehlt)
        ll.addWidget(self.liste, 1)
        formate = QLabel("Unterstützt: " + UNTERSTUETZT)
        formate.setObjectName("gedaempft")
        formate.setWordWrap(True)
        ll.addWidget(formate)
        links.setMinimumWidth(270)
        links.setMaximumWidth(380)
        teiler.addWidget(links)

        # rechte Seite: Startansicht oder Ergebnis
        self.stapel = QStackedWidget()
        self.stapel.addWidget(self._startansicht())
        self.ergebnis = QWidget()
        self.stapel.addWidget(self.ergebnis)
        er = QVBoxLayout(self.ergebnis)
        er.setContentsMargins(0, 0, 0, 0)
        er.setSpacing(12)

        self.kopfkarte = HudKarte()
        kk = QHBoxLayout(self.kopfkarte)
        kk.setContentsMargins(18, 16, 18, 16)
        kk.setSpacing(16)
        self.vorschau_platz = QHBoxLayout()
        kk.addLayout(self.vorschau_platz)
        mitte = QVBoxLayout()
        mitte.setSpacing(6)
        zeile = QHBoxLayout()
        self.dateiname = QLabel()
        self.dateiname.setObjectName("titel")
        self.dateiname.setTextInteractionFlags(Qt.TextSelectableByMouse)
        zeile.addWidget(self.dateiname)
        self.formatmarke = QLabel()
        self.formatmarke.setObjectName("marke")
        zeile.addWidget(self.formatmarke)
        zeile.addStretch(1)
        mitte.addLayout(zeile)
        self.formatname = QLabel()
        mitte.addWidget(self.formatname)
        self.pfadzeile = QLabel()
        self.pfadzeile.setObjectName("gedaempft")
        self.pfadzeile.setWordWrap(True)
        self.pfadzeile.setTextInteractionFlags(Qt.TextSelectableByMouse)
        mitte.addWidget(self.pfadzeile)
        mitte.addStretch(1)
        knoepfe = QHBoxLayout()
        k1 = QPushButton("Bericht kopieren")
        k1.clicked.connect(self._kopieren)
        knoepfe.addWidget(k1)
        k2 = QPushButton("Bericht speichern")
        menue = QMenu(k2)
        for text, art in (("Als Text (.txt)", "txt"), ("Als HTML-Bericht (.html)", "html"), ("Als JSON (.json)", "json")):
            akt = QAction(text, menue)
            akt.triggered.connect(lambda _=False, a=art: self._speichern(a))
            menue.addAction(akt)
        k2.setMenu(menue)
        knoepfe.addWidget(k2)
        k3 = QPushButton("Im Ordner zeigen")
        k3.clicked.connect(self._im_ordner_zeigen)
        knoepfe.addWidget(k3)
        knoepfe.addStretch(1)
        mitte.addLayout(knoepfe)
        kk.addLayout(mitte, 1)
        er.addWidget(self.kopfkarte)

        self.kachelflaeche = QWidget()
        self.kachelgitter = QGridLayout(self.kachelflaeche)
        self.kachelgitter.setContentsMargins(0, 0, 0, 0)
        self.kachelgitter.setSpacing(10)
        er.addWidget(self.kachelflaeche)

        self.reiter = QTabWidget()
        self.reiter.tabBar().setDrawBase(False)
        # Alle Angaben
        seite = QWidget()
        sl = QVBoxLayout(seite)
        sl.setContentsMargins(0, 10, 0, 0)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Angaben filtern (z. B. Benutzer, Version, Pfad) …")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._filtern)
        sl.addWidget(self.filter)
        self.baum = QTreeWidget()
        self.baum.setHeaderLabels(["Angabe", "Wert"])
        self.baum.setAlternatingRowColors(True)
        self.baum.setUniformRowHeights(False)
        self.baum.setWordWrap(True)
        self.baum.header().setSectionResizeMode(0, QHeaderView.Interactive)
        self.baum.header().setStretchLastSection(True)
        self.baum.setColumnWidth(0, 330)
        self.baum.setContextMenuPolicy(Qt.CustomContextMenu)
        self.baum.customContextMenuRequested.connect(self._baum_menue)
        self.baum.setSelectionMode(QAbstractItemView.ExtendedSelection)
        sl.addWidget(self.baum, 1)
        self.reiter.addTab(seite, "Alle Angaben")
        # Verlaeufe und Listen
        self.tabellen_flaeche = QScrollArea()
        self.tabellen_flaeche.setWidgetResizable(True)
        self.reiter.addTab(self.tabellen_flaeche, "Verläufe und Listen")
        # Vorschau
        self.bilder_flaeche = QScrollArea()
        self.bilder_flaeche.setWidgetResizable(True)
        self.reiter.addTab(self.bilder_flaeche, "Vorschaubilder")
        # Hinweise
        self.hinweis_flaeche = QScrollArea()
        self.hinweis_flaeche.setWidgetResizable(True)
        self.reiter.addTab(self.hinweis_flaeche, "Hinweise")
        er.addWidget(self.reiter, 1)

        teiler.addWidget(self.stapel)
        teiler.setStretchFactor(1, 1)
        teiler.setSizes([310, 1000])
        haupt.addWidget(teiler, 1)

        self.setCentralWidget(zentrum)
        self.statuszeile = QLabel("Bereit – alle Prüfungen laufen lokal, ohne Internet.")
        self.statuszeile.setObjectName("gedaempft")
        self.statuszeile.setContentsMargins(10, 2, 10, 2)
        self.statusBar().addWidget(self.statuszeile, 1)
        self.balken = QProgressBar()
        self.balken.setRange(0, 1000)
        self.balken.setFixedWidth(220)
        self.balken.setTextVisible(False)
        self.balken.hide()
        self.statusBar().addPermanentWidget(self.balken)

    def _startansicht(self) -> QWidget:
        w = HudKarte()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(40, 40, 40, 40)
        lay.addStretch(1)
        bild = QLabel()
        bild.setPixmap(QPixmap.fromImage(symbol.bild(128)))
        bild.setAlignment(Qt.AlignCenter)
        lay.addWidget(bild)
        t = QLabel("Datei auf das Feld links ziehen")
        t.setObjectName("titel")
        t.setAlignment(Qt.AlignCenter)
        lay.addWidget(t)
        text = QLabel(
            "Das Programm liest alle verfügbaren Metadaten: Ersteller, Bearbeiter, Programm und Version, "
            "Zeitpunkte, Rechnername, Pfade und Benutzerkonten, Lizenzhinweise, Einheiten, Verläufe, "
            "Feature-Listen, Abmessungen und Vorschaubilder.\n\n"
            "Formate: " + UNTERSTUETZT + ".\n\nDie Datei wird nur gelesen, nicht verändert. "
            "Es wird keine Verbindung ins Internet aufgebaut.")
        text.setObjectName("gedaempft")
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignCenter)
        text.setMaximumWidth(640)
        reihe = QHBoxLayout()
        reihe.addStretch(1)
        reihe.addWidget(text)
        reihe.addStretch(1)
        lay.addLayout(reihe)
        lay.addStretch(2)
        return w

    def _dunkle_titelleiste(self):
        if not sys.platform.startswith("win"):
            return
        try:
            import ctypes
            hwnd = int(self.winId())
            wert = ctypes.c_int(1)
            for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(wert), 4) == 0:
                    break
            farbe = ctypes.c_int(0x001C1714)  # #14171C als BGR
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(farbe), 4)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------- Ablauf
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        pfade = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if pfade:
            self.dateien_pruefen(pfade)

    def datei_waehlen(self):
        ordner = self.einstellungen.value("letzter_ordner", os.path.expanduser("~"))
        pfade, _ = QFileDialog.getOpenFileNames(
            self, "Datei zur Prüfung wählen", ordner,
            "CAD-, CAM- und 3D-Dateien (*.prt *.prt.* *.asm *.asm.* *.drw *.drw.* *.sldprt *.sldasm *.slddrw "
            "*.3dm *.f3d *.f3z *.x_t *.x_b *.xmt_txt *.xmt_bin *.nc *.ngc *.tap *.gcode *.cnc *.mpf *.h "
            "*.stl *.3mf *.stp *.step *.p21 *.ipt *.iam *.par *.psm);;Alle Dateien (*)")
        if pfade:
            self.einstellungen.setValue("letzter_ordner", os.path.dirname(pfade[0]))
            self.dateien_pruefen(pfade)

    def dateien_pruefen(self, pfade):
        for p in pfade:
            if os.path.isdir(p):
                for name in sorted(os.listdir(p)):
                    voll = os.path.join(p, name)
                    if os.path.isfile(voll):
                        self.warteschlange.append(voll)
            elif os.path.isfile(p):
                self.warteschlange.append(p)
        self._naechste()

    def _naechste(self):
        if self.aktiv or not self.warteschlange:
            return
        pfad = self.warteschlange.pop(0)
        self.aktiv = True
        self.ablage.beschaeftigt(True, "Prüfe %s …" % os.path.basename(pfad)[:40])
        self.balken.setValue(0)
        self.balken.show()
        self.statuszeile.setText("Prüfe %s …" % pfad)
        self.pruefung_anstossen.emit(pfad)

    @Slot(str, float)
    def _fortschritt(self, text, anteil):
        self.balken.setValue(int(anteil * 1000))
        self.statuszeile.setText(text)

    @Slot(object)
    def _fertig(self, bericht):
        self.aktiv = False
        self.berichte.append(bericht)
        eintrag = QListWidgetItem("%s\n%s" % (bericht.pfad.name, bericht.format_name))
        eintrag.setToolTip(str(bericht.pfad))
        self.liste.addItem(eintrag)
        self.liste.blockSignals(True)
        self.liste.setCurrentRow(self.liste.count() - 1)
        self.liste.blockSignals(False)
        self.anzeigen(bericht)
        self.ablage.beschaeftigt(False)
        self.balken.hide()
        self.statuszeile.setText("Geprüft: %s (%s) in %.2f s – %d Angaben, %d Tabellen, %d Bilder" % (
            bericht.pfad.name, bericht.format_name, bericht.dauer_s,
            sum(len(a.eintraege) for a in bericht.abschnitte), len(bericht.tabellen), len(bericht.bilder)))
        QTimer.singleShot(0, self._naechste)

    @Slot(str, str)
    def _fehler(self, pfad, text):
        self.aktiv = False
        self.ablage.beschaeftigt(False)
        self.balken.hide()
        self.statuszeile.setText("Fehler bei %s" % pfad)
        QMessageBox.warning(self, APP_TITEL, "Die Datei konnte nicht geprüft werden:\n%s\n\n%s" % (pfad, text))
        QTimer.singleShot(0, self._naechste)

    def _liste_gewaehlt(self, zeile):
        if 0 <= zeile < len(self.berichte):
            self.anzeigen(self.berichte[zeile])

    # ------------------------------------------------------------- Anzeige
    def anzeigen(self, b):
        self.aktueller = b
        self.stapel.setCurrentIndex(1)
        self.dateiname.setText(b.pfad.name)
        self.formatmarke.setText(b.format_kurz)
        self.formatname.setText(b.format_name)
        self.pfadzeile.setText(str(b.pfad.parent))

        while self.vorschau_platz.count():
            w = self.vorschau_platz.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        pixmaps = []
        for bild in b.bilder:
            pm = QPixmap()
            if pm.loadFromData(bild.daten):
                pixmaps.append((pm, bild.titel))
        if pixmaps:
            self.vorschau_platz.addWidget(Vorschau(pixmaps[0][0], pixmaps[0][1], 150))
        else:
            leer = QLabel("keine\nVorschau")
            leer.setAlignment(Qt.AlignCenter)
            leer.setFixedSize(150, 150)
            leer.setObjectName("gedaempft")
            leer.setStyleSheet("border:1px dashed %s;border-radius:8px;" % theme.LINIE)
            self.vorschau_platz.addWidget(leer)

        # Kacheln
        while self.kachelgitter.count():
            w = self.kachelgitter.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        fakten = b.fakten_sortiert()
        if not fakten:
            fakten = [("Hinweis", "Keine Kernangaben gefunden")]
        spalten = 4 if self.width() >= 1300 else 3
        for i, (k, v) in enumerate(fakten):
            self.kachelgitter.addWidget(FaktKachel(k, v, b.fakten_quelle.get(k, "")), i // spalten, i % spalten)

        # Baum
        self.baum.clear()
        for a in b.abschnitte:
            oben = QTreeWidgetItem([a.titel, "%d Angaben" % len(a.eintraege)])
            f = oben.font(0)
            f.setBold(True)
            oben.setFont(0, f)
            oben.setForeground(0, QColor(theme.TEXT))
            oben.setForeground(1, QColor(theme.TEXT_GEDAEMPFT))
            for k, v in a.eintraege:
                kind = QTreeWidgetItem([k, v])
                kind.setToolTip(1, v if len(v) < 2000 else v[:2000] + " …")
                oben.addChild(kind)
            self.baum.addTopLevelItem(oben)
            oben.setExpanded(not a.eingeklappt)
        self._filtern(self.filter.text())

        # Tabellen
        inhalt = QWidget()
        tl = QVBoxLayout(inhalt)
        tl.setContentsMargins(0, 10, 6, 10)
        tl.setSpacing(14)
        for t in b.tabellen:
            tl.addWidget(ueberschrift("%s  (%d)" % (t.titel, len(t.zeilen))))
            tab = QTableWidget(min(len(t.zeilen), 2000), len(t.spalten))
            tab.setHorizontalHeaderLabels(t.spalten)
            tab.verticalHeader().setVisible(False)
            tab.setAlternatingRowColors(True)
            tab.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tab.setSelectionBehavior(QAbstractItemView.SelectRows)
            tab.setWordWrap(False)
            for r, zeile in enumerate(t.zeilen[:2000]):
                for c, wert in enumerate(zeile):
                    item = QTableWidgetItem(str(wert))
                    item.setToolTip(str(wert))
                    tab.setItem(r, c, item)
            tab.resizeColumnsToContents()
            for c in range(len(t.spalten)):
                tab.setColumnWidth(c, min(tab.columnWidth(c) + 16, 520))
            tab.horizontalHeader().setStretchLastSection(True)
            tab.verticalHeader().setDefaultSectionSize(28)
            hoehe = (tab.horizontalHeader().sizeHint().height() + min(len(t.zeilen), 14) * 28
                     + 2 * tab.frameWidth() + tab.horizontalScrollBar().sizeHint().height() + 2)
            tab.setMinimumHeight(hoehe)
            tab.setMaximumHeight(hoehe)
            tl.addWidget(tab)
        if not b.tabellen:
            leer = QLabel("Für dieses Format gibt es keine Verläufe oder Listen.")
            leer.setObjectName("gedaempft")
            tl.addWidget(leer)
        tl.addStretch(1)
        self.tabellen_flaeche.setWidget(inhalt)
        self.reiter.setTabText(1, "Verläufe und Listen (%d)" % len(b.tabellen))

        # Bilder
        inhalt = QWidget()
        bl = QGridLayout(inhalt)
        bl.setContentsMargins(0, 10, 0, 10)
        bl.setSpacing(14)
        for i, (pm, titel) in enumerate(pixmaps):
            karte = QVBoxLayout()
            karte.addWidget(Vorschau(pm, titel, 260))
            unter = QLabel("%s\n%d × %d Pixel" % (titel, pm.width(), pm.height()))
            unter.setObjectName("gedaempft")
            unter.setWordWrap(True)
            unter.setMaximumWidth(260)
            karte.addWidget(unter)
            halter = QWidget()
            halter.setLayout(karte)
            bl.addWidget(halter, i // 3, i % 3, Qt.AlignTop | Qt.AlignLeft)
        if not pixmaps:
            leer = QLabel("Die Datei enthält kein lesbares Vorschaubild.")
            leer.setObjectName("gedaempft")
            bl.addWidget(leer, 0, 0, Qt.AlignTop | Qt.AlignLeft)
        bl.setRowStretch(bl.rowCount(), 1)
        bl.setColumnStretch(3, 1)
        self.bilder_flaeche.setWidget(inhalt)
        self.reiter.setTabText(2, "Vorschaubilder (%d)" % len(pixmaps))

        # Hinweise
        inhalt = QWidget()
        hl = QVBoxLayout(inhalt)
        hl.setContentsMargins(0, 10, 0, 10)
        for h in b.hinweise or ["Keine Hinweise."]:
            l = QLabel("•  " + h)
            l.setWordWrap(True)
            l.setStyleSheet("color:%s;" % (theme.AMBER if b.hinweise else theme.TEXT_GEDAEMPFT))
            hl.addWidget(l)
        quellen = QLabel("Die Kacheln oben zeigen unter jedem Wert, aus welcher Stelle der Datei er stammt. "
                         "Zeitangaben werden in Ortszeit mit UTC-Versatz angezeigt, sofern die Datei eine "
                         "Zeitzone kennt.")
        quellen.setObjectName("gedaempft")
        quellen.setWordWrap(True)
        hl.addSpacing(10)
        hl.addWidget(quellen)
        hl.addStretch(1)
        self.hinweis_flaeche.setWidget(inhalt)
        self.reiter.setTabText(3, "Hinweise (%d)" % len(b.hinweise))

    def _filtern(self, text):
        t = text.strip().lower()
        for i in range(self.baum.topLevelItemCount()):
            oben = self.baum.topLevelItem(i)
            titel_passt = t in oben.text(0).lower()
            sichtbar = 0
            for j in range(oben.childCount()):
                kind = oben.child(j)
                passt = not t or titel_passt or t in kind.text(0).lower() or t in kind.text(1).lower()
                kind.setHidden(not passt)
                sichtbar += passt
            oben.setHidden(bool(t) and sichtbar == 0)
            if t and sichtbar:
                oben.setExpanded(True)

    def _baum_menue(self, pos):
        item = self.baum.itemAt(pos)
        if not item:
            return
        menue = QMenu(self)
        a1 = menue.addAction("Wert kopieren")
        a2 = menue.addAction("Angabe und Wert kopieren")
        a3 = menue.addAction("Ganzen Abschnitt kopieren")
        gewaehlt = menue.exec(self.baum.viewport().mapToGlobal(pos))
        if gewaehlt == a1:
            QGuiApplication.clipboard().setText(item.text(1))
        elif gewaehlt == a2:
            QGuiApplication.clipboard().setText("%s: %s" % (item.text(0), item.text(1)))
        elif gewaehlt == a3:
            oben = item.parent() or item
            zeilen = [oben.text(0)] + ["%s: %s" % (oben.child(i).text(0), oben.child(i).text(1))
                                       for i in range(oben.childCount())]
            QGuiApplication.clipboard().setText("\n".join(zeilen))

    def _kopieren(self):
        if self.aktueller:
            QGuiApplication.clipboard().setText(export.als_text(self.aktueller))
            self.statuszeile.setText("Bericht in die Zwischenablage kopiert.")

    def _speichern(self, art):
        if not self.aktueller:
            return
        b = self.aktueller
        vorschlag = os.path.join(str(b.pfad.parent), "%s_Metadaten.%s" % (b.pfad.name, art))
        ziel, _ = QFileDialog.getSaveFileName(self, "Bericht speichern", vorschlag,
                                              {"txt": "Text (*.txt)", "html": "HTML (*.html)",
                                               "json": "JSON (*.json)"}[art])
        if not ziel:
            return
        inhalt = {"txt": export.als_text, "html": export.als_html, "json": export.als_json}[art](b)
        try:
            with open(ziel, "w", encoding="utf-8", newline="\n") as f:
                f.write(inhalt)
            self.statuszeile.setText("Bericht gespeichert: %s" % ziel)
        except OSError as e:
            QMessageBox.warning(self, APP_TITEL, "Speichern fehlgeschlagen:\n%s" % e)

    def _im_ordner_zeigen(self):
        if not self.aktueller:
            return
        pfad = str(self.aktueller.pfad)
        if sys.platform.startswith("win"):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(pfad)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", pfad])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(pfad)])

    def closeEvent(self, e):
        self._thread_beenden()
        super().closeEvent(e)
