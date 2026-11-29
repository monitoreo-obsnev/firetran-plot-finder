# FIRETRAN Plot Finder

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

## Run (development)

```
python launcher.py            # own window
python launcher.py --browser  # in the web browser
python -m pytest tests
```

Each fire is kept in `~/FIRETRAN/<fire code>/`.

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
- Steps 4–6 (HFTs, plots, export): interface only; the calculations are next.
