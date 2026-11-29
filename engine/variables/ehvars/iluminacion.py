"""Iluminación de cada píxel de la rejilla en una escena de Sentinel-2, con la posición del sol de esa pasada.

cos_i(az, elev): coseno del ángulo de incidencia del sol sobre la ladera (DEM de la rejilla: trabajo/elevacion.tif)
    cos i = cos θs·cos s + sin θs·sin s·cos(φs − aspecto)    (θs = 90° − elevación solar, φs = azimut solar)
    <= 0: autosombra (la ladera da la espalda al sol).
sombra_proyectada(az, elev): True donde el relieve de alrededor tapa el sol (sombra arrojada). Se busca, desde cada
    celda y hacia el sol, si algún punto del DEM de 30 m ampliado (trabajo/dem_30m.tif) sobresale del rayo solar en los
    `distancia` m siguientes. Se calcula a 30 m y se pasa a la rejilla."""
import numpy as np
from osgeo import gdal

from .util import NODATA


class Iluminacion:
    def __init__(self, p, distancia=10000.0):
        rej = p.rej
        self.nx, self.ny, self.res = rej.nx, rej.ny, rej.res
        z = gdal.Open(p.trabajo("elevacion.tif")).ReadAsArray().astype("float64")
        gy, gx = np.gradient(z, rej.res)
        self.slope = np.arctan(np.hypot(gx, gy))
        self.aspect = np.arctan2(-gx, gy)            # hacia dónde mira la ladera, desde el norte en sentido horario
        d = gdal.Open(p.trabajo("dem_30m.tif"))
        gt = d.GetGeoTransform()
        self.dem30 = d.ReadAsArray().astype("float64")
        self.dem30[self.dem30 == NODATA] = 0.0      # mar
        B = rej.bounds
        assert gt[1] == 30 and (B[0] - gt[0]) % 30 == 0 and (gt[3] - B[3]) % 30 == 0, "dem_30m.tif no está alineado"
        self.c0 = int(round((B[0] - gt[0]) / 30))   # celda de 30 m de la esquina NO de la zona
        self.r0 = int(round((gt[3] - B[3]) / 30))
        self.nc, self.nr = -(-rej.nx * rej.res // 30), -(-rej.ny * rej.res // 30)   # por exceso
        self.z0 = self.dem30[self.r0:self.r0 + self.nr, self.c0:self.c0 + self.nc]
        self.distancia = float(distancia)

    def cos_i(self, az, elev):
        az, th = np.radians(az), np.radians(90.0 - elev)
        return np.cos(th) * np.cos(self.slope) + np.sin(th) * np.sin(self.slope) * np.cos(az - self.aspect)

    def sombra_proyectada(self, az, elev):
        a, te = np.radians(az), np.tan(np.radians(elev))
        dx, dy = np.sin(a), np.cos(a)                # hacia el sol: este y norte
        rr, cc = np.mgrid[0:self.nr, 0:self.nc]
        D = self.dem30
        sombra = np.zeros((self.nr, self.nc), bool)
        for k in range(1, int(self.distancia / 30) + 1):
            r = self.r0 + rr - int(round(k * dy))
            c = self.c0 + cc + int(round(k * dx))
            dentro = (r >= 0) & (r < D.shape[0]) & (c >= 0) & (c < D.shape[1])
            zk = np.where(dentro, D[np.clip(r, 0, D.shape[0] - 1), np.clip(c, 0, D.shape[1] - 1)], 0.0)
            sombra |= zk - self.z0 > k * 30 * te
        fi = np.arange(self.ny) * self.res // 30      # celda de 30 m de cada fila y columna de la rejilla
        ci = np.arange(self.nx) * self.res // 30
        return sombra[np.ix_(fi, ci)]
