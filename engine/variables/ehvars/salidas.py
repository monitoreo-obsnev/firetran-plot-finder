"""Productos finales con la máscara aplicada (en los píxeles excluidos, sin dato = -9999):

  <salida>/<res>m_<periodo>_<máscara>/        variables de referencia (cada una suelta + multibanda + máscara + vista)
  <salida>/<res>m_EFAs_S2_<periodo>_<máscara>/ EFAs (media, SD, sCV, DMAX y capas de control) + temperatura + vista
Los nombres son los mismos que los de los productos de Los Guájares, con el prefijo `nombre`."""
import os
import shutil

import numpy as np
from osgeo import gdal

from .util import NODATA, anillos, leer, log, write_byte, write_multi, write_tif

# variable: (nº de banda en las carpetas de eHabitat+, nombre, etiqueta, paleta, archivo de trabajo)
REF = {"ndwi": (3, "NDWI_Gao_mediana_S2_{per}", "NDWI (Gao)", "BrBG", "ndwi_mediana.tif"),
       "pendiente": (4, "Pendiente_grados_CopernicusDEM", "Pendiente (°)", "magma", "pendiente.tif"),
       "temp_media": (5, "TempMediaAnual_gradosC_CHELSA1981-2010", "Temp. media anual (°C)", "RdYlBu_r", "temp_media.tif"),
       "precip_anual": (6, "PrecipAnual_mm_CHELSA1981-2010", "Precipitación anual (mm)", "Blues", "precip_anual.tif"),
       "twi": (7, "TWI_CopernicusDEM", "TWI = ln(a / tan β)", "GnBu", "twi.tif")}
NOMBRE = {"evi": "EVI", "ndwi": "NDWI", "albedo": "Albedo"}
FIN_MES = np.cumsum([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])


def _mascara(p):
    f = p.trabajo("mascara.tif")
    if p.c["mascara"]["aplicar"]:
        assert os.path.exists(f), "falta trabajo/mascara.tif: ejecuta antes el paso «mascara»"
        return gdal.Open(f).ReadAsArray().astype(bool)
    return np.zeros((p.rej.ny, p.rej.nx), bool)


def _nombre_mascara(p):
    return f"{p.nombre}_mascara_agua_urbano_cultivos{p.masc.replace('sinAguaUrbanoCultivos', '').replace('-', '_', 1)}_{p.res}m.tif"


def _vista(p, paneles, ncol, figsize, titulo, out, nota=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rings = anillos(p.ruta_rel(p.c["zona"]["contorno"]) if p.c["zona"]["contorno"] else None, p.epsg)
    B = p.rej.bounds
    ext = (B[0], B[2], B[1], B[3])
    nfil = -(-len(paneles) // ncol)
    fig, axs = plt.subplots(nfil, ncol, figsize=figsize, constrained_layout=True, squeeze=False)
    for ax in axs.ravel()[len(paneles):]:
        ax.axis("off")
    for ax, panel in zip(axs.ravel(), paneles):
        if isinstance(panel, str):
            ax.text(0.5, 0.5, panel, ha="center", va="center", fontsize=11, color="0.4", transform=ax.transAxes)
            ax.axis("off")
            continue
        a, lab, cm, lim = panel
        lo, hi = lim if lim else np.nanpercentile(a, [2, 98])
        cmap = plt.get_cmap(cm).copy()
        cmap.set_bad("#bdbdbd")
        im = ax.imshow(np.ma.masked_invalid(a), extent=ext, cmap=cmap, vmin=lo, vmax=hi, interpolation="nearest")
        for r in rings:
            ax.plot(r[:, 0], r[:, 1], color="k", lw=0.5)
        ax.set_title(lab, fontsize=11)
        ax.set_xticks([])
        ax.set_yticks([])
        cb = fig.colorbar(im, ax=ax, shrink=0.8)
        if cm == "hsv":
            cb.set_ticks([1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335])
            cb.set_ticklabels(["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"])
    fig.suptitle(titulo + " · en gris: máscara" + (" · línea negra: contorno" if rings else "") + nota, fontsize=12)
    fig.savefig(out, dpi=110)
    plt.close(fig)


def referencia(p, mascara):
    D = p.dir_ref
    os.makedirs(D, exist_ok=True)
    vars_ = [v for v in p.c["referencia"]["variables"] if os.path.exists(p.trabajo(REF[v][4]))]
    faltan = set(p.c["referencia"]["variables"]) - set(vars_)
    if faltan:
        log("AVISO: no se han calculado", ", ".join(sorted(faltan)), "(no van en la carpeta de referencia)")
    arrs, nombres = [], []
    for v in vars_:
        i, nom, _, _, fn = REF[v]
        nom = nom.format(per=p.per)
        a = leer(p.trabajo(fn))
        a[mascara] = np.nan
        write_tif(os.path.join(D, f"{p.nombre}_{i}_{nom}_{p.masc}_{p.res}m.tif"), a, p.rej, desc=f"{nom} ({p.masc})")
        log(f"{i} {v:13s} mín {np.nanmin(a):8.3f}  mediana {np.nanmedian(a):8.3f}  máx {np.nanmax(a):8.3f}  "
            f"sin dato {np.isnan(a).mean() * 100:.2f} %")
        arrs.append(a)
        nombres.append(nom)
    write_multi(os.path.join(D, f"{p.nombre}_{len(vars_)}variables_multibanda_S2_{p.per}_{p.masc}_{p.res}m.tif"),
                arrs, nombres, p.rej)
    if p.c["mascara"]["aplicar"]:
        ds = gdal.Open(p.trabajo("mascara.tif"))
        desc = ds.GetRasterBand(1).GetDescription()
        ds = None
        write_byte(os.path.join(D, _nombre_mascara(p)), mascara, p.rej, desc)
    shutil.copy2(p.trabajo("fechas_sentinel2.txt"), os.path.join(D, "fechas_sentinel2.txt"))
    _vista(p, [(a, REF[v][2], REF[v][3], None) for v, a in zip(vars_, arrs)], 3 if len(vars_) <= 6 else 4,
           (15 if len(vars_) <= 6 else 20, 7.5), f"{p.nombre} · Sentinel-2 {p.per} a {p.res} m",
           os.path.join(D, f"{p.nombre}_vista_rapida_S2_{p.per}_{p.masc}_{p.res}m.png"))


def efas(p, mascara):
    D = p.dir_efas
    os.makedirs(D, exist_ok=True)
    e = p.c["efas"]
    z = np.load(p.trabajo("efas_sin_mascara.npz"))
    P = f"S2_{p.per}_{p.res}m"
    paneles = []
    for v in e["variables"]:
        V = NOMBRE[v]
        metricas = [("media", "media", f"{V} medio anual (media de las 23 composiciones de 16 días)", "Ymedia"),
                    ("sd", "SD", f"{V} desviación estándar estacional (23 composiciones de 16 días)", "magma"),
                    ("dmax", "DMAX_DOY", f"{V} día del año del máximo (media circular de los años)", "hsv")]
        if v in e["scv"]:
            metricas.insert(2, ("scv", "sCV", f"{V} coef. de variación estacional SD/media (23 composiciones de 16 días)",
                                "magma"))
        for clave, met, desc, cm in metricas:
            a = z[f"{v}_{clave}"].copy()
            a[mascara] = np.nan
            fn = f"{p.nombre}_EFA_{V}_{met}_{P}.tif"
            write_tif(os.path.join(D, fn), a, p.rej, desc=desc)
            log(f"{fn}: mín {np.nanmin(a):.3f}  mediana {np.nanmedian(a):.3f}  máx {np.nanmax(a):.3f}  "
                f"sin dato {100 * np.isnan(a).mean():.2f} %")
            if cm == "Ymedia":
                cm = {"evi": "YlGn", "ndwi": "BrBG", "albedo": "cividis"}[v]
            lab = {"media": f"{V} medio", "SD": f"{V} SD estacional", "sCV": f"{V} sCV (SD/media)",
                   "DMAX_DOY": f"{V} DMAX (DOY)"}[met]
            paneles.append((a, lab, cm, (1, 365) if cm == "hsv" else None))
            if met == "SD" and v not in e["scv"]:
                paneles.append(f"{V} sCV: no se calcula")
        q = np.stack([z[f"{v}_n"], z[f"{v}_R"], z[f"{v}_ncens"]])
        q[:, mascara] = np.nan
        write_multi(os.path.join(D, f"{p.nombre}_EFA_{V}_QA_nAnios_R-DMAX_{P}.tif"), q,
                    ("nº de años válidos", "R del DMAX (0-1)", "nº de años con el DMAX censurado por un hueco de iluminación"),
                    p.rej, stats=False)
        # cuánto afecta la censura del DMAX (fuera de la máscara)
        con = ~mascara & np.isfinite(z[f"{v}_dmax"])
        nc, nA = z[f"{v}_ncens"][con], z[f"{v}_n"][con]
        ha = lambda s: s.sum() * p.res * p.res / 1e4
        log(f"{V} DMAX censurado: ningún año {ha(nc == 0):,.0f} ha; algún año {ha(nc >= 1):,.0f} ha; quedan < "
            f"{e['anios_min']} años sin censura {ha(nA - nc < e['anios_min']):,.0f} ha (de {ha(con):,.0f} ha)")
        d = z[f"{v}_dmax"][con]
        mes = np.searchsorted(FIN_MES, np.clip(np.ceil(d), 1, 365)) + 1
        log(f"  DMAX: dic-feb {100 * np.isin(mes, (12, 1, 2)).mean():.0f} %, mar-may {100 * np.isin(mes, (3, 4, 5)).mean():.0f} %")
    nilum = z["nilum"].copy()
    nilum[mascara] = np.nan
    NT = 23 * len(p.anios)
    write_tif(os.path.join(D, f"{p.nombre}_EFA_QA_ventanas_hueco_iluminacion_{P}.tif"), nilum, p.rej,
              desc=f"nº de ventanas de 16 días (de {NT}) sin ninguna observación bien iluminada (cos i < {e['cos_i_min']} o "
                   "sombra proyectada), rellenadas por interpolación")
    ftemp = p.trabajo("temperatura_efas.npz")
    if os.path.exists(ftemp):
        t = np.load(ftemp)
        a0, a1 = int(t["anios"][0]), int(t["anios"][-1])
        T = f"CHELSA_{a0}-{a1}_{p.res}m"
        for clave, met, desc, lab, cm in (
                ("media", "media", f"Temperatura del aire media (°C), CHELSA v2.1 mensual {a0}-{a1} reducida a {p.res} m",
                 f"Temp. aire media (°C), CHELSA {a0}-{a1}", "RdYlBu_r"),
                ("sd", "SD", f"Temperatura del aire, desviación estándar estacional (12 meses, °C), CHELSA {a0}-{a1}",
                 "Temp. aire SD estacional (°C)", "magma"),
                ("scv", "sCV", f"Temperatura del aire, coef. de variación estacional SD/media (12 meses, °C), CHELSA {a0}-{a1}",
                 "Temp. aire sCV (SD/media)", "magma")):
            a = t[clave].copy()
            a[mascara] = np.nan
            fn = f"{p.nombre}_EFA_TempAire_{met}_{T}.tif"
            write_tif(os.path.join(D, fn), a, p.rej, desc=desc)
            log(f"{fn}: mín {np.nanmin(a):.3f}  mediana {np.nanmedian(a):.3f}  máx {np.nanmax(a):.3f}")
            paneles.append((a, lab, cm, None))
    paneles.append((nilum, f"Ventanas rellenadas por iluminación (de {NT})", "Purples", (0, 30)))
    if os.path.exists(p.trabajo("precip_anual.tif")):
        a = leer(p.trabajo("precip_anual.tif"))
        a[mascara] = np.nan
        write_tif(os.path.join(D, f"{p.nombre}_PrecipAnual_mm_CHELSA1981-2010_{p.res}m.tif"), a, p.rej,
                  desc=f"Precipitación anual (mm) CHELSA v2.1 1981-2010 reducida a {p.res} m ({p.masc})")
    shutil.copy2(p.trabajo("fechas_sentinel2.txt"), os.path.join(D, "fechas_sentinel2.txt"))
    _vista(p, paneles, 4, (21, 3.75 * -(-len(paneles) // 4)),
           f"{p.nombre} · EFAs {p.per} (Sentinel-2, composiciones de 16 días; temperatura CHELSA)",
           os.path.join(D, f"{p.nombre}_vista_rapida_EFAs_{p.per}_{p.res}m.png"))


def escribir(p):
    mascara = _mascara(p)
    referencia(p, mascara)
    if os.path.exists(p.trabajo("efas_sin_mascara.npz")):
        efas(p, mascara)
    for d in (p.dir_ref, p.dir_efas):
        if os.path.isdir(d):
            shutil.copy2(p.ruta, os.path.join(d, "parametros_usados.yaml"))
            log(d)
            for f in sorted(os.listdir(d)):
                log("  ", f)
