# Installation

The app has two parts:

1. **The app** (the window and steps 1–3, 5 and 6): a program to download and open, nothing
   to install.
2. **The HFT engine** (step 4): GDAL, GRASS GIS and R, in the environment of the
   [eHabitat+](https://github.com/monitoreo-obsnev/eHabpy/wiki) installer. On Windows the HFT model
   of eHabitat+ does not work natively, so the engine runs in **WSL** (Ubuntu inside Windows); on
   macOS and Linux it runs directly.

You also need an internet connection: Sentinel-2, the DEM and the land-cover maps are read online.

## 1. The app

Download the file of your system from the latest
[Release](https://github.com/monitoreo-obsnev/firetran-plot-finder/releases/latest), unzip it
anywhere (your Documents folder, for example) and open the program inside the folder
`MonitorEO4Restoration`. Keep the whole folder together: the program needs the files next to it.

| System | File | Open |
|---|---|---|
| Windows 10/11 | `MonitorEO4Restoration-windows.zip` | `MonitorEO4Restoration.exe` |
| macOS (Apple Silicon: M1 or later) | `MonitorEO4Restoration-macos-arm64.zip` | `MonitorEO4Restoration` |
| Linux | `MonitorEO4Restoration-linux.tar.gz` | `./MonitorEO4Restoration` |

A console window opens next to the app: it says where your fires are saved and shows the errors,
if any. Keep it open while you use the app; closing the app window closes it too.

The program is not signed, so the first time the system warns you:

- **Windows** ("Windows protected your PC"): *More info* → *Run anyway*. If instead it says that
  **Smart App Control** blocked it, there is no way round it for an unsigned program on that
  computer: install the app from the source code (below).
- **macOS** ("cannot be opened because the developer cannot be verified"): close the message, then
  *System Settings* → *Privacy & Security* → *Open Anyway*. Or, in Terminal, once:
  `xattr -dr com.apple.quarantine ~/Downloads/MonitorEO4Restoration` (with the folder where you
  unzipped it).
- **Linux**: the window needs GTK (WebKit2GTK) or Qt; without them the app opens in the web browser.

### From the source code

With Python 3.11 or later:

```
git clone https://github.com/monitoreo-obsnev/firetran-plot-finder.git
cd firetran-plot-finder
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python launcher.py
```

`python launcher.py --browser` opens it in the web browser instead of its own window. Your fires
are saved in `FIRETRAN` in your user folder (e.g. `C:\Users\<you>\FIRETRAN`).

## 2. The HFT engine

### Windows

1. In PowerShell: `wsl --install -d Ubuntu-24.04` and restart if asked. Open *Ubuntu* and create
   your Linux user and password.
2. In Ubuntu, install eHabitat+ (about 1 GB of download and 4 GB of disk, no administrator rights):

   ```
   bash -c "$(wget -qO- https://raw.githubusercontent.com/monitoreo-obsnev/eHabpy/master/app/installer/linux/install.sh)"
   ```

3. Open the app: step 4 finds the engine by itself (`~/eHabitat/env` in Ubuntu). The first time it
   copies the engine code into `~/FIRETRAN_engine`.

### macOS and Linux

Install eHabitat+ with its installer (see the [eHabitat+ wiki](https://github.com/monitoreo-obsnev/eHabpy/wiki/Desktop-app));
the app finds it in `~/eHabitat/env`. Another location: set the environment variable `FIRETRAN_ENV`.

## Google Earth Engine

Steps 2, 3 and 5 use Google Earth Engine. By default the app uses the **shared account of
MonitorEO** (University of Granada), which gives each computer a monthly quota of free computing
hours: nothing to set up. If you have your own Google Cloud project registered in Earth Engine,
write it in step 2 → *Earth Engine account*.
