"""
Topography and previous fires on the fire grid, from Google Earth Engine:

  elevation, slope (degrees), aspect (degrees)   Copernicus DEM GLO-30 (the DEM of the
                                                  pilot's slope and TWI)
  reburn (0/1)                                    burned in the 20 years before the fire,
                                                  MODIS burned area MCD64A1 (500 m, 2000-)

Saved as topo.npz + topo.json in the fire folder; step 5 uses them to exclude steep
and recently burned pixels and to pair burned and control plots by topography.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np

REBURN_YEARS = 20
DEM = 'COPERNICUS/DEM/GLO30_2024_1'


def compute(grid: dict, fire_start: str, out_dir, progress=None) -> dict:
    import ee

    from . import gee
    say = progress or (lambda f, t: None)
    col = ee.ImageCollection(DEM).select('DEM')
    proj = col.first().projection()
    dem = col.mosaic().setDefaultProjection(proj).rename('elevation')
    terrain = ee.Terrain.products(dem)
    start = dt.date.fromisoformat(fire_start)
    t0 = max(dt.date(2000, 11, 1), dt.date(start.year - REBURN_YEARS, start.month, 1))
    # MCD64A1 is monthly (an image per month, dated the 1st): the month of the fire would
    # include the fire itself, so the window ends the month before
    t1 = dt.date(start.year, start.month, 1)
    burned = (ee.ImageCollection('MODIS/061/MCD64A1')
              .filterDate(t0.isoformat(), t1.isoformat()).select('BurnDate')
              .map(lambda i: i.gt(0)).max().unmask(0).rename('reburn'))
    img = ee.Image.cat([terrain.select(['elevation', 'slope', 'aspect']), burned])
    say(0.05, 'Downloading elevation, slope, aspect and previous fires')
    data = gee.read_grid(img, grid, ['elevation', 'slope', 'aspect', 'reburn'],
                         lambda f: say(0.05 + 0.9 * f, 'Downloading topography and previous fires'))
    out = Path(out_dir)
    np.savez_compressed(out / 'topo.npz', elevation=data[..., 0], slope=data[..., 1],
                        aspect=data[..., 2], reburn=np.nan_to_num(data[..., 3]).astype(bool))
    info = {'grid': grid, 'dem': DEM,
            'reburn': {'source': 'MODIS/061/MCD64A1', 'from': t0.isoformat(), 'to_before': t1.isoformat()},
            'computed': dt.datetime.now().isoformat(timespec='seconds')}
    (out / 'topo.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    say(1.0, 'Done')
    return info


def load(out_dir):
    out = Path(out_dir)
    j, z = out / 'topo.json', out / 'topo.npz'
    if not (j.exists() and z.exists()):
        return None, None
    return json.loads(j.read_text(encoding='utf-8')), dict(np.load(z))
