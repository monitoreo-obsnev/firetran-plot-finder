"""
Self-test of the program (`launcher.py --selftest`), above all for the executables: checks that
nothing is missing inside them (modules, PROJ and GDAL data, logos, the engine code) and that
the app runs its first step without errors. The build on GitHub Actions runs it after
PyInstaller: a web server that answers is not enough, Streamlit answers even if app.py fails.

Prints one line per check and returns the number of failures (0 = all well).
"""
from __future__ import annotations

import os
import sys
import tempfile
import traceback
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent


def _modules():
    import importlib
    for name in ('protocol', 'engine', 'export', 'fieldsheets', 'gee', 'geotiff', 'landcover',
                 'links', 'maps', 'plots', 'severity', 'storage', 'topo', 'ui'):
        importlib.import_module('firetran.' + name)
    import ee                         # noqa: F401  (Earth Engine)
    import streamlit_folium           # noqa: F401
    import altair                     # noqa: F401
    return 'firetran, ee, streamlit_folium, altair'


def _files():
    need = ['app.py', 'assets/logo_ugr.png', 'assets/logo_iista.svg', 'assets/logo_obsnev.png',
            'assets/logo_miciu_ue_aei.png', 'engine/run_fire.sh', 'engine/run_fire.py',
            'engine/variables/ejecutar.py', 'engine/variables/ehvars/sentinel2.py']
    missing = [n for n in need if not (APP_DIR / n).is_file()]
    if missing:
        raise FileNotFoundError(', '.join(missing))
    return f'{len(need)} files next to the program'


def _proj():
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, 25830, always_xy=True).transform(-3.6, 37.1)
    if not (440000 < x < 460000 and 4100000 < y < 4120000):
        raise ValueError(f'wrong transform: {x:.0f}, {y:.0f}')
    return 'pyproj with its PROJ data'


def _gpkg(tmp: Path):
    import geopandas as gpd
    from shapely.geometry import Point
    f = tmp / 'test.gpkg'
    gpd.GeoDataFrame({'plot': ['B01']}, geometry=[Point(-3.6, 37.1)], crs=4326).to_file(
        f, layer='plots', driver='GPKG')
    back = gpd.read_file(f, layer='plots').to_crs(25830)
    if len(back) != 1:
        raise ValueError('the GeoPackage did not read back')
    return 'GeoPackage written and read (pyogrio/GDAL)'


def _figures(tmp: Path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    import tifffile
    import yaml
    from PIL import Image
    from scipy import ndimage
    fig, ax = plt.subplots(figsize=(2, 2))
    ax.plot([0, 1], [0, 1])
    fig.savefig(tmp / 'fig.png')
    plt.close(fig)
    Image.open(tmp / 'fig.png').convert('RGB').save(tmp / 'fig.jpg')
    tifffile.imwrite(tmp / 'a.tif', np.arange(16, dtype='uint8').reshape(4, 4))
    if tifffile.imread(tmp / 'a.tif').sum() != 120:
        raise ValueError('GeoTIFF read back wrong')
    ndimage.binary_erosion(np.ones((5, 5), bool))
    yaml.safe_dump({'ok': True})
    return 'matplotlib, Pillow, tifffile, scipy, yaml'


def _map():
    import folium
    from firetran import maps
    b = [[37.0, -3.7], [37.2, -3.5]]
    m = maps.base(b)
    maps.overlay(m, 'Burn severity (RBR)', 'data:image/png;base64,iVBORw0KGgo=', b)
    control = folium.LayerControl(collapsed=False).add_to(m)
    maps._opacity_sliders(m, control)
    html = m.get_root().render()
    if 'Burn severity' not in html:
        raise ValueError('the map did not render')
    return 'folium map with the opacity sliders'


def _window():
    import webview                    # noqa: F401
    if sys.platform == 'win32':
        import clr                    # noqa: F401  (pythonnet, for Edge WebView2)
    return 'pywebview' + (' + pythonnet' if sys.platform == 'win32' else '')


def _app(tmp: Path):
    from streamlit.testing.v1 import AppTest
    os.environ['FIRETRAN_DATA_DIR'] = str(tmp / 'FIRETRAN')
    at = AppTest.from_file(str(APP_DIR / 'app.py'), default_timeout=120).run()
    if at.exception:
        raise RuntimeError(' | '.join(str(e.value)[:300] for e in at.exception))
    if not any('MonitorEO4Restoration' in (m.value or '') for m in at.markdown):
        raise RuntimeError('the app ran but its text is not there')
    return 'app.py runs step 1 without errors'


def run() -> int:
    from firetran import __date__, __version__
    print(f'MonitorEO4Restoration {__version__} ({__date__}) self-test', flush=True)
    print(f'  program folder: {APP_DIR}', flush=True)
    failures = 0
    with tempfile.TemporaryDirectory(prefix='firetran_selftest_') as t:
        tmp = Path(t)
        checks = [('modules', _modules), ('files', _files), ('projections', _proj),
                  ('vector files', lambda: _gpkg(tmp)), ('figures', lambda: _figures(tmp)),
                  ('maps', _map), ('window', _window), ('app', lambda: _app(tmp))]
        for name, fn in checks:
            try:
                print(f'  ok    {name}: {fn()}', flush=True)
            except Exception as exc:                     # noqa: BLE001
                failures += 1
                print(f'  FAIL  {name}: {type(exc).__name__}: {exc}', flush=True)
                traceback.print_exc()
    print('All well.' if not failures else f'{failures} check(s) failed.', flush=True)
    return failures
