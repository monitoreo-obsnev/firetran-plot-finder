"""Sentinel-2 L2A (COG del catálogo Earth Search, AWS): escenas del periodo y caché por fecha de EVI, NDWI y albedo.

  - Escenas con nubosidad < `nubosidad_max_escena` %; con escenas duplicadas (reprocesado de ESA 2018-2021) se prefiere
    la reprocesada (boa_offset_applied=True). Reflectancia = DN · 0,0001, sin offset (comprobado: NIR del agua ≈ 0).
  - Por fecha: teselas mosaicadas; válidos = SCL en `scl_validas` y a más de `margen_nubes_m` de nubes y sombras
    (`scl_nubes`); la fecha se descarta si quedan menos de `fraccion_valida_min` de píxeles válidos.
  - EVI = 2,5·(B08 − B04) / (B08 + 6·B04 − 7,5·B02 + 1) (fuera de [-1, 1], sin dato); NDWI de Gao = (B8A − B11) / (B8A +
    B11); albedo de onda corta de Liang (2001) con los coeficientes para Sentinel-2: 0,356·B2 + 0,130·B4 + 0,373·B8 +
    0,085·B11 + 0,072·B12 - 0,0018. Bandas de 20 m: bilineal a 10 m.
  - Cada fecha se guarda en la caché (.npz): se puede cortar y reanudar, y otra ejecución con la misma zona y periodo
    no vuelve a descargar.
También se calcula aquí la variable de referencia NDWI = mediana del NDWI de todas las fechas válidas."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from osgeo import gdal
from scipy import ndimage as nd

from .util import log, stac_search, warp_rej, write_tif

BANDAS = ("scl", "blue", "red", "nir", "nir08", "swir16", "swir22")


def escenas(p):
    s = p.c["sentinel2"]
    bbox = s["bbox_busqueda_lonlat"] or p.rej.bbox_lonlat()
    feats = []
    for y in p.anios:                               # búsqueda por años (límite de resultados del STAC)
        feats += stac_search(bbox, max(p.t0, f"{y}-01-01"), min(p.t1, f"{y}-12-31"), s["nubosidad_max_escena"])
    days, sin_cog = {}, 0
    for f in feats:
        if not all(f["assets"][k]["href"].startswith("https") for k in BANDAS):
            sin_cog += 1                            # escenas antiguas solo en JP2 del bucket de pago
            continue
        d = f["properties"]["datetime"][:10]
        tile = f["id"].split("_")[1]
        cur = days.setdefault(d, {}).get(tile)
        if cur is None or (f["properties"].get("earthsearch:boa_offset_applied")
                           and not cur["properties"].get("earthsearch:boa_offset_applied")):
            days[d][tile] = f
    log(len(days), "fechas candidatas;", sin_cog, "escenas sin COG público descartadas")
    return days


def calc_evi(b2, red, nir):
    with np.errstate(invalid="ignore", divide="ignore"):
        evi = 2.5 * (nir - red) / (nir + 6 * red - 7.5 * b2 + 1)
    evi[(evi < -1) | (evi > 1)] = np.nan
    return evi


def valido(z):
    """Píxeles sin nubes de la fecha (las cachés antiguas no lo guardaban: sale del primer índice guardado)."""
    return z["valido"] if "valido" in z else np.isfinite(z["ndvi"])


def descargar(p):
    s, rej = p.c["sentinel2"], p.rej
    r10 = "near" if rej.res == 10 else "average"
    r20 = "bilinear" if rej.res == 10 else "near"
    days = escenas(p)

    def rd(href, resample):
        for k in range(6):
            try:
                return warp_rej(href, rej, resample, src_nodata=0)
            except Exception as e:
                log("   reintento", k, str(e)[:120])
                gdal.VSICurlClearCache()             # que no reutilice un trozo mal descargado
                time.sleep(15 * (k + 1))
        raise RuntimeError(href)

    def mosaic(items, key, resample="near"):
        out = np.full((rej.ny, rej.nx), np.nan, "float32")
        for f in items:
            a = rd(f["assets"][key]["href"], resample)
            if key != "scl":
                a = a * 1e-4
            out = np.where(np.isnan(out), a, out)
        return out

    def procesa(d):
        fn = os.path.join(p.cache, f"{d}.npz")
        if os.path.exists(fn):
            z = np.load(fn)
            if "vacia" in z or "evi" in z:
                return d, "caché"
        items = list(days[d].values())
        scl = mosaic(items, "scl")
        nube = np.isin(scl, s["scl_nubes"])
        ok = np.isin(scl, s["scl_validas"]) & ~nd.binary_dilation(nube, iterations=max(1, s["margen_nubes_m"] // rej.res))
        frac = ok.mean()
        if frac < s["fraccion_valida_min"]:
            np.savez(fn, vacia=True)
            return d, f"descartada (válidos {frac:.2f})"
        b2, red, nir = mosaic(items, "blue", r10), mosaic(items, "red", r10), mosaic(items, "nir", r10)
        n8a, sw1, sw2 = mosaic(items, "nir08", r20), mosaic(items, "swir16", r20), mosaic(items, "swir22", r20)
        evi = calc_evi(b2, red, nir)
        with np.errstate(invalid="ignore", divide="ignore"):
            ndwi = (n8a - sw1) / (n8a + sw1)
        alb = 0.356 * b2 + 0.130 * red + 0.373 * nir + 0.085 * sw1 + 0.072 * sw2 - 0.0018
        alb[(alb <= 0) | (alb >= 1)] = np.nan
        for a in (evi, ndwi, alb):
            a[~ok] = np.nan
        np.savez_compressed(fn, valido=ok, evi=evi.astype("float16"), ndwi=ndwi.astype("float16"),
                            albedo=alb.astype("float16"))
        return d, f"válidos {frac:.2f}  EVI med {np.nanmedian(evi):.3f}  albedo med {np.nanmedian(alb):.3f}"

    def procesa_seguro(d):
        try:
            return procesa(d)
        except Exception as e:
            return d, f"ERROR, se omite: {str(e)[:100]}"

    pendientes = sorted(days)
    for vuelta in range(3):                         # las fechas que fallan (cortes de red) se repiten al final
        fallidas = []
        with ThreadPoolExecutor(int(s["hilos"])) as ex:
            for d, msg in ex.map(procesa_seguro, pendientes):
                log(d, msg)
                if msg.startswith("ERROR"):
                    fallidas.append(d)
        if not fallidas:
            break
        log(f"{len(fallidas)} fechas con error; se vuelven a intentar")
        gdal.VSICurlClearCache()
        time.sleep(60)
        pendientes = fallidas
    else:
        log(f"AVISO: {len(fallidas)} fechas no se han podido leer ({', '.join(fallidas)}). Los EFAs se calculan sin "
            "ellas; para recuperarlas, vuelve a ejecutar «sentinel2,efas,salidas» más tarde (solo descarga las que faltan)")

    fechas = [d for d in sorted(days) if os.path.exists(os.path.join(p.cache, f"{d}.npz"))
              and "evi" in np.load(os.path.join(p.cache, f"{d}.npz"))]
    sol = {d: (float(np.mean([f["properties"]["view:sun_azimuth"] for f in days[d].values()])),
               float(np.mean([f["properties"]["view:sun_elevation"] for f in days[d].values()]))) for d in fechas}
    with open(p.trabajo("fechas_sentinel2.json"), "w") as f:
        json.dump(sol, f, indent=0)
    with open(p.trabajo("fechas_sentinel2.txt"), "w") as f:
        f.write("\n".join(fechas) + "\n")

    # NDWI de referencia: mediana de todas las fechas válidas
    W = np.empty((len(fechas), rej.ny, rej.nx), "float16")
    for i, d in enumerate(fechas):
        W[i] = np.load(os.path.join(p.cache, f"{d}.npz"))["ndwi"]
    med = np.full((rej.ny, rej.nx), np.nan, "float32")
    nobs = med.copy()
    for r0 in range(0, rej.ny, 64):
        w = W[:, r0:r0 + 64].astype("float32")
        with np.errstate(all="ignore"):
            med[r0:r0 + 64] = np.nanmedian(w, axis=0)
        nobs[r0:r0 + 64] = np.isfinite(w).sum(0)
    med[nobs < 5] = np.nan
    del W
    write_tif(p.trabajo("ndwi_mediana.tif"), med, rej, desc=f"NDWI Gao (B8A-B11)/(B8A+B11) mediana {p.t0} a {p.t1}")
    write_tif(p.trabajo("qa_n_observaciones.tif"), nobs, rej, desc=f"nº de observaciones Sentinel-2 válidas {p.t0} a {p.t1}")
    log(f"{len(fechas)} fechas usadas; obs./píxel: mín {nobs.min():.0f}, mediana {np.median(nobs):.0f}")
