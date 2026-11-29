"""Utilidades comunes: lectura y escritura de rásters, búsqueda STAC, vectores y registro."""
import json
import os
import time
import urllib.request

import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions()
for _k, _v in {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
               "GDAL_HTTP_MAX_RETRY": "5", "GDAL_HTTP_RETRY_DELAY": "3", "AWS_NO_SIGN_REQUEST": "YES",
               "VSI_CACHE": "TRUE", "GDAL_CACHEMAX": "1024"}.items():
    gdal.SetConfigOption(_k, _v)

NODATA = -9999.0
STAC = "https://earth-search.aws.element84.com/v1/search"
_REGISTRO = None


def registro(ruta):
    """A partir de aquí, log() escribe también en `ruta`."""
    global _REGISTRO
    _REGISTRO = ruta


def log(*a):
    txt = " ".join(str(x) for x in a)
    print(txt, flush=True)
    if _REGISTRO:
        with open(_REGISTRO, "a", encoding="utf-8") as f:
            f.write(txt + "\n")


def wkt(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(int(epsg))
    return s.ExportToWkt()


def warp(src, bounds, res, resample="near", epsg=32630, src_nodata=None, dtype=gdal.GDT_Float32):
    """Lee `src` (ruta, url o lista) remuestreado al recuadro y resolución dados. Devuelve float32 (NaN = sin dato)."""
    srcs = src if isinstance(src, list) else [src]
    srcs = ["/vsicurl/" + s if s.startswith("http") else s for s in srcs]
    ds = gdal.Warp("", srcs, format="MEM", dstSRS=f"EPSG:{epsg}", outputBounds=bounds, xRes=res, yRes=res,
                   resampleAlg=resample, outputType=dtype, srcNodata=src_nodata, dstNodata=np.nan, multithread=True)
    return ds.GetRasterBand(1).ReadAsArray().astype("float32")


def warp_rej(src, rej, resample="near", src_nodata=None):
    return warp(src, rej.bounds, rej.res, resample, rej.epsg, src_nodata)


def leer(path):
    """GeoTIFF de una banda -> float32 con NaN en el sin dato."""
    ds = gdal.Open(path)
    b = ds.GetRasterBand(1)
    a = b.ReadAsArray().astype("float32")
    nd = b.GetNoDataValue()
    if nd is not None:
        a[a == nd] = np.nan
    return a


def stac_search(bbox_ll, t0, t1, max_cloud=60):
    body = {"collections": ["sentinel-2-l2a"], "bbox": list(bbox_ll), "datetime": f"{t0}T00:00:00Z/{t1}T23:59:59Z",
            "limit": 500, "query": {"eo:cloud_cover": {"lt": max_cloud}}}
    for k in range(6):
        try:
            req = urllib.request.Request(STAC, json.dumps(body).encode(), {"Content-Type": "application/json"})
            feats = json.load(urllib.request.urlopen(req, timeout=120))["features"]
            return sorted(feats, key=lambda f: f["properties"]["datetime"])
        except Exception as e:
            log("   reintento STAC", k, str(e)[:120])
            time.sleep(15 * (k + 1))
    raise RuntimeError("STAC de Earth Search sin respuesta")


def _gtiff(path, rej, nb, dtype=gdal.GDT_Float32):
    opts = ["COMPRESS=DEFLATE", "TILED=YES", "BIGTIFF=IF_SAFER"] + (["PREDICTOR=3"] if dtype == gdal.GDT_Float32 else [])
    if nb > 1:
        opts.append("INTERLEAVE=BAND")
    ds = gdal.GetDriverByName("GTiff").Create(path, rej.nx, rej.ny, nb, dtype, opts)
    ds.SetGeoTransform(rej.gt)
    ds.SetProjection(wkt(rej.epsg))
    return ds


def write_tif(path, arr, rej, desc=None, nodata=NODATA):
    ds = _gtiff(path, rej, 1)
    b = ds.GetRasterBand(1)
    b.WriteArray(np.where(np.isfinite(arr), arr, nodata).astype("float32"))
    b.SetNoDataValue(nodata)
    if desc:
        b.SetDescription(desc)
    b.ComputeStatistics(False)
    ds = None


def write_multi(path, arrs, descs, rej, nodata=NODATA, stats=True):
    ds = _gtiff(path, rej, len(arrs))
    for i, (a, d) in enumerate(zip(arrs, descs), 1):
        b = ds.GetRasterBand(i)
        b.WriteArray(np.nan_to_num(a, nan=nodata))
        b.SetNoDataValue(nodata)
        b.SetDescription(d)
        if stats:
            b.ComputeStatistics(False)
    ds = None


def write_byte(path, arr, rej, desc=None):
    ds = _gtiff(path, rej, 1, gdal.GDT_Byte)
    ds.GetRasterBand(1).WriteArray(arr.astype("uint8"))
    if desc:
        ds.GetRasterBand(1).SetDescription(desc)
    ds = None


def abrir_vector(path):
    """Ruta a un vector; los .zip se abren por dentro (primer .shp o .gpkg que contengan)."""
    if path.lower().endswith(".zip"):
        base = "/vsizip/" + os.path.abspath(path).replace("\\", "/")
        dentro = [f for f in gdal.ReadDirRecursive(base) or [] if f.lower().endswith((".shp", ".gpkg"))]
        assert dentro, f"{path}: no hay ningún .shp ni .gpkg dentro"
        return f"{base}/{dentro[0]}"
    return path


def rasterizar(path, rej, where=None, buf=0):
    """Polígonos (o líneas ensanchadas `buf` m) a la rejilla: True si el centro del píxel cae dentro. El vector se pasa
    antes a la proyección de la rejilla."""
    vsi = f"/vsimem/rasterizar_{abs(hash((path, where, buf)))}.gpkg"
    gdal.VectorTranslate(vsi, abrir_vector(path), dstSRS=f"EPSG:{rej.epsg}", format="GPKG", where=where,
                         options=["-nlt", "PROMOTE_TO_MULTI"])
    mem = gdal.GetDriverByName("MEM").Create("", rej.nx, rej.ny, 1, gdal.GDT_Byte)
    mem.SetGeoTransform(rej.gt)
    mem.SetProjection(wkt(rej.epsg))
    src = ogr.Open(vsi)
    lyr = src.GetLayer(0)
    tmp = None
    if buf:
        tmp = ogr.GetDriverByName("MEM").CreateDataSource("")
        tl = tmp.CreateLayer("buf", lyr.GetSpatialRef())
        for f in lyr:
            o = ogr.Feature(tl.GetLayerDefn())
            o.SetGeometry(f.GetGeometryRef().Buffer(buf))
            tl.CreateFeature(o)
        lyr = tl
    gdal.RasterizeLayer(mem, [1], lyr, burn_values=[1])
    out = mem.ReadAsArray().astype(bool)
    src = tmp = None
    gdal.Unlink(vsi)
    return out


def anillos(path, epsg):
    """Contornos exteriores de los polígonos de `path` en la proyección `epsg` (para dibujarlos en las vistas)."""
    if not path:
        return []
    vsi = "/vsimem/contorno.gpkg"
    gdal.VectorTranslate(vsi, abrir_vector(path), dstSRS=f"EPSG:{epsg}", format="GPKG")
    ds = ogr.Open(vsi)
    out = []
    for f in ds.GetLayer(0):
        g = f.GetGeometryRef()
        partes = [g] if g.GetGeometryType() in (ogr.wkbPolygon, ogr.wkbPolygon25D) else \
            [g.GetGeometryRef(i) for i in range(g.GetGeometryCount())]
        for p in partes:
            if p.GetGeometryCount():
                out.append(np.array(p.GetGeometryRef(0).GetPoints())[:, :2])
    ds = None
    gdal.Unlink(vsi)
    return out
