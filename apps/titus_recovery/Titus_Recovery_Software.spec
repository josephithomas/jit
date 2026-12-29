# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller single-file executable spec for Titus Recovery Software."""

import os

block_cipher = None

datas = [
    ('app_icon.ico', '.'),
    ('app_icon.png', '.'),
    ('README.md', '.'),
    ('recovery_app', 'recovery_app'),
]

agent_core_dir = os.path.abspath(os.path.join('..', '..', 'agent_core'))
if os.path.isdir(agent_core_dir):
    datas.append((agent_core_dir, 'agent_core'))

binaries = []
for candidate in (
    os.path.join('engine', 'target', 'release', 'titus-reclaim-engine.exe'),
    os.path.join('engine', 'target', 'release', 'titus-reclaim-engine'),
    os.path.join('engine', 'target', 'debug', 'titus-reclaim-engine.exe'),
    os.path.join('engine', 'target', 'debug', 'titus-reclaim-engine'),
):
    if os.path.isfile(candidate):
        binaries.append((candidate, '.'))
        break

hiddenimports = [
    'PyQt6',
    'PyQt6.QtCore',
    'PyQt6.QtGui',
    'PyQt6.QtWidgets',
    'PIL',
    'agent_core',
    'agent_core.providers',
    'agent_core.providers.free_providers',
    'recovery_app',
    'recovery_app.core',
    'recovery_app.core.models',
    'recovery_app.core.python_carver',
    'recovery_app.core.drive_discovery',
    'recovery_app.core.disk_imager',
    'recovery_app.core.virtual_raid',
    'recovery_app.core.reclaim_bridge',
    'recovery_app.core.chatbot_service',
    'recovery_app.ui',
    'recovery_app.ui.advanced_dialogs',
    'recovery_app.ui.assets',
    'recovery_app.ui.theme',
    'recovery_app.ui.title_bar',
    'recovery_app.ui.search_bar',
    'recovery_app.ui.hex_preview_widget',
    'recovery_app.ui.chatbot_panel',
    'recovery_app.ui.main_window',
]

a = Analysis(
    ['run_recovery.py'],
    pathex=['.', '../..'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'pandas', 'scipy', 'statsmodels', 'pyarrow'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Titus_Recovery_Software',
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
    uac_admin=True,
    icon='app_icon.ico',
)
