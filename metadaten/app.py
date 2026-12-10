"""Programmstart."""
from __future__ import annotations

import os
import sys


def start(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selbsttest" in argv:
        from .selbsttest import ausfuehren
        protokoll = None
        if "--protokoll" in argv:
            i = argv.index("--protokoll")
            protokoll = argv[i + 1] if i + 1 < len(argv) else None
        return ausfuehren(protokoll, oberflaeche="--ohne-oberflaeche" not in argv)

    if "--bericht" in argv:
        return _bericht_kommandozeile(argv)

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from .ui import theme
    from .ui.fenster import Hauptfenster
    from .ui.symbol import icon
    from .version import APP_NAME

    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Scorch1262." + APP_NAME)
        except Exception:  # noqa: BLE001
            pass
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    schrift = QFont("Segoe UI" if sys.platform.startswith("win") else app.font().family(), 10)
    app.setFont(schrift)
    app.setStyleSheet(theme.STIL)
    app.setWindowIcon(icon())
    fenster = Hauptfenster()
    fenster.show()
    dateien = [a for a in argv if not a.startswith("--") and os.path.exists(a)]
    if dateien:
        fenster.dateien_pruefen(dateien)
    return app.exec()


def _bericht_kommandozeile(argv) -> int:
    """--bericht DATEI [DATEI ...] [--json|--html] [--ausgabe ZIEL]"""
    from . import export
    from .analyse import analysieren

    ziel = None
    if "--ausgabe" in argv:
        i = argv.index("--ausgabe")
        ziel = argv[i + 1] if i + 1 < len(argv) else None
    art = "json" if "--json" in argv else ("html" if "--html" in argv else "txt")
    dateien = [a for a in argv if not a.startswith("--") and a != ziel and os.path.isfile(a)]
    if not dateien:
        return 2
    teile = []
    for d in dateien:
        b = analysieren(d)
        teile.append({"txt": export.als_text, "json": export.als_json, "html": export.als_html}[art](b))
    text = ("\n" if art != "txt" else "\n\n").join(teile)
    if ziel:
        with open(ziel, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    else:
        try:
            sys.stdout.write(text)
        except (AttributeError, OSError, UnicodeEncodeError):
            return 3
    return 0
