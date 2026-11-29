"""Relieve con el Copernicus DEM GLO-30 (COG en AWS; las teselas de 1° se eligen solas según la zona).

  dem_y_pendiente: elevación y pendiente (grados) en la rejilla de trabajo (DEM remuestreado con cubic spline).
  dem30: DEM a 30 m (resolución nativa) en un recuadro ampliado y alineado con la rejilla (cada celda de 30 m contiene
         3 x 3 píxeles de 10 m). Lo usan el TWI (para que el área drenada no se corte en el borde) y la sombra
         proyectada de iluminacion.py (necesita al menos `efas.distancia_sombra_m` de margen). El mar (cota <= 0) queda
         sin dato."""
import math

import numpy as np
from osgeo import gdal

from .config import bbox_lonlat
from .util import NODATA, log, write_tif

URL = "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{t}_00_DEM/Copernicus_DSM_COG_10_{t}_00_DEM.tif"


def teselas(lon0, lat0, lon1, lat1):
    """Teselas del Copernicus DEM que tocan el recuadro (en el mar no hay tesela)."""
    out = []
    for la in range(math.floor(lat0), math.floor(lat1) + 1):
        for lo in range(math.floor(lon0), math.floor(lon1) + 1):
            t = f"{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}"
            u = "/vsicurl/" + URL.format(t=t)
            if gdal.VSIStatL(u) is not None:
                out.append(u)
    assert out, "no hay teselas del Copernicus DEM para la zona"
    return out


def dem_y_pendiente(p):
    rej = p.rej
    pad = 100
    Bp = (rej.bounds[0] - pad, rej.bounds[1] - pad, rej.bounds[2] + pad, rej.bounds[3] + pad)
    dem = gdal.Warp("", teselas(*rej.bbox_lonlat(pad + 500)), format="MEM", dstSRS=f"EPSG:{rej.epsg}", outputBounds=Bp,
                    xRes=rej.res, yRes=rej.res, resampleAlg="cubicspline", outputType=gdal.GDT_Float32)
    slope = gdal.DEMProcessing("", dem, "slope", format="MEM", slopeFormat="degree", computeEdges=True)
    k = pad // rej.res
    z = dem.GetRasterBand(1).ReadAsArray()[k:-k, k:-k]
    pend = slope.GetRasterBand(1).ReadAsArray()[k:-k, k:-k]
    write_tif(p.trabajo("pendiente.tif"), pend, rej, desc=f"Pendiente (grados), Copernicus DEM GLO-30 remuestreado a {rej.res} m")
    write_tif(p.trabajo("elevacion.tif"), z, rej, desc=f"Elevación (m), Copernicus DEM GLO-30 remuestreado a {rej.res} m")
    log(f"elevación {np.nanmin(z):.0f}-{np.nanmax(z):.0f} m; pendiente media {np.nanmean(pend):.1f}°")


def recuadro_30m(p):
    """Recuadro del DEM de 30 m: twi.recuadro_utm o la zona + margen, ajustado para que la esquina NO de la rejilla de
    trabajo caiga en un borde de celda de 30 m."""
    B, t = p.rej.bounds, p.c["twi"]
    if t["recuadro_utm"]:
        X0, Y0, X1, Y1 = [float(v) for v in t["recuadro_utm"]]
    else:
        m = max(float(t["margen_m"]), float(p.c["efas"]["distancia_sombra_m"]))
        X0, Y0, X1, Y1 = B[0] - m, B[1] - m, B[2] + m, B[3] + m
    X0 = B[0] - 30 * math.ceil((B[0] - X0) / 30)
    Y1 = B[3] + 30 * math.ceil((Y1 - B[3]) / 30)
    X1 = X0 + 30 * math.ceil((X1 - X0) / 30)
    Y0 = Y1 - 30 * math.ceil((Y1 - Y0) / 30)
    dmin = min(B[0] - X0, Y1 - B[3], X1 - B[2], B[1] - Y0)
    if dmin < float(p.c["efas"]["distancia_sombra_m"]):
        log(f"AVISO: el DEM de 30 m solo tiene {dmin:.0f} m de margen; la sombra proyectada busca hasta "
            f"{p.c['efas']['distancia_sombra_m']} m")
    return X0, Y0, X1, Y1


def dem30(p):
    X0, Y0, X1, Y1 = recuadro_30m(p)
    dest = p.trabajo("dem_30m.tif")
    ds = gdal.Warp(dest, teselas(*bbox_lonlat((X0, Y0, X1, Y1), p.epsg, 500)), dstSRS=f"EPSG:{p.epsg}",
                   outputBounds=(X0, Y0, X1, Y1), xRes=30, yRes=30, resampleAlg="bilinear", outputType=gdal.GDT_Float32,
                   dstNodata=NODATA, creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=3", "TILED=YES"], multithread=True)
    b = ds.GetRasterBand(1)
    z = b.ReadAsArray()
    z[(z <= 0) & (z != NODATA)] = NODATA                      # mar: sin dato (salida del flujo)
    b.WriteArray(z)
    b.SetNoDataValue(NODATA)
    ds = None
    ok = z != NODATA
    log(f"DEM 30 m: {z.shape[1]} x {z.shape[0]} celdas ({(X1 - X0) / 1000:.1f} x {(Y1 - Y0) / 1000:.1f} km), "
        f"cota {z[ok].min():.0f}-{z[ok].max():.0f} m, mar {100 * (~ok).mean():.1f} %")
