"""
FIRETRAN Plot Finder: Streamlit interface (opened by launcher.py in its own window).

A wizard of six steps. Each fire is a project saved in ~/FIRETRAN/<fire code>/.
In this first version (skeleton) the steps keep the user's choices; the
calculations (severity, HFTs, plots, export) come in the next steps of development.

Every technical term has a help text (the "?" icon); they are all in HELP below.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import numpy as np
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from firetran import __version__                      # noqa: E402
from firetran import protocol as P                     # noqa: E402
from firetran import engine as hft_engine              # noqa: E402
from firetran import gee                               # noqa: E402
from firetran import geotiff                           # noqa: E402
from firetran import landcover as lc                   # noqa: E402
from firetran import severity as sev                   # noqa: E402
from firetran import storage                           # noqa: E402
from firetran import ui                                # noqa: E402

st.set_page_config(page_title='FIRETRAN Plot Finder', page_icon='🔥', layout='wide')

STEPS = [
    ('fire', '1 · Fire'),
    ('severity', '2 · Burn severity'),
    ('mask', '3 · Land-cover mask'),
    ('hft', '4 · Habitat Functional Types'),
    ('plots', '5 · Plots'),
    ('export', '6 · Export'),
]

COUNTRIES = {
    'ES': 'Spain', 'PT': 'Portugal', 'FR': 'France', 'IT': 'Italy', 'GR': 'Greece',
    'HR': 'Croatia', 'CY': 'Cyprus', 'MT': 'Malta', 'TR': 'Türkiye', 'MA': 'Morocco',
    'DZ': 'Algeria', 'TN': 'Tunisia', 'IL': 'Israel', 'LB': 'Lebanon', 'AL': 'Albania',
    'ME': 'Montenegro', 'SI': 'Slovenia', 'BA': 'Bosnia and Herzegovina', 'XX': 'Other',
}

# ---------------------------------------------------------------- help texts ("?")
HELP = {
    'app': (
        'FIRETRAN is a Mediterranean network that monitors how forests recover after '
        'wildfires. To compare sites, every team places its plots in the same way: '
        'burned plots at high severity and unburned control plots nearby, both in the '
        'same Habitat Functional Type (HFT). This app does it for you.'),
    'fire_code': (
        'Short identifier of the fire, made from the country code, the fire name and '
        'the year. It is used in every plot code and file name, so plots from '
        'different sites never get mixed up.'),
    'protocol': (
        'Version of the FIRETRAN plot protocol (thresholds, plot size, image dates, '
        'HFT settings). It is written in every exported file, so you always know '
        'which rules were used.'),
    'fire_name': (
        'The usual name of the fire (for example, the nearest village). It goes into '
        'the fire code: FT-<country>-<name><year>.'),
    'country': 'Country where the fire was. Its two-letter ISO code goes into the fire code.',
    'year': 'Year of the fire.',
    'fire_start': 'Date the fire started.',
    'fire_end': (
        'Date the fire was declared controlled. Leave the same date as the start if '
        'you do not know it. It sets when the post-fire images begin.'),
    'windows': (
        'Severity compares a Sentinel-2 image from before the fire with one from '
        'after it. The app picks the clearest images in these windows: the 60 days '
        'before the start, and from 3 to about 7 weeks after the fire was controlled '
        '(after the smoke and ash are gone, before vegetation starts to regrow). The '
        'windows are the same for every site so that severities are comparable.'),
    'perimeter': (
        'The outline of the burned area. Use the official perimeter if you have one; '
        'otherwise the app can map it from Sentinel-2 images.'),
    'perimeter_upload': (
        'A polygon file of the burned area in any coordinate system: GeoJSON (.geojson), '
        'GeoPackage (.gpkg), Google Earth (.kml) or a shapefile compressed in a .zip '
        '(with its .shp, .shx, .dbf and .prj files).'),
    'monitoreo': (
        'MonitorEO is the satellite monitoring tool of the University of Granada. It '
        'maps the burned area by comparing Sentinel-2 images from before and after the '
        'fire.'),
    'rbr': (
        'RBR (Relativized Burn Ratio; Parks et al. 2014) measures how much the '
        'vegetation changed with the fire. It is the drop in NBR (dNBR) divided by the '
        'NBR before the fire + 1.001. Dividing by the pre-fire value makes it '
        'comparable between fires with dense and sparse vegetation, which is why the '
        'protocol uses it for the whole Mediterranean.'),
    'nbr': (
        'NBR (Normalized Burn Ratio) uses two Sentinel-2 bands: near infrared (healthy '
        'vegetation reflects it strongly) and shortwave infrared (bare and burned '
        'ground reflects it strongly). NBR is high in green vegetation and drops when '
        'it burns. dNBR = NBR before − NBR after.'),
    'thresholds': (
        'RBR limits between severity classes, from Botella-Martínez & Fernández-Manso '
        '(2017), calibrated with field data in Mediterranean fires. Other common '
        'thresholds come from forests in the United States and overestimate high '
        'severity here. They are fixed so that all sites use the same ones.'),
    'nbr_pre': (
        'Where there was little vegetation before the fire (NBR < 0.1: bare soil, '
        'rock, very sparse scrub), the change cannot be measured reliably, so those '
        'pixels get no severity value and no plots.'),
    'composite': (
        'Instead of a single image, the app takes all the Sentinel-2 images of each '
        'window, removes clouds and shadows with the scene classification band (SCL) '
        'and keeps, for each pixel, the median NBR. This fills the gaps left by clouds '
        'and avoids one bad image changing the result.'),
    'offset': (
        'Even without fire, NBR changes between the two windows (summer drought, first '
        'rains, sun angle). Following Parks et al. (2014), the mean dNBR of a ring of '
        'unburned vegetation outside the fire (200–1000 m from the perimeter) is '
        'subtracted before calculating RBR.'),
    'not_evaluated': (
        'Pixels with no RBR: too little vegetation before the fire (NBR < 0.1: rock, '
        'bare soil, crops after harvest, urban areas) or no clear image. No plots are '
        'placed there.'),
    'earth_engine': (
        'The images are processed in Google Earth Engine, so nothing heavy is '
        'downloaded. By default the app uses the shared account of MonitorEO (University '
        'of Granada), which gives each computer some free hours of calculation per month. '
        'If you have your own Google Cloud project registered in Earth Engine, you can '
        'use it instead.'),
    'hft_variables': (
        'The same 14 variables as the Los Guájares pilot (Granada, 2022), so that the HFTs '
        'of every site of the network are built in the same way. The Sentinel-2 variables '
        'use the 4 calendar years before the fire, in 16-day composites without clouds, '
        'snow or badly lit slopes. CHELSA monthly temperature ends in 2019, so for recent '
        'fires it is 2018-2019.'),
    'hft_time': (
        'Most of the time goes into reading every Sentinel-2 image of 4 years (about 50 '
        'per year, 7 bands each) from Amazon Web Services: about 2-3 hours for a fire like '
        'Los Guájares (200 km² with the 2 km around it), less with a good connection. The '
        'HFT model itself takes a few minutes. The engine keeps running if you close the '
        'app; open it again to see the result.'),
    'hft_candidates': (
        'For each HFT: hectares of high severity inside the mask, inside the fire (where '
        'burned plots can go), and hectares unburned inside the mask, more than 200 m '
        'outside the fire (where control plots can go). An HFT needs both to get pairs.'),
    'mask': (
        'A map of which pixels are the vegetation you want to study (for example, '
        'forest and shrubland). Plots are only placed inside it, so they do not fall '
        'on crops, roads, water or buildings. There is no default because global maps '
        'can differ a lot from reality: your own, local map is the best option.'),
    'mask_upload': (
        'A GeoTIFF (.tif) whose pixels are classes (whole numbers: for example 0 = '
        'vegetation, 1 = crops), in any coordinate system with an EPSG code; or a '
        'polygon layer (GeoPackage, GeoJSON, KML or a zipped shapefile) of the '
        'vegetation, or of land-cover classes in one of its columns. It must cover the '
        'fire and 2 km around it.'),
    'mask_sources': (
        'Use your own map if you have one: it is usually more detailed and more accurate '
        'than the European or global maps. In Europe, CORINE is the common reference. '
        'Outside Europe, WorldCover is the only one available at 10 m, but it often '
        'classifies olive groves and orchards as tree cover.'),
    'mask_column': (
        'If your polygons have a column with land-cover classes, choose it and then '
        'pick which classes count. If you leave it empty, every polygon counts as '
        'vegetation to study.'),
    'mask_classes': (
        'Tick the classes where plots can go: usually forests, shrublands and natural '
        'grasslands. Leave out crops, urban areas, water and bare ground. The map and '
        'the hectares update as you change them.'),
    'candidates': (
        'These areas are only an upper limit: plots also need a homogeneous 3 × 3 '
        'block, the same HFT, a maximum slope and a minimum distance from the '
        'perimeter (step 5).'),
    'hft': (
        'Habitat Functional Types (HFTs) are areas with similar climate, topography '
        'and ecosystem functioning (for example, how green the vegetation is through '
        'the year). Comparing burned and unburned plots of the same HFT makes sure '
        'that the difference between them is due to the fire, not to the place.'),
    'ehabitat': (
        'eHabitat+ is the method that calculates the HFTs (developed at the University '
        'of Granada). It combines satellite variables, groups the area into segments '
        'and then into types. The app runs it with the same settings as the Granada '
        'pilot; you do not need to install or open it.'),
    'engine': (
        'Exact version of the eHabitat+ code the app uses. It is fixed so that every '
        'site gets its HFTs from the same code.'),
    'plot_pixel': (
        'A plot is the square of one Sentinel-2 pixel (10 × 10 m) so that the field '
        'data and the satellite data cover exactly the same ground in the future.'),
    's2_grid': (
        'Sentinel-2 pixels follow a fixed grid. The plot centre is placed at the centre '
        'of a pixel, not at a random point, so the plot does not straddle two pixels.'),
    'block': (
        'The plot pixel and its 8 neighbours (a 30 × 30 m block) must all have the same '
        'HFT and severity class and be inside the mask. This avoids edges and makes the '
        'plot robust to GPS errors of a few metres.'),
    'pairs': (
        'Number of plot pairs per HFT. Each pair is one burned plot (inside the fire, '
        'high severity) and one control plot (outside the fire, unburned) in the same '
        'HFT and with similar slope, aspect and elevation.'),
    'reserves': (
        'Extra pairs per HFT, to be used if a plot cannot be reached or does not match '
        'in the field (for example, it has been cleared or is fenced off).'),
    'min_distance': (
        'Minimum distance between any two plots, so they are not too close and do not '
        'repeat the same information.'),
    'reburns': (
        'Areas that also burned in the previous 20 years (from the MODIS burned area '
        'product) are excluded, because their recovery would mix two fires.'),
    'slope': (
        'Pixels steeper than this are excluded: they are dangerous or impossible to '
        'sample, and their satellite signal is affected by shadows.'),
    'plot_code': (
        'Every plot gets a unique code: fire code + HFT number + IN (burned) or OUT '
        '(control) + plot number. The pair shares HFT and number, e.g. '
        'H03-IN-01 and H03-OUT-01.'),
    'gpx_kml': (
        'GPX: the format of GPS devices and apps such as OsmAnd or Locus. KML: opens '
        'in Google Earth and most phone map apps.'),
    'gpkg_csv': (
        'GeoPackage (.gpkg): the plots as a GIS layer for QGIS or ArcGIS. CSV: the same '
        'table for spreadsheets, with coordinates, HFT, severity, slope and elevation.'),
    'sheets': (
        'A printable page per plot, with its code, coordinates, a small map and the '
        'fields to fill in during fieldwork.'),
    'params': (
        'A text file with everything used to place the plots (protocol version, image '
        'dates, mask, eHabitat+ version), so the result can be reproduced and checked '
        'by the network.'),
}

ui.apply_style()


# ---------------------------------------------------------------- state
def project() -> P.Project:
    if 'project' not in st.session_state:
        # on opening the app: the fire worked on most recently, if any
        saved = sorted(storage.list_projects(), key=lambda p: p.stat().st_mtime)
        try:
            st.session_state.project = storage.load(saved[-1]) if saved else P.Project()
        except Exception:                                # noqa: BLE001
            st.session_state.project = P.Project()
    return st.session_state.project


def mark_done(step: str):
    pr = project()
    if step not in pr.steps_done:
        pr.steps_done.append(step)
    storage.save(pr)


def go(step: str):
    st.session_state.step = step


def soon(text: str):
    st.markdown(f'<div class="ft-soon"><b>Coming soon.</b> {text}</div>',
                unsafe_allow_html=True)


def next_button(step: str, label: str = 'Save and continue', disabled: bool = False):
    keys = [k for k, _ in STEPS]
    i = keys.index(step)
    if st.button(label, type='primary', disabled=disabled, key=f'next_{step}'):
        mark_done(step)
        if i + 1 < len(keys):
            go(keys[i + 1])
        st.rerun()


def earth_engine(pr: P.Project) -> bool:
    """Start Earth Engine once per session (shared account unless a project is set)."""
    key = f'ee_ok_{pr.ee_project}'
    if not st.session_state.get(key):
        with st.spinner('Connecting to Google Earth Engine…'):
            ok, msg = gee.initialize(pr.ee_project or None)
        st.session_state[key] = ok
        st.session_state['ee_msg'] = msg
        if not ok:
            st.error(msg)
            return False
    return True


def severity_map(summary: dict, arrays: dict, perimeter_file: str | None):
    import folium
    from streamlit_folium import st_folium
    uri, bounds = sev.overlay_png(arrays['cls'], summary['grid'])
    centre = [(bounds[0][0] + bounds[1][0]) / 2, (bounds[0][1] + bounds[1][1]) / 2]
    m = folium.Map(location=centre, zoom_start=12, tiles='Esri.WorldImagery')
    folium.raster_layers.ImageOverlay(uri, bounds, name='Burn severity (RBR)',
                                      opacity=0.85).add_to(m)
    if perimeter_file and Path(perimeter_file).exists():
        import geopandas as gpd
        folium.GeoJson(gpd.read_file(perimeter_file).to_crs(4326), name='Perimeter',
                       style_function=lambda _: {'color': '#FFFFFF', 'weight': 2,
                                                 'fillOpacity': 0}).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.fit_bounds(bounds)
    legend = ''.join(
        f'<span style="display:inline-block;width:.9em;height:.9em;margin:0 .3em 0 .9em;'
        f'background:rgba{sev.CLASS_COLOURS[k][:3] + (sev.CLASS_COLOURS[k][3] / 255,)}">'
        f'</span>{sev.CLASS_NAMES[k]}' for k in (1, 2, 3, 4))
    st.markdown(legend + ' &nbsp; (no colour: not evaluated)', unsafe_allow_html=True)
    st_folium(m, height=480, width='stretch', returned_objects=[])


def severity_step(pr: P.Project):
    st.markdown('**Calculate**', help=HELP['earth_engine'])
    if not (pr.perimeter_file and Path(pr.perimeter_file).exists()):
        st.warning('Upload the fire perimeter in step 1 first.')
        return
    with st.expander('Earth Engine account'):
        st.caption(st.session_state.get('ee_msg', 'Not connected yet.'))
        pr.ee_project = st.text_input(
            'Your Google Cloud project (leave empty to use the shared MonitorEO account)',
            pr.ee_project, help=HELP['earth_engine']).strip()

    folder = storage.fire_dir(pr)
    summary, arrays = sev.load(folder)
    stale = bool(summary) and (summary['windows'] != {
        'pre': [d.isoformat() for d in sev.windows(pr.fire_start, pr.fire_end)[:2]],
        'post': [d.isoformat() for d in sev.windows(pr.fire_start, pr.fire_end)[2:]]})
    if stale:
        st.warning('The fire dates have changed since this severity was calculated. '
                   'Calculate it again.')
    label = 'Calculate burn severity' if summary is None else 'Calculate again'
    if st.button(label, type='primary' if summary is None or stale else 'secondary'):
        if earth_engine(pr):
            bar = st.progress(0.0, 'Starting…')
            try:
                sev.compute(pr.perimeter_file, pr.fire_start, pr.fire_end, folder,
                            progress=lambda f, t: bar.progress(min(f, 1.0), t))
            except Exception as exc:                     # noqa: BLE001
                st.error(f'The severity could not be calculated: {exc}')
                return
            storage.save(pr)
            st.rerun()
        return
    if summary is None:
        st.caption('It takes a few minutes (about 3 for a fire of 5,000 ha).')
        return

    evaluated = sum(v for k, v in summary['inside_ha'].items() if k != 'Not evaluated')
    imgs = summary['images']
    ui.kpis([
        (f"{summary['inside_ha']['High']:,.0f}", 'ha of high severity',
         f"{summary['inside_ha']['High'] / evaluated:.0%} of the evaluated area" if evaluated else '', True),
        (f"{evaluated:,.0f}", 'ha evaluated', f"of {summary['perimeter_ha']:,.0f} ha burned"),
        (f"{summary['outside_ha']['Unburned']:,.0f}", 'ha unburned outside',
         f'up to {P.STUDY_BUFFER_M / 1000:g} km from the fire'),
        (f"{len(imgs['pre'])} + {len(imgs['post'])}", 'Sentinel-2 images', 'before + after the fire'),
    ])
    st.markdown('#### Hectares per class')
    rows = ['High', 'Moderate', 'Low', 'Unburned', 'Not evaluated']
    st.table({
        'Class': rows,
        'Inside the perimeter (ha)': [f"{summary['inside_ha'][r]:,.0f}" for r in rows],
        f'Outside, up to {P.STUDY_BUFFER_M / 1000:g} km (ha)':
            [f"{summary['outside_ha'][r]:,.0f}" for r in rows],
    })
    if evaluated:
        st.caption(f"High severity: {summary['inside_ha']['High'] / evaluated:.0%} of the "
                   f"evaluated area inside the perimeter "
                   f"({evaluated:,.0f} of {summary['perimeter_ha']:,.0f} ha).",
                   help=HELP['not_evaluated'])
    st.caption(f"Images: {len(imgs['pre'])} before the fire ({imgs['pre'][0]} → "
               f"{imgs['pre'][-1]}), {len(imgs['post'])} after ({imgs['post'][0]} → "
               f"{imgs['post'][-1]}).", help=HELP['composite'])
    st.caption(f"dNBR offset subtracted: {summary['dnbr_offset']:+.3f}.",
               help=HELP['offset'])
    severity_map(summary, arrays, pr.perimeter_file)


def overlay_map(layers, perimeter_file: str | None, height: int = 480):
    """Satellite map with image layers [(name, uri, bounds)] and the perimeter."""
    import folium
    from streamlit_folium import st_folium
    bounds = layers[0][2]
    centre = [(bounds[0][0] + bounds[1][0]) / 2, (bounds[0][1] + bounds[1][1]) / 2]
    m = folium.Map(location=centre, zoom_start=12, tiles='Esri.WorldImagery')
    for name, uri, b in layers:
        folium.raster_layers.ImageOverlay(uri, b, name=name, opacity=0.9).add_to(m)
    if perimeter_file and Path(perimeter_file).exists():
        import geopandas as gpd
        folium.GeoJson(gpd.read_file(perimeter_file).to_crs(4326), name='Perimeter',
                       style_function=lambda _: {'color': '#FFFFFF', 'weight': 2,
                                                 'fillOpacity': 0}).add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.fit_bounds(bounds)
    st_folium(m, height=height, width='stretch', returned_objects=[])


def mask_step(pr: P.Project):
    if not pr.fire_name:
        st.warning('Enter the fire in step 1 first.')
        return
    folder = storage.fire_dir(pr)
    summary, arrays = sev.load(folder)
    if summary is None:
        st.warning('Calculate the burn severity in step 2 first (the mask uses the same '
                   'map grid).')
        return
    grid = summary['grid']

    keys = list(P.LAND_COVER_OPTIONS)
    choice = st.radio('Land-cover map', keys,
                      index=keys.index(pr.mask) if pr.mask in keys else None,
                      format_func=P.LAND_COVER_OPTIONS.get,
                      captions=[P.LAND_COVER_HELP[k] for k in keys],
                      help=HELP['mask_sources'])
    if choice is None:
        return
    if choice != pr.mask:
        pr.mask, pr.mask_classes = choice, []
        storage.save(pr)

    if pr.mask == 'upload':
        up = st.file_uploader('Your map: GeoTIFF of classes, or polygons (GeoPackage, '
                              'GeoJSON, KML or zipped shapefile)',
                              type=['tif', 'tiff', 'gpkg', 'geojson', 'json', 'kml', 'zip'],
                              help=HELP['mask_upload'])
        if up is not None:
            dest = folder / f'mask_{up.name}'
            if not dest.exists() or dest.stat().st_size != up.size:
                dest.write_bytes(up.getvalue())
            if pr.mask_file != str(dest):
                pr.mask_file, pr.mask_classes = str(dest), []
                storage.save(pr)
        if not (pr.mask_file and Path(pr.mask_file).exists()):
            return
        st.caption(f'Your map: {Path(pr.mask_file).name}')
        if not geotiff.is_raster(pr.mask_file):
            try:
                cols = geotiff.polygon_columns(pr.mask_file)
            except Exception as exc:                     # noqa: BLE001
                st.error(f'The layer could not be read: {exc}')
                return
            options = [''] + cols
            col = st.selectbox(
                'Classes from the column', options,
                index=options.index(pr.mask_column) if pr.mask_column in options else 0,
                format_func=lambda c: c or '— none: every polygon is vegetation to study —',
                help=HELP['mask_column'])
            if col != pr.mask_column:
                pr.mask_column, pr.mask_classes = col, []
                storage.save(pr)

    info, codes = lc.load_saved(folder)
    wanted = {'source': pr.mask,
              'file': pr.mask_file if pr.mask == 'upload' else '',
              'column': pr.mask_column if pr.mask == 'upload' else ''}
    loaded = info is not None and all(info.get(k, '') == v for k, v in wanted.items()) \
        and info.get('grid') == grid
    if not loaded:
        if st.button('Load the land-cover map', type='primary'):
            if pr.mask != 'upload' and not earth_engine(pr):
                return
            bar = st.progress(0.0, 'Starting…')
            try:
                lc.load(pr.mask, grid, pr.year, folder, file=wanted['file'],
                        column=wanted['column'],
                        progress=lambda f, t: bar.progress(min(f, 1.0), t))
            except Exception as exc:                     # noqa: BLE001
                st.error(f'The land-cover map could not be loaded: {exc}')
                return
            pr.mask_classes = []
            storage.save(pr)
            st.rerun()
        if pr.mask != 'upload':
            st.caption('It takes less than a minute.')
        return

    name = P.LAND_COVER_OPTIONS[pr.mask].split(',')[0]
    if info.get('edition'):
        name += f" {info['edition']}"
    if info.get('note'):
        st.warning(info['note'])
    labels = {int(k): v for k, v in info['labels'].items()}
    area = {int(k): v for k, v in info['area_ha'].items()}
    order = sorted(labels, key=lambda c: -area.get(c, 0))
    default = pr.mask_classes or lc.default_classes(pr.mask, info['labels'])
    chosen = st.multiselect(
        f'Classes of {name} that count as vegetation to study', order,
        default=[c for c in default if c in labels],
        format_func=lambda c: f'{labels[c]} ({area.get(c, 0):,.0f} ha)',
        help=HELP['mask_classes'])
    if not chosen:
        st.info('Choose at least one class.')
        return
    mask = lc.build(codes, chosen)
    s = lc.summarise(mask, codes, arrays['inside'], arrays['cls'], grid['res'])
    if sorted(chosen) != sorted(pr.mask_classes) or lc.load_mask(folder)[0] is None:
        pr.mask_classes = sorted(int(c) for c in chosen)
        lc.save_mask(folder, mask, info, chosen, s)
        storage.save(pr)

    ui.kpis([
        (f"{s['mask_inside_ha']:,.0f}", 'ha of vegetation to study', f"of {s['perimeter_ha']:,.0f} ha burned"),
        (f"{s['high_in_mask_ha']:,.0f}", 'ha of high severity in the mask',
         f"of {s['high_ha']:,.0f} ha of high severity", True),
        (f"{s['unburned_outside_in_mask_ha']:,.0f}", 'ha unburned in the mask, outside',
         f"of {s['unburned_outside_ha']:,.0f} ha unburned"),
    ])
    st.table({
        '': ['Vegetation to study (mask)', 'High severity', 'Unburned'],
        'Inside the perimeter (ha)': [
            f"{s['mask_inside_ha']:,.0f} of {s['perimeter_ha']:,.0f}",
            f"{s['high_in_mask_ha']:,.0f} of {s['high_ha']:,.0f} in the mask", '—'],
        f'Outside, up to {P.STUDY_BUFFER_M / 1000:g} km (ha)': [
            f"{s['mask_outside_ha']:,.0f}", '—',
            f"{s['unburned_outside_in_mask_ha']:,.0f} of {s['unburned_outside_ha']:,.0f} "
            'in the mask'],
    })
    st.caption('High severity in the mask is where burned plots can go; unburned in the '
               'mask, outside the fire, is where control plots can go.',
               help=HELP['candidates'])
    view = np.where(mask, 1, np.where(np.isfinite(codes), 2, 0)).astype('uint8')
    uri, bounds = sev.overlay_png(view, grid, colours=lc.MASK_COLOURS)
    suri, _ = sev.overlay_png(arrays['cls'], grid)
    st.markdown('<span style="display:inline-block;width:.9em;height:.9em;margin-right:.3em;'
                'background:rgba(0,200,120,.6)"></span>Vegetation to study '
                '<span style="display:inline-block;width:.9em;height:.9em;margin:0 .3em 0 1em;'
                'background:rgba(40,40,40,.45)"></span>Excluded', unsafe_allow_html=True)
    overlay_map([('Burn severity (RBR)', suri, bounds), ('Mask', uri, bounds)],
                pr.perimeter_file)


def hft_candidates(hft, arrays, mask, res):
    """Per HFT: ha of high severity in the mask inside the fire, and ha unburned in the
    mask more than CONTROL_MIN_DIST m outside the perimeter."""
    from scipy import ndimage
    inside = arrays['inside']
    dist_out = ndimage.distance_transform_edt(~inside) * res
    ha = res * res / 1e4
    burned = (arrays['cls'] == 4) & mask & inside
    control = (arrays['cls'] == 1) & mask & ~inside & (dist_out > P.CONTROL_MIN_DIST_FROM_PERIMETER_M)
    rows = []
    for k in range(1, int(hft.max()) + 1):
        h = hft == k
        rows.append({'HFT': k, 'area_ha': (h.sum()) * ha, 'inside_ha': (h & inside).sum() * ha,
                     'burned_high_ha': (h & burned).sum() * ha, 'control_ha': (h & control).sum() * ha})
    return rows


def hft_step(pr: P.Project):
    if not pr.fire_name:
        st.warning('Enter the fire in step 1 first.')
        return
    folder = storage.fire_dir(pr)
    summary, arrays = sev.load(folder)
    minfo, mask = lc.load_mask(folder)
    if summary is None or minfo is None:
        st.warning('Calculate the burn severity (step 2) and create the mask (step 3) first.')
        return
    if 'engine_ok' not in st.session_state:
        with st.spinner('Looking for the HFT engine…'):
            st.session_state.engine_ok = hft_engine.check()
    ok, msg = st.session_state.engine_ok
    if not ok:
        st.error(msg)
        if st.button('Look again'):
            del st.session_state['engine_ok']
            st.rerun()
        return

    @st.fragment(run_every=15)
    def progress():
        s = hft_engine.status(folder)
        state = s.get('state')
        if state in ('starting', 'running'):
            what = {'vars': 'Calculating the 14 variables', 'hft': 'Running the HFT model'}.get(
                s.get('step'), 'Starting')
            st.info(f"**{what}** · {s.get('detail', '')} · last update {s.get('updated', '—')[11:19]}",
                    icon='⏳')
            st.caption('You can close the app: the engine keeps running.', help=HELP['hft_time'])
            with st.expander('Engine messages'):
                st.code(hft_engine.log_tail(folder) or '…', language=None)
        elif state == 'done' and st.session_state.get('hft_was_running'):
            st.session_state.hft_was_running = False
            st.rerun(scope='app')
        if state in ('starting', 'running'):
            st.session_state.hft_was_running = True

    s = hft_engine.status(folder)
    if s.get('state') in ('starting', 'running'):
        progress()
        return
    if s.get('state') == 'failed':
        st.error(f"The engine stopped: {s.get('error', 'unknown error')}")
        with st.expander('Engine messages', expanded=True):
            st.code(hft_engine.log_tail(folder, 30) or '…', language=None)

    info, hft = hft_engine.results(folder)
    c1, c2 = st.columns(2)
    if info is None:
        if c1.button('Calculate the HFTs', type='primary', help=HELP['hft_time']):
            hft_engine.launch(folder, 'vars,hft')
            st.rerun()
        if s.get('vars_done') and c2.button('Run only the HFT model (variables already done)'):
            hft_engine.launch(folder, 'hft')
            st.rerun()
        st.caption('About 2-3 hours for a fire like Los Guájares; the HFT model itself, a few '
                   'minutes.', help=HELP['hft_time'])
        return

    if hft.shape != arrays['cls'].shape:
        st.warning('The HFTs were calculated on another grid (the severity was recalculated '
                   'later). Run the HFT model again.')
    else:
        rows = hft_candidates(hft, arrays, mask, summary['grid']['res'])
        with_pairs = sum(1 for r in rows if r['burned_high_ha'] >= 1 and r['control_ha'] >= 1)
        ui.kpis([
            (info['n_hft'], 'HFTs', f"threshold {info['threshold']} · cut {info['cut']} (suggested)"),
            (with_pairs, 'HFTs with burned and control area', 'can get pairs of plots', True),
            (f"{sum(r['burned_high_ha'] for r in rows):,.0f}", 'ha of high severity with an HFT',
             'inside the fire, in the mask'),
            (f"{sum(r['control_ha'] for r in rows):,.0f}", 'ha for control plots',
             f'unburned, > {P.CONTROL_MIN_DIST_FROM_PERIMETER_M} m outside'),
        ])
        st.markdown('#### Where plots can go', help=HELP['hft'])
        st.dataframe([{'HFT': r['HFT'], 'Area (ha)': round(r['area_ha']),
                       'Inside the fire (ha)': round(r['inside_ha']),
                       'High severity, in the mask (ha)': round(r['burned_high_ha']),
                       f'Unburned > {P.CONTROL_MIN_DIST_FROM_PERIMETER_M} m outside (ha)':
                           round(r['control_ha'])} for r in rows],
                     hide_index=True, width='stretch')
        st.caption('An HFT needs both high severity inside and unburned area outside to get '
                   'pairs of plots.', help=HELP['hft_candidates'])
        colours = {}
        for k, c in info.get('colours', {}).items():
            c = c.lstrip('#')
            colours[int(k)] = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 200)
        uri, bounds = sev.overlay_png(hft, summary['grid'], colours=colours)
        suri, _ = sev.overlay_png(arrays['cls'], summary['grid'])
        legend = ''.join(
            f'<span style="display:inline-block;width:.9em;height:.9em;margin:0 .3em 0 .8em;'
            f'background:{c}"></span>{k}' for k, c in sorted(info.get('colours', {}).items(),
                                                             key=lambda kv: int(kv[0])))
        st.markdown('HFT ' + legend, unsafe_allow_html=True)
        overlay_map([('Burn severity (RBR)', suri, bounds), ('HFTs', uri, bounds)],
                    pr.perimeter_file)
        heat = sorted((folder / 'hft').glob('heatmap_*.png'))
        if heat:
            with st.expander('Profile of each HFT (heat map of eHabitat+)'):
                st.image(str(heat[0]), width='stretch')
    with st.expander('Calculate again'):
        a, b = st.columns(2)
        if a.button('Only the HFT model'):
            hft_engine.launch(folder, 'hft')
            st.rerun()
        if b.button('Variables and HFT model'):
            hft_engine.launch(folder, 'vars,hft')
            st.rerun()


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    ui.sidebar_brand(__version__, P.PROTOCOL_VERSION)
    pr = project()
    st.session_state.setdefault('step', 'fire')
    with st.container(key='stepper'):
        for key, label in STEPS:
            name = label.split('·', 1)[1].strip()
            if st.session_state.step == key:
                icon = ':material/radio_button_checked:'
            elif key in pr.steps_done:
                icon = ':material/check_circle:'
            else:
                icon = ':material/radio_button_unchecked:'
            if st.button(name, key=f'nav_{key}', icon=icon, width='stretch',
                         type='primary' if st.session_state.step == key else 'secondary'):
                go(key)
                st.rerun()
    st.write('')
    if pr.fire_name:
        dates = pr.fire_start if pr.fire_start == pr.fire_end else f'{pr.fire_start} → {pr.fire_end}'
        ui.firebox(pr.code, f'{pr.fire_name}, {COUNTRIES.get(pr.country, pr.country)}', dates,
                   str(storage.data_dir() / pr.code))
    with st.expander('Your fires'):
        saved = storage.list_projects()
        if saved:
            names = ['—'] + [p.parent.name for p in saved]
            pick = st.selectbox('Open a saved fire', names, key='open_pick')
            if pick != '—' and st.button('Open', width='stretch'):
                st.session_state.project = storage.load(storage.data_dir() / pick / 'project.json')
                go('fire')
                st.rerun()
        if st.button('New fire', icon=':material/add:', width='stretch'):
            st.session_state.project = P.Project()
            go('fire')
            st.rerun()
    st.caption(f'Protocol {P.PROTOCOL_VERSION}', help=HELP['protocol'])


# ---------------------------------------------------------------- header
step = st.session_state.step
pr = project()
_keys = [k for k, _ in STEPS]
ui.crumb(f'Step {_keys.index(step) + 1} of {len(STEPS)}' + (f' · {pr.code}' if pr.fire_name else ''))


# ---------------------------------------------------------------- 1 fire
if step == 'fire':
    st.subheader('The fire')
    st.markdown('Paired sampling plots inside and outside a burned area, matched by Habitat '
                'Functional Type (HFT), with the burned plots at high severity, to monitor '
                'post-fire recovery in the field and with Sentinel-2.', help=HELP['app'])
    c1, c2, c3 = st.columns([3, 2, 1])
    pr.fire_name = c1.text_input('Fire name', pr.fire_name, placeholder='Los Guájares',
                                 help=HELP['fire_name'])
    codes = list(COUNTRIES)
    pr.country = c2.selectbox('Country', codes,
                              index=codes.index(pr.country) if pr.country in codes else 0,
                              format_func=lambda c: f'{COUNTRIES[c]} ({c})',
                              help=HELP['country'])
    pr.year = int(c3.number_input('Year', 1985, dt.date.today().year, pr.year,
                                  help=HELP['year']))

    d1, d2 = st.columns(2)
    start = d1.date_input('Fire start', dt.date.fromisoformat(pr.fire_start)
                          if pr.fire_start else dt.date(pr.year, 7, 1),
                          help=HELP['fire_start'])
    end = d2.date_input('Fire controlled on', dt.date.fromisoformat(pr.fire_end)
                        if pr.fire_end else start, help=HELP['fire_end'])
    pr.fire_start, pr.fire_end = start.isoformat(), max(end, start).isoformat()

    pre = (start + dt.timedelta(P.PRE_WINDOW_DAYS[0]), start + dt.timedelta(P.PRE_WINDOW_DAYS[1]))
    post = (max(end, start) + dt.timedelta(P.POST_WINDOW_DAYS[0]),
            max(end, start) + dt.timedelta(P.POST_WINDOW_DAYS[1]))
    st.caption(f'Sentinel-2 images: before the fire {pre[0]} → {pre[1]}; '
               f'after the fire {post[0]} → {post[1]} (fixed by the protocol).',
               help=HELP['windows'])

    st.markdown('**Fire perimeter**', help=HELP['perimeter'])
    src = st.radio('Perimeter', ['upload', 'monitoreo'], horizontal=True,
                   index=0 if pr.perimeter_source == 'upload' else 1,
                   format_func={'upload': 'Upload my perimeter',
                                'monitoreo': 'Map it from Sentinel-2 (MonitorEO)'}.get,
                   label_visibility='collapsed')
    pr.perimeter_source = src
    if src == 'upload':
        up = st.file_uploader('GeoJSON, GeoPackage, KML or zipped shapefile',
                              type=['geojson', 'json', 'gpkg', 'kml', 'zip'],
                              help=HELP['perimeter_upload'])
        if up is not None and pr.fire_name:
            dest = storage.fire_dir(pr) / f'perimeter_{up.name}'
            dest.write_bytes(up.getvalue())
            pr.perimeter_file = str(dest)
        if pr.perimeter_file and Path(pr.perimeter_file).exists():
            try:
                import folium
                import geopandas as gpd
                from streamlit_folium import st_folium
                g = gpd.read_file(pr.perimeter_file).to_crs(4326)
                ha = g.to_crs(g.estimate_utm_crs()).area.sum() / 1e4
                st.success(f'Perimeter: {Path(pr.perimeter_file).name} · {ha:,.0f} ha')
                b = g.total_bounds
                m = folium.Map(tiles='Esri.WorldImagery')
                folium.GeoJson(g, style_function=lambda _: {
                    'color': '#FF5722', 'weight': 2, 'fillOpacity': 0.1}).add_to(m)
                m.fit_bounds([[b[1], b[0]], [b[3], b[2]]])
                st_folium(m, height=420, width='stretch', returned_objects=[])
            except Exception as exc:                  # noqa: BLE001
                st.error(f'The perimeter could not be read: {exc}')
        elif up is not None:
            st.warning('Enter the fire name first.')
    else:
        st.caption('About MonitorEO', help=HELP['monitoreo'])
        soon('The app will map the burned area from Sentinel-2 images taken before and '
             'after the fire (as MonitorEO does), and you will be able to check it on '
             'the map.')

    next_button('fire', disabled=not pr.fire_name)


# ---------------------------------------------------------------- 2 severity
elif step == 'severity':
    st.subheader('Burn severity (RBR)', help=HELP['rbr'])
    st.markdown(
        'Severity is measured with the **RBR** index (Relativized Burn Ratio), which '
        'can be compared between fires with different pre-fire vegetation. It is based '
        'on the change in **NBR** between the images before and after the fire.',
        help=HELP['nbr'])
    st.markdown('Severity classes (Botella-Martínez & Fernández-Manso 2017, calibrated '
                'for Mediterranean ecosystems):', help=HELP['thresholds'])
    st.table({
        'Class': ['Unburned', 'Low', 'Moderate', 'High'],
        'RBR': [f'< {P.RBR_UNBURNED_MAX}', f'{P.RBR_UNBURNED_MAX} – {P.RBR_LOW_MAX}',
                f'{P.RBR_LOW_MAX} – {P.RBR_MODERATE_MAX}', f'≥ {P.RBR_MODERATE_MAX}'],
        'Used for': ['Control plots (outside the fire)', '—', '—',
                     'Burned plots (inside the fire)'],
    })
    st.caption(f'Pixels with pre-fire NBR < {P.NBR_PRE_MIN} (little vegetation before '
               'the fire) are not evaluated.', help=HELP['nbr_pre'])
    severity_step(pr)
    next_button('severity', disabled=sev.load(storage.fire_dir(pr))[0] is None
                if pr.fire_name else True)


# ---------------------------------------------------------------- 3 mask
elif step == 'mask':
    st.subheader('Land-cover mask', help=HELP['mask'])
    st.markdown('The mask marks which pixels are the vegetation you want to study (for '
                'example, forest and shrubland). Plots are only placed inside it. '
                '**There is no default**: if you have your own map, it is the best '
                'option.')
    mask_step(pr)
    next_button('mask', disabled=lc.load_mask(storage.fire_dir(pr))[0] is None
                if pr.fire_name else True)


# ---------------------------------------------------------------- 4 HFT
elif step == 'hft':
    st.subheader('Habitat Functional Types', help=HELP['hft'])
    st.markdown('HFTs divide the area, burned and unburned, into types with similar '
                'climate, topography and ecosystem functioning. They are calculated '
                'with the **eHabitat+** method used in the Granada pilot. The settings '
                'are the same at every site, but the HFTs themselves are specific to '
                'your fire.', help=HELP['ehabitat'])
    st.markdown('The 14 variables of the pilot, from the 4 years before the fire:',
                help=HELP['hft_variables'])
    st.markdown('- **Vegetation functioning** (Sentinel-2): EVI, NDWI and albedo — mean, '
                'seasonal variation and day of the maximum\n'
                '- **Climate**: air temperature (mean and seasonal variation, CHELSA) and annual '
                'precipitation (CHELSA, refined with altitude)\n'
                '- **Topography**: slope and topographic wetness index (TWI)')
    st.caption(f'Engine: {P.EHABPY_REPO} @ {P.EHABPY_COMMIT}', help=HELP['engine'])
    hft_step(pr)
    next_button('hft', disabled=hft_engine.results(storage.fire_dir(pr))[0] is None
                if pr.fire_name else True)


# ---------------------------------------------------------------- 5 plots
elif step == 'plots':
    st.subheader('Plots')
    st.markdown(f'Each plot is **one Sentinel-2 pixel ({P.PIXEL_SIZE_M} × '
                f'{P.PIXEL_SIZE_M} m)**.', help=HELP['plot_pixel'])
    st.markdown('Its centre is the centre of a pixel of the Sentinel-2 grid.',
                help=HELP['s2_grid'])
    st.markdown(f'It lies in a homogeneous {P.BLOCK_PIXELS} × {P.BLOCK_PIXELS} block: '
                'same HFT, same severity class, inside the mask.', help=HELP['block'])
    st.markdown(f'Burned plots: RBR ≥ {P.RBR_MODERATE_MAX}. Control plots: RBR < '
                f'{P.RBR_UNBURNED_MAX} and more than '
                f'{P.CONTROL_MIN_DIST_FROM_PERIMETER_M} m outside the perimeter. Each '
                'burned plot is paired with a control plot in the same HFT and with '
                'similar topography.', help=HELP['pairs'])
    c1, c2, c3 = st.columns(3)
    pr.plots_per_hft = int(c1.number_input('Pairs per HFT', 1, 20, pr.plots_per_hft,
                                           help=HELP['pairs']))
    pr.reserves_per_hft = int(c2.number_input('Reserve pairs per HFT', 0, 10,
                                              pr.reserves_per_hft, help=HELP['reserves']))
    pr.min_plot_distance_m = int(c3.number_input('Minimum distance between plots (m)',
                                                 30, 2000, pr.min_plot_distance_m, step=10,
                                                 help=HELP['min_distance']))
    c4, c5 = st.columns(2)
    pr.exclude_reburns = c4.checkbox('Exclude areas burned in the previous 20 years',
                                     pr.exclude_reburns, help=HELP['reburns'])
    pr.max_slope_deg = int(c5.slider('Maximum slope (°)', 10, 60, pr.max_slope_deg,
                                     help=HELP['slope']))
    fire = pr.code
    st.caption(f'Plot codes look like {P.plot_code(fire, 3, True, 1)} and '
               f'{P.plot_code(fire, 3, False, 1)}.', help=HELP['plot_code'])
    soon('The app will place the plots and show them on the map, with a table per HFT.')
    next_button('plots')


# ---------------------------------------------------------------- 6 export
elif step == 'export':
    st.subheader('Export')
    st.markdown('Files for fieldwork and for the network:')
    st.markdown('- **GPX** and **KML**, for GPS units and phones', help=HELP['gpx_kml'])
    st.markdown('- **GeoPackage** and **CSV**, with all plots and their attributes',
                help=HELP['gpkg_csv'])
    st.markdown('- **PDF field sheets**, one per plot', help=HELP['sheets'])
    st.markdown('- **Parameters file**, so the results can be reproduced',
                help=HELP['params'])
    soon('A download button for each file, plus a ZIP with everything.')
    if st.button('Save project', type='primary'):
        path = storage.save(pr)
        st.success(f'Saved: {path}')


# ---------------------------------------------------------------- credits (every page)
ui.credits()
