# Methods

## Grid

Every map of a fire shares one grid: UTM (zone of the fire centre), 10 m, aligned with the
Sentinel-2 grid (pixel corners on multiples of 10 m), covering the bounding box of the perimeter
plus 2 km.

## Burn severity (step 2)

- Sentinel-2 surface reflectance (`COPERNICUS/S2_SR_HARMONIZED`), scenes with < 70 % cloud,
  pixels kept with the SCL classes 4, 5, 6, 7 and 11.
- Windows: the 60 days before the fire start; from 21 to 46 days after the fire was controlled.
- NBR = (B8 − B12)/(B8 + B12); median of each window; dNBR = NBR pre − NBR post.
- dNBR offset (Parks et al. 2014): the mean dNBR of a 200–1000 m ring outside the perimeter, where
  NBR pre ≥ 0.1, is subtracted.
- **RBR** = (dNBR − offset) / (NBR pre + 1.001) (Parks et al. 2014); classes of Botella-Martínez &
  Fernández-Manso (2017). Pixels with NBR pre < 0.1 are not evaluated.

## Land-cover mask (step 3)

The user's map (GeoTIFF of classes or polygons, any CRS, resampled by nearest neighbour), CORINE
Land Cover (last edition before the fire) or ESA WorldCover (2020 or 2021, the one before the fire
if any), and the classes the user ticks.

## Habitat Functional Types (step 4)

The method of the Los Guájares 2022 pilot (Granada):

- **14 variables**, from the 4 calendar years before the fire, with `variables_ehabitat`
  (`engine/variables`): EVI, NDWI and albedo from Sentinel-2 L2A (Earth Search, AWS) in 16-day
  composites without clouds, snow or badly lit slopes, as mean, seasonal SD and day of the
  maximum; air temperature mean and seasonal SD (CHELSA monthly, 2018–2019); annual precipitation
  (CHELSA 1981–2010, downscaled with altitude); slope (Copernicus DEM) and TWI (GRASS
  `r.watershed`, multiple flow direction).
- The mask of step 3 is applied to the variables.
- **eHabitat+** (HFT model): PCA, segmentation at several thresholds, threshold chosen
  automatically (F-function), hierarchical classification of the segments; the cut suggested by
  eHabitat+ is used. Study area: the grid of the fire (perimeter + 2 km), as in the pilot.

## Plots (step 5)

See the [plot protocol](Plot-protocol.md). Elevation, slope and aspect from the Copernicus DEM
GLO-30 (2024). Pairing score: |Δelevation|/SD + |Δslope|/SD + Δaspect/90° (on slopes ≥ 5°) +
0.25 × distance in km.

## References

- Botella-Martínez, M.A., Fernández-Manso, A. (2017). Estudio de la severidad post-incendio en la
  Comunidad Valenciana comparando los índices dNBR, RdNBR y RBR a partir de imágenes Landsat 8.
  *Revista de Teledetección* 49: 33–47.
- Parks, S.A., Dillon, G.K., Miller, C. (2014). A new metric for quantifying burn severity: the
  Relativized Burn Ratio. *Remote Sensing* 6: 1827–1844.
- eHabitat+: https://github.com/monitoreo-obsnev/eHabpy (Zenodo DOI 10.5281/zenodo.595844).
