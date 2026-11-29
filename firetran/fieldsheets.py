"""
PDF field sheets: one A4 page per plot, made with matplotlib (no other PDF library).

Each page: plot code and role, location (decimal degrees, degrees-minutes-seconds, UTM),
terrain, why it was selected, its pair (code, distance, bearing), a detail map (~300 m)
with the 10 m plot pixel and its 30 m window, an overview map with the perimeter and the
pair, and boxes to fill in the field.

Maps on Esri World Imagery tiles (the same imagery as the app), cached in the fire folder;
without internet the maps are drawn without imagery.
"""
from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np

from . import protocol as P

TILE_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
R = 6378137.0
RED, BLUE, INK, MUTED = '#CB2A31', '#2C7BB6', '#231F20', '#6B6767'
DPI = 140                         # pages are printed: 140 dpi keeps 8 pt text sharp, ~150 KB a page


def _tile_of(mx, my, z):
    n = 2 ** z
    return (mx + math.pi * R) / (2 * math.pi * R) * n, (math.pi * R - my) / (2 * math.pi * R) * n


def _fetch(z, x, y, cache: Path, session):
    from PIL import Image
    f = cache / f'{z}_{x}_{y}.jpg'
    if f.exists():
        try:
            return Image.open(f).convert('RGB')
        except Exception:                                # noqa: BLE001
            pass
    try:
        r = session.get(TILE_URL.format(z=z, x=x, y=y), timeout=15,
                        headers={'User-Agent': 'MonitorEO4Restoration (field sheets)'})
        if r.status_code != 200:
            return None
        img = Image.open(io.BytesIO(r.content)).convert('RGB')
        cache.mkdir(parents=True, exist_ok=True)
        img.save(f, quality=90)
        return img
    except Exception:                                    # noqa: BLE001
        return None


def basemap(mx0, my0, mx1, my1, z, cache, session):
    """Satellite image of a Web Mercator box: (array, extent) or (None, extent)."""
    from PIL import Image
    tx0, ty0 = _tile_of(mx0, my1, z)
    tx1, ty1 = _tile_of(mx1, my0, z)
    xs, ys = range(int(tx0), int(tx1) + 1), range(int(ty0), int(ty1) + 1)
    mosaic = Image.new('RGB', (256 * len(xs), 256 * len(ys)), (60, 60, 60))
    got = False
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            t = _fetch(z, x, y, cache, session)
            if t is not None:
                mosaic.paste(t, (256 * i, 256 * j))
                got = True
    if not got:
        return None, (mx0, mx1, my0, my1)
    left, top = (tx0 - xs[0]) * 256, (ty0 - ys[0]) * 256
    right, bottom = (tx1 - xs[0]) * 256, (ty1 - ys[0]) * 256
    crop = mosaic.crop((int(left), int(top), int(math.ceil(right)), int(math.ceil(bottom))))
    return np.asarray(crop), (mx0, mx1, my0, my1)


class JpegPdf:
    """A minimal PDF writer whose pages are JPEG images (A4), written one by one: a
    page with satellite maps weighs ~100 KB instead of the ~400 KB of matplotlib's
    lossless images, and memory does not grow with the number of pages."""
    W, H = 595.28, 841.89                                  # A4 in points

    def __init__(self, path: Path, title: str = ''):
        self.f = open(path, 'wb')
        self.offsets, self.pages = {}, []
        self.f.write(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
        self.next_id = 3                                   # 1 catalog, 2 page tree
        self.title = title

    def _obj(self, num, body: bytes):
        self.offsets[num] = self.f.tell()
        self.f.write(f'{num} 0 obj\n'.encode() + body + b'\nendobj\n')

    def add_page(self, jpeg: bytes, width_px: int, height_px: int):
        img, content, page = self.next_id, self.next_id + 1, self.next_id + 2
        self.next_id += 3
        self._obj(img, (f'<< /Type /XObject /Subtype /Image /Width {width_px} /Height {height_px} '
                        f'/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpeg)} >>\n'
                        'stream\n').encode() + jpeg + b'\nendstream')
        ops = f'q {self.W} 0 0 {self.H} 0 0 cm /Im0 Do Q'.encode()
        self._obj(content, f'<< /Length {len(ops)} >>\nstream\n'.encode() + ops + b'\nendstream')
        self._obj(page, (f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.W} {self.H}] '
                         f'/Resources << /XObject << /Im0 {img} 0 R >> >> /Contents {content} 0 R >>').encode())
        self.pages.append(page)

    def close(self):
        kids = ' '.join(f'{p} 0 R' for p in self.pages)
        self._obj(2, f'<< /Type /Pages /Kids [{kids}] /Count {len(self.pages)} >>'.encode())
        self._obj(1, b'<< /Type /Catalog /Pages 2 0 R >>')
        info = self.next_id
        title = self.title.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        self._obj(info, f'<< /Title ({title}) /Creator (MonitorEO4Restoration) >>'.encode('latin-1', 'replace'))
        xref = self.f.tell()
        n = info + 1
        self.f.write(f'xref\n0 {n}\n0000000000 65535 f \n'.encode())
        for i in range(1, n):
            self.f.write(f'{self.offsets.get(i, 0):010d} 00000 n \n'.encode())
        self.f.write(f'trailer\n<< /Size {n} /Root 1 0 R /Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
        self.f.close()


def _zoom_for(width_m, lat, pixels=600):
    m_per_px = width_m / pixels
    z = math.log2(156543.03 * math.cos(math.radians(lat)) / m_per_px)
    return int(max(10, min(18, round(z))))


def _fmt(v, nd=0, unit=''):
    return '—' if v is None else f'{v:,.{nd}f}{unit}'


def write(path: Path, project, plots: list[dict], grid: dict, cache: Path, satellite: bool = True,
          progress=None, preview_png: Path | None = None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import requests
    from matplotlib.patches import Polygon as MplPolygon
    from PIL import Image
    from pyproj import Transformer

    from .export import bearing_deg, compass, dms, partners
    to_m = Transformer.from_crs(grid['epsg'], 3857, always_xy=True)
    pair_of = partners(plots)
    perim = None
    if project.perimeter_file and Path(project.perimeter_file).exists():
        import geopandas as gpd
        g = gpd.read_file(project.perimeter_file).to_crs(3857).geometry.union_all()
        perim = [np.asarray(r.coords) for part in (g.geoms if hasattr(g, 'geoms') else [g])
                 for r in [part.exterior, *part.interiors]]
    session = requests.Session()
    total = len(plots)

    def square(ax, p, half, **kw):
        xs = [p['x'] - half, p['x'] + half, p['x'] + half, p['x'] - half]
        ys = [p['y'] - half, p['y'] - half, p['y'] + half, p['y'] + half]
        mx, my = to_m.transform(xs, ys)
        ax.add_patch(MplPolygon(np.c_[mx, my], closed=True, **kw))

    def map_axes(ax, p, half_m, other=None, overview=False):
        cx, cy = to_m.transform(p['x'], p['y'])
        k = 1 / math.cos(math.radians(p['lat']))          # Web Mercator metres per ground metre
        h = half_m * k
        mx, my = cx, cy
        if overview and other is not None:                 # centred between the two plots
            ox_, oy_ = to_m.transform(other['x'], other['y'])
            mx, my = (cx + ox_) / 2, (cy + oy_) / 2
        box = (mx - h, my - h, mx + h, my + h)
        img = None
        if satellite:
            img, ext = basemap(*box, _zoom_for(2 * half_m, p['lat']), cache, session)
        if img is not None:
            ax.imshow(img, extent=ext, interpolation='bilinear')
        else:
            ax.set_facecolor('#E9E8E8')
        if perim:
            for ring in perim:
                ax.plot(ring[:, 0], ring[:, 1], color='white', lw=1.4 if overview else 1.8)
        colour = RED if p['role'] == 'burned' else BLUE
        if overview:
            if other is not None:
                ox, oy = to_m.transform(other['x'], other['y'])
                ax.plot([cx, ox], [cy, oy], color='white', lw=1.2, ls='--')
                ax.plot(ox, oy, marker='^' if other['role'] == 'burned' else 'o', ms=9,
                        color=RED if other['role'] == 'burned' else BLUE, mec='white')
                ax.annotate(other['code'].split('-', 3)[-1], (ox, oy), xytext=(6, 6), textcoords='offset points',
                            color='white', fontsize=7, weight='bold')
            ax.plot(cx, cy, marker='^' if p['role'] == 'burned' else 'o', ms=11, color=colour, mec='white')
        else:
            square(ax, p, P.PIXEL_SIZE_M * P.BLOCK_PIXELS / 2, fill=False, ec='white', lw=1.4, ls='--')
            square(ax, p, P.PIXEL_SIZE_M / 2, fill=True, fc=colour, ec='white', lw=1.4, alpha=0.85)
        ax.set_xlim(box[0], box[2])
        ax.set_ylim(box[1], box[3])
        ax.set_xticks([])
        ax.set_yticks([])
        # scale bar and north
        sb = 50 if not overview else (500 if half_m < 2000 else 1000)
        x0, y0 = box[0] + 0.06 * (box[2] - box[0]), box[1] + 0.06 * (box[3] - box[1])
        ax.plot([x0, x0 + sb * k], [y0, y0], color='white', lw=3, solid_capstyle='butt')
        ax.text(x0 + sb * k / 2, y0 + 0.02 * (box[3] - box[1]), f'{sb} m', color='white', ha='center',
                fontsize=7, weight='bold')
        ax.annotate('N', xy=(0.93, 0.93), xytext=(0.93, 0.80), xycoords='axes fraction', ha='center',
                    color='white', fontsize=8, weight='bold', arrowprops={'arrowstyle': '-|>', 'color': 'white'})
        if img is not None:
            ax.text(0.99, 0.01, 'Imagery © Esri', transform=ax.transAxes, ha='right', va='bottom',
                    fontsize=5.5, color='white')

    pdf = JpegPdf(path, f'{project.code} - FIRETRAN field sheets')
    try:
        for i, p in enumerate(plots, 1):
            fig = plt.figure(figsize=(8.27, 11.69))
            colour = RED if p['role'] == 'burned' else BLUE
            fig.add_artist(plt.Line2D([0.06, 0.94], [0.965, 0.965], color=RED, lw=2.5))
            fig.text(0.06, 0.975, 'MonitorEO4Restoration · FIRETRAN network', fontsize=8, color=MUTED)
            fig.text(0.94, 0.975, f'{project.fire_name} · {project.fire_start}', fontsize=8, color=MUTED,
                     ha='right')
            fig.text(0.06, 0.925, p['code'], fontsize=17, weight='bold', color=INK)
            role = ('BURNED PLOT' if p['role'] == 'burned' else 'CONTROL PLOT') + (' · RESERVE' if p['reserve'] else '')
            fig.text(0.06, 0.9, role, fontsize=10, weight='bold', color=colour)
            fig.text(0.94, 0.9, f"HFT {p['hft']}", fontsize=12, weight='bold', color=INK, ha='right')

            other = pair_of.get(p['code'])
            rows = [
                ('LOCATION', None),
                ('Latitude, longitude', f"{p['lat']:.6f}, {p['lon']:.6f}"),
                ('', f"{dms(p['lat'], 'N', 'S')}  {dms(p['lon'], 'E', 'W')}"),
                (f"UTM (EPSG:{p['epsg']})", f"X {p['x']:,.1f}   Y {p['y']:,.1f}"),
                ('Plot', f'{P.PIXEL_SIZE_M} × {P.PIXEL_SIZE_M} m Sentinel-2 pixel'),
                ('TERRAIN', None),
                ('Elevation', _fmt(p['elevation_m'], 0, ' m')),
                ('Slope, aspect', f"{_fmt(p['slope_deg'], 0, '°')}, {_fmt(p['aspect_deg'], 0, '°')} "
                                  f"({compass(p['aspect_deg'] or 0)})"),
                ('SELECTION', None),
                ('Burn severity (RBR)', f"{p['rbr']} ({p['severity']})"),
                ('Distance to the fire edge', _fmt(p.get('dist_edge_m'), 0, ' m')),
                ('PAIR', None),
                ('Paired plot', other['code'] if other else '—'),
            ]
            if other:
                b = bearing_deg(p['x'], p['y'], other['x'], other['y'])
                rows += [('Distance, bearing', f"{p['pair_distance_m']:,} m, {b:.0f}° ({compass(b)})"),
                         ('Its location', f"{other['lat']:.6f}, {other['lon']:.6f}")]
            y = 0.865
            for label, value in rows:
                if value is None:
                    y -= 0.008
                    fig.text(0.06, y, label, fontsize=7.5, weight='bold', color=RED)
                    y -= 0.019
                    continue
                fig.text(0.06, y, label, fontsize=8.5, color=MUTED)
                fig.text(0.245, y, value, fontsize=8.5, color=INK)
                y -= 0.019

            ax1 = fig.add_axes([0.52, 0.585, 0.42, 0.3])
            map_axes(ax1, p, 150)
            ax1.set_title(f'Plot ({P.PIXEL_SIZE_M} m, filled) and its 3 × 3 window (dashed)', fontsize=7.5,
                          color=MUTED, pad=3)
            half_o = 1200 if not other else max(1200, p['pair_distance_m'] * 0.5 + 600)
            ax2 = fig.add_axes([0.06, 0.29, 0.42, 0.24])
            map_axes(ax2, p, half_o, other=other, overview=True)
            ax2.set_title('Overview: perimeter and the paired plot', fontsize=7.5, color=MUTED, pad=3)

            fx = 0.52
            fig.text(fx, 0.545, 'FIELD RECORD', fontsize=7.5, weight='bold', color=RED)
            fields = ['Date', 'Team', 'GPS used / accuracy (m)', 'Plot found:   ☐ yes   ☐ moved ____ m   ☐ reserve used',
                      'Photos (N, E, S, W, nadir)', 'Canopy / vegetation notes']
            yy = 0.515
            for f in fields:
                fig.text(fx, yy, f, fontsize=8, color=INK)
                if 'Plot found' not in f:
                    fig.add_artist(plt.Line2D([fx + 0.2, 0.94], [yy - 0.003, yy - 0.003], color='#BBBBBB', lw=0.6))
                yy -= 0.037
            fig.text(0.06, 0.255, 'NOTES', fontsize=7.5, weight='bold', color=RED)
            for k in range(8):
                ly = 0.23 - k * 0.025
                fig.add_artist(plt.Line2D([0.06, 0.94], [ly, ly], color='#CCCCCC', lw=0.6))
            fig.text(0.06, 0.025, f'FIRETRAN plot protocol {P.PROTOCOL_VERSION} · pair {p["pair"]} · '
                     'coordinates of the centre of the Sentinel-2 pixel', fontsize=6.5, color=MUTED)
            fig.text(0.94, 0.025, f'{i} / {total}', fontsize=7, color=MUTED, ha='right')
            buf = io.BytesIO()
            fig.savefig(buf, format='png', dpi=DPI)
            plt.close(fig)
            img = Image.open(buf).convert('RGB')
            if preview_png is not None and i == 1:
                img.save(preview_png)
            jpg = io.BytesIO()
            img.save(jpg, 'JPEG', quality=75, optimize=True)
            pdf.add_page(jpg.getvalue(), *img.size)
            if progress:
                progress(i / total)
    finally:
        pdf.close()
