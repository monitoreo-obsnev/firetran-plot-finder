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

Skeleton: the six steps (fire, severity, mask, HFTs, plots, export) keep the user's
choices; the calculations are next.
