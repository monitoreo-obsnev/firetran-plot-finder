"""
Step 6: the files of a fire for fieldwork and for the network, in <fire>/export/:

  <code>_plots.gpx              waypoints for GPS units and phone apps
  <code>_plots.kml              Google Earth / phone maps (burned, control, reserves)
  <code>_plots.gpkg             GIS layers: plots, plot_pixels (10 m), windows (30 m),
                                perimeter, buffer (500 m)
  <code>_plots.csv              the table of plots
  <code>_field_sheets.pdf       one page per plot (fieldsheets.py)
  <code>_parameters.yaml        everything needed to repeat the selection
  README.txt                    what each file is
  <code>_FIRETRAN.zip           all of the above
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from . import __version__
from . import protocol as P

CRS_WGS84 = 4326


def dms(value: float, pos: str, neg: str) -> str:
    """36.905966 -> 36°54'21.5"N."""
    h = pos if value >= 0 else neg
    v = abs(value)
    d = int(v)
    m = int((v - d) * 60)
    s = (v - d - m / 60) * 3600
    if s >= 59.95:
        s, m = 0.0, m + 1
    if m == 60:
        m, d = 0, d + 1
    return f"{d}°{m:02d}'{s:04.1f}\"{h}"


def bearing_deg(x0, y0, x1, y1) -> float:
    """Grid bearing (degrees from grid north, clockwise) from (x0, y0) to (x1, y1)."""
    return (math.degrees(math.atan2(x1 - x0, y1 - y0)) + 360) % 360


def compass(b: float) -> str:
    return ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][int((b + 22.5) // 45) % 8]


def partners(plots: list[dict]) -> dict:
    """code -> the other plot of its pair."""
    by_pair: dict[str, list] = {}
    for p in plots:
        by_pair.setdefault(p['pair'], []).append(p)
    out = {}
    for members in by_pair.values():
        if len(members) == 2:
            a, b = members
            out[a['code']], out[b['code']] = b, a
    return out


def _square(x, y, half):
    from shapely.geometry import box
    return box(x - half, y - half, x + half, y + half)


# ---------------------------------------------------------------- GIS formats
def write_gpx(path: Path, plots: list[dict], fire_name: str):
    sym = {'burned': 'Flag, Red', 'control': 'Flag, Blue'}
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<gpx version="1.1" creator="MonitorEO4Restoration" xmlns="http://www.topografix.com/GPX/1/1">',
             f'  <metadata><name>{escape(fire_name)} - FIRETRAN plots</name></metadata>']
    for p in plots:
        kind = p['role'] + (' (reserve)' if p['reserve'] else '')
        desc = (f"{kind}; HFT {p['hft']}; pair {p['pair']}; {p['elevation_m']:.0f} m; "
                f"slope {p['slope_deg']:.0f} deg; aspect {p['aspect_deg']:.0f} deg; RBR {p['rbr']}")
        lines.append(f'  <wpt lat="{p["lat"]:.7f}" lon="{p["lon"]:.7f}"><ele>{p["elevation_m"]:.1f}</ele>'
                     f'<name>{escape(p["code"])}</name><desc>{escape(desc)}</desc>'
                     f'<sym>{"Flag, Green" if p["reserve"] else sym[p["role"]]}</sym></wpt>')
    lines.append('</gpx>')
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def write_kml(path: Path, plots: list[dict], fire_name: str, grid: dict):
    from pyproj import Transformer
    to_ll = Transformer.from_crs(grid['epsg'], CRS_WGS84, always_xy=True)
    half = P.PIXEL_SIZE_M / 2

    def ring(p, h):
        xs = [p['x'] - h, p['x'] + h, p['x'] + h, p['x'] - h, p['x'] - h]
        ys = [p['y'] - h, p['y'] - h, p['y'] + h, p['y'] + h, p['y'] - h]
        lon, lat = to_ll.transform(xs, ys)
        return ' '.join(f'{a:.7f},{b:.7f},0' for a, b in zip(lon, lat))

    # KML colours are aabbggrr
    styles = {'burned': ('ff312acb', 'http://maps.google.com/mapfiles/kml/shapes/triangle.png'),
              'control': ('ffb67b2c', 'http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png')}
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
           f'<name>{escape(fire_name)} - FIRETRAN plots</name>']
    for role, (colour, icon) in styles.items():
        for reserve in (False, True):
            sid = f'{role}{"_r" if reserve else ""}'
            c = ('80' + colour[2:]) if reserve else colour
            out.append(f'<Style id="{sid}"><IconStyle><color>{c}</color><scale>1.1</scale><Icon><href>{icon}'
                       f'</href></Icon></IconStyle><LineStyle><color>{c}</color><width>2</width></LineStyle>'
                       f'<PolyStyle><color>40{colour[2:]}</color></PolyStyle></Style>')
    folders = [('Burned plots', lambda p: p['role'] == 'burned' and not p['reserve']),
               ('Control plots', lambda p: p['role'] == 'control' and not p['reserve']),
               ('Reserve plots', lambda p: p['reserve'])]
    for title, keep in folders:
        out.append(f'<Folder><name>{title}</name>')
        for p in plots:
            if not keep(p):
                continue
            sid = f'{p["role"]}{"_r" if p["reserve"] else ""}'
            desc = (f"{p['role']}{' (reserve)' if p['reserve'] else ''} · HFT {p['hft']} · pair {p['pair']}<br>"
                    f"{p['lat']:.6f}, {p['lon']:.6f} · {p['elevation_m']:.0f} m · slope {p['slope_deg']:.0f}° · "
                    f"aspect {p['aspect_deg']:.0f}° · RBR {p['rbr']}")
            out.append(f'<Placemark><name>{escape(p["code"])}</name><description><![CDATA[{desc}]]></description>'
                       f'<styleUrl>#{sid}</styleUrl><MultiGeometry><Point><coordinates>{p["lon"]:.7f},'
                       f'{p["lat"]:.7f},0</coordinates></Point><Polygon><outerBoundaryIs><LinearRing>'
                       f'<coordinates>{ring(p, half)}</coordinates></LinearRing></outerBoundaryIs></Polygon>'
                       '</MultiGeometry></Placemark>')
        out.append('</Folder>')
    out.append('</Document></kml>')
    path.write_text('\n'.join(out) + '\n', encoding='utf-8')


def write_gpkg(path: Path, plots: list[dict], grid: dict, perimeter_file: str | None):
    import geopandas as gpd
    from shapely.geometry import Point
    epsg = grid['epsg']
    if path.exists():
        path.unlink()
    rows = [{k: v for k, v in p.items() if k not in ('row', 'col')} for p in plots]
    pts = gpd.GeoDataFrame(rows, geometry=[Point(p['x'], p['y']) for p in plots], crs=epsg)
    pts.to_file(path, layer='plots', driver='GPKG')
    pix = pts.copy()
    pix['geometry'] = [_square(p['x'], p['y'], P.PIXEL_SIZE_M / 2) for p in plots]
    pix.to_file(path, layer='plot_pixels', driver='GPKG')
    win = pts.copy()
    win['geometry'] = [_square(p['x'], p['y'], P.PIXEL_SIZE_M * P.BLOCK_PIXELS / 2) for p in plots]
    win.to_file(path, layer='windows', driver='GPKG')
    if perimeter_file and Path(perimeter_file).exists():
        per = gpd.read_file(perimeter_file).to_crs(epsg)
        geom = per.geometry.union_all()
        gpd.GeoDataFrame({'name': ['perimeter']}, geometry=[geom], crs=epsg).to_file(
            path, layer='perimeter', driver='GPKG')
        from .severity import fill_holes
        outer = fill_holes(geom)
        ring = outer.buffer(P.PLOT_BUFFER_M).difference(outer)
        gpd.GeoDataFrame({'name': [f'buffer {P.PLOT_BUFFER_M} m']}, geometry=[ring], crs=epsg).to_file(
            path, layer='buffer', driver='GPKG')


def write_csv(path: Path, plots: list[dict]):
    from .plots import FIELDS
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:       # BOM: opens right in Excel
        w = csv.DictWriter(f, fieldnames=FIELDS + ['lat_dms', 'lon_dms'], extrasaction='ignore')
        w.writeheader()
        for p in plots:
            w.writerow({**p, 'lat_dms': dms(p['lat'], 'N', 'S'), 'lon_dms': dms(p['lon'], 'E', 'W')})


# ---------------------------------------------------------------- parameters
def parameters(project, folder: Path, result: dict) -> dict:
    def load(name):
        f = folder / name
        return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    sev, mask, hft = load('severity.json'), load('mask.json'), load('hft/hft.json')
    topo = load('topo.json')
    per_hft = [{k: s[k] for k in ('hft', 'burned_candidates_ha', 'control_candidates_ha', 'pairs', 'reserves')}
               for s in result['summary']]
    return {
        'app': {'name': 'MonitorEO4Restoration', 'version': __version__,
                'protocol': 'FIRETRAN plot protocol', 'protocol_version': P.PROTOCOL_VERSION,
                'exported': dt.datetime.now().isoformat(timespec='seconds')},
        'fire': {'code': project.code, 'name': project.fire_name, 'country': project.country,
                 'start': project.fire_start, 'controlled': project.fire_end,
                 'perimeter_file': Path(project.perimeter_file).name if project.perimeter_file else None,
                 'perimeter_ha': sev.get('perimeter_ha')},
        'grid': sev.get('grid'),
        'severity': {'index': 'RBR (Parks et al. 2014)', 'thresholds': sev.get('thresholds'),
                     'thresholds_source': 'Botella-Martínez & Fernández-Manso (2017)',
                     'collection': P.S2_COLLECTION, 'windows': sev.get('windows'),
                     'images': sev.get('images'), 'dnbr_offset': sev.get('dnbr_offset'),
                     'offset_ring_m': list(P.OFFSET_RING_M), 'nbr_pre_min': P.NBR_PRE_MIN,
                     'area_ha_inside': sev.get('inside_ha')},
        'mask': {k: mask.get(k) for k in ('source', 'edition', 'file', 'column', 'classes', 'class_names')},
        'hft': {'method': 'eHabitat+ (HFT model), settings of the Los Guájares pilot',
                'ehabpy_version': hft.get('ehabpy_version'), 'n_hft': hft.get('n_hft'),
                'threshold': hft.get('threshold'), 'cut': hft.get('cut'),
                'variables': '14 variables of the pilot (EVI, NDWI, albedo: mean, SD, DMAX; air temperature '
                             'mean and SD; annual precipitation; slope; TWI)'},
        'plots': {**result['params'], 'per_hft': per_hft,
                  'n_pairs': sum(s['pairs'] for s in result['summary']),
                  'n_reserve_pairs': sum(s['reserves'] for s in result['summary']),
                  'topography': {'dem': topo.get('dem'), 'reburn': topo.get('reburn')}},
    }


README = """MonitorEO4Restoration - FIRETRAN plots of {name} ({code})
Exported {date} with MonitorEO4Restoration {version}, FIRETRAN plot protocol {protocol}.

Files
  {code}_plots.gpx          Waypoints for GPS units and phone apps (OsmAnd, Locus, Garmin...).
                            Red flags: burned plots; blue: control plots; green: reserves.
  {code}_plots.kml          The same for Google Earth and phone maps, with the 10 m plot squares,
                            in folders: burned, control and reserve plots.
  {code}_plots.gpkg         GIS layers (QGIS, ArcGIS) in {crs}: plots (points), plot_pixels (the
                            10 m Sentinel-2 pixel of each plot), windows (its 3 x 3 window, 30 m),
                            perimeter and buffer ({buffer} m).
  {code}_plots.csv          The table of plots (opens in Excel), with coordinates in decimal
                            degrees, degrees-minutes-seconds and {crs}.
  {code}_field_sheets.pdf   One printable page per plot.
  {code}_parameters.yaml    Everything used to place the plots (protocol, severity, mask, HFTs,
                            plot options and random seed), so the result can be reproduced.

Plot codes: fire code - HFT - IN (burned) or OUT (control) - number. The two plots of a pair share
HFT and number (e.g. H03-IN-01 and H03-OUT-01). Pairs numbered after the requested number of pairs
per HFT are reserves, to be used if a plot cannot be sampled.

Each plot is one Sentinel-2 pixel of 10 x 10 m: its coordinates are the centre of that pixel.
"""


def export_all(project, folder: Path, result: dict, grid: dict, progress=None, satellite: bool = True) -> dict:
    """Write every file and the ZIP. Returns {kind: path}."""
    import yaml

    from . import fieldsheets
    say = progress or (lambda f, t: None)
    out = folder / 'export'
    out.mkdir(exist_ok=True)
    code, plots = project.code, result['plots']
    files = {}
    say(0.02, 'GPS and map files')
    files['gpx'] = out / f'{code}_plots.gpx'
    write_gpx(files['gpx'], plots, project.fire_name)
    files['kml'] = out / f'{code}_plots.kml'
    write_kml(files['kml'], plots, project.fire_name, grid)
    files['csv'] = out / f'{code}_plots.csv'
    write_csv(files['csv'], plots)
    say(0.06, 'GIS layers')
    files['gpkg'] = out / f'{code}_plots.gpkg'
    write_gpkg(files['gpkg'], plots, grid, project.perimeter_file)
    say(0.1, 'Parameters')
    files['params'] = out / f'{code}_parameters.yaml'
    files['params'].write_text(yaml.safe_dump(parameters(project, folder, result), allow_unicode=True,
                                              sort_keys=False), encoding='utf-8')
    files['pdf'] = out / f'{code}_field_sheets.pdf'
    fieldsheets.write(files['pdf'], project, plots, grid, cache=folder / '.tiles', satellite=satellite,
                      progress=lambda f: say(0.12 + 0.83 * f, 'Field sheets'))
    files['readme'] = out / 'README.txt'
    files['readme'].write_text(README.format(
        name=project.fire_name, code=code, date=dt.date.today().isoformat(), version=__version__,
        protocol=P.PROTOCOL_VERSION, crs=f"EPSG:{grid['epsg']}", buffer=P.PLOT_BUFFER_M), encoding='utf-8')
    say(0.97, 'ZIP')
    files['zip'] = out / f'{code}_FIRETRAN.zip'
    with zipfile.ZipFile(files['zip'], 'w', zipfile.ZIP_DEFLATED) as z:
        for k, f in files.items():
            if k != 'zip':
                z.write(f, f.name)
    say(1.0, 'Done')
    return files
