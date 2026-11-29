# The FIRETRAN plot protocol

Version 0.1.0. The rules are fixed in `firetran/protocol.py`, so that every site of the network
places its plots in the same way; the version is written in every exported file.

A **plot** is one Sentinel-2 pixel (10 × 10 m), centred on the Sentinel-2 grid, with its **3 × 3
window** (30 × 30 m).

## All plots

1. In the burned area or in the **500 m** around it (buffer).
2. **Same pre-fire HFT**: at least **8 of the 9 pixels** of the window belong to the HFT of the
   plot (the plot pixel included), to make sure the plot was ecologically homogeneous before the
   fire.
3. With the **land-cover mask** applied.
4. More than **20 m** from the perimeter of the fire, to avoid edges.

## Burned plots

- The whole window **burned** (RBR ≥ 0.105 in the 9 pixels).
- **High severity**: the plot pixel has RBR ≥ 0.355.

## Control (unburned) plots

- The whole window **unburned** (RBR < 0.105 in the 9 pixels).
- **Outside** the perimeter, in the 500 m buffer. Unburned islands inside the fire do not count as
  outside.

## Selection

- Only HFTs with candidate plots **both inside and outside** the fire.
- The **same number** of burned and control plots in each HFT: they are placed as **pairs**.
- Burned plots are drawn at random among the candidates of each HFT, with a seed fixed by the fire
  code (the same fire always gives the same plots), keeping the minimum distance between plots.
- Each burned plot gets the control of the same HFT most similar in **elevation, slope and
  aspect** (aspect only on slopes of 5° or more), with a small preference for the nearest ones.
- After the pairs asked for, **reserve pairs**, to use if a plot cannot be sampled.

## Severity thresholds (RBR)

| Class | RBR | Used for |
|---|---|---|
| Unburned | < 0.105 | Control plots |
| Low | 0.105 – 0.200 | — |
| Moderate | 0.200 – 0.355 | — |
| High | ≥ 0.355 | Burned plots |

Botella-Martínez & Fernández-Manso (2017), calibrated for Mediterranean ecosystems.

## Optional filters (not in the protocol)

Off by default: maximum slope, and excluding areas burned in the 20 years before the fire (MODIS
burned area). If used, they are written in the parameters file.
