"""Farben und Stylesheet im Design der Dashboards."""
from __future__ import annotations

FENSTER = "#14171C"
FELD = "#0F1216"
KARTE = "#181C22"
KARTE_HOVER = "#1E232B"
LINIE = "#262B33"
TEXT = "#E6E9EE"
TEXT_GEDAEMPFT = "#8A92A0"
TEAL = "#35D0BA"
TEAL_DUNKEL = "#1D4943"
AMBER = "#FFB84D"
ROT = "#FF5C5C"

STIL = f"""
* {{ outline: none; }}
QWidget {{ background: {FENSTER}; color: {TEXT}; font-size: 10pt; }}
QMainWindow, QDialog {{ background: {FENSTER}; }}
QLabel {{ background: transparent; }}
QLabel#gedaempft {{ color: {TEXT_GEDAEMPFT}; }}
QLabel#titel {{ font-size: 15pt; font-weight: 600; }}
QLabel#untertitel {{ color: {TEXT_GEDAEMPFT}; font-size: 9pt; letter-spacing: 1px; }}
QLabel#abschnitt {{ color: {TEXT_GEDAEMPFT}; font-size: 8.5pt; font-weight: 600; letter-spacing: 1px; }}
QLabel#marke {{ background: {TEAL_DUNKEL}; color: {TEAL}; border: 1px solid {TEAL}; border-radius: 9px;
               padding: 2px 10px; font-size: 9pt; font-weight: 600; }}
QLabel#version {{ color: {TEXT_GEDAEMPFT}; border: 1px solid {LINIE}; border-radius: 9px; padding: 2px 9px;
                 font-size: 8.5pt; }}

QFrame#karte {{ background: {KARTE}; border: 1px solid {LINIE}; border-radius: 10px; }}
QFrame#kachel {{ background: {FELD}; border: 1px solid {LINIE}; border-radius: 8px; }}
QFrame#kachel:hover {{ border-color: {TEAL_DUNKEL}; }}
QLabel#kachelName {{ color: {TEXT_GEDAEMPFT}; font-size: 8pt; font-weight: 600; letter-spacing: 1px; }}
QLabel#kachelWert {{ color: {TEAL}; font-size: 11pt; }}
QLabel#kachelQuelle {{ color: {TEXT_GEDAEMPFT}; font-size: 7.5pt; }}

QPushButton {{ background: {KARTE}; color: {TEXT}; border: 1px solid {LINIE}; border-radius: 7px;
              padding: 6px 14px; }}
QPushButton:hover {{ border-color: {TEAL}; color: {TEAL}; }}
QPushButton:pressed {{ background: {TEAL_DUNKEL}; }}
QPushButton:disabled {{ color: #4A515C; border-color: {LINIE}; }}
QPushButton#primaer {{ background: {TEAL}; color: #0B1F1C; border: 1px solid {TEAL}; font-weight: 600; }}
QPushButton#primaer:hover {{ background: #4FE0CB; color: #0B1F1C; }}
QPushButton::menu-indicator {{ subcontrol-origin: padding; subcontrol-position: right center; right: 6px; }}

QLineEdit {{ background: {FELD}; border: 1px solid {LINIE}; border-radius: 7px; padding: 6px 10px;
            selection-background-color: {TEAL_DUNKEL}; }}
QLineEdit:focus {{ border-color: {TEAL}; }}

QTreeWidget, QTableWidget, QListWidget {{ background: {FELD}; alternate-background-color: #12161B;
    border: 1px solid {LINIE}; border-radius: 8px; gridline-color: {LINIE};
    selection-background-color: {TEAL_DUNKEL}; selection-color: {TEXT}; }}
QTreeWidget::item, QListWidget::item {{ padding: 4px 2px; border: none; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {KARTE_HOVER}; }}
QTreeWidget::item:selected, QListWidget::item:selected, QTableWidget::item:selected {{
    background: {TEAL_DUNKEL}; color: {TEXT}; }}
QTableWidget::item {{ padding: 3px 6px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {KARTE}; color: {TEXT_GEDAEMPFT}; border: none;
    border-bottom: 1px solid {LINIE}; padding: 6px 8px; font-weight: 600; }}
QTableCornerButton::section {{ background: {KARTE}; border: none; }}

QTabWidget::pane {{ border: none; top: 0px; background: transparent; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: {KARTE}; color: {TEXT_GEDAEMPFT}; border: 1px solid {LINIE}; padding: 7px 16px;
    margin-right: 4px; border-radius: 7px; }}
QTabBar::tab:selected {{ background: {TEAL}; color: #0B1F1C; border-color: {TEAL}; font-weight: 600; }}
QTabBar::tab:hover:!selected {{ color: {TEAL}; border-color: {TEAL}; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2E3440; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {TEAL_DUNKEL}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2E3440; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {TEAL_DUNKEL}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; border: none; width: 0; height: 0; }}

QMenu {{ background: {KARTE}; border: 1px solid {LINIE}; border-radius: 8px; padding: 5px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: 5px; background: transparent; }}
QMenu::item:selected {{ background: {TEAL_DUNKEL}; color: {TEAL}; }}
QMenu::separator {{ height: 1px; background: {LINIE}; margin: 4px 6px; }}

QToolTip {{ background: {KARTE}; color: {TEXT}; border: 1px solid {LINIE}; padding: 5px 8px; }}
QProgressBar {{ background: {FELD}; border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {TEAL}; border-radius: 2px; }}
QSplitter::handle {{ background: transparent; width: 8px; }}
QStatusBar {{ background: {FENSTER}; color: {TEXT_GEDAEMPFT}; border-top: 1px solid {LINIE}; }}
QStatusBar::item {{ border: none; }}
QMessageBox {{ background: {KARTE}; }}
"""
