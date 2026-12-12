# -*- mode: python ; coding: utf-8 -*-
import os

block_cipher = None

binaries_list = []
if os.path.exists('../desktop/bin/ffmpeg.exe'):
    binaries_list.append(('../desktop/bin/ffmpeg.exe', 'bin'))
if os.path.exists('../desktop/bin/ngrok.exe'):
    binaries_list.append(('../desktop/bin/ngrok.exe', 'bin'))

a = Analysis(
    ['../desktop/src/main.py'],
    pathex=['..'],
    binaries=binaries_list,
    datas=[
        ('../desktop/config/config.default.json', 'desktop/config'),
        ('../desktop/assets', 'desktop/assets') if os.path.exists('../desktop/assets') else ('../desktop/config', 'desktop/config'),
    ],
    hiddenimports=[
        'PyQt6',
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'sqlite3',
        'qrcode',
        'plyer',
        'keyring',
        'googleapiclient',
        'google_auth_oauthlib',
        'requests',
        'cryptography',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='BLACKOUT-RECEIVER',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='../desktop/assets/icon.ico' if os.path.exists('../desktop/assets/icon.ico') else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='BLACKOUT-RECEIVER',
)
