# Output files

Step 6 writes them in the `export` folder of the fire (`FIRETRAN/<fire code>/export`) and in one
ZIP, `<fire code>_FIRETRAN.zip`.

| File | For | Content |
|---|---|---|
| `<code>_field_sheets.pdf` | Printing | One A4 page per plot: code, role, coordinates (decimal, degrees-minutes-seconds, UTM), elevation, slope and aspect, RBR, distance to the fire edge, its pair (code, distance, bearing), a detail map (~300 m) with the 10 m plot and its window, an overview map with the perimeter and the pair, and boxes for the field |
| `<code>_plots.gpx` | GPS units and phone apps (OsmAnd, Locus, Garmin…) | Waypoints: red flags burned, blue control, green reserves |
| `<code>_plots.kml` | Google Earth and phone maps | Plots and their 10 m squares, in folders: burned, control, reserves |
| `<code>_plots.gpkg` | QGIS / ArcGIS | Layers `plots` (points), `plot_pixels` (10 m), `windows` (30 m), `perimeter`, `buffer` (500 m), in UTM |
| `<code>_plots.csv` | Spreadsheets | Every plot and its values (opens directly in Excel) |
| `<code>_parameters.yaml` | Reproducibility | App and protocol versions; fire; severity (images, offset, thresholds); mask; HFTs (eHabitat+ version, threshold, cut); plot options, random seed and plots per HFT |
| `README.txt` | | What each file is |

## Plot codes

`FT-ES-LosGuajares2022-H03-IN-01`: fire code – HFT – **IN** (burned) or **OUT** (control) –
number. The two plots of a pair share HFT and number (`H03-IN-01` and `H03-OUT-01`). Pairs numbered
after the number asked for are reserves.

## Columns of the table

`code`, `pair`, `hft`, `role` (burned/control), `number`, `reserve`, `x`, `y`, `epsg` (UTM),
`lon`, `lat` (WGS84), `severity`, `rbr`, `elevation_m`, `slope_deg`, `aspect_deg`, `dist_edge_m`
(distance from the plot centre to the fire edge), `pair_distance_m`, `lat_dms`, `lon_dms`.
