"""
Land-cover mask: which pixels are the vegetation to study. Plots are only placed
inside it (and it will also be used for the HFTs).

Three sources (FIRETRAN decision, 29-11-2026: CORINE, the user's own mask, and one
global map for countries outside Europe):
  - upload: the user's own map, a GeoTIFF of classes or polygons;
  - corine: CORINE Land Cover 100 m (Europe), the latest edition before the fire;
  - worldcover: ESA WorldCover 10 m (global), the edition before the fire if any.

Two stages, so that choosing classes is instant:
  1. load(): the land-cover codes on the fire grid -> landcover.npz / landcover.json
  2. build(): the mask from the chosen classes   -> mask.npz / mask.json
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import numpy as np

from . import geotiff
from . import protocol as P

CORINE_EDITIONS = (1990, 2000, 2006, 2012, 2018)
CORINE_CLASSES = {
    111: 'Continuous urban fabric', 112: 'Discontinuous urban fabric',
    121: 'Industrial or commercial units', 122: 'Road and rail networks',
    123: 'Port areas', 124: 'Airports', 131: 'Mineral extraction sites',
    132: 'Dump sites', 133: 'Construction sites', 141: 'Green urban areas',
    142: 'Sport and leisure facilities', 211: 'Non-irrigated arable land',
    212: 'Permanently irrigated land', 213: 'Rice fields', 221: 'Vineyards',
    222: 'Fruit trees and berry plantations', 223: 'Olive groves', 231: 'Pastures',
    241: 'Annual crops associated with permanent crops',
    242: 'Complex cultivation patterns',
    243: 'Agriculture with significant areas of natural vegetation',
    244: 'Agro-forestry areas', 311: 'Broad-leaved forest', 312: 'Coniferous forest',
    313: 'Mixed forest', 321: 'Natural grasslands', 322: 'Moors and heathland',
    323: 'Sclerophyllous vegetation', 324: 'Transitional woodland-shrub',
    331: 'Beaches, dunes, sands', 332: 'Bare rocks', 333: 'Sparsely vegetated areas',
    334: 'Burnt areas', 335: 'Glaciers and perpetual snow', 411: 'Inland marshes',
    412: 'Peat bogs', 421: 'Salt marshes', 422: 'Salines', 423: 'Intertidal flats',
    511: 'Water courses', 512: 'Water bodies', 521: 'Coastal lagoons', 522: 'Estuaries',
    523: 'Sea and ocean',
}
CORINE_DEFAULT = (311, 312, 313, 321, 322, 323, 324)

WORLDCOVER_EDITIONS = {2020: 'ESA/WorldCover/v100', 2021: 'ESA/WorldCover/v200'}
WORLDCOVER_CLASSES = {
    10: 'Tree cover', 20: 'Shrubland', 30: 'Grassland', 40: 'Cropland', 50: 'Built-up',
    60: 'Bare / sparse vegetation', 70: 'Snow and ice', 80: 'Permanent water bodies',
    90: 'Herbaceous wetland', 95: 'Mangroves', 100: 'Moss and lichen',
}
WORLDCOVER_DEFAULT = (10, 20, 30)

MASK_COLOURS = {1: (0, 200, 120, 150), 2: (40, 40, 40, 110)}   # in mask / excluded


def corine_edition(fire_year: int) -> tuple[int, str | None]:
    before = [e for e in CORINE_EDITIONS if e < fire_year]
    if before:
        return before[-1], None
    return CORINE_EDITIONS[0], ('There is no CORINE edition before this fire; the 1990 '
                                'edition is used.')


def worldcover_edition(fire_year: int) -> tuple[int, str | None]:
    before = [e for e in WORLDCOVER_EDITIONS if e < fire_year]
    if before:
        return before[-1], None
    return 2020, ('WorldCover only exists for 2020 and 2021, after this fire: burned '
                  'areas may appear as grassland or bare ground. CORINE or your own map '
                  'is better for this fire.')


# ---------------------------------------------------------------- stage 1: codes
def load(source: str, grid: dict, fire_year: int, out_dir, file: str = '',
         column: str = '', progress=None) -> dict:
    """Land-cover codes on the fire grid. Saves landcover.npz and landcover.json and
    returns the json (source, edition, labels {code: name}, note, ha per code)."""
    say = progress or (lambda f, t: None)
    note = None
    edition = None
    if source == 'corine':
        import ee

        from . import gee
        edition, note = corine_edition(fire_year)
        img = ee.Image(f'COPERNICUS/CORINE/V20/100m/{edition}').select('landcover')
        say(0.05, f'Downloading CORINE {edition}')
        codes = gee.read_grid(img, grid, ['landcover'],
                              lambda f: say(0.05 + 0.9 * f, f'Downloading CORINE {edition}'))[..., 0]
        if not np.isfinite(codes).any():
            raise RuntimeError('CORINE does not cover this area (it only covers Europe). '
                               'Use WorldCover or your own map.')
        labels = CORINE_CLASSES
    elif source == 'worldcover':
        import ee

        from . import gee
        edition, note = worldcover_edition(fire_year)
        img = ee.ImageCollection(WORLDCOVER_EDITIONS[edition]).first().select('Map')
        say(0.05, f'Downloading WorldCover {edition}')
        codes = gee.read_grid(img, grid, ['Map'],
                              lambda f: say(0.05 + 0.9 * f, f'Downloading WorldCover {edition}'))[..., 0]
        labels = WORLDCOVER_CLASSES
    elif source == 'upload':
        if not file or not Path(file).exists():
            raise ValueError('Upload your map first.')
        say(0.2, 'Reading your map')
        if geotiff.is_raster(file):
            codes = geotiff.sample_to_grid(file, grid)
            vals = np.unique(codes[np.isfinite(codes)])
            if len(vals) == 0:
                raise ValueError('Your map has no data over the fire area.')
            if len(vals) > 100 or np.any(vals != np.round(vals)):
                raise ValueError('Your map has continuous values; the mask must be a map '
                                 'of classes (whole numbers, at most 100 different '
                                 'values).')
            labels = {int(v): f'Value {int(v)}' for v in vals}
        else:
            codes, labels = geotiff.rasterize_polygons(file, grid, column or None)
    else:
        raise ValueError(f'Unknown land-cover source: {source}')

    present, counts = np.unique(codes[np.isfinite(codes)].astype(int), return_counts=True)
    area = {int(c): round(float(n) * grid['res'] ** 2 / 1e4, 1)
            for c, n in zip(present, counts)}
    info = {
        'source': source, 'edition': edition, 'file': file, 'column': column,
        'note': note, 'fire_year': fire_year,
        'labels': {str(int(k)): v for k, v in labels.items() if int(k) in area},
        'area_ha': {str(k): v for k, v in area.items()},
        'grid': grid, 'loaded': dt.datetime.now().isoformat(timespec='seconds'),
    }
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / 'landcover.npz', codes=codes.astype('float32'))
    (out / 'landcover.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    say(1.0, 'Done')
    return info


def load_saved(out_dir):
    """(info, codes) of the land-cover map loaded for this fire, or (None, None)."""
    out = Path(out_dir)
    j, z = out / 'landcover.json', out / 'landcover.npz'
    if not (j.exists() and z.exists()):
        return None, None
    return json.loads(j.read_text(encoding='utf-8')), np.load(z)['codes']


def default_classes(source: str, labels: dict) -> list[int]:
    present = [int(k) for k in labels]
    if source == 'corine':
        return [c for c in CORINE_DEFAULT if c in present]
    if source == 'worldcover':
        return [c for c in WORLDCOVER_DEFAULT if c in present]
    if len(present) == 1:
        return present
    return []


# ---------------------------------------------------------------- stage 2: mask
def build(codes: np.ndarray, classes) -> np.ndarray:
    return np.isin(codes, np.asarray(list(classes), dtype='float32')) & np.isfinite(codes)


def summarise(mask, codes, inside, sev_cls=None, res: int = P.PIXEL_SIZE_M) -> dict:
    ha = res * res / 1e4
    s = {
        'mask_inside_ha': round(float((mask & inside).sum() * ha), 1),
        'mask_outside_ha': round(float((mask & ~inside).sum() * ha), 1),
        'no_data_inside_ha': round(float((~np.isfinite(codes) & inside).sum() * ha), 1),
        'perimeter_ha': round(float(inside.sum() * ha), 1),
    }
    if sev_cls is not None:
        high = (sev_cls == 4) & inside
        unb = (sev_cls == 1) & ~inside
        s['high_ha'] = round(float(high.sum() * ha), 1)
        s['high_in_mask_ha'] = round(float((high & mask).sum() * ha), 1)
        s['unburned_outside_ha'] = round(float(unb.sum() * ha), 1)
        s['unburned_outside_in_mask_ha'] = round(float((unb & mask).sum() * ha), 1)
    return s


def save_mask(out_dir, mask, info: dict, classes, summary: dict):
    out = Path(out_dir)
    np.savez_compressed(out / 'mask.npz', mask=mask)
    data = {'source': info['source'], 'edition': info.get('edition'),
            'file': info.get('file'), 'column': info.get('column'),
            'classes': sorted(int(c) for c in classes),
            'class_names': [info['labels'].get(str(int(c)), str(c)) for c in sorted(classes)],
            'protocol_version': P.PROTOCOL_VERSION, **summary}
    (out / 'mask.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    return data


def load_mask(out_dir):
    out = Path(out_dir)
    j, z = out / 'mask.json', out / 'mask.npz'
    if not (j.exists() and z.exists()):
        return None, None
    return json.loads(j.read_text(encoding='utf-8')), np.load(z)['mask']
