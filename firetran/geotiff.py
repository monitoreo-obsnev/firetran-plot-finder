"""
Read a user's GeoTIFF without GDAL (tifffile is pure Python): its georeference, its
CRS (EPSG code from the GeoKeys) and the values of only the part that covers the
fire, resampled (nearest neighbour) to the app's 10 m grid.

Why: on Windows computers with Smart App Control, the compiled GDAL libraries of
rasterio are sometimes blocked (as in the Borreguiles app).

Covers north-up rasters with an EPSG code, one band (the first one is used),
stripped or tiled, uncompressed, deflate, LZW or PackBits.
"""
from __future__ import annotations

import numpy as np

_SCALE, _TIEPOINT, _GEOKEYS, _GDAL_NODATA = 33550, 33922, 34735, 42113
_PROJECTED, _GEOGRAPHIC = 3072, 2048


def lzw_decode(data, out=None) -> bytes:
    """TIFF LZW decompression in pure Python (MSB-first codes, 'early change'), for
    when the compiled imagecodecs package is not available."""
    data = bytes(data)
    nbits = len(data) * 8
    padded = data + b'\x00\x00\x00\x00'
    result = bytearray()
    table: list[bytes] = []
    width, pos, prev = 9, 0, None
    while pos + width <= nbits:
        i = pos >> 3
        chunk = int.from_bytes(padded[i:i + 4], 'big')
        code = (chunk >> (32 - (pos & 7) - width)) & ((1 << width) - 1)
        pos += width
        if code == 256:                                  # clear
            table = [bytes([k]) for k in range(256)] + [b'', b'']
            width, prev = 9, None
            continue
        if code == 257:                                  # end of information
            break
        if prev is None:
            entry = table[code]
        else:
            if code < len(table):
                entry = table[code]
                table.append(prev + entry[:1])
            else:
                entry = prev + prev[:1]
                table.append(entry)
            if len(table) >= (1 << width) - 1 and width < 12:
                width += 1
        result += entry
        prev = entry
    return bytes(result)


def _enable_lzw():
    """Use lzw_decode for LZW GeoTIFFs if imagecodecs is not installed."""
    import tifffile
    try:
        tifffile.TIFF.DECOMPRESSORS[5]
    except KeyError:
        codecs = getattr(tifffile.TIFF.DECOMPRESSORS, '_codecs', None)
        if isinstance(codecs, dict):
            codecs[5] = lzw_decode


def _geokeys(values) -> dict:
    v = [int(x) for x in values]
    return {v[i]: v[i + 3] for i in range(4, 4 + 4 * v[3], 4) if v[i + 1] == 0}


class Raster:
    def __init__(self, path):
        import tifffile
        _enable_lzw()
        self._tif = tifffile.TiffFile(path)
        p = self._page = self._tif.pages[0]
        if _SCALE not in p.tags or _TIEPOINT not in p.tags:
            raise ValueError('the file has no georeference (it is not a GeoTIFF)')
        sx, sy = (float(v) for v in p.tags[_SCALE].value[:2])
        i, j, _, x, y = (float(v) for v in p.tags[_TIEPOINT].value[:5])
        self.sx, self.sy = sx, sy
        self.x0, self.y0 = x - i * sx, y + j * sy
        keys = _geokeys(p.tags[_GEOKEYS].value) if _GEOKEYS in p.tags else {}
        self.epsg = keys.get(_PROJECTED) or keys.get(_GEOGRAPHIC)
        if not self.epsg or self.epsg == 32767:
            raise ValueError('the coordinate system of the file has no EPSG code; '
                             'save it again with an EPSG code (for example in QGIS)')
        self.width, self.height = int(p.imagewidth), int(p.imagelength)
        self.samples = int(p.samplesperpixel)
        self.dtype = p.dtype
        self.nodata = None
        if _GDAL_NODATA in p.tags:
            t = p.tags[_GDAL_NODATA].value
            t = t.decode() if isinstance(t, bytes) else str(t)
            try:
                self.nodata = float(t.strip('\x00 '))
            except ValueError:
                pass

    def close(self):
        self._tif.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def bounds(self):
        return (self.x0, self.y0 - self.height * self.sy,
                self.x0 + self.width * self.sx, self.y0)

    def read_window(self, row0, row1, col0, col1) -> np.ndarray:
        """Band 1 for rows [row0, row1) and columns [col0, col1) (clipped)."""
        p = self._page
        row0, row1 = max(0, row0), min(self.height, row1)
        col0, col1 = max(0, col0), min(self.width, col1)
        out = np.zeros((max(0, row1 - row0), max(0, col1 - col0)), dtype=self.dtype)
        if out.size == 0:
            return out
        if p.is_tiled:
            sl, sw = int(p.tilelength), int(p.tilewidth)
        else:
            sl, sw = int(p.rowsperstrip or self.height), self.width
        per_row = -(-self.width // sw)
        separate = int(p.planarconfig) == 2
        fh = self._tif.filehandle
        for sr in range(row0 // sl, (row1 - 1) // sl + 1):
            for sc in range(col0 // sw, (col1 - 1) // sw + 1):
                idx = sr * per_row + sc
                if p.databytecounts[idx] == 0:
                    continue
                fh.seek(p.dataoffsets[idx])
                try:
                    seg = p.decode(fh.read(p.databytecounts[idx]), idx, _fullsize=True)[0]
                except (KeyError, ValueError) as e:
                    if 'imagecodecs' in str(e):
                        raise ValueError(
                            'this GeoTIFF uses a compression the app cannot read; save '
                            'it again without compression or with DEFLATE or LZW (for '
                            'example in QGIS: Export > Save As)') from e
                    raise
                seg = np.asarray(seg)
                seg = seg.reshape(-1, sw, 1 if separate else self.samples)[:sl, :, 0]
                r0, r1 = max(row0, sr * sl), min(row1, (sr + 1) * sl)
                c0, c1 = max(col0, sc * sw), min(col1, (sc + 1) * sw)
                out[r0 - row0:r1 - row0, c0 - col0:c1 - col0] = \
                    seg[r0 - sr * sl:r1 - sr * sl, c0 - sc * sw:c1 - sc * sw]
        return out


def sample_to_grid(path, grid) -> np.ndarray:
    """Values of the GeoTIFF at the centre of every pixel of the app grid (nearest
    neighbour). Pixels outside the raster or with its no-data value -> NaN.
    Returns float64 (height, width)."""
    from pyproj import Transformer
    s = grid['res']
    xs = grid['x0'] + s / 2 + s * np.arange(grid['width'])
    ys = grid['y0'] - s / 2 - s * np.arange(grid['height'])
    with Raster(path) as r:
        tr = Transformer.from_crs(grid['epsg'], r.epsg, always_xy=True)
        XX, YY = np.meshgrid(xs, ys)
        X, Y = tr.transform(XX, YY)
        col = np.floor((X - r.x0) / r.sx).astype(np.int64)
        row = np.floor((r.y0 - Y) / r.sy).astype(np.int64)
        ok = (col >= 0) & (col < r.width) & (row >= 0) & (row < r.height)
        out = np.full(XX.shape, np.nan)
        if not ok.any():
            raise ValueError('the raster does not cover the fire area')
        r0, r1 = int(row[ok].min()), int(row[ok].max()) + 1
        c0, c1 = int(col[ok].min()), int(col[ok].max()) + 1
        if (r1 - r0) * (c1 - c0) > 400_000_000:
            raise ValueError('the raster is too large around the fire; clip it first')
        win = r.read_window(r0, r1, c0, c1).astype('float64')
        vals = win[row[ok] - r0, col[ok] - c0]
        if r.nodata is not None:
            vals[vals == r.nodata] = np.nan
        out[ok] = vals
    return out


def rasterize_polygons(path, grid, column: str | None = None):
    """Polygon layer on the app grid: (codes float array, {code: label}).
    Without column: 1 inside any polygon, NaN outside. With column: a code per value
    of that column (1, 2…), NaN outside the polygons."""
    import geopandas as gpd
    import shapely
    g = gpd.read_file(path)
    if g.crs is None:
        raise ValueError('the layer has no coordinate system')
    g = g.to_crs(grid['epsg'])
    g = g[g.geometry.notna() & ~g.geometry.is_empty]
    s = grid['res']
    xs = grid['x0'] + s / 2 + s * np.arange(grid['width'])
    ys = grid['y0'] - s / 2 - s * np.arange(grid['height'])
    XX, YY = np.meshgrid(xs, ys)
    out = np.full(XX.shape, np.nan)
    if column:
        values = sorted(g[column].dropna().astype(str).unique())
        labels = {i + 1: v for i, v in enumerate(values)}
        for code, v in labels.items():
            geom = g.loc[g[column].astype(str) == v].geometry.union_all()
            shapely.prepare(geom)
            out[shapely.contains_xy(geom, XX, YY)] = code
        return out, labels
    geom = g.geometry.union_all()
    shapely.prepare(geom)
    out[shapely.contains_xy(geom, XX, YY)] = 1
    return out, {1: 'Inside the polygons'}


def polygon_columns(path) -> list[str]:
    """Text or integer columns with few values (candidates for classes)."""
    import geopandas as gpd
    g = gpd.read_file(path, rows=5000)
    cols = []
    for c in g.columns:
        if c == g.geometry.name:
            continue
        n = g[c].nunique(dropna=True)
        if 1 < n <= 60 and (g[c].dtype == object or str(g[c].dtype).startswith('int')):
            cols.append(c)
    return cols


def is_raster(path) -> bool:
    return str(path).lower().endswith(('.tif', '.tiff'))
