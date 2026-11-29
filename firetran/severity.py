"""
Burn severity (RBR) of a fire, computed in Google Earth Engine and saved in the fire
folder as severity.npz (+ severity.json with the summary).

Grid: UTM (zone of the fire centre), 10 m, aligned with the Sentinel-2 grid (pixel
corners on multiples of 10 m), covering the perimeter plus protocol.STUDY_BUFFER_M.

Arrays saved (float32, NaN = no data):
  nbr_pre, nbr_post, dnbr, rbr      (rbr already has the dNBR offset subtracted)
  cls (uint8): 0 not evaluated, 1 unburned, 2 low, 3 moderate, 4 high
  inside (bool): pixel centre inside the perimeter
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import numpy as np

from . import protocol as P

CLASS_NAMES = {0: 'Not evaluated', 1: 'Unburned', 2: 'Low', 3: 'Moderate', 4: 'High'}
CLASS_COLOURS = {0: (0, 0, 0, 0), 1: (26, 152, 80, 200), 2: (254, 224, 139, 210),
                 3: (244, 109, 67, 220), 4: (165, 0, 38, 230)}
NO_DATA = -9999.0
BLOCK = 512


# ---------------------------------------------------------------- dates and grid
def windows(fire_start: str, fire_end: str):
    """(pre_start, pre_end, post_start, post_end) as dates; end dates inclusive."""
    s = dt.date.fromisoformat(fire_start)
    e = max(dt.date.fromisoformat(fire_end or fire_start), s)
    return (s + dt.timedelta(P.PRE_WINDOW_DAYS[0]), s + dt.timedelta(P.PRE_WINDOW_DAYS[1]),
            e + dt.timedelta(P.POST_WINDOW_DAYS[0]), e + dt.timedelta(P.POST_WINDOW_DAYS[1]))


def utm_epsg(lon: float, lat: float) -> int:
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) + 1


def read_perimeter(path):
    """Perimeter as one shapely geometry in WGS84 (EPSG:4326)."""
    import geopandas as gpd
    g = gpd.read_file(path)
    if g.crs is None:
        g = g.set_crs(4326)
    return g.to_crs(4326).geometry.union_all()


def grid_for(perimeter_wgs84) -> dict:
    """10 m UTM grid aligned to Sentinel-2 around the perimeter plus the buffer."""
    from pyproj import Transformer
    from shapely.ops import transform
    c = perimeter_wgs84.centroid
    epsg = utm_epsg(c.x, c.y)
    to_utm = Transformer.from_crs(4326, epsg, always_xy=True).transform
    minx, miny, maxx, maxy = transform(to_utm, perimeter_wgs84).bounds
    b, s = P.STUDY_BUFFER_M, P.PIXEL_SIZE_M
    x0 = math.floor((minx - b) / s) * s
    y1 = math.ceil((maxy + b) / s) * s
    x1 = math.ceil((maxx + b) / s) * s
    y0 = math.floor((miny - b) / s) * s
    return {'epsg': epsg, 'x0': x0, 'y0': y1, 'width': int((x1 - x0) / s),
            'height': int((y1 - y0) / s), 'res': s}


def rasterize_inside(perimeter_wgs84, grid) -> np.ndarray:
    """Boolean array: pixel centre inside the perimeter (shapely, no GDAL)."""
    import shapely
    from pyproj import Transformer
    from shapely.ops import transform
    to_utm = Transformer.from_crs(4326, grid['epsg'], always_xy=True).transform
    poly = transform(to_utm, perimeter_wgs84)
    s = grid['res']
    xs = grid['x0'] + s / 2 + s * np.arange(grid['width'])
    ys = grid['y0'] - s / 2 - s * np.arange(grid['height'])
    xx, yy = np.meshgrid(xs, ys)
    shapely.prepare(poly)
    return shapely.contains_xy(poly, xx, yy)


# ---------------------------------------------------------------- Earth Engine
def _ee_images(perimeter_wgs84, grid, w):
    """Server-side images: (stack with nbr_pre, nbr_post, dnbr, rbr; info dict)."""
    import ee
    from shapely.geometry import mapping
    fire = ee.Geometry(mapping(perimeter_wgs84.simplify(0.00005)))
    s = grid['res']
    region = ee.Geometry.Rectangle(
        [grid['x0'], grid['y0'] - grid['height'] * s, grid['x0'] + grid['width'] * s,
         grid['y0']], f"EPSG:{grid['epsg']}", False)

    def nbr(img):
        scl = img.select('SCL')
        ok = scl.remap(list(P.SCL_VALID), [1] * len(P.SCL_VALID), 0)
        return (img.normalizedDifference([P.NIR_BAND, P.SWIR_BAND]).rename('nbr')
                .updateMask(ok))

    def collection(a, b):
        return (ee.ImageCollection(P.S2_COLLECTION).filterBounds(region)
                .filterDate(a.isoformat(), (b + dt.timedelta(1)).isoformat())
                .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', P.S2_MAX_CLOUD_PCT)))

    pre_col, post_col = collection(w[0], w[1]), collection(w[2], w[3])
    pre = pre_col.map(nbr).median().rename('nbr_pre')
    post = post_col.map(nbr).median().rename('nbr_post')
    dnbr = pre.subtract(post).rename('dnbr')

    # offset: mean dNBR in a ring outside the perimeter, where there was vegetation
    r0, r1 = P.OFFSET_RING_M
    ring = fire.buffer(r1, 10).difference(fire.buffer(r0, 10), 10)
    offset = (dnbr.updateMask(pre.gte(P.NBR_PRE_MIN))
              .reduceRegion(ee.Reducer.mean(), ring, 20, f"EPSG:{grid['epsg']}",
                            maxPixels=1e9, tileScale=4).get('dnbr'))
    rbr = dnbr.subtract(ee.Number(offset)).divide(pre.add(1.001)).rename('rbr')
    stack = ee.Image.cat([pre, post, dnbr, rbr]).toFloat()

    def dates(col):
        return col.aggregate_array('system:time_start').map(
            lambda t: ee.Date(t).format('YYYY-MM-dd'))

    info = ee.Dictionary({'offset': offset, 'pre_dates': dates(pre_col),
                          'post_dates': dates(post_col)}).getInfo()
    info['pre_dates'] = sorted(set(info['pre_dates']))
    info['post_dates'] = sorted(set(info['post_dates']))
    return stack, info


def _read_blocks(stack, grid, bands, progress=None):
    """computePixels in blocks of BLOCK x BLOCK pixels -> (height, width, bands)."""
    import time

    import ee
    try:
        ee.data.setDeadline(300_000)
    except Exception:                                    # noqa: BLE001
        pass
    img = stack.unmask(NO_DATA, False)
    s, W, H = grid['res'], grid['width'], grid['height']
    out = np.full((H, W, len(bands)), np.nan, dtype='float32')
    blocks = [(c, r) for r in range(0, H, BLOCK) for c in range(0, W, BLOCK)]
    for i, (c, r) in enumerate(blocks):
        w, h = min(BLOCK, W - c), min(BLOCK, H - r)
        last = None
        for attempt in range(3):
            try:
                arr = ee.data.computePixels({
                    'expression': img, 'fileFormat': 'NUMPY_NDARRAY', 'bandIds': bands,
                    'grid': {'dimensions': {'width': w, 'height': h},
                             'affineTransform': {'scaleX': s, 'shearX': 0,
                                                 'translateX': grid['x0'] + c * s,
                                                 'shearY': 0, 'scaleY': -s,
                                                 'translateY': grid['y0'] - r * s},
                             'crsCode': f"EPSG:{grid['epsg']}"}})
                out[r:r + h, c:c + w] = np.stack([arr[b] for b in bands], -1)
                break
            except Exception as e:                       # noqa: BLE001
                last = e
                time.sleep(4 * (attempt + 1))
        else:
            raise RuntimeError(f'Earth Engine did not return part of the map ({last}).')
        if progress:
            progress((i + 1) / len(blocks))
    out[out == NO_DATA] = np.nan
    return out


# ---------------------------------------------------------------- classes and summary
def classify(rbr: np.ndarray, nbr_pre: np.ndarray) -> np.ndarray:
    cls = np.zeros(rbr.shape, dtype='uint8')
    ok = np.isfinite(rbr) & np.isfinite(nbr_pre) & (nbr_pre >= P.NBR_PRE_MIN)
    cls[ok] = 1 + np.digitize(rbr[ok], [P.RBR_UNBURNED_MAX, P.RBR_LOW_MAX,
                                        P.RBR_MODERATE_MAX]).astype('uint8')
    return cls


def summarise(cls: np.ndarray, inside: np.ndarray, res: int) -> dict:
    ha = res * res / 1e4
    return {
        'inside_ha': {CLASS_NAMES[k]: round(float(((cls == k) & inside).sum() * ha), 1)
                      for k in CLASS_NAMES},
        'outside_ha': {CLASS_NAMES[k]: round(float(((cls == k) & ~inside).sum() * ha), 1)
                       for k in CLASS_NAMES},
        'perimeter_ha': round(float(inside.sum() * ha), 1),
    }


# ---------------------------------------------------------------- main
def compute(perimeter_path, fire_start, fire_end, out_dir, progress=None) -> dict:
    """Compute severity and save severity.npz and severity.json in out_dir.
    Earth Engine must be initialised (gee.initialize). Returns the summary."""
    say = progress or (lambda frac, text: None)
    say(0.02, 'Reading the perimeter')
    perim = read_perimeter(perimeter_path)
    grid = grid_for(perim)
    w = windows(fire_start, fire_end)
    say(0.05, 'Preparing the Sentinel-2 images in Earth Engine')
    stack, info = _ee_images(perim, grid, w)
    if not info['pre_dates'] or not info['post_dates']:
        raise RuntimeError('There are no clear Sentinel-2 images in the '
                           + ('pre-fire' if not info['pre_dates'] else 'post-fire')
                           + ' window. Check the fire dates.')
    say(0.1, f"Downloading the severity map ({grid['width']} × {grid['height']} pixels)")
    bands = ['nbr_pre', 'nbr_post', 'dnbr', 'rbr']
    data = _read_blocks(stack, grid, bands,
                        lambda f: say(0.1 + 0.8 * f, 'Downloading the severity map'))
    say(0.92, 'Classifying')
    arrays = {b: data[..., i] for i, b in enumerate(bands)}
    inside = rasterize_inside(perim, grid)
    cls = classify(arrays['rbr'], arrays['nbr_pre'])
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_dir / 'severity.npz', cls=cls, inside=inside, **arrays)
    summary = {
        'protocol_version': P.PROTOCOL_VERSION,
        'computed': dt.datetime.now().isoformat(timespec='seconds'),
        'grid': grid,
        'windows': {'pre': [w[0].isoformat(), w[1].isoformat()],
                    'post': [w[2].isoformat(), w[3].isoformat()]},
        'images': {'pre': info['pre_dates'], 'post': info['post_dates']},
        'dnbr_offset': info['offset'],
        'thresholds': {'unburned_max': P.RBR_UNBURNED_MAX, 'low_max': P.RBR_LOW_MAX,
                       'moderate_max': P.RBR_MODERATE_MAX, 'nbr_pre_min': P.NBR_PRE_MIN},
        **summarise(cls, inside, grid['res']),
    }
    (out_dir / 'severity.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    say(1.0, 'Done')
    return summary


def load(out_dir):
    """(summary, arrays) of a saved severity, or (None, None)."""
    out_dir = Path(out_dir)
    j, z = out_dir / 'severity.json', out_dir / 'severity.npz'
    if not (j.exists() and z.exists()):
        return None, None
    return json.loads(j.read_text(encoding='utf-8')), dict(np.load(z))


# ---------------------------------------------------------------- map overlay
def overlay_png(cls: np.ndarray, grid: dict, max_side: int = 1600):
    """Class map as a PNG (data URI) reprojected to a regular lon/lat grid, and its
    bounds [[south, west], [north, east]] for folium.ImageOverlay."""
    import base64
    import io

    from PIL import Image
    from pyproj import Transformer
    s = grid['res']
    x0, y0, W, H = grid['x0'], grid['y0'], grid['width'], grid['height']
    to_ll = Transformer.from_crs(grid['epsg'], 4326, always_xy=True)
    to_utm = Transformer.from_crs(4326, grid['epsg'], always_xy=True)
    cx = np.array([x0, x0 + W * s, x0, x0 + W * s])
    cy = np.array([y0, y0, y0 - H * s, y0 - H * s])
    lon, lat = to_ll.transform(cx, cy)
    west, east, south, north = lon.min(), lon.max(), lat.min(), lat.max()
    k = max(1, math.ceil(max(W, H) / max_side))
    nw, nh = math.ceil(W / k), math.ceil(H / k)
    # Leaflet stretches the image linearly in Web Mercator: sample rows in Mercator y
    merc = lambda la: np.log(np.tan(np.pi / 4 + np.radians(la) / 2))   # noqa: E731
    my = np.linspace(merc(north), merc(south), nh)
    lats = np.degrees(2 * np.arctan(np.exp(my)) - np.pi / 2)
    lons = np.linspace(west, east, nw)
    LON, LAT = np.meshgrid(lons, lats)
    X, Y = to_utm.transform(LON, LAT)
    col = np.floor((X - x0) / s).astype(int)
    row = np.floor((y0 - Y) / s).astype(int)
    ok = (col >= 0) & (col < W) & (row >= 0) & (row < H)
    sampled = np.zeros(LON.shape, dtype='uint8')
    sampled[ok] = cls[row[ok], col[ok]]
    lut = np.array([CLASS_COLOURS[i] for i in range(5)], dtype='uint8')
    buf = io.BytesIO()
    Image.fromarray(lut[sampled], 'RGBA').save(buf, 'PNG')
    uri = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    return uri, [[float(south), float(west)], [float(north), float(east)]]
