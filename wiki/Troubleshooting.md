# Troubleshooting

**"Could not connect to the shared MonitorEO account"** – check the internet connection. If this
computer has used up its monthly hours, write your own Google Cloud project registered in Earth
Engine in step 2 → *Earth Engine account*.

**"The HFT engine needs WSL" / "The eHabitat+ environment is not installed"** – see
[Installation](Installation.md), part 2.

**Step 4 takes long** – about 1 hour for a fire like Los Guájares (200 km² with the 2 km around it),
mostly reading Sentinel-2. You can close the app: the engine keeps running, and step 4 shows the
result when you open it again. *Engine messages* shows what it is doing.

**"The engine stopped before finishing"** – open *Technical details* and *Engine messages*, and
press the button again. If it keeps failing, *Report an error* (Help and suggestions) with that
text.

**"The name, country and start date are locked"** – the fire already has results, which are kept
under its code. To change them, create a new fire (*Your fires* → *New fire*).

**"…have changed since…"** – a step was calculated again after a later one: calculate the later
steps again (the app says which).

**Your mask GeoTIFF cannot be read** – save it again without compression or with DEFLATE or LZW
(QGIS: Export → Save As), with an EPSG code; it must be a map of classes (whole numbers).

**The maps of the field sheets are grey** – the satellite imagery needs internet; make the files
again when connected.
