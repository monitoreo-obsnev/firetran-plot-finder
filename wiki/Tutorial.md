# Tutorial: the six steps

Every step has **?** icons with explanations. The sidebar shows the steps (✓ when they have
results), your fire and, at the bottom, *Your fires* (open a saved fire or start a new one) and
*Help and suggestions*. Everything is saved as you go: you can close the app and continue later.

## 1 · Fire

- **Fire name** (e.g. the nearest village), **country** and **start date**; the date the fire was
  **controlled** if you know it. They make the fire code, e.g. `FT-ES-LosGuajares2022`, used in every
  plot code and file name. Once the fire has results they are locked; for other ones, create a new
  fire.
- The app shows the **Sentinel-2 windows** set by the protocol: the 60 days before the fire, and
  from 3 to about 7 weeks after it was controlled.
- **Perimeter**: upload the outline of the burned area (GeoJSON, GeoPackage, KML or a zipped
  shapefile, in any coordinate system). The official perimeter is best.

## 2 · Burn severity

Press **Calculate burn severity** (about 3 minutes for 5,000 ha). The app combines all the clear
Sentinel-2 images of each window in Google Earth Engine and calculates the **RBR**, with the
thresholds of Botella-Martínez & Fernández-Manso (2017). You get the hectares of each class inside
the fire and in the 2 km around it, and the map. Pixels with little vegetation before the fire
(NBR < 0.1) are *not evaluated*.

## 3 · Land-cover mask

The mask says which pixels are the vegetation you want to study; plots only go there. Choose
**your own map** (a GeoTIFF of classes or polygons), **CORINE** (Europe) or **ESA WorldCover**
(whole world), press **Load the land-cover map** and tick the classes to study (forests,
shrublands, natural grasslands…). The map and the hectares update as you tick.

## 4 · Habitat Functional Types

Press **Calculate the HFTs**. The engine calculates the **14 variables of the Los Guájares pilot**
(EVI, NDWI and albedo: mean, seasonal variation and day of the maximum; air temperature mean and
variation; precipitation; slope; TWI) from the 4 years before the fire, applies your mask and runs
the HFT model of **eHabitat+** with the settings of the pilot. It takes about **1 hour** (most of it
reading Sentinel-2), and **keeps running if you close the app**. When it ends you get the map of
the HFTs and, for each one, the hectares where burned and control plots can go.

## 5 · Plots

The rules of the [FIRETRAN plot protocol](Plot-protocol.md) are shown on the screen. Choose the
**pairs per HFT**, the **reserve pairs** and the **minimum distance between plots**, and press
**Place the plots**. You get the pairs on the map (▲ burned, ● control, pale: reserves, dashed
line: pair) and the table of plots. The same fire always gives the same plots.

## 6 · Export

Press **Make the files** and download them one by one or all in a **ZIP**: see
[Output files](Outputs.md). They are also in the `export` folder of the fire (**Open the folder**).
