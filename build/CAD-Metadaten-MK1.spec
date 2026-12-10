# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Bauplan: eine einzelne exe ohne Konsole, mit Symbol und Versionsangaben.
# Aufruf aus dem Projektordner: pyinstaller --noconfirm --clean build/CAD-Metadaten-MK1.spec
import os
import runpy
import sys

WURZEL = os.path.abspath(os.path.join(SPECPATH, ".."))
VERSION = runpy.run_path(os.path.join(WURZEL, "metadaten", "version.py"))["APP_VERSION"]
NAME = "CAD-Metadaten-MK1"

versionsinfo = None
if sys.platform.startswith("win"):
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)
    zahlen = tuple(int(x) for x in (VERSION.split(".") + ["0", "0", "0"])[:4])
    versionsinfo = VSVersionInfo(
        ffi=FixedFileInfo(filevers=zahlen, prodvers=zahlen, mask=0x3F, flags=0x0, OS=0x40004,
                          fileType=0x1, subtype=0x0, date=(0, 0)),
        kids=[StringFileInfo([StringTable("040704B0", [
            StringStruct("CompanyName", "Scorch1262"),
            StringStruct("FileDescription", "CAD-Metadaten-MK1 - Metadaten aus CAD-, CAM- und 3D-Dateien"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", NAME),
            StringStruct("OriginalFilename", NAME + ".exe"),
            StringStruct("ProductName", NAME),
            StringStruct("ProductVersion", VERSION)])]),
            VarFileInfo([VarStruct("Translation", [0x0407, 1200])])])

a = Analysis(
    [os.path.join(WURZEL, "main.py")],
    pathex=[WURZEL],
    binaries=[],
    datas=[],
    hiddenimports=["olefile", "rhino3dm", "numpy", "uuid", "datetime", "enum", "json"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
              "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtPdf", "PySide6.QtPdfWidgets"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(WURZEL, "build", "icon.ico"),
    version=versionsinfo,
)
