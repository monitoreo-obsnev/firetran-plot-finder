"""
FIRETRAN engine: the HFTs of one fire, with the method of the Granada pilot
(Los Guájares 2022), run inside the eHabitat+ environment (GDAL, GRASS GIS, R).

On Windows it runs in WSL (Ubuntu); on macOS and Linux, directly. The app launches
it and reads what it leaves in the fire folder.

Steps:
  vars   the 14 variables of the pilot with variables_ehabitat (engine/variables):
         EVI, NDWI and albedo (mean, seasonal SD, day of the maximum) from Sentinel-2
         in the 4 calendar years before the fire; air temperature mean and SD (CHELSA
         monthly); annual precipitation (CHELSA 1981-2010 downscaled with altitude);
         slope and TWI (Copernicus DEM, GRASS r.watershed). Same 10 m grid as the
         app (perimeter bounding box + 2 km, aligned with Sentinel-2).
  hft    the land-cover mask of the app applied to the 14 variables, then the HFT
         model of eHabitat+ (setup.py + run_hft.py) with the pilot settings.

Usage (inside the environment):
  python run_fire.py --fire-dir /path/to/FIRETRAN/<fire code> [--steps vars,hft]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'variables'))

STUDY_MARGIN_M = 2000
TEMP_LAST_YEAR = 2019           # CHELSA monthly ends in December 2019
# the 14 variables of the pilot, in the order of the file names of the pilot
VARIABLES = [
    ('slope', 'ref', '4_Pendiente_grados_CopernicusDEM'),
    ('twi', 'ref', '7_TWI_CopernicusDEM'),
    ('albedo_dmax', 'efa', 'EFA_Albedo_DMAX_DOY_S2'),
    ('albedo_mean', 'efa', 'EFA_Albedo_media_S2'),
    ('albedo_sd', 'efa', 'EFA_Albedo_SD_S2'),
    ('evi_dmax', 'efa', 'EFA_EVI_DMAX_DOY_S2'),
    ('evi_mean', 'efa', 'EFA_EVI_media_S2'),
    ('evi_sd', 'efa', 'EFA_EVI_SD_S2'),
    ('ndwi_dmax', 'efa', 'EFA_NDWI_DMAX_DOY_S2'),
    ('ndwi_mean', 'efa', 'EFA_NDWI_media_S2'),
    ('ndwi_sd', 'efa', 'EFA_NDWI_SD_S2'),
    ('temp_mean', 'efa', 'EFA_TempAire_media_CHELSA'),
    ('temp_sd', 'efa', 'EFA_TempAire_SD_CHELSA'),
    ('precip', 'efa', 'PrecipAnual_mm_CHELSA1981-2010'),
]


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def status(fire_dir: Path, **kw):
    """engine_status.json in the fire folder: what the app shows while it runs."""
    f = fire_dir / 'engine_status.json'
    try:
        d = json.loads(f.read_text(encoding='utf-8'))
    except Exception:                                    # noqa: BLE001
        d = {}
    d.update(kw, updated=dt.datetime.now().isoformat(timespec='seconds'))
    f.write_text(json.dumps(d, indent=2), encoding='utf-8')


def to_local(path: str) -> str:
    """A Windows path written by the app (C:\\Users\\...) as seen from WSL (/mnt/c/...)."""
    if len(path) > 2 and path[1] == ':' and os.name != 'nt':
        return '/mnt/' + path[0].lower() + path[2:].replace('\\', '/')
    return path


def years_before(fire_start: str) -> tuple[int, int]:
    y = int(fire_start[:4])
    return y - 4, y - 1


# ---------------------------------------------------------------- step vars
def vars_config(fire_dir: Path, work: Path, project: dict, grid: dict) -> Path:
    import yaml
    y0, y1 = years_before(project['fire_start'])
    t1 = min(y1, TEMP_LAST_YEAR)
    grass = shutil.which('grass') or shutil.which('grass85') or shutil.which('grass84')
    cfg = {
        'nombre': 'FT',
        'salida': str(work / 'vars'),
        'cache': str(work / 's2_cache'),
        'descargas': str(work / 'downloads'),
        'zona': {'vector': to_local(project['perimeter_file']), 'margen_m': STUDY_MARGIN_M,
                 'epsg': int(grid['epsg'])},
        'resolucion': 10,
        'periodo': {'inicio': f'{y0}-01-01', 'fin': f'{y1}-12-31',
                    'etiqueta': f'preincendio_{y0}-{y1}'},
        'pasos': ['relieve', 'clima', 'twi', 'sentinel2', 'efas', 'temperatura', 'salidas'],
        'temperatura': {'calcular': True, 'anios': [t1 - 1, t1]},
        'twi': {'calcular': True, 'grass': grass, 'recuadro_utm': None, 'margen_m': 30000},
        'referencia': {'variables': ['pendiente', 'precip_anual', 'twi']},
        'mascara': {'aplicar': False},
    }
    f = work / 'variables.yaml'
    f.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
    return f


def run_vars(fire_dir: Path, work: Path, project: dict, grid: dict):
    from ehvars import util
    from ehvars.config import Proyecto
    import ejecutar
    cfg = vars_config(fire_dir, work, project, grid)
    p = Proyecto(str(cfg))
    g = p.rej
    if (g.bounds[0], g.bounds[3], g.nx, g.ny) != (grid['x0'], grid['y0'], grid['width'], grid['height']):
        log(f'WARNING: variables grid {g} differs from the app grid {grid}')
    os.makedirs(p.salida, exist_ok=True)
    util.registro(os.path.join(p.salida, 'registro.txt'))
    for i, step in enumerate(p.c['pasos']):
        status(fire_dir, state='running', step='vars', detail=step,
               progress=round(i / len(p.c['pasos']), 2))
        t = time.time()
        log(f'=== {step}')
        ejecutar.PASOS[step](p)
        log(f'=== {step}: {(time.time() - t) / 60:.1f} min')
    return p


def collect_vars(p) -> dict:
    """The 14 files of the pilot set from the outputs of variables_ehabitat."""
    found = {}
    for key, where, pattern in VARIABLES:
        folder = Path(p.dir_ref if where == 'ref' else p.dir_efas)
        hits = sorted(f for f in folder.glob('*.tif') if pattern in f.name and 'QA' not in f.name)
        if not hits and key == 'precip':
            hits = sorted(Path(p.dir_ref).glob('*PrecipAnual*.tif'))
        if not hits:
            raise FileNotFoundError(f'variable {key} ({pattern}) not found in {folder}')
        found[key] = str(hits[0])
    return found


# ---------------------------------------------------------------- step hft
EHABPY_SRC = Path(os.environ.get('FIRETRAN_EHABPY', Path.home() / 'FIRETRAN_engine' / 'ehabpy'))
EHABPY_SKIP = ('results', 'inVars', 'inVars_1km', 'pas', 'similarity_fit_examples', 'algorithm_comparison',
               'classification_comparison', 'feature_comparison', 'threshold_comparison', '.git', 'app',
               'docs')


def prepare_ehabpy(work: Path) -> Path:
    """A copy of the eHabitat+ code for this fire (config.py, pa/ and results/ are per fire)."""
    dst = work / 'ehabpy'
    if not (dst / 'segm_optim' / 'run_hft.py').exists():
        if not (EHABPY_SRC / 'segm_optim' / 'run_hft.py').exists():
            raise FileNotFoundError(f'eHabitat+ code not found in {EHABPY_SRC} (set FIRETRAN_EHABPY)')
        shutil.copytree(EHABPY_SRC, dst, ignore=shutil.ignore_patterns(*EHABPY_SKIP))
    for d in ('inVars', 'segm_optim/pa', 'segm_optim/results'):
        (dst / d).mkdir(parents=True, exist_ok=True)
    return dst


def masked_variables(fire_dir: Path, files: dict, grid: dict, out: Path):
    """The 14 variables on the app grid, NoData outside the app's land-cover mask."""
    import numpy as np
    from osgeo import gdal
    gdal.UseExceptions()
    m = np.load(fire_dir / 'mask.npz')['mask']
    if m.shape != (grid['height'], grid['width']):
        raise ValueError(f"the mask ({m.shape}) is not on the grid of the fire; create the mask again "
                         f"(step 3) after the severity (step 2)")
    s = grid['res']
    bounds = (grid['x0'], grid['y0'] - grid['height'] * s, grid['x0'] + grid['width'] * s, grid['y0'])
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for key, f in files.items():
        ds = gdal.Warp('', f, format='MEM', outputBounds=bounds, xRes=s, yRes=s, dstSRS=f"EPSG:{grid['epsg']}",
                       resampleAlg='near', dstNodata=-9999)
        a = ds.GetRasterBand(1).ReadAsArray().astype('float32')
        a[~m] = -9999
        a[~np.isfinite(a)] = -9999
        dst = gdal.GetDriverByName('GTiff').Create(str(out / Path(f).name), grid['width'], grid['height'], 1,
                                                  gdal.GDT_Float32, ['COMPRESS=DEFLATE', 'PREDICTOR=2', 'TILED=YES'])
        dst.SetGeoTransform(ds.GetGeoTransform())
        dst.SetProjection(ds.GetProjection())
        b = dst.GetRasterBand(1)
        b.SetNoDataValue(-9999)
        b.WriteArray(a)
        b.SetDescription(key)
        dst = None
        log(f'  {key}: {100 * (a != -9999).mean():.1f} % of the study area with data')


def study_area(grid: dict, path: Path):
    """The study area of eHabitat+: the rectangle of the grid (perimeter + 2 km), as in the pilot."""
    from osgeo import ogr, osr
    s = grid['res']
    x0, y1 = grid['x0'], grid['y0']
    x1, y0 = x0 + grid['width'] * s, y1 - grid['height'] * s
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(int(grid['epsg']))
    if path.exists():
        path.unlink()
    ds = ogr.GetDriverByName('GPKG').CreateDataSource(str(path))
    lyr = ds.CreateLayer('study_area', srs, ogr.wkbPolygon)
    ring = ogr.Geometry(ogr.wkbLinearRing)
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)):
        ring.AddPoint_2D(x, y)
    poly = ogr.Geometry(ogr.wkbPolygon)
    poly.AddGeometry(ring)
    f = ogr.Feature(lyr.GetLayerDefn())
    f.SetGeometry(poly)
    lyr.CreateFeature(f)
    ds = None


def run(cmd, cwd, fire_dir, detail):
    import subprocess
    status(fire_dir, state='running', step='hft', detail=detail)
    log('$', ' '.join(str(c) for c in cmd))
    # no keyboard: a script that asks something must not wait for an answer that never comes
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError(f'{detail} failed (exit {r.returncode})')


def run_hft(fire_dir: Path, work: Path, grid: dict, files: dict) -> Path:
    eh = prepare_ehabpy(work)
    so = eh / 'segm_optim'
    log('Applying the land-cover mask to the 14 variables')
    status(fire_dir, state='running', step='hft', detail='mask')
    masked_variables(fire_dir, files, grid, eh / 'inVars' / 'firetran')
    for f in (so / 'pa').glob('*'):
        f.unlink()
    sa = so / 'pa' / f'{fire_dir.name.replace("-", "_")}.gpkg'
    study_area(grid, sa)
    cfg = (so / 'config.py').read_text(encoding='utf-8')
    import re
    cfg = re.sub(r"^INVARS_FOLDER = .*$", "INVARS_FOLDER = 'firetran'", cfg, flags=re.M)
    (so / 'config.py').write_text(cfg, encoding='utf-8')
    run([sys.executable, 'setup.py', '--study-area', sa.relative_to(so), '--grassdb', work / 'grassdata',
         '--overwrite'], so, fire_dir, 'setup')
    # the results of earlier runs of this fire would make run_hft.py ask whether to replace them
    for old in (so / 'results').glob('*/firetran*'):
        shutil.rmtree(old, ignore_errors=True)
    run([sys.executable, 'run_hft.py', '--scenario', 'firetran'], so, fire_dir, 'HFT model')
    return so / 'results'               # eHabitat+ writes its results in segm_optim/results


# ---------------------------------------------------------------- results for the app
def export_results(fire_dir: Path, results: Path, grid: dict) -> dict:
    """The HFTs of the suggested cut ('optim') on the app grid -> <fire>/hft/:
    hft.npz (uint8, 0 = no HFT), hft.gpkg (polygons), hft_means.csv, figures and hft.json."""
    import csv

    import numpy as np
    from osgeo import gdal
    gdal.UseExceptions()
    run_dirs = [d for d in results.glob('*/firetran') if d.is_dir()]
    if not run_dirs:
        raise FileNotFoundError(f'no results of the HFT model in {results}')
    run_dir = run_dirs[0]
    shp = sorted(run_dir.glob('p*/park_segm_*_optim_class.shp'))
    if not shp:
        raise FileNotFoundError(f'the HFT model suggested no cut in {run_dir}')
    shp = shp[0]
    cut_dir = shp.parent
    out = fire_dir / 'hft'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    s = grid['res']
    bounds = (grid['x0'], grid['y0'] - grid['height'] * s, grid['x0'] + grid['width'] * s, grid['y0'])
    ds = gdal.Rasterize('', str(shp), format='MEM', outputBounds=bounds, xRes=s, yRes=s,
                        attribute='hft', outputType=gdal.GDT_Byte, noData=0, initValues=0)
    hft = ds.GetRasterBand(1).ReadAsArray().astype('uint8')
    np.savez_compressed(out / 'hft.npz', hft=hft)
    gdal.VectorTranslate(str(out / 'hft.gpkg'), str(shp), format='GPKG', layerName='hft',
                         geometryType='MULTIPOLYGON')
    means = sorted(cut_dir.glob('hft_means_*.csv'))
    if means:
        shutil.copy(means[0], out / 'hft_means.csv')
    for pattern in ('heatmap_*_hft_profiles.png', 'map_*_segms_hclust.png', 'pca_biplot_*_hft.png',
                    'boxplot_*_hft_pixels.png', 'hft_colours_*.csv', '*_class_fields.csv'):
        for f in cut_dir.glob(pattern):
            shutil.copy(f, out / f.name)
    for f in ('parameters.yaml', 'processing_metadata.txt'):
        if (run_dir / f).exists():
            shutil.copy(run_dir / f, out / f)
    colours = {}
    cut = cut_dir.name
    threshold = None
    if means:
        with open(means[0], encoding='utf-8') as fh:
            rows = list(csv.reader(fh, delimiter=' '))
        head, first = rows[0], rows[1] if len(rows) > 1 else []
        if 'threshold' in head and first:
            threshold = float(first[head.index('threshold')])
        if 'HFT' in head and 'colour' in head:
            colours = {int(r[head.index('HFT')]): r[head.index('colour')].strip('"') for r in rows[1:]}
    n = int(hft.max())
    version = None                         # the release of eHabitat+ that made these HFTs
    readme = results.parent.parent / 'README.md'
    if readme.exists():
        import re
        m = re.search(r'^### \[(\d+(?:\.\d+)+)\]', readme.read_text(encoding='utf-8'), flags=re.M)
        version = m.group(1) if m else None
    info = {'cut': cut, 'threshold': threshold, 'n_hft': n, 'colours': colours, 'ehabpy_version': version,
            'area_ha': {str(k): round(float((hft == k).sum() * s * s / 1e4), 1) for k in range(1, n + 1)},
            'ehabpy_results': str(run_dir), 'created': dt.datetime.now().isoformat(timespec='seconds')}
    (out / 'hft.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    log(f'{n} HFTs (cut {cut}, threshold {threshold}) written to {out}')
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--fire-dir', required=True)
    ap.add_argument('--work', default=None, help='working folder (default ~/FIRETRAN_engine/<code>)')
    ap.add_argument('--steps', default='vars,hft')
    a = ap.parse_args()
    fire_dir = Path(to_local(a.fire_dir))
    project = json.loads((fire_dir / 'project.json').read_text(encoding='utf-8-sig'))
    grid = json.loads((fire_dir / 'severity.json').read_text(encoding='utf-8'))['grid']
    code = fire_dir.name
    work = Path(a.work or Path.home() / 'FIRETRAN_engine' / code)
    work.mkdir(parents=True, exist_ok=True)
    steps = a.steps.split(',')
    t0 = time.time()
    try:
        if 'vars' in steps:
            p = run_vars(fire_dir, work, project, grid)
            files = collect_vars(p)
            (work / 'variables.json').write_text(json.dumps(files, indent=2), encoding='utf-8')
            status(fire_dir, vars_done=True, vars_minutes=round((time.time() - t0) / 60, 1))
            log(f'14 variables ready ({(time.time() - t0) / 60:.0f} min)')
        if 'hft' in steps:
            files = json.loads((work / 'variables.json').read_text(encoding='utf-8'))
            results = run_hft(fire_dir, work, grid, files)
            export_results(fire_dir, results, grid)
    except Exception as e:                               # noqa: BLE001
        status(fire_dir, state='failed', error=f'{type(e).__name__}: {e}')
        raise
    status(fire_dir, state='done', step=','.join(steps), progress=1.0,
           minutes=round((time.time() - t0) / 60, 1))


if __name__ == '__main__':
    main()
