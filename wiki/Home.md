# MonitorEO4Restoration

**Paired post-fire sampling plots for the FIRETRAN network.**

MonitorEO4Restoration places sampling plots inside and outside a burned area so that every team of
the [FIRETRAN](https://doi.org/10.5194/egusphere-plinius19-117) network sets up its plots in the
same way: burned plots at high burn severity and unburned control plots nearby, both in the same
pre-fire **Habitat Functional Type (HFT)**. Each plot is one Sentinel-2 pixel (10 × 10 m), so that
post-fire recovery can be followed both in the field and from satellite.

It is a desktop app (it opens in its own window) for Windows, macOS and Linux, developed at the
University of Granada.

## In six steps

| Step | What you do | Time |
|---|---|---|
| 1 · Fire | Name, country, dates and perimeter of the fire | 2 min |
| 2 · Burn severity | The app calculates RBR from Sentinel-2 | ~3 min |
| 3 · Land-cover mask | Your own map, CORINE or WorldCover, and the classes to study | ~1 min |
| 4 · Habitat Functional Types | The app calculates the 14 variables of the pilot and runs eHabitat+ | ~1 h |
| 5 · Plots | The app places the pairs with the FIRETRAN plot protocol | seconds |
| 6 · Export | GPX, KML, GeoPackage, CSV, PDF field sheets, parameters | ~2 min |

## Pages

- [Installation](Installation.md)
- [Tutorial: the six steps](Tutorial.md)
- [The FIRETRAN plot protocol](Plot-protocol.md)
- [Output files](Outputs.md)
- [Methods](Methods.md)
- [Troubleshooting](Troubleshooting.md)
- [Changelog](Changelog.md)

## Suggestions and errors

In the app, **Help and suggestions** (bottom of the sidebar): *Report an error* or *Suggest a
change* open a GitHub issue with the version filled in.

## Credits

Developed at the University of Granada (UGR) within:

- **FireTran** – Transforming Forest Management by Assessing Post-FIRE TRAjectories through a
  Distributed Scientific Network. VELUX Stiftung, Forestry call, ref. 2540 (2026–2030). PI:
  Alexandro B. Leverkus; co-PI: Carl Beierkuhnlein.
- **EVEREST** – Essential variables for the remote characterisation and monitoring of mountain
  ecosystems along a biogeographic gradient: from data to decision-making. Project
  PID2023-151939OB-I00 funded by MICIU/AEI/10.13039/501100011033 and co-funded by the European
  Union. PI: Javier Martínez López; co-PI: Domingo Alcaraz Segura.

Licence: GPL-3.0.
