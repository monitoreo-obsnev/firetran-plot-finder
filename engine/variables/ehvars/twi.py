"""Índice topográfico de humedad TWI = ln(a / tan β) con GRASS r.watershed sobre el DEM de 30 m ampliado.

Flujo múltiple (MFD, convergencia `twi.convergencia`; Holmgren 1994), depresiones resueltas por búsqueda de mínimo coste
(sin rellenar el DEM), -a = acumulación positiva también en celdas que quizá reciben flujo de fuera del recuadro. La
salida «tci» es ln(a / tan β), con a = área drenada por unidad de longitud de curva de nivel (m). Después se remuestrea
(bilineal) a la rejilla de trabajo. El recuadro del DEM (twi.recuadro_utm o twi.margen_m) debe contener toda la cuenca
que drena hacia la zona; si no, el TWI de los cauces que entran por el borde sale bajo.
GRASS viene con QGIS (grass84.bat); la ruta va en twi.grass."""
import os
import subprocess

import numpy as np

from .util import NODATA, log, warp_rej, write_tif

SCRIPT = r'''
import os
import grass.script as gs
gs.run_command("r.in.gdal", input=os.environ["EHV_DEM"], output="dem", flags="o", overwrite=True)
gs.run_command("g.region", raster="dem")
gs.run_command("r.watershed", elevation="dem", accumulation="acc", tci="tci", convergence=int(os.environ["EHV_CONV"]),
               memory=int(os.environ["EHV_MEM"]), flags="a", overwrite=True)
gs.run_command("r.out.gdal", input="tci", output=os.environ["EHV_TWI"], format="GTiff", type="Float32", nodata=-9999,
               createopt="COMPRESS=DEFLATE,PREDICTOR=3,TILED=YES", flags="cf", overwrite=True)
print(gs.read_command("r.univar", map="tci", flags="g"))
'''


def calcular(p):
    t = p.c["twi"]
    grass = p.ruta_rel(t["grass"])
    assert os.path.exists(grass), (f"no se encuentra GRASS en {grass}: pon la ruta de grass84.bat en twi.grass "
                                   "o twi.calcular: false")
    script = p.trabajo("twi_grass.py")
    with open(script, "w") as f:
        f.write(SCRIPT)
    twi30 = p.trabajo("twi_30m.tif")
    env = dict(os.environ, EHV_DEM=p.trabajo("dem_30m.tif"), EHV_TWI=twi30, EHV_CONV=str(t["convergencia"]),
               EHV_MEM=str(t["memoria_mb"]))
    for k in ("PYTHONHOME", "PYTHONPATH"):            # que GRASS use su propio Python
        env.pop(k, None)
    r = subprocess.run([grass, "--tmp-project", f"EPSG:{p.epsg}", "--exec", "python", script], env=env,
                       capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or not os.path.exists(twi30):
        log(r.stdout[-3000:], r.stderr[-3000:])
        raise RuntimeError("GRASS r.watershed ha fallado (ver arriba)")
    a = warp_rej(twi30, p.rej, "bilinear", src_nodata=NODATA)
    write_tif(p.trabajo("twi.tif"), a, p.rej, desc=f"TWI ln(a/tan b), GRASS r.watershed MFD sobre Copernicus DEM GLO-30 "
                                                   f"a 30 m, remuestreado a {p.res} m")
    log(f"TWI: mín {np.nanmin(a):.2f}, mediana {np.nanmedian(a):.2f}, P99 {np.nanpercentile(a, 99):.2f}, "
        f"máx {np.nanmax(a):.2f}, sin dato {100 * np.isnan(a).mean():.2f} %")
