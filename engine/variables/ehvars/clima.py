"""Clima de CHELSA v2.1 (~1 km) reducido a la rejilla de trabajo.

Reducción de escala (regresión + residuos, tipo regression-kriging simplificado):
  1. En una ventana de ±`ventana_m` alrededor de la zona, cada celda CHELSA (30") recibe la elevación media del DEM.
  2. Ajuste por mínimos cuadrados  clima = a + b·z + c·x + d·y   (z elevación, x/y UTM -> gradiente costa-interior).
  3. Residuo en cada celda CHELSA -> interpolado a la rejilla (bilineal): conserva lo que el modelo no explica.
  4. Clima en la rejilla = a + b·z + c·x + d·y + residuo.

  referencia(p): temperatura media anual (bio1) y precipitación anual (bio12), normal 1981-2010.
  temperatura(p): EFAs de la temperatura del aire con CHELSA mensual (tas): cada mes se reduce por separado (el
      gradiente altitudinal cambia con la estación); por año, media, SD y sCV = SD/media de los 12 meses (°C); resultado
      = media de los años. CHELSA mensual llega hasta dic-2019. tas viene en décimas de kelvin sin escala en los
      metadatos: °C = valor · 0,1 - 273,15."""
import numpy as np
from osgeo import gdal, osr
from scipy import ndimage as nd

from .config import srs
from .relieve import teselas
from .util import NODATA, leer, log, warp, wkt, write_tif

BIO = "https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/bio/CHELSA_{v}_1981-2010_V.2.1.tif"
TAS = "https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/monthly/tas/CHELSA_tas_{m:02d}_{y}_V.2.1.tif"


class Ventana:
    """Celdas CHELSA de la ventana alrededor de la zona, con su elevación media y sus coordenadas UTM."""

    def __init__(self, p, url_ref, ventana):
        self.rej = rej = p.rej
        B = rej.bounds
        tr = osr.CoordinateTransformation(srs(rej.epsg), srs(4326))
        inv = osr.CoordinateTransformation(srs(4326), srs(rej.epsg))
        cs = [tr.TransformPoint(x, y)[:2] for x in (B[0] - ventana, B[2] + ventana) for y in (B[1] - ventana, B[3] + ventana)]
        gt = gdal.Open("/vsicurl/" + url_ref).GetGeoTransform()
        r = self.r = gt[1]
        lon0 = gt[0] + np.floor((min(c[0] for c in cs) - gt[0]) / r) * r
        lon1 = gt[0] + np.ceil((max(c[0] for c in cs) - gt[0]) / r) * r
        lat1 = gt[3] - np.floor((gt[3] - max(c[1] for c in cs)) / r) * r
        lat0 = gt[3] - np.ceil((gt[3] - min(c[1] for c in cs)) / r) * r
        self.BG = (lon0, lat0, lon1, lat1)
        self.zc = warp(teselas(lon0, lat0, lon1, lat1), self.BG, r, "average", epsg=4326)
        ny, nx = self.zc.shape
        LON, LAT = np.meshgrid(lon0 + r * (0.5 + np.arange(nx)), lat1 - r * (0.5 + np.arange(ny)))
        XY = np.array([inv.TransformPoint(a, b)[:2] for a, b in zip(LON.ravel(), LAT.ravel())])
        self.xc, self.yc = XY[:, 0].reshape(ny, nx), XY[:, 1].reshape(ny, nx)
        # coordenadas de la rejilla de trabajo (centros de píxel) y centro de referencia (km) para la regresión
        self.x10 = (B[0] + rej.res / 2 + rej.res * np.arange(rej.nx))[None, :].repeat(rej.ny, 0)
        self.y10 = (B[3] - rej.res / 2 - rej.res * np.arange(rej.ny))[:, None].repeat(rej.nx, 1)
        self.xr = round((B[0] + B[2]) / 2000) * 1000
        self.yr = round((B[1] + B[3]) / 2000) * 1000

    def leer(self, url, src_nodata):
        return warp(url, self.BG, self.r, "near", src_nodata=src_nodata, epsg=4326)

    def mem_grid(self, arr):
        ny, nx = arr.shape
        ds = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Float32)
        ds.SetGeoTransform((self.BG[0], self.r, 0, self.BG[3], 0, -self.r))
        ds.SetProjection(wkt(4326))
        b = ds.GetRasterBand(1)
        b.WriteArray(np.nan_to_num(arr, nan=NODATA))
        b.SetNoDataValue(NODATA)
        return ds

    def a_rejilla(self, arr, resample):
        rej = self.rej
        ds = gdal.Warp("", self.mem_grid(arr), format="MEM", dstSRS=f"EPSG:{rej.epsg}", outputBounds=rej.bounds,
                       xRes=rej.res, yRes=rej.res, resampleAlg=resample, outputType=gdal.GDT_Float32)
        return ds.GetRasterBand(1).ReadAsArray()

    def reduce(self, c, z10):
        """Celdas CHELSA `c` -> rejilla de trabajo con la elevación `z10`. Devuelve (clima, R², coeficientes, nº celdas)."""
        ok = np.isfinite(c) & np.isfinite(self.zc)                     # solo tierra
        A = np.column_stack([np.ones(ok.sum()), self.zc[ok], (self.xc[ok] - self.xr) / 1000, (self.yc[ok] - self.yr) / 1000])
        coef, *_ = np.linalg.lstsq(A, c[ok], rcond=None)
        pred = A @ coef
        r2 = 1 - ((c[ok] - pred) ** 2).sum() / ((c[ok] - c[ok].mean()) ** 2).sum()
        res = np.full(c.shape, np.nan)
        res[ok] = c[ok] - pred
        # residuos en el mar = vecino válido más próximo, para que la interpolación no pierda la costa
        idx = nd.distance_transform_edt(~ok, return_distances=False, return_indices=True)
        res10 = self.a_rejilla(res[tuple(idx)], "bilinear")
        out = (coef[0] + coef[1] * z10 + coef[2] * (self.x10 - self.xr) / 1000 + coef[3] * (self.y10 - self.yr) / 1000
               + res10)
        return out, r2, coef, ok


def referencia(p):
    v = Ventana(p, BIO.format(v="bio1"), float(p.c["clima"]["ventana_m"]))
    z10 = leer(p.trabajo("elevacion.tif"))
    informe = []
    for var, nombre, desc in (("bio1", "temp_media", "Temperatura media anual (°C) CHELSA v2.1 1981-2010 reducida a {} m"),
                              ("bio12", "precip_anual", "Precipitación anual (mm) CHELSA v2.1 1981-2010 reducida a {} m")):
        url = BIO.format(v=var)
        ds = gdal.Open("/vsicurl/" + url)
        b = ds.GetRasterBand(1)
        c = v.leer(url, -99999) * b.GetScale() + b.GetOffset()
        out, r2, coef, ok = v.reduce(c, z10)
        if var == "bio12":
            out = np.maximum(out, 0)
        orig = v.a_rejilla(c, "near")
        write_tif(p.trabajo(f"{nombre}.tif"), out, p.rej, desc=desc.format(p.res))
        write_tif(p.trabajo(f"qa_{nombre}_chelsa_1km.tif"), np.where(orig == NODATA, np.nan, orig), p.rej,
                  desc=f"CHELSA {var} original 1 km (solo control)")
        txt = (f"{nombre}: n={ok.sum()} celdas, R²={r2:.3f}, pendiente altitudinal {coef[1] * 100:+.3f} por 100 m, "
               f"rango {p.res} m {np.nanmin(out):.1f}-{np.nanmax(out):.1f}, rango CHELSA {np.nanmin(c[ok]):.1f}-"
               f"{np.nanmax(c[ok]):.1f}")
        log(txt)
        informe.append(txt)
    with open(p.trabajo("informe_reduccion_escala.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(informe) + "\n")


def temperatura(p):
    t = p.c["temperatura"]
    anios = [int(y) for y in t["anios"]]
    assert max(anios) <= 2019, "CHELSA mensual llega hasta 2019"
    v = Ventana(p, TAS.format(m=1, y=anios[0]), float(t["ventana_m"]))
    z10 = leer(p.trabajo("elevacion.tif")).astype("float64")
    medias, sds, cvs = [], [], []
    for y in anios:
        meses = []
        for m in range(1, 13):
            c = v.leer(TAS.format(m=m, y=y), -2147483647) * 0.1 - 273.15
            out, r2, coef, _ = v.reduce(c, z10)
            log(f"{y}-{m:02d}: R² {r2:.3f}, {coef[1] * 100:+.2f} °C/100 m, {p.res} m {np.nanmin(out):.1f} a "
                f"{np.nanmax(out):.1f} °C")
            meses.append(out.astype("float32"))
        mes = np.stack(meses)
        medias.append(mes.mean(0))
        sds.append(mes.std(0))
        cvs.append(sds[-1] / medias[-1])
    np.savez_compressed(p.trabajo("temperatura_efas.npz"), media=np.mean(medias, 0), sd=np.mean(sds, 0),
                        scv=np.mean(cvs, 0), anios=np.array(anios))
    log(f"temperatura {anios[0]}-{anios[-1]}: media {np.nanmedian(np.mean(medias, 0)):.2f} °C, "
        f"SD {np.nanmedian(np.mean(sds, 0)):.3f} °C (medianas)")
