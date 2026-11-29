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


# Colours of the sidebar and of the strong rules. 'light' is calmer and closer to ugr.es (white with
# red accents); 'dark' is a charcoal sidebar. The sidebar widgets also take colours from the theme
# (.streamlit/config.toml and launcher.py, [theme.sidebar]): keep them in step with the look.
LOOKS = {
    'light': {
        'css': '--side:#FFFFFF; --side-edge:#E4DFDC; --side-text:#3F3B3C; --side-strong:#231F20; --side-muted:#8A8381; '
               '--side-line:#ECE8E6; --side-hover:#F6F3F2; --side-on-bg:transparent; --side-on-text:#CB2A31; '
               '--step-ring:#CFC8C5; --step-on-bg:transparent; --step-on-fg:#CB2A31; --tick-bg:#EFEBE9; --tick-fg:#231F20; '
               '--side-card:#F7F5F3; --side-btn:#CFC8C5; --side-link:#CB2A31; --rule:#BDB5B2;',
        'theme': {'backgroundColor': '#FFFFFF', 'secondaryBackgroundColor': '#F7F5F3', 'textColor': '#231F20',
                  'borderColor': '#E4DFDC', 'primaryColor': '#CB2A31'},
    },
    'dark': {
        'css': '--side:#262223; --side-edge:#262223; --side-text:#EEE9E7; --side-strong:#FFFFFF; --side-muted:#A49B98; '
               '--side-line:rgba(255,255,255,.10); --side-hover:rgba(255,255,255,.06); --side-on-bg:rgba(255,255,255,.09); '
               '--side-on-text:#FFFFFF; --step-ring:#6A6260; --step-on-bg:#CB2A31; --step-on-fg:#FFFFFF; --tick-bg:#4B4445; '
               '--tick-fg:#FFFFFF; --side-card:rgba(255,255,255,.06); --side-btn:rgba(255,255,255,.22); --side-link:#F2A6AA; '
               '--rule:#231F20;',
        'theme': {'backgroundColor': '#262223', 'secondaryBackgroundColor': '#3A3536', 'textColor': '#EEE9E7',
                  'borderColor': '#4A4344', 'primaryColor': '#CB2A31'},
    },
}
LOOK = 'light'                    # the look of the app (?look=light|dark to try the other)


def font_set() -> dict:
    return FONT_SETS.get(st.session_state.get('font', FONT), FONT_SETS[FONT])


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?__GOOGLE__&display=swap');
:root{
  --ugr:#CB2A31; --ugr-dark:#9E1F25; --ugr-soft:#F7E4E5; --ink:#231F20; --paper:#F7F5F3;
  --text:#3F3B3C; --muted:#6B6767; --line:#E4DFDC; --line2:#CFC8C5;
  __LOOK__
  --sans:__SANS__;
  --serif:__SERIF__;
  --r:6px;
}

/* ---------- type */
[data-testid="stApp"] td, [data-testid="stApp"] th, .ft-kpi .v{font-variant-numeric:lining-nums tabular-nums}
html, body, [data-testid="stApp"], [data-testid="stApp"] p, [data-testid="stApp"] li,
[data-testid="stApp"] label, [data-testid="stApp"] input, [data-testid="stApp"] textarea,
[data-testid="stApp"] button, [data-testid="stApp"] td, [data-testid="stApp"] th,
[data-testid="stMarkdownContainer"]{font-family:var(--sans)}
[data-testid="stApp"]{background:var(--paper);color:var(--text)}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li{font-size:15.5px;line-height:1.55;color:var(--text)}
[data-testid="stMain"] strong{color:var(--ink)}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p{color:var(--muted)!important;font-size:13px!important}

/* ---------- no Streamlit chrome: toolbar, running man, menu, anchors, sidebar arrow */
[data-testid="stHeader"]{background:transparent;height:0}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"],
[data-testid="stMainMenu"], #MainMenu, footer,
[data-testid="stHeaderActionElements"], [data-testid="stSidebarCollapseButton"]{display:none!important}

/* ---------- layout and rhythm */
[data-testid="stMainBlockContainer"], .block-container{max-width:1080px;padding:2.6rem 3rem 3rem}
[data-testid="stMain"] [data-testid="stVerticalBlock"]{gap:.75rem}

/* ---------- titles */
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3{
  font-family:var(--serif)!important;color:var(--ink);font-weight:500;letter-spacing:-.005em}
[data-testid="stMain"] h3{font-size:2.5rem;line-height:1.08;padding:.05rem 0 .2rem}
[data-testid="stMain"] h4{font-family:var(--serif)!important;font-size:1.3rem;font-weight:500;color:var(--ink);padding:.9rem 0 0}
.ft-crumb{font:600 11.5px var(--sans);letter-spacing:.16em;text-transform:uppercase;color:var(--ugr);margin-bottom:.1rem}

/* ---------- the "?" help marks: quiet until pointed at */
button[aria-label^="Help"]{opacity:.32;transition:opacity .15s}
button[aria-label^="Help"]:hover, label:hover button[aria-label^="Help"]{opacity:1}
button[aria-label^="Help"] svg{width:13px;height:13px}

/* ---------- buttons: square-ish, flat */
[data-testid="stMain"] [data-testid^="stBaseButton-primary"], [data-testid="stMain"] [data-testid^="stBaseButton-secondary"]{
  border-radius:var(--r);font-weight:600;padding:.5rem 1.1rem;min-height:2.45rem;box-shadow:none;transition:background .15s,border-color .15s}
[data-testid="stMain"] [data-testid^="stBaseButton-primary"]{background:var(--ugr);border:1px solid var(--ugr);color:#fff}
[data-testid="stMain"] [data-testid^="stBaseButton-primary"]:hover{background:var(--ugr-dark);border-color:var(--ugr-dark);color:#fff}
[data-testid="stMain"] [data-testid^="stBaseButton-secondary"]{background:#fff;border:1px solid var(--line2);color:var(--ink)}
[data-testid="stMain"] [data-testid^="stBaseButton-secondary"]:hover{border-color:var(--ink);color:var(--ink);background:#fff}
[data-testid="stMain"] [data-testid^="stBaseButton"] p{font-weight:600;color:inherit!important}

/* ---------- inputs */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"], [data-baseweb="base-input"]{border-radius:var(--r)!important}
[data-testid="stMain"] [data-baseweb="input"], [data-testid="stMain"] [data-baseweb="select"] > div{background:#fff;border-color:var(--line2)}
[data-testid="stNumberInputStepDown"], [data-testid="stNumberInputStepUp"]{display:none}
[data-testid="stWidgetLabel"] p{font-weight:600!important;color:var(--ink)!important;font-size:14px!important}
[data-testid="stMain"] [data-baseweb="tag"]{background:var(--ugr-soft)!important;border-radius:4px!important}
[data-testid="stMain"] [data-baseweb="tag"] span{color:var(--ugr-dark)!important;font-weight:600}
[data-testid="stMain"] [data-baseweb="tag"] svg{color:var(--ugr-dark)!important}
[data-testid="stFileUploaderDropzone"]{background:#fff;border:1.5px dashed var(--line2);border-radius:var(--r)}
[data-testid="stMain"] [data-testid="stRadio"] label p{font-weight:600;color:var(--ink)}

/* ---------- drop-downs: a rule and a title, not a box */
[data-testid="stMain"] [data-testid="stExpander"]{background:transparent;border:0}
[data-testid="stMain"] [data-testid="stExpander"] details{border:0;border-top:1px solid var(--line);border-radius:0;background:transparent}
[data-testid="stMain"] [data-testid="stExpander"] summary{padding:.75rem 0;border-radius:0}
[data-testid="stMain"] [data-testid="stExpander"] summary p{font-weight:600;color:var(--ink);font-size:14.5px}
[data-testid="stMain"] [data-testid="stExpander"] summary:hover p{color:var(--ugr)}
[data-testid="stMain"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"]{color:var(--ugr)}
[data-testid="stMain"] [data-testid="stExpanderDetails"]{padding:.1rem 0 1.1rem 0}

/* ---------- messages: white with a coloured edge */
[data-testid="stAlertContainer"]{background:#fff!important;border:1px solid var(--line);border-left:3px solid var(--muted);
  border-radius:var(--r);color:var(--ink)!important}
[data-testid="stAlertContainer"] p{color:var(--ink)!important}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]){border-left-color:#D9A300}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]){border-left-color:var(--ugr)}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]){border-left-color:#2E8B57}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]){border-left-color:#2C7BB6}

/* ---------- figures: a ruled strip, not cards */
.ft-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));margin:.5rem 0 .9rem;
  border-top:1px solid var(--rule);border-bottom:1px solid var(--line)}
.ft-kpi{padding:14px 18px 13px;border-left:1px solid var(--line)}
.ft-kpi:first-child{border-left:0;padding-left:0}
.ft-kpi .v{font-family:var(--serif);font-size:2.15rem;line-height:1;color:var(--ink)}
.ft-kpi.red .v{color:var(--ugr)}
.ft-kpi .l{font-size:13.5px;color:var(--ink);margin-top:.45rem;font-weight:600}
.ft-kpi .s{font-size:12.5px;color:var(--muted);margin-top:1px}

/* ---------- tables, maps, charts */
[data-testid="stTable"] table{background:transparent;border:0;box-shadow:none;border-collapse:collapse}
[data-testid="stTable"] th{color:var(--muted);font-weight:600;font-size:12.5px;background:transparent;border:0;border-bottom:1px solid var(--rule)}
[data-testid="stTable"] td{border:0;border-bottom:1px solid var(--line);background:transparent}
iframe[title*="st_folium"], [data-testid="stCustomComponentV1"]{border-radius:8px;border:1px solid var(--line)}
[data-testid="stDataFrame"]{border-radius:var(--r)}
.ft-soon{border-left:3px solid var(--ugr);background:#fff;padding:.75rem 1rem;border-radius:var(--r);margin:.7rem 0}

/* ---------- sidebar with the six steps numbered (colours: LOOKS) */
[data-testid="stSidebar"]{background:var(--side);border-right:1px solid var(--side-edge)}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.2rem}
[data-testid="stSidebar"] [data-testid="stSidebarHeader"]{height:1.2rem;min-height:0;padding:0}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p, [data-testid="stSidebar"] li{color:var(--side-text)}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:var(--side-muted)!important;font-size:12px!important}
[data-testid="stSidebar"] a{color:var(--side-link)!important;text-decoration:none}
.ft-brand{margin:.2rem 0 .9rem;padding:0 .2rem}
.ft-app .t{font:600 19px var(--serif);color:var(--side-strong);line-height:1.15}
.ft-app .s{font-size:12px;color:var(--side-muted);margin-top:3px;letter-spacing:.01em}
.st-key-stepper{counter-reset:step}
.st-key-stepper [data-testid="stVerticalBlock"]{gap:.1rem}
.st-key-stepper .stButton{counter-increment:step}
[data-testid="stSidebar"] .st-key-stepper button[data-testid^="stBaseButton"]{justify-content:flex-start;border:0;background:transparent;
  color:var(--side-text);padding:.5rem .55rem;border-radius:var(--r);min-height:0;box-shadow:none;width:100%}
.st-key-stepper button p{font-size:14.5px;color:var(--side-text)}
.st-key-stepper button > div, .st-key-stepper button > div > span{justify-content:flex-start;text-align:left;width:auto}
.st-key-stepper button::before{content:counter(step);display:inline-flex;align-items:center;justify-content:center;flex:none;
  width:22px;height:22px;border-radius:50%;border:1.5px solid var(--step-ring);color:var(--side-muted);font:600 11.5px var(--sans);margin-right:11px}
.st-key-stepper button:has([data-testid="stIconMaterial"])::before{display:none}
.st-key-stepper button [data-testid="stIconMaterial"]{display:inline-flex;align-items:center;justify-content:center;flex:none;
  width:22px;height:22px;border-radius:50%;background:var(--tick-bg);color:var(--tick-fg);font-size:14px;margin-right:3px}
[data-testid="stSidebar"] .st-key-stepper button[data-testid^="stBaseButton"]:hover{background:var(--side-hover)}
[data-testid="stSidebar"] .st-key-stepper button[kind="primary"]{background:var(--side-on-bg);box-shadow:inset 3px 0 0 var(--ugr)}
.st-key-stepper button[kind="primary"] p{color:var(--side-on-text);font-weight:600}
.st-key-stepper button[kind="primary"]::before{background:var(--step-on-bg);border-color:var(--ugr);color:var(--step-on-fg)}
.ft-firebox{padding:.75rem .85rem;border-radius:var(--r);background:var(--side-card);font-size:12.5px;color:var(--side-muted);line-height:1.5}
.ft-firebox b{color:var(--side-strong);letter-spacing:.03em;font-weight:600}
[data-testid="stSidebar"] [data-testid="stExpander"]{background:transparent;border:0}
[data-testid="stSidebar"] [data-testid="stExpander"] details{border:0;border-top:1px solid var(--side-line);border-radius:0;background:transparent}
[data-testid="stSidebar"] [data-testid="stExpander"] summary{padding:.6rem .2rem}
[data-testid="stSidebar"] [data-testid="stExpander"] summary p{color:var(--side-text);font-size:14px}
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover p{color:var(--side-strong)}
[data-testid="stSidebar"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"]{color:var(--side-muted)}
[data-testid="stSidebar"] [data-testid^="stBaseButton-secondary"]{background:transparent;border:1px solid var(--side-btn);color:var(--side-text);border-radius:var(--r)}
[data-testid="stSidebar"] [data-testid^="stBaseButton-secondary"]:hover{border-color:var(--side-strong);color:var(--side-strong)}
[data-testid="stSidebar"] [data-testid="stTooltipIcon"]{color:var(--side-muted)}

/* ---------- credits */
.ft-credits{margin-top:3rem;padding-top:1.4rem;border-top:1px solid var(--line);font-size:12.5px;color:var(--muted)}
.ft-credits h5{font:700 11px var(--sans);letter-spacing:.14em;text-transform:uppercase;color:var(--ink);margin:0 0 .5rem}
.ft-credits .p{margin:0 0 .9rem;line-height:1.5}
.ft-credits .p b{color:var(--ink);font-family:var(--serif);font-size:15px;font-weight:600}
.ft-logos{display:flex;flex-wrap:wrap;align-items:center;gap:18px 34px;margin-top:1.2rem;padding:16px 0;
  border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.ft-logos img{height:52px;width:auto}
.ft-logos img.ugr{height:64px}
.ft-logos img.iista{height:46px}
.ft-logos img.funders{height:42px}
@media (max-width:900px){[data-testid="stMainBlockContainer"], .block-container{padding:1.4rem 1rem 2rem}}
</style>
"""


@functools.lru_cache(maxsize=8)
def _data_uri(name: str) -> str:
    f = ASSETS / name
    if not f.exists():
        return ''
    mime = 'image/svg+xml' if f.suffix == '.svg' else 'image/png'
    return f'data:{mime};base64,' + base64.b64encode(f.read_bytes()).decode()


def apply_style():
    f = font_set()
    look = LOOKS.get(st.session_state.get('look', LOOK), LOOKS[LOOK])
    st.markdown(CSS.replace('__GOOGLE__', f['google']).replace('__SANS__', f['sans'])
                .replace('__SERIF__', f['serif']).replace('__LOOK__', look['css']), unsafe_allow_html=True)


def sidebar_brand(version: str, protocol: str):
    st.markdown('<div class="ft-brand"><div class="ft-app"><div class="t">MonitorEO4Restoration</div>'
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


# logos at the foot of every page: (file, alternative text, class)
LOGOS = [
    ('logo_ugr.png', 'Universidad de Granada', 'ugr'),
    ('logo_iista.svg', 'IISTA, Instituto Interuniversitario de Investigación del Sistema Tierra en Andalucía', 'iista'),
    ('logo_obsnev.png', 'Observatorio de Cambio Global de Sierra Nevada', 'obsnev'),
    ('logo_miciu_ue_aei.png', 'MICIU, European Union and AEI', 'funders'),
]


def credits():
    from . import links
    projects = ''.join(
        f'<p class="p"><b>{html.escape(p["name"])}</b> — {html.escape(p["title"])}.<br>'
        f'{html.escape(p["funding"])}. {html.escape(p["people"])}.</p>' for p in PROJECTS)
    logos = ''.join(f'<img class="{c}" src="{_data_uri(f)}" alt="{html.escape(alt)}" title="{html.escape(alt)}">'
                    for f, alt, c in LOGOS if _data_uri(f))
    st.markdown(
        f'<div class="ft-credits"><h5>Developed at the University of Granada (UGR) within</h5>{projects}'
        f'<div class="ft-logos">{logos}</div>'
        f'<p class="p" style="margin-top:1rem">MonitorEO4Restoration {html.escape(links.version_text())} · '
        f'<a href="{links.REPO_URL}">GitHub</a> · <a href="{links.WIKI_URL}">Manual</a> · GPL-3.0</p>'
        f'</div>', unsafe_allow_html=True)
