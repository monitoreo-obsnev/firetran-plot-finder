"""
Look of the app: the "editorial" design chosen by the FIRETRAN team (29-11-2026) on the
visual identity of the Universidad de Granada (ugr.es): UGR red #CB2A31, ink #231F20,
greys #E9E8E8 / #4F4C4D. Typeface: Source Sans 3 for text and Source Serif 4 for titles
(Google Fonts; chosen by Bea on 29-11-2026 over the Gill Sans + Minion of ugr.es, whose
numerals are hard to read in tables).

Also the logos and the credits of the projects behind the app.
"""
from __future__ import annotations

import base64
import functools
import html
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parent.parent / 'assets'

UGR_RED, UGR_RED_DARK, UGR_RED_SOFT = '#CB2A31', '#9E1F25', '#F7E4E5'
CONTROL_BLUE = '#2C7BB6'        # control plots and unburned areas (not green: colour blindness)
INK, PAPER = '#231F20', '#F7F5F3'

PROJECTS = [
    {
        'name': 'FireTran',
        'title': 'Transforming Forest Management by Assessing Post-FIRE TRAjectories through a '
                 'Distributed Scientific Network',
        'funding': 'VELUX Stiftung, Forestry call, ref. 2540 (2026–2030)',
        'people': 'PI: Alexandro B. Leverkus · co-PI: Carl Beierkuhnlein',
    },
    {
        'name': 'EVEREST',
        'title': 'Essential variables for the remote characterisation and monitoring of mountain '
                 'ecosystems along a biogeographic gradient: from data to decision-making',
        'funding': 'Project PID2023-151939OB-I00 funded by MICIU/AEI/10.13039/501100011033 and '
                   'co-funded by the European Union',
        'people': 'PI: Javier Martínez López · co-PI: Domingo Alcaraz Segura',
    },
]

# Typefaces: text (sans) and titles (serif), from Google Fonts. 'ugr' is the identity of
# ugr.es (Gill Sans, Minion Pro); its numerals are hard to read in tables (1 looks like I),
# so the app offers three alternatives with clear, aligned numbers.
FONT_SETS = {
    'ugr': {'label': 'UGR · Gill Sans + Minion',
            'sans': '"Gill Sans","Gill Sans MT","Cabin",system-ui,sans-serif',
            'serif': '"Minion Pro","MinionPro","Crimson Pro",Georgia,serif',
            'google': 'family=Cabin:wght@400;500;600;700&family=Crimson+Pro:wght@400;500;600'},
    'source': {'label': 'A · Source Sans + Source Serif',
               'sans': '"Source Sans 3",system-ui,sans-serif',
               'serif': '"Source Serif 4",Georgia,serif',
               'google': 'family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,500;8..60,600'},
    'inter': {'label': 'B · Inter + Newsreader',
              'sans': '"Inter",system-ui,sans-serif',
              'serif': '"Newsreader",Georgia,serif',
              'google': 'family=Inter:wght@400;500;600;700&family=Newsreader:opsz,wght@6..72,400;6..72,500;6..72,600'},
    'plex': {'label': 'C · IBM Plex Sans + Plex Serif',
             'sans': '"IBM Plex Sans",system-ui,sans-serif',
             'serif': '"IBM Plex Serif",Georgia,serif',
             'google': 'family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Serif:wght@400;500;600'},
}
FONT = 'source'                   # the typeface of the app (?font=ugr|inter|plex to try others)


def font_set() -> dict:
    return FONT_SETS.get(st.session_state.get('font', FONT), FONT_SETS[FONT])


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?__GOOGLE__&display=swap');
:root{
  --ugr:#CB2A31; --ugr-dark:#9E1F25; --ugr-soft:#F7E4E5; --ink:#231F20; --paper:#F7F5F3;
  --text:#4A4747; --muted:#6B6767; --line:#E2DEDC;
  --sans:__SANS__;
  --serif:__SERIF__;
  --shadow:0 1px 2px rgba(35,31,32,.06),0 8px 24px -12px rgba(35,31,32,.14);
}
[data-testid="stApp"] td, [data-testid="stApp"] th, .ft-kpi .v{font-variant-numeric:lining-nums tabular-nums}
html, body, [data-testid="stApp"], [data-testid="stApp"] p, [data-testid="stApp"] li,
[data-testid="stApp"] label, [data-testid="stApp"] input, [data-testid="stApp"] textarea,
[data-testid="stApp"] button, [data-testid="stApp"] td, [data-testid="stApp"] th,
[data-testid="stMarkdownContainer"]{font-family:var(--sans)}
[data-testid="stApp"]{background:var(--paper);color:var(--text)}
[data-testid="stHeader"]{background:transparent}
[data-testid="stMainBlockContainer"], .block-container{max-width:1180px;padding:2.2rem 3rem 3rem}

/* titles */
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3{
  font-family:var(--serif)!important;color:var(--ink);font-weight:500;letter-spacing:0}
[data-testid="stMain"] h3{font-size:2.6rem;line-height:1.08;padding:.1rem 0 .4rem}
[data-testid="stMain"] h4{font-family:var(--serif);font-size:1.5rem;font-weight:500;color:var(--ink)}
.ft-crumb{font:600 12px var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--ugr);margin-bottom:.2rem}

/* sidebar */
[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line)}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.4rem}
.ft-brand{display:flex;flex-direction:column;gap:.9rem;margin:.2rem 0 .4rem}
.ft-brand img{width:112px;height:auto}
.ft-app .t{font:600 19px var(--serif);letter-spacing:.005em;color:var(--ink);line-height:1.1}
.ft-app .s{font-size:12.5px;color:var(--muted);margin-top:2px}
.st-key-stepper button{justify-content:flex-start;border:0;background:transparent;color:var(--ink);
  font-size:14.5px;padding:.42rem .65rem;border-radius:8px;min-height:0;box-shadow:none}
.st-key-stepper button > div, .st-key-stepper button > div > span{justify-content:flex-start;text-align:left;width:100%}
.st-key-stepper button span[data-testid="stIconMaterial"]{color:var(--muted)}
.st-key-stepper button[kind="primary"] span[data-testid="stIconMaterial"]{color:var(--ugr)}
.st-key-stepper button:hover{background:#F4F2F1;color:var(--ink)}
.st-key-stepper button p{font-size:14.5px}
.st-key-stepper button[kind="primary"]{background:var(--ugr-soft);color:var(--ugr-dark);font-weight:600}
.st-key-stepper button[kind="primary"] p{font-weight:600}
.st-key-stepper [data-testid="stVerticalBlock"]{gap:.15rem}
.ft-firebox{padding:.8rem .9rem;border-radius:10px;background:#F4F4F4;font-size:12.5px;color:var(--muted);line-height:1.45}
.ft-firebox b{color:var(--ink);letter-spacing:.04em}

/* buttons */
[data-testid="stMain"] .stButton button, [data-testid="stMain"] .stDownloadButton button{border-radius:999px;padding:.45rem 1.2rem;font-weight:600}
[data-testid="stMain"] .stButton button[kind="primary"]{background:var(--ugr);border-color:var(--ugr)}
[data-testid="stMain"] .stButton button[kind="primary"]:hover{background:var(--ugr-dark);border-color:var(--ugr-dark)}

/* cards */
.ft-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:.6rem 0 1.1rem}
.ft-kpi{background:#fff;border-radius:14px;padding:16px 18px 14px;box-shadow:var(--shadow)}
.ft-kpi .v{font-family:var(--serif);font-size:2.3rem;line-height:1;color:var(--ink);font-variant-numeric:tabular-nums}
.ft-kpi.red .v{color:var(--ugr)}
.ft-kpi .l{font-size:13px;color:var(--ink);margin-top:.45rem}
.ft-kpi .s{font-size:12px;color:var(--muted)}
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {border-radius:16px}
[data-testid="stTable"] table{background:#fff;border-radius:12px;overflow:hidden;box-shadow:var(--shadow);border:0}
[data-testid="stTable"] th{color:var(--muted);font-weight:600;font-size:12.5px;background:#fff}
[data-testid="stTable"] td, [data-testid="stTable"] th{border-color:#EFECEA}
iframe[title*="st_folium"], [data-testid="stCustomComponentV1"]{border-radius:16px;box-shadow:var(--shadow)}
[data-testid="stExpander"]{background:#fff;border-radius:12px;border:1px solid var(--line)}
.ft-soon{border-left:4px solid var(--ugr);background:#fff;padding:.75rem 1rem;border-radius:10px;margin:.7rem 0;box-shadow:var(--shadow)}
.ft-legend span{display:inline-block;width:.9em;height:.9em;border-radius:3px;margin:0 .3em 0 .8em;vertical-align:-1px}

/* credits */
.ft-credits{margin-top:3rem;padding-top:1.4rem;border-top:1px solid var(--line);display:grid;
  grid-template-columns:150px minmax(0,1fr);gap:1.6rem;font-size:12.5px;color:var(--muted)}
.ft-credits .logo img{width:120px}
.ft-credits h5{font:700 11px var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--ink);margin:0 0 .5rem}
.ft-credits .p{margin:0 0 .9rem;line-height:1.5}
.ft-credits .p b{color:var(--ink);font-family:var(--serif);font-size:15px;font-weight:600}
.ft-credits .funders img{height:44px;margin-top:.2rem}
@media (max-width:900px){.ft-credits{grid-template-columns:1fr}
  [data-testid="stMainBlockContainer"], .block-container{padding:1.4rem 1rem 2rem}}
</style>
"""


@functools.lru_cache(maxsize=8)
def _data_uri(name: str) -> str:
    f = ASSETS / name
    if not f.exists():
        return ''
    return 'data:image/png;base64,' + base64.b64encode(f.read_bytes()).decode()


def apply_style():
    f = font_set()
    st.markdown(CSS.replace('__GOOGLE__', f['google']).replace('__SANS__', f['sans'])
                .replace('__SERIF__', f['serif']), unsafe_allow_html=True)


def sidebar_brand(version: str, protocol: str):
    logo = _data_uri('logo_ugr.png')
    img = f'<img src="{logo}" alt="Universidad de Granada">' if logo else ''
    st.markdown(f'<div class="ft-brand">{img}<div class="ft-app"><div class="t">MonitorEO4Restoration</div>'
                f'<div class="s">Paired post-fire plots · FIRETRAN network</div></div></div>',
                unsafe_allow_html=True)


def crumb(text: str):
    st.markdown(f'<div class="ft-crumb">{html.escape(text)}</div>', unsafe_allow_html=True)


def kpis(items):
    """items: [(value, label, sub, red?)] -> a row of figure cards."""
    cards = ''.join(
        f'<div class="ft-kpi{" red" if (len(i) > 3 and i[3]) else ""}"><div class="v">{html.escape(str(i[0]))}</div>'
        f'<div class="l">{html.escape(i[1])}</div><div class="s">{html.escape(i[2] if len(i) > 2 else "")}</div></div>'
        for i in items)
    st.markdown(f'<div class="ft-kpis">{cards}</div>', unsafe_allow_html=True)


def firebox(code: str, place: str, dates: str):
    st.markdown(f'<div class="ft-firebox"><b>{html.escape(code)}</b><br>{html.escape(place)}<br>'
                f'{html.escape(dates)}</div>', unsafe_allow_html=True)


def error(message: str, exc: BaseException | None = None):
    """An error in words, with the technical details folded away."""
    st.error(message)
    if exc is not None:
        with st.expander('Technical details'):
            st.code(f'{type(exc).__name__}: {exc}', language=None)


def credits():
    from . import links
    logo = _data_uri('logo_ugr.png')
    funders = _data_uri('logo_miciu_ue_aei.png')
    projects = ''.join(
        f'<p class="p"><b>{html.escape(p["name"])}</b> — {html.escape(p["title"])}.<br>'
        f'{html.escape(p["funding"])}. {html.escape(p["people"])}.</p>' for p in PROJECTS)
    st.markdown(
        f'<div class="ft-credits"><div class="logo">{f"<img src={chr(34)}{logo}{chr(34)} alt=UGR>" if logo else ""}'
        f'</div><div><h5>Developed at the University of Granada (UGR) within</h5>{projects}'
        f'<div class="funders">{f"<img src={chr(34)}{funders}{chr(34)} alt={chr(34)}MICIU, EU and AEI{chr(34)}>" if funders else ""}'
        f'</div><p class="p" style="margin-top:.9rem">MonitorEO4Restoration {html.escape(links.version_text())} · '
        f'<a href="{links.REPO_URL}">GitHub</a> · <a href="{links.WIKI_URL}">Manual</a> · GPL-3.0</p>'
        f'</div></div>', unsafe_allow_html=True)
