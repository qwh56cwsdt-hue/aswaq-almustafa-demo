# -*- mode: python ; coding: utf-8 -*-

block_cipher = None
from pathlib import Path

project = Path(SPECPATH)

a = Analysis(
    ['run.py'],
    pathex=[str(project)],
    binaries=[],
    datas=[
        (str(project / 'app' / 'templates'), 'app/templates'),
        (str(project / 'app' / 'static'), 'app/static'),
    ],
    hiddenimports=['app', 'app.routes.auth', 'app.routes.main', 'app.routes.pos',
                   'app.routes.products', 'app.routes.customers', 'app.routes.purchases',
                   'app.routes.inventory', 'app.routes.reports', 'app.routes.employees',
                   'app.routes.expenses', 'app.routes.settings_routes', 'app.routes.api',
                   'app.routes.sync', 'app.routes.finance', 'openpyxl',
                   'waitress', 'webview', 'webview.platforms.winforms', 'webview.platforms.edgechromium',
                   'clr_loader', 'reportlab', 'reportlab.graphics', 'reportlab.graphics.barcode',
                   'reportlab.pdfbase', 'reportlab.pdfbase.ttfonts', 'reportlab.pdfbase.pdfmetrics',
                   'reportlab.lib.utils', 'PIL', 'arabic_reshaper', 'bidi', 'bidi.algorithm'],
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
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='AswaqAlMustafa',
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
    icon=None,
)
