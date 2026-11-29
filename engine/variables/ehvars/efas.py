"""Atributos funcionales (EFAs) de EVI, NDWI y albedo con las fechas de Sentinel-2 de la caché.

Para cada variable y cada año del periodo:
  0. Iluminación: en cada fecha y píxel se descarta la observación si el sol de esa pasada llega muy rasante a la ladera
     (cos i < `cos_i_min`) o el relieve de alrededor la tapa (sombra proyectada). En esas condiciones el rojo cae a ~0,
     los índices de vegetación de invierno se inflan en vegetación densa y el albedo se hunde. Una ventana sin dato en
     la que ninguna fecha podía verse bien iluminada en ese píxel es un "hueco por iluminación".
  1. Composición de 16 días (como MOD13Q1): mediana de las fechas válidas de cada ventana DOY 1-16, 17-32, ..., 353-fin
     (23 por año). Los huecos se rellenan por interpolación lineal en el tiempo entre las ventanas válidas vecinas si
     tienen como mucho `hueco_max_nubes` ventanas sin dato por nubes; las ventanas con hueco por iluminación no cuentan
     para ese límite.
  2. Con los años que tienen >= `ventanas_min` de las 23 ventanas:
       media = media de las 23 ventanas;  SD = desviación estándar de las 23 ventanas;  sCV = SD / media;
       DMAX  = DOY central de la ventana del máximo (8, 24, ..., 360), sin contar las ventanas rellenadas por iluminación.
     DMAX censurado: la ventana del máximo linda con un hueco por iluminación (también entre años) o algún valor
     rellenado en ese hueco llega al máximo menos `tol_censura` de la amplitud del año.
  3. Resumen de los años válidos (>= `anios_min`): media de las medias, de las SD y de los sCV, y media CIRCULAR de los
     DMAX (ángulo = 2π·DOY/365,25), con la longitud del vector medio R (0-1), el nº de años y el nº de años censurados.
Resultado sin máscara en trabajo/efas_sin_mascara.npz (la máscara se aplica en salidas.py)."""
import datetime
import json
import os
import warnings

import numpy as np

from .iluminacion import Iluminacion
from .util import log

NV = 23                                           # ventanas de 16 días por año
CENTRO = np.array([16 * k + 8 for k in range(NV)])


def circ_media(doys, valid):
    ang = 2 * np.pi * doys / 365.25
    s = np.where(valid, np.sin(ang), 0).sum(0)
    co = np.where(valid, np.cos(ang), 0).sum(0)
    n = valid.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        R = np.hypot(s, co) / n
        doy = (np.degrees(np.arctan2(s, co)) % 360) * 365.25 / 360
    doy = np.where(doy < 0.5, 365.25, doy)
    return doy, R, n


def calcular(p):
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    e, rej = p.c["efas"], p.rej
    NX, NY = rej.nx, rej.ny
    VARS = list(e["variables"])
    ANIOS = p.anios
    NT = len(ANIOS) * NV
    with open(p.trabajo("fechas_sentinel2.json")) as f:
        sol = {d: tuple(v) for d, v in json.load(f).items()}
    fechas = sorted(sol)

    ventana = {}
    for d in fechas:
        dt = datetime.date.fromisoformat(d)
        ventana.setdefault((dt.year, min((dt.timetuple().tm_yday - 1) // 16, NV - 1)), []).append(d)
    log(f"{len(fechas)} fechas; fechas por ventana y año:")
    for y in ANIOS:
        log(f"  {y}: " + " ".join(str(len(ventana.get((y, k), []))) for k in range(NV)))

    il = Iluminacion(p, e["distancia_sombra_m"])
    cmin = float(e["cos_i_min"])
    if e["sombra_proyectada"]:
        mal_fecha = lambda az, el: (il.cos_i(az, el) < cmin) | il.sombra_proyectada(az, el)
    else:
        mal_fecha = lambda az, el: il.cos_i(az, el) < cmin
    # sol medio de cada ventana (para las ventanas de un año sin ninguna fecha)
    sol_k = {}
    for d in fechas:
        sol_k.setdefault(min((datetime.date.fromisoformat(d).timetuple().tm_yday - 1) // 16, NV - 1), []).append(sol[d])

    comp = {v: np.full((NT, NY, NX), np.nan, "float16") for v in VARS}
    hueco_ilum = np.zeros((NT, NY, NX), bool)
    descartadas = 0
    for i, y in enumerate(ANIOS):
        for k in range(NV):
            ds = ventana.get((y, k), [])
            if not ds:
                if k in sol_k:
                    hueco_ilum[i * NV + k] = mal_fecha(*np.mean(sol_k[k], 0))
                continue
            st = {v: [] for v in VARS}
            siempre_mal = np.ones((NY, NX), bool)
            for d in ds:
                z = np.load(os.path.join(p.cache, f"{d}.npz"))
                mal = mal_fecha(*sol[d])
                siempre_mal &= mal
                descartadas += ((z["valido"] if "valido" in z else np.isfinite(z["ndvi"])) & mal).sum()
                for v in VARS:
                    a = z[v].astype("float32")
                    a[mal] = np.nan
                    st[v].append(a)
            for v in VARS:
                s = np.stack(st[v])
                comp[v][i * NV + k] = np.nanmedian(s, axis=0) if len(ds) > 1 else s[0]
            hueco_ilum[i * NV + k] = siempre_mal
    log(f"observaciones descartadas por iluminación: {descartadas:,} "
        f"({100 * descartadas / (len(fechas) * NX * NY):.2f} % de los píxeles-fecha)")

    def rellena(c, ilum):
        """Interpolación lineal en el tiempo (en el sitio, por bloques de filas). Devuelve dónde ha rellenado huecos
        por iluminación (para no usarlos en el DMAX)."""
        t = np.arange(NT)[:, None, None]
        relleno_ilum = np.zeros(c.shape, bool)
        for r0 in range(0, NY, 128):
            a = c[:, r0:r0 + 128].astype("float32")
            il_ = ilum[:, r0:r0 + 128]
            val = np.isfinite(a)
            prev = np.maximum.accumulate(np.where(val, t, -1), axis=0)
            nxt = np.minimum.accumulate(np.where(val, t, NT)[::-1], axis=0)[::-1]
            ip, inx = np.clip(prev, 0, NT - 1), np.clip(nxt, 0, NT - 1)
            nub = np.cumsum(~val & ~il_, axis=0)                     # huecos por nubes acumulados
            nub_hueco = np.take_along_axis(nub, inx, 0) - np.take_along_axis(nub, ip, 0)
            hueco = ~val & (prev >= 0) & (nxt < NT) & (nub_hueco <= int(e["hueco_max_nubes"]))
            a0 = np.take_along_axis(a, ip, 0)
            a1 = np.take_along_axis(a, inx, 0)
            w = (t - prev) / np.maximum(nxt - prev, 1)
            a[hueco] = (a0 + w * (a1 - a0))[hueco]
            c[:, r0:r0 + 128] = a.astype("float16")
            relleno_ilum[:, r0:r0 + 128] = hueco & il_
        return relleno_ilum

    out = {"nilum": hueco_ilum.sum(0).astype("float32")}
    for v in VARS:
        huecos0 = np.isnan(comp[v]).mean()
        relleno_ilum = rellena(comp[v], hueco_ilum)
        log(f"{v}: ventanas sin dato {100 * huecos0:.1f} % -> {100 * np.isnan(comp[v]).mean():.1f} % tras rellenar "
            f"(de ellas por iluminación {100 * relleno_ilum.mean():.1f} % del total)")
        medias, sds, scvs, dmaxs, oks, cens = [], [], [], [], [], []
        for i, y in enumerate(ANIOS):
            a = comp[v][i * NV:(i + 1) * NV].astype("float32")
            ok = np.isfinite(a).sum(0) >= int(e["ventanas_min"])
            m = np.nanmean(a, axis=0)
            sd = np.nanstd(a, axis=0)
            ri = relleno_ilum[i * NV:(i + 1) * NV]
            a_max = np.where(np.isfinite(a) & ~ri, a, -np.inf)
            kmax = np.argmax(a_max, axis=0)
            M = np.take_along_axis(a_max, kmax[None], 0)[0]
            umbral = M - float(e["tol_censura"]) * (M - np.nanmin(a, axis=0))
            cerca = (np.where(ri, a, -np.inf) >= umbral[None]).any(0)
            g = i * NV + kmax
            linda = ((g > 0) & np.take_along_axis(hueco_ilum, np.maximum(g - 1, 0)[None], 0)[0]) | \
                    ((g < NT - 1) & np.take_along_axis(hueco_ilum, np.minimum(g + 1, NT - 1)[None], 0)[0])
            medias.append(np.where(ok, m, np.nan))
            sds.append(np.where(ok, sd, np.nan))
            scvs.append(np.where(ok, sd / m, np.nan))
            dmaxs.append(CENTRO[kmax].astype("float32"))
            oks.append(ok)
            cens.append(ok & np.isfinite(M) & (cerca | linda))
            log(f"  {v} {y}: píxeles con año válido {100 * ok.mean():.1f} %, DMAX censurado {100 * cens[-1].mean():.1f} %")
        oks, cens = np.stack(oks), np.stack(cens)
        doy, R, n = circ_media(np.stack(dmaxs), oks)
        bueno = n >= int(e["anios_min"])
        out.update({f"{v}_media": np.where(bueno, np.nanmean(np.stack(medias), 0), np.nan),
                    f"{v}_sd": np.where(bueno, np.nanmean(np.stack(sds), 0), np.nan),
                    f"{v}_scv": np.where(bueno, np.nanmean(np.stack(scvs), 0), np.nan),
                    f"{v}_dmax": np.where(bueno, doy, np.nan).astype("float32"),
                    f"{v}_R": np.where(bueno, R, np.nan).astype("float32"),
                    f"{v}_n": n.astype("float32"),
                    f"{v}_ncens": np.where(bueno, cens.sum(0), np.nan).astype("float32")})
        del comp[v]
    np.savez_compressed(p.trabajo("efas_sin_mascara.npz"), **out)
