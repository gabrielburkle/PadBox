# -*- mode: python ; coding: utf-8 -*-
# Gera dist\PadBox\PadBox.exe (pasta com tudo dentro). Uso: pyinstaller --noconfirm padbox.spec

a = Analysis(
    ["padbox.py"],
    pathex=[],
    binaries=[],
    datas=[("assets", "assets")],
    hiddenimports=["PySide6.QtMultimedia", "PySide6.QtSvg"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PadBox",
    debug=False,
    strip=False,
    upx=False,
    console=False,                       # sem janela preta
    icon="assets/padbox2.ico",
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="PadBox")
