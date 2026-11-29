"""Máscara de agua, urbano y cultivos (1 = excluido) en la rejilla de trabajo. Un píxel entra en la máscara si su
centro cae dentro de alguno de estos polígonos (las líneas de DERA se ensanchan `buffer_m` m):
  - ESA WorldCover 2021 v200 (10 m), clases `worldcover_clases` (40 cultivos, 50 urbano, 80 agua);
  - polígonos de OpenStreetMap (`osm`, opcional: un vector ya descargado);
  - SIOSE Andalucía 2020 (REDIAM, 1:10.000): polígonos que cumplen alguna de las reglas `siose.excluir` (filtros SQL
    sobre cod_os, os_cod_n1..n4 y pct_*). Se descarga por provincias (`siose.provincias`, ~0,4-0,9 GB cada una) o se
    usan archivos locales (`siose.archivos`);
  - DERA (IECA) por WFS de IDEAndalucía o desde un archivo local (`archivo`): por defecto embalses, masas de agua tipo
    embalse o lago, carreteras y caminos con firme de tratamiento superficial.
SIOSE Andalucía y DERA solo cubren Andalucía."""
import math
import os
import time
import urllib.request

import numpy as np
from osgeo import gdal, ogr

from .util import log, rasterizar, warp_rej, write_byte

WC = ("/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
      "ESA_WorldCover_10m_2021_v200_{t}_Map.tif")
SIOSE = ("https://portalrediam.cica.es/repositorio/01_CARACTERIZACION_TERRITORIO/06_USOS_COBERTURAS/06_SIOSE/"
         "SioseA20_OS_Detalle_2024_01/InfGeografica/InfVectorial/Gpkg/SIOSEA_2020_OS_{p}.gpkg")
WFS = "WFS:https://www.ideandalucia.es/services/{}/wfs?"


def teselas_worldcover(lon0, lat0, lon1, lat1):
    out = []
    for la in range(math.floor(lat0 / 3) * 3, math.floor(lat1 / 3) * 3 + 1, 3):
        for lo in range(math.floor(lon0 / 3) * 3, math.floor(lon1 / 3) * 3 + 1, 3):
            u = WC.format(t=f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}")
            if gdal.VSIStatL(u) is not None:
                out.append(u)
    return out


def descarga(url, dest):
    """Descarga reanudable (si se corta, vuelve a empezar donde iba)."""
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        total = int(urllib.request.urlopen(req, timeout=60).headers["Content-Length"])
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{url}: {e}. Descárgalo del portal de REDIAM y pon la ruta en mascara.siose.archivos")
    for intento in range(30):
        hecho = os.path.getsize(dest) if os.path.exists(dest) else 0
        if hecho >= total:
            return dest
        if intento == 0:
            log(f"descargando {os.path.basename(dest)} ({total / 1e6:.0f} MB) en {os.path.dirname(dest)}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={hecho}-"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "ab") as f:
                while True:
                    b = r.read(4 << 20)
                    if not b:
                        break
                    f.write(b)
        except Exception as e:
            log("   corte, se reanuda:", str(e)[:100])
            time.sleep(10)
    raise RuntimeError(f"no se ha podido descargar {url}")


def siose_zona(p):
    """SIOSE de las provincias/archivos indicados, recortado a la zona y en la proyección de la rejilla."""
    s = p.c["mascara"]["siose"]
    fuentes = [p.ruta_rel(a) for a in s["archivos"]]
    os.makedirs(p.descargas, exist_ok=True)
    for prov in s["provincias"]:
        fuentes.append(descarga(SIOSE.format(p=int(prov)), os.path.join(p.descargas, f"SIOSEA_2020_OS_{int(prov)}.gpkg")))
    if not fuentes:
        return None
    dest = p.trabajo("siose_zona.gpkg")
    if os.path.exists(dest):
        os.remove(dest)
    B = p.rej.bounds
    for i, src in enumerate(fuentes):
        gdal.VectorTranslate(dest, src, format="GPKG", dstSRS=f"EPSG:{p.epsg}", spatFilter=B, spatSRS=f"EPSG:{p.epsg}",
                             clipDst=B, layerName="siose", geometryType="PROMOTE_TO_MULTI",
                             accessMode="append" if i else None)
    ds = ogr.Open(dest)
    lyr = ds.GetLayer(0)
    log(f"SIOSE en la zona: {lyr.GetFeatureCount()} polígonos de {len(fuentes)} archivo(s)")
    return dest


def dera_zona(p, capa):
    """Capa DERA recortada a la zona (archivo local o WFS; lo descargado se guarda en trabajo/ y se reutiliza).
    Devuelve None si la capa no tiene nada en la zona."""
    if capa.get("archivo"):
        return p.ruta_rel(capa["archivo"])
    srv, nom = capa["capa"].split(":")
    dest = p.trabajo(f"DERA_{nom}.gpkg")
    vacia = dest + ".vacia"
    if os.path.exists(vacia):
        return None
    if not os.path.exists(dest):
        gdal.SetConfigOption("OGR_WFS_PAGING_ALLOWED", "ON")
        gdal.SetConfigOption("OGR_WFS_PAGE_SIZE", "5000")
        tmp = p.trabajo(f"DERA_{nom}_descargando.gpkg")
        for k in range(5):
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
                gdal.VectorTranslate(tmp, WFS.format(srv) + f"TYPENAME={capa['capa']}", layers=[capa["capa"]],
                                     format="GPKG", dstSRS=f"EPSG:{p.epsg}", spatFilter=p.rej.bounds,
                                     spatSRS=f"EPSG:{p.epsg}", clipDst=p.rej.bounds, layerName=nom,
                                     options=["-nlt", "CONVERT_TO_LINEAR", "-nlt", "PROMOTE_TO_MULTI"])
                if os.path.exists(tmp):
                    os.replace(tmp, dest)
                break
            except Exception as e:
                log(f"   reintento WFS {nom}", k, str(e)[:120])
                time.sleep(20 * (k + 1))
        else:
            raise RuntimeError(f"el WFS de IDEAndalucía no responde para {capa['capa']}: vuelve a intentarlo más tarde "
                               "o pon la capa descargada en «archivo»")
        ds = ogr.Open(dest) if os.path.exists(dest) else None
        n = ds.GetLayer(0).GetFeatureCount() if ds is not None and ds.GetLayerCount() else 0
        ds = None
        log(f"DERA {nom}: {n} entidades en la zona (WFS)")
        if not n:
            open(vacia, "w").close()
            return None
    return dest


def calcular(p):
    m, rej = p.c["mascara"], p.rej
    partes = []
    if m["worldcover_clases"]:
        t = teselas_worldcover(*rej.bbox_lonlat())
        partes.append(("WorldCover " + "/".join(str(c) for c in m["worldcover_clases"]),
                       np.isin(warp_rej(t, rej, "near"), m["worldcover_clases"])))
    if m["osm"]:
        partes.append(("OpenStreetMap", rasterizar(p.ruta_rel(m["osm"]), rej)))
    siose = siose_zona(p)
    if siose:
        for k, w in m["siose"]["excluir"].items():
            if w:
                partes.append((f"SIOSE {k}", rasterizar(siose, rej, w)))
    for capa in m["dera"]:
        path = dera_zona(p, capa)
        partes.append((f"DERA {capa['nombre']}" + (f" ±{capa['buffer_m']} m" if capa.get("buffer_m") else ""),
                       rasterizar(path, rej, capa.get("filtro"), capa.get("buffer_m") or 0) if path
                       else np.zeros((rej.ny, rej.nx), bool)))
    mascara = np.zeros((rej.ny, rej.nx), bool)
    contorno = rasterizar(p.ruta_rel(p.c["zona"]["contorno"]), rej) if p.c["zona"]["contorno"] else None
    for nombre, a in partes:
        nuevas = a & ~mascara
        mascara |= a
        log(f"  {nombre}: {rej.ha(a):,.0f} ha ({rej.ha(nuevas):,.0f} nuevas)"
            + (f", en el contorno {rej.ha(a & contorno):,.0f}" if contorno is not None else ""))
    log(f"Máscara: {rej.ha(mascara):,.0f} ha excluidas de {rej.ha(np.ones_like(mascara)):,.0f} ({100 * mascara.mean():.1f} %)"
        + (f"; dentro del contorno {rej.ha(mascara & contorno):,.0f} de {rej.ha(contorno):,.0f} ha"
           if contorno is not None else ""))
    write_byte(p.trabajo("mascara.tif"), mascara, rej,
               "1 = excluido (" + "; ".join(n for n, _ in partes) + ")")
