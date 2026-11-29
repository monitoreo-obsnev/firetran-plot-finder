"""Configuración (archivo YAML) y rejilla de trabajo.

Todo lo que cambia de una zona o de un análisis a otro va en el YAML; aquí solo están los valores por defecto (los del
proyecto de Los Guájares) y la rejilla, que se ajusta a la de Sentinel-2 (múltiplos de la resolución en UTM)."""
import copy
import math
import os
import tempfile

import yaml
from osgeo import ogr, osr

DEFECTO = {
    "nombre": "Zona",                       # prefijo de los archivos
    "salida": "salida",                     # carpeta de resultados (relativa al YAML)
    "cache": None,                          # caché de Sentinel-2 por fecha (None = carpeta temporal del sistema)
    "descargas": None,                      # SIOSE descargado (None = carpeta temporal del sistema)
    "zona": {"vector": None, "recuadro_utm": None, "recuadro_lonlat": None, "margen_m": 0, "epsg": 32630,
             "contorno": None},
    "resolucion": 10,
    "periodo": {"inicio": "2018-01-01", "fin": "2021-12-31", "etiqueta": None},
    "pasos": ["relieve", "clima", "twi", "mascara", "sentinel2", "efas", "temperatura", "salidas"],
    "sentinel2": {"nubosidad_max_escena": 60, "scl_validas": [4, 5, 6, 7, 11], "scl_nubes": [3, 8, 9, 10],
                  "margen_nubes_m": 30, "fraccion_valida_min": 0.2, "hilos": 8, "bbox_busqueda_lonlat": None},
    "efas": {"variables": ["evi", "ndwi", "albedo"], "scv": ["evi", "albedo"], "cos_i_min": 0.3,
             "sombra_proyectada": True, "distancia_sombra_m": 10000, "ventanas_min": 20, "hueco_max_nubes": 3,
             "anios_min": 2, "tol_censura": 0.1},
    "temperatura": {"calcular": True, "anios": [2018, 2019], "ventana_m": 25000},
    "clima": {"ventana_m": 25000},
    "twi": {"calcular": True, "grass": r"C:\Program Files\QGIS 3.40.13\bin\grass84.bat", "recuadro_utm": None,
            "margen_m": 30000, "convergencia": 5, "memoria_mb": 4000},
    "referencia": {"variables": ["ndwi", "pendiente", "temp_media", "precip_anual", "twi"]},
    "mascara": {
        "aplicar": True,
        "etiqueta": None,
        "worldcover_clases": [40, 50, 80],
        "osm": None,
        "siose": {
            "provincias": [],
            "archivos": [],
            "excluir": {
                "A artificial": "os_cod_n2 IN ('11', '12', '13', '16') AND cod_os <> 191",
                "B viario asfaltado y ferrocarril": "cod_os IN (131, 133)",
                "C cultivos": "os_cod_n2 IN ('21', '22', '23')",
                "D mosaicos de cultivos": "cod_os = 410",
                "E cultivo y vegetación >= 50 %": "cod_os = 899 AND COALESCE(pct_culth, 0) + COALESCE(pct_cultl, 0) >= 50",
                "F agua": "cod_os IN (341, 345, 318, 346, 319)",
            },
        },
        "dera": [
            {"nombre": "embalses", "capa": "DERA_g3_hidrografia:g03_06_Embalse", "filtro": None, "buffer_m": 0},
            {"nombre": "masas de agua", "capa": "DERA_g3_hidrografia:g03_02_MasaAgua",
             "filtro": "tipo IN ('Embalse', 'Lago')", "buffer_m": 0},
            {"nombre": "carreteras", "capa": "DERA_g9_transport_com:g09_14_RedCarreteras", "filtro": None, "buffer_m": 5},
            {"nombre": "caminos con tratamiento superficial", "capa": "DERA_g9_transport_com:g09_19_Camino",
             "filtro": None, "buffer_m": 5},
        ],
    },
}


def _mezcla(base, extra):
    """Valores del YAML sobre los de por defecto (los diccionarios se mezclan; listas y valores se sustituyen)."""
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mezcla(base[k], v)
        else:
            base[k] = v
    return base


def srs(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(int(epsg))
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


def bbox_lonlat(bounds, epsg, margen=0):
    """Recuadro en grados (lon_min, lat_min, lon_max, lat_max) que contiene `bounds` (UTM) + `margen` m."""
    tr = osr.CoordinateTransformation(srs(epsg), srs(4326))
    x0, y0, x1, y1 = bounds[0] - margen, bounds[1] - margen, bounds[2] + margen, bounds[3] + margen
    pts = [tr.TransformPoint(x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * j / 10)[:2] for i in range(11) for j in range(11)]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


class Rejilla:
    """Rejilla de salida: recuadro UTM (xmin, ymin, xmax, ymax), resolución y EPSG."""

    def __init__(self, bounds, res, epsg):
        self.bounds = tuple(float(b) for b in bounds)
        self.res, self.epsg = int(res), int(epsg)
        self.nx = int(round((self.bounds[2] - self.bounds[0]) / self.res))
        self.ny = int(round((self.bounds[3] - self.bounds[1]) / self.res))
        self.gt = (self.bounds[0], self.res, 0, self.bounds[3], 0, -self.res)

    def bbox_lonlat(self, margen=0):
        return bbox_lonlat(self.bounds, self.epsg, margen)

    def ha(self, m):
        return m.sum() * self.res * self.res / 1e4

    def __str__(self):
        return (f"EPSG:{self.epsg}, {self.res} m, {self.nx} x {self.ny} píxeles, X {self.bounds[0]:.0f}-{self.bounds[2]:.0f}, "
                f"Y {self.bounds[1]:.0f}-{self.bounds[3]:.0f}")


class Proyecto:
    """Parámetros del YAML + rejilla + carpetas."""

    def __init__(self, ruta):
        self.ruta = os.path.abspath(ruta)
        self.dir = os.path.dirname(self.ruta)
        with open(self.ruta, encoding="utf-8") as f:
            self.c = _mezcla(copy.deepcopy(DEFECTO), yaml.safe_load(f) or {})
        c = self.c
        self.nombre = c["nombre"]
        self.res = int(c["resolucion"])
        assert self.res in (10, 20), "resolucion: 10 o 20"
        self.epsg = int(c["zona"]["epsg"])
        self.t0, self.t1 = str(c["periodo"]["inicio"]), str(c["periodo"]["fin"])
        self.anios = list(range(int(self.t0[:4]), int(self.t1[:4]) + 1))
        self.per = c["periodo"]["etiqueta"] or f"{self.t0[:4]}-{self.t1[:4]}"
        x0, y0, x1, y1 = self._recuadro()
        r = self.res
        self.rej = Rejilla((math.floor(x0 / r) * r, math.floor(y0 / r) * r, math.ceil(x1 / r) * r, math.ceil(y1 / r) * r),
                           r, self.epsg)
        self.salida = self.ruta_rel(c["salida"])
        self.trabajo_dir = os.path.join(self.salida, "trabajo")
        tmp = tempfile.gettempdir()
        self.cache = self.ruta_rel(c["cache"]) if c["cache"] else os.path.join(
            tmp, f"ehvars_cache_{self.nombre}_{self.per}_{self.res}m")
        self.descargas = self.ruta_rel(c["descargas"]) if c["descargas"] else os.path.join(tmp, "ehvars_descargas")
        m = c["mascara"]
        hay_siose_dera = bool(m["siose"]["provincias"] or m["siose"]["archivos"] or m["dera"])
        if not m["aplicar"]:
            self.masc = "sinMascara"
        else:
            self.masc = m["etiqueta"] or ("sinAguaUrbanoCultivos" + ("-SIOSE-DERA" if hay_siose_dera else ""))
        self.dir_ref = os.path.join(self.salida, f"{self.res}m_{self.per}_{self.masc}")
        self.dir_efas = os.path.join(self.salida, f"{self.res}m_EFAs_S2_{self.per}_{self.masc}")
        for d in (self.trabajo_dir, self.cache):
            os.makedirs(d, exist_ok=True)

    def ruta_rel(self, r):
        r = os.path.expanduser(os.path.expandvars(str(r)))
        return r if os.path.isabs(r) else os.path.normpath(os.path.join(self.dir, r))

    def trabajo(self, nombre):
        return os.path.join(self.trabajo_dir, nombre)

    def _recuadro(self):
        z = self.c["zona"]
        m = float(z["margen_m"] or 0)
        if z["recuadro_utm"]:
            e = [float(v) for v in z["recuadro_utm"]]
        elif z["recuadro_lonlat"]:
            lo0, la0, lo1, la1 = [float(v) for v in z["recuadro_lonlat"]]
            tr = osr.CoordinateTransformation(srs(4326), srs(self.epsg))
            pts = [tr.TransformPoint(lo0 + (lo1 - lo0) * i / 10, la0 + (la1 - la0) * j / 10)[:2]
                   for i in range(11) for j in range(11)]
            e = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
        elif z["vector"]:
            ds = ogr.Open(self.ruta_rel(z["vector"]))
            assert ds is not None, f"no se puede abrir zona.vector: {z['vector']}"
            lyr = ds.GetLayer(0)
            s = lyr.GetSpatialRef().Clone()
            s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
            tr = osr.CoordinateTransformation(s, srs(self.epsg))
            e = [math.inf, math.inf, -math.inf, -math.inf]
            for f in lyr:
                g = f.GetGeometryRef().Clone()
                g.Transform(tr)
                gx0, gx1, gy0, gy1 = g.GetEnvelope()
                e = [min(e[0], gx0), min(e[1], gy0), max(e[2], gx1), max(e[3], gy1)]
        else:
            raise ValueError("zona: hace falta vector, recuadro_utm o recuadro_lonlat")
        return e[0] - m, e[1] - m, e[2] + m, e[3] + m
