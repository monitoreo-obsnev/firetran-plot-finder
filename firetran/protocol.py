"""
The FIRETRAN plot protocol: fixed values shared by every site of the network.

Changing anything here changes the protocol, so it goes with a new PROTOCOL_VERSION
(written into every exported parameters file and field sheet).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

PROTOCOL_VERSION = '0.1.0'

# eHabitat+ engine used for the HFTs (same method and parameters as the Granada pilot).
# Pinned here so every site gets HFTs from the same code.
EHABPY_REPO = 'monitoreo-obsnev/eHabpy'
EHABPY_COMMIT = '7bb14f4'   # TODO: confirm with Javi the exact pilot commit

# Burn severity: RBR (Parks et al. 2014), thresholds of Botella-Martínez &
# Fernández-Manso (2017) for Mediterranean ecosystems.
RBR_UNBURNED_MAX = 0.105     # below: unburned / unchanged (control plots)
RBR_LOW_MAX = 0.200
RBR_MODERATE_MAX = 0.355     # above: high severity (burned plots)
NBR_PRE_MIN = 0.1            # pixels with less pre-fire vegetation are not evaluated

# Sentinel-2 for severity: surface reflectance, harmonized (the +1000 offset of
# processing baseline 04.00 already removed), clouds removed with the SCL band, and
# the median NBR of each window. NBR = (B8 - B12) / (B8 + B12), at 10 m (B12, 20 m,
# is split into its four 10 m pixels).
S2_COLLECTION = 'COPERNICUS/S2_SR_HARMONIZED'
S2_MAX_CLOUD_PCT = 70        # scenes with more cloud are skipped
SCL_VALID = (4, 5, 6, 7, 11)  # vegetation, bare soil, water, unclassified, snow
NIR_BAND, SWIR_BAND = 'B8', 'B12'

# dNBR offset (Parks et al. 2014): the mean dNBR of unburned pixels in a ring outside
# the perimeter is subtracted, so that changes not due to the fire (phenology,
# different sun angle) do not count as severity.
OFFSET_RING_M = (200, 1000)

# Area analysed around the fire: the perimeter plus this buffer (control plots and
# the unburned part of the HFTs).
STUDY_BUFFER_M = 2000

# Plots (FIRETRAN plot protocol, 29-11-2026). A plot is one Sentinel-2 pixel, centred
# on the native S2 grid, with its 3 x 3 window. ALL PLOTS:
#   1. in the burned area or in the buffer of PLOT_BUFFER_M around it;
#   2. same pre-fire HFT: at least HFT_MIN_SAME of the 9 pixels of the window in the
#      HFT of the plot (the centre pixel included);
#   3. with the land-cover mask applied (those pixels inside the mask);
#   4. more than EDGE_MIN_DIST_M from the perimeter (no edges).
# BURNED PLOTS: the whole window burned (RBR >= RBR_UNBURNED_MAX) and high severity
#   (the plot pixel RBR >= RBR_MODERATE_MAX).
# CONTROL PLOTS: the whole window unburned (RBR < RBR_UNBURNED_MAX), outside the
#   perimeter, in the buffer; unburned islands inside the fire do not count as outside.
# SELECTION: only HFTs with candidates both inside and outside the fire, with the same
#   number of burned and control plots per HFT.
PIXEL_SIZE_M = 10
BLOCK_PIXELS = 3
HFT_MIN_SAME = 8
EDGE_MIN_DIST_M = 20
PLOT_BUFFER_M = 500

# Pre- and post-fire image windows (days relative to the fire start / end).
PRE_WINDOW_DAYS = (-60, -1)
POST_WINDOW_DAYS = (21, 46)

# Land-cover mask: the user's own map, CORINE (Europe) or one global map (FIRETRAN
# decision, 29-11-2026). No default: the user must choose.
LAND_COVER_OPTIONS = {
    'upload': 'My own map',
    'corine': 'CORINE Land Cover, 100 m (Europe)',
    'worldcover': 'ESA WorldCover, 10 m (whole world)',
}

# One line under each option of the mask step.
LAND_COVER_HELP = {
    'upload': 'A local map of land cover or vegetation (GeoTIFF of classes, or '
              'polygons). The most accurate option if you have one.',
    'corine': 'European Environment Agency map, 44 classes, updated every 6 years; the '
              'app uses the last edition before the fire. Coarse for 10 m plots.',
    'worldcover': 'European Space Agency map from Sentinel-1 and Sentinel-2, 11 '
                  'classes, for 2020 and 2021. For countries outside Europe.',
}


def severity_class(rbr: float) -> str:
    """RBR value -> 'unburned' | 'low' | 'moderate' | 'high'."""
    if rbr < RBR_UNBURNED_MAX:
        return 'unburned'
    if rbr < RBR_LOW_MAX:
        return 'low'
    if rbr < RBR_MODERATE_MAX:
        return 'moderate'
    return 'high'


def snap_to_s2_centre(x: float, y: float) -> tuple[float, float]:
    """Centre of the Sentinel-2 pixel that contains (x, y), in UTM metres (the S2
    10 m grid has its corners on multiples of 10 m, so centres end in 5 m)."""
    def snap(v: float) -> float:
        return (v // PIXEL_SIZE_M) * PIXEL_SIZE_M + PIXEL_SIZE_M / 2
    return snap(x), snap(y)


def slug(text: str, max_len: int = 24) -> str:
    """'Los Guájares 2022' -> 'LosGuajares2022' (ASCII letters and digits only)."""
    import unicodedata
    t = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    t = ''.join(w[:1].upper() + w[1:] for w in re.split(r'[^A-Za-z0-9]+', t) if w)
    return t[:max_len]


def fire_code(country_iso2: str, fire_name: str, year: int) -> str:
    name = slug(fire_name)
    if not name.endswith(str(year)):
        name += str(year)
    return f'FT-{country_iso2.upper()}-{name}'


def plot_code(fire: str, hft: int, inside: bool, number: int) -> str:
    """fire_code + HFT + IN/OUT + number, e.g. FT-ES-LosGuajares2022-H03-IN-01."""
    return f'{fire}-H{hft:02d}-{"IN" if inside else "OUT"}-{number:02d}'


@dataclass
class Project:
    """What the user enters in the wizard; saved as project.json in the fire folder."""
    fire_name: str = ''
    country: str = ''
    year: int = 2022
    fire_start: str = ''          # ISO dates
    fire_end: str = ''
    perimeter_source: str = 'upload'   # 'upload' | 'monitoreo'
    perimeter_file: str = ''
    mask: str = ''                # '' (not chosen yet) | 'upload' | 'corine' | 'worldcover'
    mask_file: str = ''
    mask_column: str = ''         # polygons: attribute with the classes ('' = all)
    mask_classes: list[int] = field(default_factory=list)
    plots_per_hft: int = 3        # pairs (IN + OUT) per HFT
    reserves_per_hft: int = 2
    min_plot_distance_m: int = 100
    # optional extra filters, not in the protocol (off by default)
    exclude_reburns: bool = False
    use_max_slope: bool = False
    max_slope_deg: int = 35
    ee_project: str = ''          # empty: MonitorEO's shared Earth Engine account
    steps_done: list[str] = field(default_factory=list)
    protocol_version: str = PROTOCOL_VERSION

    @property
    def code(self) -> str:
        return fire_code(self.country or 'XX', self.fire_name or 'Fire', self.year)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> 'Project':
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        if known.get('mask') not in LAND_COVER_OPTIONS:
            known['mask'] = ''
        return cls(**known)
