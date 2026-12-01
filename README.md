# MonitorEO4Restoration

*Paired post-fire sampling plots for the FIRETRAN network.*

Desktop app for the FIRETRAN network (Leverkus & Beierkuhnlein,
[Plinius19-117](https://doi.org/10.5194/egusphere-plinius19-117)): it places paired
sampling plots inside and outside a burned area, matched by Habitat Functional Type
(HFT), with the burned plots at high severity, to monitor post-fire recovery in the
field and with Sentinel-2.

## Protocol (version 0.1.0)

- Severity: RBR (Parks et al. 2014), thresholds of Botella-Martínez &
  Fernández-Manso (2017): burned plots RBR ≥ 0.355, control plots RBR < 0.105 and
  more than 200 m outside the perimeter. Pre-fire NBR < 0.1 is not evaluated.
- Plots: one Sentinel-2 pixel (10 m), centred on the S2 grid, inside a homogeneous
  3×3 block (same HFT, same severity class, inside the mask).
- Land-cover mask: none by default; the user uploads one or chooses WorldCover,
  Dynamic World, CORINE (Europe) or MODIS.
- HFTs: eHabitat+ engine (eHabpy), same parameters as the Granada pilot, pinned
  version.

The fixed values are in [firetran/protocol.py](firetran/protocol.py).

## Download

The program for Windows, macOS and Linux is in
[Releases](https://github.com/monitoreo-obsnev/firetran-plot-finder/releases/latest); how to open it
and how to install the HFT engine (step 4): [Installation](https://github.com/monitoreo-obsnev/firetran-plot-finder/wiki/Installation).

## Run (development)

```
python launcher.py            # own window
python launcher.py --browser  # in the web browser
python launcher.py --selftest # check that nothing is missing (also inside the executables)
python -m pytest tests
```

Each fire is kept in `~/FIRETRAN/<fire code>/`.

## Build the executables

GitHub Actions builds them with [firetran.spec](firetran.spec) (PyInstaller) on each system
([.github/workflows/build.yml](.github/workflows/build.yml)): a `test-*` tag (or by hand in
*Actions*) leaves them as artifacts of the run for 30 days; a `v*` tag (e.g. `v0.3.0`) publishes
them as a Release. By hand, on one system: `pyinstaller firetran.spec --noconfirm`.

## Status

- Step 1 (fire, perimeter, image windows): done.
- Step 2 (burn severity): done. RBR from Sentinel-2 median composites in Google Earth
  Engine (shared MonitorEO account by default), with the dNBR offset of Parks et al.
  (2014); saved as `severity.npz` and `severity.json` in the fire folder. Los Guájares
  2022: 1,979 ha of high severity, 57 % of the evaluated area, in about 3 minutes.
- Step 3 (land-cover mask): done. The user's own map (GeoTIFF of classes read
  without GDAL, including LZW; or polygons), CORINE (last edition before the fire)
  or ESA WorldCover; the user ticks the classes and the mask updates instantly.
  Saved as `mask.npz` and `mask.json`.
- Step 4 (HFTs): engine built, being tested. `engine/run_fire.sh` computes the 14
  variables of the Los Guájares pilot with `engine/variables` (EVI, NDWI and albedo
  EFAs from Sentinel-2, CHELSA temperature and precipitation, slope, TWI; 2–3 h per
  fire), applies the mask of step 3 and runs the HFT model of eHabitat+ (minutes). It
  needs GDAL, GRASS GIS and R (the eHabitat+ environment): in WSL (Ubuntu) on Windows,
  directly on macOS and Linux. With the pilot's own variables and SIOSE mask it gives
  the pilot's 11 HFTs at the suggested p25 cut (threshold 0.5).
- Step 5 (plots): done, with the FIRETRAN plot protocol (`firetran/protocol.py`):
  all plots in the burned area or its 500 m buffer, at least 8 of the 9 pixels of the
  3×3 window in the pre-fire HFT of the plot and in the mask, more than 20 m from the
  perimeter; burned plots with the whole window burned and the plot at high severity;
  controls with the whole window unburned, outside the perimeter (unburned islands are
  not outside), in the buffer; only HFTs with candidates inside and outside, as many
  burned as control plots per HFT. Burned plots are drawn with a seed fixed by the fire
  code (reproducible) keeping a minimum distance, and each gets the control of the same
  HFT most similar in elevation, slope and aspect (Copernicus DEM GLO-30 2024). Maximum
  slope and previous fires (MODIS MCD64A1) are optional filters, off by default. Saved
  as `plots.json` and `plots.csv`. Los Guájares: 30 pairs + 20 reserve pairs in 10 of
  the 11 HFTs.
- Step 6 (export): done. GPX, KML, GeoPackage (plots, pixels, windows, perimeter,
  buffer), CSV, PDF field sheets (one page per plot, maps on Esri imagery, written as
  JPEG pages: ~180 KB a page), parameters (YAML), README and a ZIP.

Manual: the [wiki](https://github.com/monitoreo-obsnev/firetran-plot-finder/wiki) (its pages
are written in [wiki/](wiki/Home.md) and copied there). Suggestions: GitHub issue forms in `.github/ISSUE_TEMPLATE`; the anonymous form
is described in [docs/feedback_form.md](docs/feedback_form.md).

## Design and credits

Visual identity of the Universidad de Granada ("editorial" design, `firetran/ui.py`;
demos in `design/demos`). Developed at the Universidad de Granada within:

- **FireTran** – Transforming Forest Management by Assessing Post-FIRE TRAjectories through
  a Distributed Scientific Network. VELUX Stiftung, Forestry call, ref. 2540 (2026–2030).
  PI: Alexandro B. Leverkus; co-PI: Carl Beierkuhnlein.
- **EVEREST** – Essential variables for the remote characterisation and monitoring of
  mountain ecosystems along a biogeographic gradient: from data to decision-making.
  Project PID2023-151939OB-I00 funded by MICIU/AEI/10.13039/501100011033 and co-funded by
  the European Union. PI: Javier Martínez López; co-PI: Domingo Alcaraz Segura.
