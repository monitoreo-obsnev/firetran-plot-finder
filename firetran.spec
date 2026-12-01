# -*- mode: python ; coding: utf-8 -*-
"""
firetran.spec: PyInstaller recipe of the executables of MonitorEO4Restoration (as borreguil.spec
of the Borreguiles app).

It makes a self-contained folder (onedir) with the program `MonitorEO4Restoration`. Each system
is built on itself (PyInstaller cannot build for another one): GitHub Actions does it
(.github/workflows/build.yml).

    pyinstaller firetran.spec --noconfirm
    dist/MonitorEO4Restoration/MonitorEO4Restoration --selftest

The HFT engine (step 4: GDAL, GRASS GIS and R of eHabitat+) is NOT inside: it is installed apart
(wiki/Installation.md). Only its code (engine/) travels with the program, which copies it to
the Linux side when it runs it.
"""
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata

# the .spec runs with exec(): PyInstaller gives SPECPATH instead of __file__
APP_DIR = Path(globals().get('SPECPATH', os.getcwd())).resolve()

datas, binaries, hiddenimports = [], [], []


def add_package(name, with_metadata=True):
    """Data, binaries and submodules of a package (without its test suites)."""
    global datas, binaries, hiddenimports
    try:
        d, b, h = collect_all(name)
    except Exception as exc:                     # noqa: BLE001
        print(f'[spec] LEFT OUT (not installed): {name} -> {exc}')
        return
    datas += d
    binaries += b
    # the test suites of numpy/scipy/pandas weigh hundreds of MB; filtered here and not with
    # `excludes`, which would break hidden imports that collect_all already declared
    hiddenimports += [m for m in h if '.tests' not in m and '.test_' not in m
                      and not m.endswith('.conftest')]
    if with_metadata:
        try:
            datas += copy_metadata(name)
        except Exception:                        # noqa: BLE001
            pass
    print(f'[spec] included: {name}')


# --- interface: Streamlit needs its static files and metadata (it checks its version) -----
add_package('streamlit')
datas += collect_data_files('streamlit', include_py_files=True)
for meta in ('streamlit', 'altair', 'pandas', 'numpy', 'pyarrow', 'packaging', 'click',
             'tornado', 'watchdog', 'gitpython', 'pydeck', 'protobuf'):
    try:
        datas += copy_metadata(meta)
    except Exception:                            # noqa: BLE001
        pass

# --- maps and charts ----------------------------------------------------------------------
for pkg in ('altair', 'folium', 'streamlit_folium', 'branca', 'jinja2', 'matplotlib'):
    add_package(pkg)

# --- geospatial (pyproj and pyogrio carry the PROJ and GDAL data) ------------------------
for pkg in ('pyproj', 'geopandas', 'shapely', 'pyogrio'):
    add_package(pkg)

# --- its own window: the pyinstaller-hooks-contrib hooks bring the DLLs and JavaScript;
# launcher.py imports webview inside a function, so it is declared here. Windows: pythonnet.
hiddenimports += ['webview']
if sys.platform == 'win32':
    hiddenimports += ['clr', 'clr_loader']

# --- data ---------------------------------------------------------------------------------
for pkg in ('numpy', 'pandas', 'scipy', 'tifffile', 'PIL', 'yaml'):
    add_package(pkg)

# --- online services (Earth Engine through the MonitorEO broker) ---------------------------
for pkg in ('ee', 'google', 'google_auth_httplib2', 'googleapiclient', 'httplib2',
            'requests', 'certifi', 'urllib3', 'charset_normalizer'):
    add_package(pkg)

hiddenimports += [
    'streamlit.runtime.scriptrunner.magic_funcs',
    'streamlit.web.bootstrap',
    'streamlit.testing.v1',                      # the self-test runs app.py with it
    'pandas._libs.tslibs.base',
    'encodings.idna',
    'fileinput',                                 # numpy.f2py imports them lazily
    'numpy.f2py',
]

# --- the app itself -------------------------------------------------------------------------
# The firetran package goes in as code (its imports analysed); app.py goes as a file, because
# Streamlit runs it as a script. ui.py and engine.py find assets/ and engine/ next to it.
# The modules are listed from the files: collect_submodules('firetran') found nothing on GitHub
# Actions (the package is not importable while the .spec runs) and app.py failed (01-12-2026).
hiddenimports += ['firetran'] + ['firetran.' + p.stem for p in sorted((APP_DIR / 'firetran').glob('*.py'))
                                 if p.stem != '__init__']
datas.append((str(APP_DIR / 'app.py'), '.'))
for folder in ('assets', 'engine'):
    for p in (APP_DIR / folder).rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('.'):
            datas.append((str(p), str(p.parent.relative_to(APP_DIR))))
datas.append((str(APP_DIR / 'LICENSE'), '.'))

# Files left out of the final list (after Analysis, because PyInstaller's own hooks add them):
# - streamlit/.agents/ (Streamlit 1.58): guides for coding assistants, not used by the app,
#   with paths so deep that Windows cannot copy them (over 260 characters, 01-12-2026);
# - the descriptions of ~500 Google APIs in googleapiclient (90 MB): Earth Engine downloads
#   its own (ee: static_discovery=False), so only earthengine's is kept.
def _left_out(dest_name):
    p = Path(dest_name)
    if '.agents' in p.parts:
        return True
    return 'discovery_cache' in p.parts and p.parent.name == 'documents' \
        and not p.name.startswith('earthengine')

# Packages the app does not use (some come in through optional imports of others).
excludes = ['tkinter', 'notebook', 'jupyter', 'IPython', 'ipywidgets', 'sphinx', 'torch',
            'tensorflow', 'numba', 'dask', 'cupy', 'skimage', 'sklearn', 'rasterio', 'fiona',
            'planetary_computer', 'pystac_client', 'cv2', 'xarray', 'pytest', 'selenium']

icon = APP_DIR / 'assets' / ('icon.icns' if sys.platform == 'darwin' else 'icon.ico')
if not icon.exists():
    icon = APP_DIR / 'assets' / 'icon.png'       # PyInstaller converts it (with Pillow)

a = Analysis(
    [str(APP_DIR / 'launcher.py')],
    pathex=[str(APP_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
a.datas = [entry for entry in a.datas if not _left_out(entry[0])]

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MonitorEO4Restoration',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # console=True: the console says where the fires are saved and shows the errors; and
    # without a console sys.stdout is None and print() would stop the program
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon) if icon.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='MonitorEO4Restoration',
)
