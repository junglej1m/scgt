# PyInstaller spec for SCGT.exe
# Run: pyinstaller SCGT.spec

import os
block_cipher = None

_HERE = os.path.abspath('.')

_datas = [
    ('data',      'data'),
    ('assets',    'assets'),
    ('ac_plugin', 'ac_plugin'),
    ('config.py', '.'),
]

# Licensed base-pack builds ship a populated bundled_content/ tree.
# Skip it entirely in open-source builds where the folder is absent/empty.
_bundled_dir = os.path.join(_HERE, 'bundled_content')
if os.path.isdir(_bundled_dir) and os.listdir(_bundled_dir):
    _datas.append(('bundled_content', 'bundled_content'))

# Icon is optional — only set if present, since PyInstaller errors on a
# missing icon path rather than silently skipping it.
_icon_path = os.path.join(_HERE, 'assets', 'images', 'logo_scgt.ico')
_icon = _icon_path if os.path.isfile(_icon_path) else None

a = Analysis(
    ['SCGT.py'],
    pathex=[_HERE],
    binaries=[],
    datas=_datas,
    hiddenimports=[
        'winreg',
        'psutil',
        'pygame',
        'pygame.mixer',
        'pygame.font',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'numpy',
        'scipy',
        'PIL',
    ],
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
    name='SCGT',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # No console window — pure GUI app
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=_icon,
    version_file=None,
)
