"""
MonitorEO4Restoration: Streamlit interface (opened by launcher.py in its own window).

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
from firetran import links                             # noqa: E402
from firetran import maps                              # noqa: E402
from firetran import geotiff                           # noqa: E402
from firetran import landcover as lc                   # noqa: E402
from firetran import severity as sev                   # noqa: E402
from firetran import plots as plotsmod                 # noqa: E402
from firetran import storage                           # noqa: E402
from firetran import topo                              # noqa: E402
from firetran import ui                                # noqa: E402

st.set_page_config(page_title='MonitorEO4Restoration', page_icon='🔥', layout='wide',
                   initial_sidebar_state='expanded')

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
        'Date the fire was declared controlled. If you do not know it, leave it empty: '
        'the start date is used. It sets when the post-fire images begin.'),
    'windows': (
        'Severity compares Sentinel-2 images from before the fire with images from '
        'after it. The app combines all the clear images of each window (the median NBR of '
        'each pixel): the 60 days '
        'before the start, and from 3 to about 7 weeks after the fire was controlled '
        '(after the smoke and ash are gone, before vegetation starts to regrow). The '
        'windows are the same for every site so that severities are comparable.'),
    'perimeter': (
        'The outline of the burned area: the official perimeter, or one mapped from '
        'satellite images (for example with MonitorEO).'),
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
        'vegetation changed with the fire. It is the drop in NBR (dNBR) divided by '
        '(pre-fire NBR + 1.001). Dividing by the pre-fire value makes it '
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
        'of Granada), which gives each computer a monthly quota of free computing hours. '
        'If you have your own Google Cloud project registered in Earth Engine, you can '
        'use it instead.'),
    'hft_variables': (
        'The same 14 variables as the Los Guájares pilot (Granada, 2022), so that the HFTs '
        'of every site of the network are built in the same way. The Sentinel-2 variables '
        'use the 4 calendar years before the fire, in 16-day composites without clouds, '
        'snow or badly lit slopes. CHELSA monthly temperature ends in 2019, so for recent '
        'fires it is 2018–2019.'),
    'hft_time': (
        'Most of the time goes into reading every Sentinel-2 image of 4 years (about 50 '
        'per year, 7 bands each) from Amazon Web Services: about 1 hour for a fire like '
        'Los Guájares (200 km² with the 2 km around it), depending on the connection. The '
        'HFT model itself takes a few minutes. The engine keeps running if you close the '
        'app; open it again to see the result.'),
    'hft_candidates': (
        'For each HFT: hectares where a burned plot can go (the plot at high severity, its '
        'whole 3 × 3 window burned, inside the fire and more than 20 m from its edge) and '
        'where a control plot can go (the whole window unburned, outside the fire, 20–500 m '
        'from it), with at least 8 of the 9 pixels of the window in that HFT and in the mask. '
        'Only HFTs with both get plots.'),
    'pairing': (
        'Each burned plot gets, among the control candidates of the same HFT, the one most '
        'similar in elevation, slope and aspect (aspect only on slopes of 5° or more), with '
        'a small preference for the nearest ones (4 km weigh as much as one standard '
        'deviation of elevation or slope). The burned plots are drawn at random with a seed '
        'fixed by the fire code, so the same fire always gives the same plots.'),
    'pair_distance': ('Distance between the burned plot and its control plot.'),
    'topo_source': (
        'Elevation, slope and aspect from the Copernicus DEM (GLO-30, 2024), the same DEM as '
        'the slope and TWI of the HFTs; previous fires from the MODIS burned area product '
        '(MCD64A1, 500 m, since November 2000), up to the month before the fire.'),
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
        'These areas are only an upper limit: plots also need a 3 × 3 window that is '
        'entirely burned or entirely unburned, with at least 8 of its 9 pixels in the same '
        'HFT, more than 20 m from the perimeter, and controls within 500 m of the fire '
        '(steps 4 and 5).'),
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
        'The plot pixel and its 8 neighbours form a 30 × 30 m window. At least 8 of the 9 '
        'pixels must be in the pre-fire HFT of the plot and inside the mask, so that the '
        'plot is ecologically homogeneous before the fire. A burned plot needs the whole '
        'window burned; a control plot, the whole window unburned. This avoids edges and '
        'makes the plot robust to GPS errors of a few metres.'),
    'zone': (
        'Plots go in the burned area or in the 500 m around it. Burned plots inside the '
        'fire, more than 20 m from the edge of the burned area (also the edges of unburned '
        'islands). Control plots outside the fire, between 20 and 500 m from its outer '
        'edge: the unburned islands inside the fire do not count as outside.'),
    'pairs': (
        'Number of plot pairs per HFT. Each pair is one burned plot (high severity) and '
        'one control plot (unburned) in the same HFT, so every HFT has as many burned as '
        'control plots. Only HFTs with candidates both inside and outside the fire get '
        'plots.'),
    'optional_filters': (
        'These two filters are not part of the FIRETRAN protocol, so they are off by '
        'default. Use them only if your team decides to, and say so when sharing the plots '
        '(they are written in the parameters file).'),
    'reserves': (
        'Extra pairs per HFT, to be used if a plot cannot be reached or does not match '
        'in the field (for example, it has been cleared or is fenced off).'),
    'min_distance': (
        'Minimum distance between any two plots, so they are not too close and do not '
        'repeat the same information.'),
    'reburns': (
        'If ticked, areas that also burned in the 20 years before the fire (MODIS burned '
        'area product) are excluded, because their recovery would mix two fires.'),
    'slope': (
        'If ticked, pixels steeper than this are excluded: they are dangerous or '
        'impossible to sample, and their satellite signal is affected by shadows.'),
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

if st.query_params.get('font') in ui.FONT_SETS:     # ?font=source|inter|plex|ugr to try a typeface
    st.session_state.font = st.query_params['font']
if st.query_params.get('look') in ui.LOOKS:          # ?look=light|dark to try the other look
    st.session_state.look = st.query_params['look']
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


def step_done(pr: P.Project, key: str) -> bool:
    """A step is done when its results exist (not only when its button was pressed)."""
    if not (pr.fire_name and pr.fire_start):
        return False
    folder = storage.data_dir() / pr.code
    return {
        'fire': bool(pr.perimeter_file) and Path(pr.perimeter_file).exists(),
        'severity': (folder / 'severity.json').exists(),
        'mask': (folder / 'mask.json').exists(),
        'hft': (folder / 'hft' / 'hft.json').exists(),
        'plots': (folder / 'plots.json').exists(),
        'export': (folder / 'export').exists(),
    }.get(key, False)


def go(step: str):
    st.session_state.step = step


def soon(text: str):
    st.markdown(f'<div class="ft-soon"><b>Coming soon.</b> {text}</div>',
                unsafe_allow_html=True)


def next_button(step: str, label: str = 'Save and continue', disabled: bool = False, why: str = ''):
    keys = [k for k, _ in STEPS]
    i = keys.index(step)
    if disabled and why:
        st.caption(why)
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


def severity_legend():
    return ('Burn severity (RBR)',
            [maps.swatch(maps.rgba(sev.CLASS_COLOURS[k][:3] + (255,)), sev.CLASS_NAMES[k]) for k in (4, 3, 2, 1)])


def severity_map(summary: dict, arrays: dict, perimeter_file: str | None):
    uri, bounds = sev.overlay_png(arrays['cls'], summary['grid'])
    m = maps.base(bounds)
    maps.overlay(m, 'Burn severity (RBR)', uri, bounds, opacity=0.9)
    maps.perimeter(m, perimeter_file)
    maps.legend(m, [severity_legend()], note='No colour: not evaluated. White line: fire perimeter.')
    maps.show(m, bounds, height=520)


def severity_chart(summary: dict):
    """Bars: hectares of each severity class inside the perimeter."""
    import altair as alt
    import pandas as pd
    f = ui.font_set()['sans']
    rows = [{'Class': sev.CLASS_NAMES[k], 'ha': summary['inside_ha'][sev.CLASS_NAMES[k]],
             'colour': maps.rgba(sev.CLASS_COLOURS[k][:3] + (255,)) if k else '#C9C4C2'}
            for k in (4, 3, 2, 1, 0)]
    df = pd.DataFrame(rows)
    df['label'] = df['ha'].map(lambda v: f'{v:,.0f} ha')
    top = max(float(df['ha'].max()), 1.0) * 1.18           # room for the labels
    base = alt.Chart(df).encode(
        y=alt.Y('Class:N', sort=None, title=None,
                axis=alt.Axis(labelFontSize=13, labelColor='#231F20', ticks=False, domain=False, labelPadding=10)),
        x=alt.X('ha:Q', title=None, scale=alt.Scale(domain=[0, top], nice=False),
                axis=alt.Axis(grid=True, gridColor='#EEEAE8', domain=False, ticks=False, labelColor='#6B6767',
                              format=',d', tickCount=5)))
    bars = base.mark_bar(cornerRadiusEnd=4, size=20).encode(
        color=alt.Color('colour:N', scale=None, legend=None),
        tooltip=['Class', alt.Tooltip('ha:Q', title='Hectares', format=',.0f')])
    text = base.mark_text(align='left', dx=6, fontSize=12.5, color='#231F20').encode(text='label:N')
    chart = (bars + text).properties(height=180, background='transparent')         .configure(font=f).configure_view(stroke=None)         .configure_axis(labelFont=f, titleFont=f)
    st.altair_chart(chart, width='stretch', theme=None)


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
    new_perimeter = bool(summary) and Path(pr.perimeter_file).stat().st_mtime > \
        (folder / 'severity.json').stat().st_mtime
    if new_perimeter and not stale:
        st.warning('A new perimeter was uploaded after this severity was calculated. Calculate it again.')
        stale = True
    elif stale:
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
                ui.error('The burn severity could not be calculated. Check the internet connection and try again; if it keeps failing, use your own Earth Engine project (Earth Engine account, above).', exc)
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
    st.caption('Inside the fire perimeter.')
    severity_chart(summary)
    severity_map(summary, arrays, pr.perimeter_file)
    rows = ['High', 'Moderate', 'Low', 'Unburned', 'Not evaluated']
    with st.expander('Details: table, images and offset', icon=':material/table:'):
        st.table({
            'Class': rows,
            'Inside the perimeter (ha)': [f"{summary['inside_ha'][r]:,.0f}" for r in rows],
            f'Outside, up to {P.STUDY_BUFFER_M / 1000:g} km (ha)':
                [f"{summary['outside_ha'][r]:,.0f}" for r in rows],
        })
        st.caption('Not evaluated: pixels with little vegetation before the fire.',
                   help=HELP['not_evaluated'])
        st.caption(f"Images: {len(imgs['pre'])} before the fire ({imgs['pre'][0]} → "
                   f"{imgs['pre'][-1]}), {len(imgs['post'])} after ({imgs['post'][0]} → "
                   f"{imgs['post'][-1]}).", help=HELP['composite'])
        st.caption(f"dNBR offset subtracted: {summary['dnbr_offset']:+.3f}.",
                   help=HELP['offset'])


def overlay_map(layers, perimeter_file: str | None, legend_sections, note: str = '', height: int = 520):
    """Satellite map with image layers [(name, uri, bounds, shown)], the perimeter and a legend."""
    bounds = layers[0][2]
    m = maps.base(bounds)
    for name, uri, b, shown in layers:
        maps.overlay(m, name, uri, b, opacity=0.9, show=shown)
    maps.perimeter(m, perimeter_file)
    maps.legend(m, legend_sections, note=note)
    maps.show(m, bounds, height=height)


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
                ui.error('The layer could not be read. Check that it is a polygon layer with a coordinate system.', exc)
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
                if isinstance(exc, (ValueError, RuntimeError)):
                    st.error(str(exc))
                else:
                    ui.error('The land-cover map could not be loaded.', exc)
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
    view = np.where(mask, 1, np.where(np.isfinite(codes), 2, 0)).astype('uint8')
    uri, bounds = sev.overlay_png(view, grid, colours=lc.MASK_COLOURS)
    suri, _ = sev.overlay_png(arrays['cls'], grid)
    overlay_map([('Burn severity (RBR)', suri, bounds, False), ('Land-cover mask', uri, bounds, True)],
                pr.perimeter_file,
                [('Land-cover mask', [maps.swatch(maps.rgba(lc.MASK_COLOURS[1][:3] + (255,)), 'Vegetation to study'),
                                      maps.swatch(maps.rgba(lc.MASK_COLOURS[2][:3] + (160,)), 'Excluded')])],
                note='Burn severity: switch it on in Layers.')
    with st.expander('Table, inside and outside the perimeter', icon=':material/table:'):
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

def inside_filled(pr: P.Project, summary: dict, arrays: dict):
    """Inside the outer edge of the fire (islands included); computed from the perimeter
    for severities saved before it was stored."""
    if 'inside_filled' in arrays:
        return arrays['inside_filled']
    return sev.rasterize_inside(sev.read_perimeter(pr.perimeter_file), summary['grid'], filled=True)


def hft_candidates(pr, hft, summary, arrays, mask):
    """Per HFT: ha where burned and control plots can go (protocol rules, plots.py)."""
    res = summary['grid']['res']
    filled = inside_filled(pr, summary, arrays)
    burned, control, h, _ = plotsmod.candidates(arrays['cls'], arrays['rbr'], arrays['inside'], filled,
                                                mask, hft, res=res)
    ha = res * res / 1e4
    rows = []
    for k in range(1, int(hft.max()) + 1):
        hk = hft == k
        rows.append({'HFT': k, 'area_ha': hk.sum() * ha, 'inside_ha': (hk & filled).sum() * ha,
                     'burned_high_ha': (burned & (h == k)).sum() * ha,
                     'control_ha': (control & (h == k)).sum() * ha})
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
        if st.button('Check again'):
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
        st.error('The HFT engine stopped before finishing. Its messages (below) say why; press the button again to retry.')
        with st.expander('Technical details'):
            st.code(s.get('error', 'unknown error'), language=None)
        with st.expander('Engine messages', expanded=True):
            st.code(hft_engine.log_tail(folder, 30) or '…', language=None)

    info, hft = hft_engine.results(folder)
    c1, c2 = st.columns(2)
    if info is None:
        if c1.button('Calculate the HFTs', type='primary', help=HELP['hft_time']):
            hft_engine.launch(folder, 'vars,hft')
            st.rerun()
        if s.get('vars_done') and c2.button('Run only the HFT model (variables already calculated)'):
            hft_engine.launch(folder, 'hft')
            st.rerun()
        st.caption('About 1 hour for a fire like Los Guájares, depending on the connection; the '
                   'HFT model itself, a few minutes.', help=HELP['hft_time'])
        return

    if hft.shape != arrays['cls'].shape:
        st.warning('The HFTs were calculated on another grid (the severity was recalculated '
                   'later). Run the HFT model again.')
    else:
        rows = hft_candidates(pr, hft, summary, arrays, mask)
        with_pairs = sum(1 for r in rows if r['burned_high_ha'] > 0 and r['control_ha'] > 0)
        ui.kpis([
            (info['n_hft'], 'HFTs', f"threshold {info['threshold']} · cut {info['cut']} (suggested)"),
            (with_pairs, 'HFTs with burned and control candidates', 'they will get plots', True),
            (f"{sum(r['burned_high_ha'] for r in rows):,.1f}", 'ha for burned plots',
             'high severity, window burned, > 20 m from the edge'),
            (f"{sum(r['control_ha'] for r in rows):,.1f}", 'ha for control plots',
             f'window unburned, {P.EDGE_MIN_DIST_M}–{P.PLOT_BUFFER_M} m outside'),
        ])
        colours = {}
        for k, c in info.get('colours', {}).items():
            c = c.lstrip('#')
            colours[int(k)] = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 200)
        uri, bounds = sev.overlay_png(hft, summary['grid'], colours=colours)
        suri, _ = sev.overlay_png(arrays['cls'], summary['grid'])
        hft_items = [maps.swatch(c, f'HFT {k}') for k, c in sorted(info.get('colours', {}).items(),
                                                                    key=lambda kv: int(kv[0]))]
        overlay_map([('Burn severity (RBR)', suri, bounds, False), ('Habitat Functional Types', uri, bounds, True)],
                    pr.perimeter_file, [('Habitat Functional Types', hft_items)],
                    note='Burn severity: switch it on in Layers.')
        with st.expander('Where plots can go, per HFT', icon=':material/table:'):
            st.dataframe([{'HFT': r['HFT'], 'Area (ha)': round(r['area_ha']),
                           'Inside the fire (ha)': round(r['inside_ha']),
                           'Candidates for burned plots (ha)': round(r['burned_high_ha'], 1),
                           'Candidates for control plots (ha)': round(r['control_ha'], 1)} for r in rows],
                         hide_index=True, width='stretch')
            st.caption('An HFT needs both high severity inside and unburned area outside to get '
                       'pairs of plots.', help=HELP['hft_candidates'])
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


def plots_map(result, info, hft, summary, perimeter_file):
    import folium
    grid = summary['grid']
    colours = {}
    for k, c in info.get('colours', {}).items():
        c = c.lstrip('#')
        colours[int(k)] = (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 120)
    uri, bounds = sev.overlay_png(hft, grid, colours=colours)
    m = maps.base(bounds)
    maps.overlay(m, 'Habitat Functional Types', uri, bounds, opacity=0.7, show=False)
    maps.perimeter(m, perimeter_file)
    pairs = folium.FeatureGroup(name='Plots').add_to(m)
    by_pair = {}
    for p in result['plots']:
        by_pair.setdefault(p['pair'], []).append(p)
    for members in by_pair.values():
        if len(members) == 2:
            folium.PolyLine([[q['lat'], q['lon']] for q in members], color='#FFFFFF', weight=1.2,
                            opacity=0.8, dash_array='4 4').add_to(pairs)
    for p in result['plots']:
        tip = (f"<b>{p['code']}</b>{' (reserve)' if p['reserve'] else ''}<br>HFT {p['hft']} · "
               f"{p['elevation_m']:.0f} m · {p['slope_deg']:.0f}° · aspect {p['aspect_deg']:.0f}°<br>"
               f"{p['lat']:.6f}, {p['lon']:.6f}")
        opacity = 0.35 if p['reserve'] else 1.0
        if p['role'] == 'burned':                 # red triangle
            folium.RegularPolygonMarker([p['lat'], p['lon']], number_of_sides=3, rotation=30,
                                        radius=8 if not p['reserve'] else 7, color='#FFFFFF', weight=1.5,
                                        fill=True, fill_color=ui.UGR_RED, fill_opacity=opacity,
                                        tooltip=tip).add_to(pairs)
        else:                                     # blue circle
            folium.CircleMarker([p['lat'], p['lon']], radius=6 if not p['reserve'] else 5, color='#FFFFFF',
                                weight=1.5, fill=True, fill_color=ui.CONTROL_BLUE, fill_opacity=opacity,
                                tooltip=tip).add_to(pairs)
    maps.legend(m, [('Plots', [maps.swatch(ui.UGR_RED, 'Burned', 'triangle'),
                               maps.swatch(ui.CONTROL_BLUE, 'Control', 'circle'),
                               maps.swatch(ui.UGR_RED, 'Burned, reserve', 'triangle', 0.4),
                               maps.swatch(ui.CONTROL_BLUE, 'Control, reserve', 'circle', 0.4),
                               maps.swatch('#231F20', 'Pair', 'line')])],
                note='Point at a plot to see its code. HFTs: switch them on in Layers.')
    maps.show(m, bounds, height=600)


def plots_step(pr: P.Project):
    if not pr.fire_name:
        st.warning('Enter the fire in step 1 first.')
        return
    folder = storage.fire_dir(pr)
    summary, arrays = sev.load(folder)
    minfo, mask = lc.load_mask(folder)
    hinfo, hft = hft_engine.results(folder)
    if summary is None or minfo is None or hinfo is None:
        st.warning('Complete the burn severity (step 2), the mask (step 3) and the HFTs (step 4) first.')
        return
    if hft.shape != arrays['cls'].shape or mask.shape != arrays['cls'].shape:
        st.warning('The mask or the HFTs are on another grid than the severity: create them again '
                   '(steps 3 and 4).')
        return
    result = plotsmod.load(folder)
    max_slope = pr.max_slope_deg if pr.use_max_slope else None
    wanted = {'pairs_per_hft': pr.plots_per_hft, 'reserves_per_hft': pr.reserves_per_hft,
              'min_distance_m': pr.min_plot_distance_m, 'max_slope_deg': max_slope,
              'exclude_reburns': pr.exclude_reburns, 'hft_min_same': P.HFT_MIN_SAME,
              'edge_min_dist_m': P.EDGE_MIN_DIST_M, 'buffer_m': P.PLOT_BUFFER_M}
    changed = result is not None and any(result['params'].get(k) != v for k, v in wanted.items())
    if changed:
        st.warning('The options above have changed since the plots were placed. Place them again.')
    inputs = [folder / 'hft' / 'hft.json', folder / 'mask.json', folder / 'severity.json']
    if result is not None and not changed and any(
            f.exists() and f.stat().st_mtime > (folder / 'plots.json').stat().st_mtime for f in inputs):
        changed = True
        st.warning('The severity, the mask or the HFTs have changed since the plots were placed. '
                   'Place them again.')
    label = 'Place the plots' if result is None else 'Place the plots again'
    if st.button(label, type='primary' if result is None or changed else 'secondary',
                 help=HELP['pairing']):
        tinfo, t = topo.load(folder)
        if tinfo is None or tinfo.get('grid') != summary['grid']:
            if not earth_engine(pr):
                return
            bar = st.progress(0.0, 'Starting…')
            try:
                topo.compute(summary['grid'], pr.fire_start, folder,
                             progress=lambda f, txt: bar.progress(min(f, 1.0), txt))
            except Exception as exc:                     # noqa: BLE001
                ui.error('The elevation and slope could not be downloaded from Earth Engine. Check the internet connection and try again.', exc)
                return
            tinfo, t = topo.load(folder)
        with st.spinner('Placing the plots…'):
            result = plotsmod.place(pr.code, summary['grid'], arrays['cls'], arrays['rbr'], arrays['inside'],
                                    inside_filled(pr, summary, arrays), mask, hft, t,
                                    pr.plots_per_hft, pr.reserves_per_hft, pr.min_plot_distance_m,
                                    max_slope, pr.exclude_reburns)
            plotsmod.save(folder, result)
        storage.save(pr)
        st.rerun()
    if result is None:
        st.caption('The first time it downloads the elevation, slope, aspect and previous fires '
                   '(about a minute).', help=HELP['topo_source'])
        return

    plots_ = result['plots']
    main = [p for p in plots_ if not p['reserve']]
    burned = [p for p in main if p['role'] == 'burned']
    pairs_ok = [s for s in result['summary'] if s['pairs'] > 0]
    dists = sorted(p['pair_distance_m'] for p in burned)
    by_code = {p['code']: p for p in plots_}
    delev = sorted(abs(p['elevation_m'] - by_code[p['code'].replace('-IN-', '-OUT-')]['elevation_m'])
                   for p in burned if p['code'].replace('-IN-', '-OUT-') in by_code)
    ui.kpis([
        (len(burned), 'pairs of plots', f"{2 * len(burned)} plots in the field", True),
        (sum(s['reserves'] for s in result['summary']), 'reserve pairs', 'in case a plot cannot be used'),
        (f"{len(pairs_ok)} of {len(result['summary'])}", 'HFTs with plots',
         f"{sum(1 for s in pairs_ok if s['pairs'] >= pr.plots_per_hft)} with all {pr.plots_per_hft} pairs"),
        (f"{(dists[len(dists) // 2] / 1000 if dists else 0):.1f} km", 'median distance in a pair',
         f"median elevation difference {delev[len(delev) // 2] if delev else 0:.0f} m"),
    ])
    plots_map(result, hinfo, hft, summary, pr.perimeter_file)
    with st.expander(f'Table of the plots ({len(plots_)})', icon=':material/table:'):
        st.dataframe([{
            'Code': p['code'], 'Role': p['role'].capitalize() + (' (reserve)' if p['reserve'] else ''),
            'HFT': p['hft'], 'Latitude': p['lat'], 'Longitude': p['lon'], f"X (EPSG:{p['epsg']})": p['x'],
            f"Y (EPSG:{p['epsg']})": p['y'], 'RBR': p['rbr'], 'Elevation (m)': p['elevation_m'],
            'Slope (°)': p['slope_deg'], 'Aspect (°)': p['aspect_deg'],
            'To the fire edge (m)': p.get('dist_edge_m'), 'Pair distance (m)': p['pair_distance_m'],
        } for p in plots_], hide_index=True, width='stretch', height=420)
        st.caption('The same table is exported as CSV in step 6.', help=HELP['plot_code'])
    with st.expander('Candidates and plots per HFT', icon=':material/table:'):
        st.dataframe([{'HFT': s['hft'], 'Burned candidates (ha)': s['burned_candidates_ha'],
                       'Control candidates (ha)': s['control_candidates_ha'], 'Pairs': s['pairs'],
                       'Reserve pairs': s['reserves']} for s in result['summary']],
                     hide_index=True, width='stretch')
        st.caption('Candidates: plot pixels whose 3 × 3 window meets every rule of the protocol.',
                   help=HELP['block'])
        none_ = [s for s in result['summary'] if s['pairs'] == 0]
        few = [s for s in result['summary'] if 0 < s['pairs'] < pr.plots_per_hft]
        if none_:
            st.caption('HFTs without plots (they need candidates both inside and outside the fire): '
                       + '; '.join(f"HFT {s['hft']} ({s['burned_candidates_ha']:.1f} ha for burned, "
                                   f"{s['control_candidates_ha']:.1f} ha for control plots)" for s in none_)
                       + '.', help=HELP['pairs'])
        if few:
            st.caption('HFTs with fewer pairs than asked: ' + '; '.join(
                f"HFT {s['hft']} ({s['pairs']})" for s in few) + '.', help=HELP['block'])

EXPORT_FILES = [
    ('zip', 'Everything (ZIP)', 'All the files below in one ZIP, to keep or send to the network.'),
    ('pdf', 'Field sheets (PDF)', 'One printable page per plot.'),
    ('gpx', 'GPS waypoints (GPX)', 'For GPS units and phone apps.'),
    ('kml', 'Google Earth (KML)', 'Plots and their 10 m squares, by type.'),
    ('gpkg', 'GIS layers (GeoPackage)', 'Plots, pixels, windows, perimeter and buffer.'),
    ('csv', 'Table (CSV)', 'Every plot with its coordinates and values.'),
    ('params', 'Parameters (YAML)', 'Everything needed to repeat the selection.'),
]


EXPORT_HELP = {'pdf': 'sheets', 'gpx': 'gpx_kml', 'kml': 'gpx_kml', 'gpkg': 'gpkg_csv', 'csv': 'gpkg_csv',
               'params': 'params'}


def open_folder(path: Path):
    import os
    import subprocess
    if sys.platform.startswith('win'):
        os.startfile(str(path))                           # noqa: S606
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', str(path)])
    else:
        subprocess.Popen(['xdg-open', str(path)])


def export_step(pr: P.Project):
    from firetran import export as exportmod
    if not pr.fire_name:
        st.warning('Enter the fire in step 1 first.')
        return
    folder = storage.fire_dir(pr)
    result = plotsmod.load(folder)
    summary, _ = sev.load(folder)
    if result is None or summary is None:
        st.warning('Place the plots in step 5 first.')
        return
    out = folder / 'export'
    zip_ = out / f'{pr.code}_FIRETRAN.zip'
    done = zip_.exists()
    stale = done and (folder / 'plots.json').stat().st_mtime > zip_.stat().st_mtime
    if stale:
        st.warning('The plots have changed since the files were made. Make them again.')
    satellite = st.checkbox('Satellite imagery in the field sheets (needs internet)', value=True,
                            help='The maps of the field sheets use Esri World Imagery. Without it they are '
                                 'drawn on a plain background, faster and without internet.')
    n = len(result['plots'])
    label = 'Make the files' if not done else 'Make the files again'
    if st.button(label, type='primary' if not done or stale else 'secondary'):
        bar = st.progress(0.0, 'Starting…')
        try:
            exportmod.export_all(pr, folder, result, summary['grid'], satellite=satellite,
                                 progress=lambda f, t: bar.progress(min(f, 1.0), t))
        except Exception as exc:                          # noqa: BLE001
            ui.error('The files could not be made.', exc)
            return
        st.rerun()
    if not done:
        st.caption(f'{n} plots: about {max(1, round(n * 1.5 / 60))} minute(s) with satellite imagery.')
        return

    st.markdown('#### Download', help=HELP['params'])
    files = {k: out / f'{pr.code}_{suffix}' for k, suffix in
             (('zip', 'FIRETRAN.zip'), ('pdf', 'field_sheets.pdf'), ('gpx', 'plots.gpx'), ('kml', 'plots.kml'),
              ('gpkg', 'plots.gpkg'), ('csv', 'plots.csv'), ('params', 'parameters.yaml'))}
    mimes = {'zip': 'application/zip', 'pdf': 'application/pdf', 'gpx': 'application/gpx+xml',
             'kml': 'application/vnd.google-earth.kml+xml', 'gpkg': 'application/geopackage+sqlite3',
             'csv': 'text/csv', 'params': 'application/x-yaml'}
    for key, title, desc in EXPORT_FILES:
        f = files[key]
        if not f.exists():
            continue
        c1, c2 = st.columns([1.25, 2], vertical_alignment='center')
        c1.download_button(f'{title} · {f.stat().st_size / 1e6:.1f} MB' if f.stat().st_size > 1e6
                           else f'{title} · {f.stat().st_size / 1e3:.0f} KB', f.read_bytes(), file_name=f.name,
                           mime=mimes[key], key=f'dl_{key}', type='primary' if key == 'zip' else 'secondary',
                           width='stretch', help=HELP[EXPORT_HELP[key]] if key in EXPORT_HELP else None)
        c2.caption(desc)
    if st.button('Open the folder with the files', icon=':material/folder_open:', help=str(out)):
        open_folder(out)


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    ui.sidebar_brand(__version__, P.PROTOCOL_VERSION)
    pr = project()
    if 'step' not in st.session_state:           # ?step=plots opens the app at that step
        wanted_step = st.query_params.get('step', 'fire')
        st.session_state.step = wanted_step if wanted_step in dict(STEPS) else 'fire'
    with st.container(key='stepper'):
        for key, label in STEPS:
            name = label.split('·', 1)[1].strip()
            # the number of the step is drawn by the CSS; a finished step shows a tick instead
            icon = ':material/check:' if step_done(pr, key) and st.session_state.step != key else None
            if st.button(name, key=f'nav_{key}', icon=icon, width='stretch',
                         type='primary' if st.session_state.step == key else 'secondary'):
                go(key)
                st.rerun()
    st.write('')
    if pr.fire_name:
        dates = pr.fire_start if pr.fire_start == pr.fire_end else f'{pr.fire_start} → {pr.fire_end}'
        ui.firebox(pr.code, f'{pr.fire_name}, {COUNTRIES.get(pr.country, pr.country)}', dates)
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
    with st.expander('Help and suggestions'):
        st.markdown(f':material/menu_book: [Manual (wiki)]({links.WIKI_URL})')
        st.markdown(f':material/bug_report: [Report an error]({links.issue("error.yml")})')
        st.markdown(f':material/lightbulb: [Suggest a change]({links.issue("suggestion.yml")})')
        if links.form():
            st.markdown(f':material/chat: [Anonymous form]({links.form()})')
        st.caption('GitHub needs an account; you can paste screenshots and follow the answer. '
                   + ('The anonymous form needs no account, name or email, so nobody can answer you. '
                      if links.form() else '') + 'The version is already filled in.')
    st.caption(f'Version {links.version_text()} · protocol {P.PROTOCOL_VERSION}', help=HELP['protocol'])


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
    # name, country and year make the fire code and its folder: once there are results
    # they cannot change (the results would stay in the folder of the old code)
    locked = bool(pr.fire_name) and (storage.data_dir() / pr.code / 'severity.json').exists()
    old_code = pr.code if pr.fire_name else None
    c1, c2 = st.columns([3, 2])
    pr.fire_name = c1.text_input('Fire name', pr.fire_name, placeholder='e.g. Los Guájares',
                                 help=HELP['fire_name'], disabled=locked).strip()
    codes = list(COUNTRIES)
    pr.country = c2.selectbox('Country', codes,
                              index=codes.index(pr.country) if pr.country in codes else 0,
                              format_func=lambda c: f'{COUNTRIES[c]} ({c})',
                              help=HELP['country'], disabled=locked)

    d1, d2 = st.columns(2)
    today = dt.date.today()
    start = d1.date_input('Fire start', dt.date.fromisoformat(pr.fire_start) if pr.fire_start else None,
                          min_value=dt.date(2016, 1, 1), max_value=today, help=HELP['fire_start'],
                          disabled=locked)
    end = d2.date_input('Fire controlled on', dt.date.fromisoformat(pr.fire_end) if pr.fire_end else None,
                        min_value=dt.date(2016, 1, 1), max_value=today, help=HELP['fire_end'])
    if start is not None:
        if end is not None and end < start:
            st.error('The fire cannot be controlled before it started: check the dates.')
            end = start
        pr.fire_start, pr.fire_end = start.isoformat(), (end or start).isoformat()
        pr.year = start.year
    if locked:
        st.caption(f'Fire code **{pr.code}**. The name, country and start date are locked because this '
                   'fire already has results; to use other ones, create a new fire (Your fires → New fire).',
                   help=HELP['fire_code'])
    elif pr.fire_name and start is not None:
        st.caption(f'Fire code: **{pr.code}**', help=HELP['fire_code'])
        new_dir = storage.data_dir() / pr.code
        if old_code and old_code != pr.code and (storage.data_dir() / old_code).exists() \
                and not new_dir.exists():
            # the name (or country, or year) changed before any result: the folder follows it
            storage.rename_fire(pr, old_code)

    if start is not None:
        pre_ = (start + dt.timedelta(P.PRE_WINDOW_DAYS[0]), start + dt.timedelta(P.PRE_WINDOW_DAYS[1]))
        stop = end or start
        post = (stop + dt.timedelta(P.POST_WINDOW_DAYS[0]), stop + dt.timedelta(P.POST_WINDOW_DAYS[1]))
        st.caption(f'Sentinel-2 images: before the fire {pre_[0]} → {pre_[1]}; '
                   f'after the fire {post[0]} → {post[1]} (set by the protocol).',
                   help=HELP['windows'])

    st.markdown('**Fire perimeter**', help=HELP['perimeter'])
    pr.perimeter_source = 'upload'
    up = st.file_uploader('GeoJSON, GeoPackage, KML or zipped shapefile',
                          type=['geojson', 'json', 'gpkg', 'kml', 'zip'],
                          help=HELP['perimeter_upload'])
    ready = bool(pr.fire_name) and bool(pr.fire_start)
    if up is not None and ready:
        dest = storage.fire_dir(pr) / f'perimeter_{up.name}'
        if not dest.exists() or dest.stat().st_size != up.size:
            dest.write_bytes(up.getvalue())
        pr.perimeter_file = str(dest)
    elif up is not None:
        st.warning('Enter the fire name and the start date first.')
    if pr.perimeter_file and Path(pr.perimeter_file).exists():
        try:
            import folium
            import geopandas as gpd
            g = gpd.read_file(pr.perimeter_file).to_crs(4326)
            ha = g.to_crs(g.estimate_utm_crs()).area.sum() / 1e4
            st.success(f'Perimeter: {Path(pr.perimeter_file).name} · {ha:,.0f} ha')
            b = g.total_bounds
            bounds = [[b[1], b[0]], [b[3], b[2]]]
            m = maps.base(bounds)
            folium.GeoJson(g, name='Fire perimeter', style_function=lambda _: {
                'color': ui.UGR_RED, 'weight': 2.5, 'fillColor': ui.UGR_RED, 'fillOpacity': 0.12}).add_to(m)
            maps.legend(m, [('Fire', [maps.swatch(ui.UGR_RED, f'Perimeter · {ha:,.0f} ha', 'solid')])])
            maps.show(m, bounds, height=440)
        except Exception as exc:                      # noqa: BLE001
            ui.error('The perimeter could not be read. Check that it is a polygon layer with a '
                     'coordinate system.', exc)

    if ready:
        storage.save(pr)                              # every change is kept at once
    missing = [t for t, ok in (('the fire name', pr.fire_name), ('the start date', pr.fire_start),
                               ('the perimeter', pr.perimeter_file and Path(pr.perimeter_file).exists()))
               if not ok]
    next_button('fire', disabled=bool(missing),
                why=('To continue, enter ' + ', '.join(missing[:-1]) + (' and ' if len(missing) > 1 else '')
                     + missing[-1] + '.') if missing else '')


# ---------------------------------------------------------------- 2 severity
elif step == 'severity':
    st.subheader('Burn severity (RBR)', help=HELP['rbr'])
    st.markdown('Burned plots go where severity is **high**; control plots, where it is **unburned**.')
    with st.expander('How severity is measured and classified', icon=':material/info:'):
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
    st.markdown('Types of habitat with similar climate, topography and ecosystem functioning '
                'before the fire. Each pair of plots shares one.', help=HELP['ehabitat'])
    with st.expander('How they are calculated: eHabitat+ and the 14 variables', icon=':material/info:'):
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
        _hinfo = hft_engine.results(storage.data_dir() / pr.code)[0] if pr.fire_name else None
        _v = (_hinfo or {}).get('ehabpy_version')
        st.caption(f'Engine: eHabitat+ {_v}' if _v else 'Engine: eHabitat+ (installed with the app)',
                   help=HELP['engine'])
    hft_step(pr)
    next_button('hft', disabled=hft_engine.results(storage.fire_dir(pr))[0] is None
                if pr.fire_name else True)


# ---------------------------------------------------------------- 5 plots
elif step == 'plots':
    st.subheader('Plots')
    st.markdown(f'Pairs of plots of **one Sentinel-2 pixel ({P.PIXEL_SIZE_M} × {P.PIXEL_SIZE_M} m)**: '
                'one burned at high severity and one unburned control, in the same HFT.',
                help=HELP['plot_pixel'])
    with st.expander('The FIRETRAN plot protocol', icon=':material/rule:'):
        st.markdown('**All plots**', help=HELP['block'])
        st.markdown(f'- In the burned area or in the **{P.PLOT_BUFFER_M} m** around it\n'
                    f'- **Same pre-fire HFT**: at least {P.HFT_MIN_SAME} of the 9 pixels of the '
                    f'{P.BLOCK_PIXELS} × {P.BLOCK_PIXELS} window in the HFT of the plot\n'
                    '- With the land-cover **mask** applied\n'
                    f'- More than **{P.EDGE_MIN_DIST_M} m** from the perimeter (no edges)')
        b1, b2 = st.columns(2)
        b1.markdown('**Burned plots**', help=HELP['zone'])
        b1.markdown(f'- The whole window **burned** (RBR ≥ {P.RBR_UNBURNED_MAX})\n'
                    f'- **High severity** (RBR ≥ {P.RBR_MODERATE_MAX})')
        b2.markdown('**Control plots**', help=HELP['zone'])
        b2.markdown(f'- The whole window **unburned** (RBR < {P.RBR_UNBURNED_MAX})\n'
                    f'- **Outside** the perimeter, in the {P.PLOT_BUFFER_M} m buffer (unburned '
                    'islands inside the fire do not count as outside)')
        st.markdown('**Selection**: only HFTs with candidates both inside and outside the fire, '
                    'with as many burned as control plots in each HFT (pairs with similar '
                    'topography).', help=HELP['pairing'])
        st.caption('The centre of each plot is the centre of a pixel of the Sentinel-2 grid.',
                   help=HELP['s2_grid'])
        st.caption(f'Plot codes look like {P.plot_code(pr.code, 3, True, 1)} and '
                   f'{P.plot_code(pr.code, 3, False, 1)}.', help=HELP['plot_code'])
    c1, c2, c3 = st.columns(3)
    pr.plots_per_hft = int(c1.number_input('Pairs per HFT', 1, 20, pr.plots_per_hft,
                                           help=HELP['pairs']))
    pr.reserves_per_hft = int(c2.number_input('Reserve pairs per HFT', 0, 10,
                                              pr.reserves_per_hft, help=HELP['reserves']))
    pr.min_plot_distance_m = int(c3.number_input('Minimum distance between plots (m)',
                                                 30, 2000, pr.min_plot_distance_m, step=10,
                                                 help=HELP['min_distance']))
    with st.expander('Optional filters (not in the protocol)'):
        st.caption('Off by default.', help=HELP['optional_filters'])
        pr.exclude_reburns = st.checkbox('Exclude areas burned in the previous 20 years',
                                         pr.exclude_reburns, help=HELP['reburns'])
        c4, c5 = st.columns([1, 2])
        pr.use_max_slope = c4.checkbox('Maximum slope', pr.use_max_slope, help=HELP['slope'])
        pr.max_slope_deg = int(c5.slider('Maximum slope (°)', 10, 60, pr.max_slope_deg,
                                         disabled=not pr.use_max_slope, label_visibility='collapsed'))
    plots_step(pr)
    next_button('plots', disabled=plotsmod.load(storage.fire_dir(pr)) is None
                if pr.fire_name else True)


# ---------------------------------------------------------------- 6 export
elif step == 'export':
    st.subheader('Export')
    st.markdown('Files for fieldwork (GPS, Google Earth, field sheets) and for the network '
                '(GIS layers, table, parameters). Point at a file to see what it is for.')
    export_step(pr)


# ---------------------------------------------------------------- credits (every page)
ui.credits()
