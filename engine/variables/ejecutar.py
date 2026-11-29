"""Calcula las variables de referencia de eHabitat+ y los EFAs para la zona, el periodo y la máscara del archivo de
configuración. Ver README.md.

Uso:
  python ejecutar.py config.yaml                    todos los pasos de `pasos` del YAML
  python ejecutar.py config.yaml mascara,salidas    solo esos pasos (p. ej. tras cambiar la máscara)

Pasos (en este orden; cada uno usa lo que dejan los anteriores en <salida>/trabajo/):
  relieve      DEM y pendiente en la rejilla, DEM de 30 m ampliado
  clima        temperatura media y precipitación anual (CHELSA 1981-2010)
  twi          índice topográfico de humedad (GRASS)
  mascara      máscara de agua, urbano y cultivos
  sentinel2    descarga de Sentinel-2 a la caché y NDWI mediano
  efas         EFAs de EVI, NDWI y albedo
  temperatura  EFAs de la temperatura del aire (CHELSA mensual)
  salidas      productos finales con la máscara aplicada y vistas rápidas
"""
import os
import sys
import time

from ehvars import clima, efas, mascara, relieve, salidas, sentinel2, twi, util
from ehvars.config import Proyecto

PASOS = {
    "relieve": lambda p: (relieve.dem_y_pendiente(p), relieve.dem30(p)),
    "clima": clima.referencia,
    "twi": lambda p: twi.calcular(p) if p.c["twi"]["calcular"] else util.log("TWI desactivado (twi.calcular: false)"),
    "mascara": lambda p: mascara.calcular(p) if p.c["mascara"]["aplicar"] else util.log("sin máscara (mascara.aplicar: false)"),
    "sentinel2": sentinel2.descargar,
    "efas": efas.calcular,
    "temperatura": lambda p: clima.temperatura(p) if p.c["temperatura"]["calcular"] else util.log("temperatura desactivada"),
    "salidas": salidas.escribir,
}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    p = Proyecto(sys.argv[1])
    pasos = sys.argv[2].split(",") if len(sys.argv) > 2 else list(p.c["pasos"])
    malos = [x for x in pasos if x not in PASOS]
    if malos:
        sys.exit(f"pasos desconocidos: {', '.join(malos)}; válidos: {', '.join(PASOS)}")
    pasos = [x for x in PASOS if x in pasos]                   # siempre en el orden correcto
    os.makedirs(p.salida, exist_ok=True)
    util.registro(os.path.join(p.salida, "registro.txt"))
    util.log(f"\n##### {time.strftime('%Y-%m-%d %H:%M')}  {p.ruta}")
    util.log(f"{p.nombre}: {p.rej}; periodo {p.t0} a {p.t1} ({p.per}); máscara {p.masc}")
    util.log(f"caché de Sentinel-2: {p.cache}")
    for paso in pasos:
        t = time.time()
        util.log(f"=== {paso}")
        PASOS[paso](p)
        util.log(f"=== {paso}: {(time.time() - t) / 60:.1f} min")


if __name__ == "__main__":
    main()
