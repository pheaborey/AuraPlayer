# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['installer/setup_app.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/BT2/Desktop/AI Projects/AuraPlayer/dist/Aura Player', '_payload/Aura Player'), ('C:/Users/BT2/Desktop/AI Projects/AuraPlayer/installer/build/uninstall.exe', '_payload'), ('C:/Users/BT2/Desktop/AI Projects/AuraPlayer/installer/assets/aura.ico', '_payload')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Aura Player Setup',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['C:/Users/BT2/Desktop/AI Projects/AuraPlayer/installer/assets/aura.ico'],
)
