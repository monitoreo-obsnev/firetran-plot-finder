# Variables de eHabitat+ y EFAs con Sentinel-2

Calcula, para cualquier zona, las mismas variables que se prepararon para Los Guájares. Todas salen en la misma rejilla
de 10 o 20 m, alineada con Sentinel-2:

- **Variables de referencia**:
  - 3 NDWI (mediana del periodo);
  - 4 pendiente;
  - 5 temperatura media y 6 precipitación anual (CHELSA 1981-2010 reducido con la altitud);
  - 7 TWI.
- **EFAs**:
  - media, SD estacional, sCV y fecha del máximo (DMAX) del EVI, el NDWI y el albedo, con composiciones de 16 días
    como MOD13Q1 y filtro de iluminación;
  - media, SD y sCV de la temperatura del aire (CHELSA mensual);
  - capas de control.
- **Máscara** de agua, urbano y cultivos: WorldCover, OpenStreetMap, SIOSE Andalucía 2020 y DERA.

El método está explicado en `LEEME.txt` y `LEEME_EFAs.txt` de las carpetas de Los Guájares, y al principio de cada
módulo de `ehvars/`.

`config_guajares.yaml` reproduce los productos de Los Guájares entregados en oct-2026. Se ha comprobado píxel a píxel:
- todo sale idéntico;
- la temperatura media y la precipitación de referencia difieren menos de 0,00001 °C y 0,0001 mm (redondeo);
- los datos auxiliares de la zona están en `datos/`.

`config_ejemplo_otra_zona.yaml` es una plantilla para otra zona (un recuadro en la Sierra de Huétor).

## Instalación

Basta con el Python de QGIS 3.40, que ya trae GDAL, numpy, scipy, matplotlib y PyYAML, y GRASS para el TWI. No hay
que instalar nada más. Se ejecuta desde esta carpeta:

```
"C:\Program Files\QGIS 3.40.13\bin\python-qgis-ltr.bat" ejecutar.py config_guajares.yaml
```

Sin QGIS sirve el entorno conda de `environment.yml`. En ese caso el TWI necesita GRASS 8.4 aparte (`twi.grass`) o se
desactiva con `twi.calcular: false`.

Hace falta internet. Todo se lee en remoto:
- Sentinel-2 L2A de Earth Search (AWS);
- Copernicus DEM y WorldCover (AWS);
- CHELSA;
- SIOSE (REDIAM) y DERA (WFS de IDEAndalucía).

## Uso

1. Copia `config_guajares.yaml` con otro nombre y cambia lo que haga falta. Cada opción está comentada en el propio
   archivo. Lo que no aparezca toma el valor por defecto de `ehvars/config.py`, que es el de Los Guájares.
2. Ejecuta `ejecutar.py <config>.yaml`.
3. Los resultados quedan en la carpeta `salida` del YAML:

```
<salida>/<res>m_<periodo>_<máscara>/           variables de referencia: cada una suelta, el multibanda, la máscara y la vista rápida
<salida>/<res>m_EFAs_S2_<periodo>_<máscara>/   EFAs, temperatura, precipitación, capas de control y vista rápida
<salida>/trabajo/                              intermedios sin máscara (los usan los pasos siguientes)
<salida>/registro.txt                          todo lo que se ha hecho, con estadísticas y avisos
```

Cada carpeta de resultados lleva una copia del YAML usado (`parametros_usados.yaml`).

### Repetir solo una parte

Los pasos se pueden ejecutar por separado. Cada uno usa lo que dejan los anteriores en `trabajo/`:

```
ejecutar.py <config>.yaml mascara,salidas
```

| Si cambias... | Vuelve a ejecutar |
|---|---|
| la máscara (clases de WorldCover o del SIOSE, DERA, OSM) | `mascara,salidas` |
| umbrales de los EFAs (`efas:`) | `efas,salidas` |
| años de la temperatura | `temperatura,salidas` |
| TWI (recuadro, convergencia) | `twi,salidas` |
| filtros de nubes (`sentinel2:`) | borra la caché y ejecuta `sentinel2,efas,salidas` |
| zona, periodo o resolución | todo, con otra `salida` y otra `cache` |

### Una zona nueva

- **Zona.** En `zona` pon un polígono (`vector`) o un recuadro (`recuadro_utm` o `recuadro_lonlat`) y el `margen_m`.
- **Recuadro del TWI.** Quita `twi.recuadro_utm`, que es la cuenca del Guadalfeo. Con `twi.margen_m` (30 km por
  defecto), comprueba que el recuadro contiene toda la cuenca que drena hacia la zona.
- **Búsqueda de escenas.** Quita `sentinel2.bbox_busqueda_lonlat`.
- **SIOSE.** Usa `mascara.siose.provincias` con los códigos de las provincias que toque y deja `archivos: []`. Se
  descarga solo, entre 0,4 y 0,9 GB por provincia. El de Málaga no está con el mismo nombre en REDIAM: descárgalo a mano
  y ponlo en `archivos`.
- **DERA.** Quita las líneas `archivo:` de `mascara.dera`; las capas se descargan por WFS.
- **OpenStreetMap.** Quita `mascara.osm` o pon un vector de usos de OSM de la nueva zona.
- **Fuera de Andalucía** no hay SIOSE Andalucía ni DERA: deja `provincias: []`, `archivos: []` y `dera: []`. La máscara
  queda solo con WorldCover (y OSM si lo hay) y se llama `sinAguaUrbanoCultivos`.
- **Otra zona UTM.** Al oeste de 6° O (Huelva occidental, Portugal) usa `epsg: 32629`.

## Tiempos y límites

- **Sentinel-2** es lo más lento. Hay que leer 7 bandas de cada fecha (unas 50 por año).
  - Para Los Guájares (200 km², 4 años a 10 m) son unas 2-3 h con buena conexión.
  - Una zona pequeña no tarda mucho menos, porque manda el número de lecturas: la prueba de Huétor (7 km², 2 años)
    tardó 45 min.
  - Cada fecha queda en la caché, así que si se corta se reanuda donde iba.
  - Las fechas que fallan por cortes de AWS se repiten solas al final. Si alguna sigue fallando, el registro lo avisa;
    vuelve a ejecutar `sentinel2,efas,salidas` más tarde.
  - La caché de una zona y periodo no sirve para otros.
- **Años válidos.** Un píxel necesita `efas.anios_min` años con al menos 20 de las 23 ventanas. Con un periodo de 2 años
  hacen falta los dos, y en Huétor un 13 % de los píxeles se queda sin EFA. Con 4 años, como en Los Guájares, solo el
  3 %.
- **Memoria.** El paso `efas` guarda en memoria las 92 composiciones de cada variable. Con 16 GB de RAM caben zonas de
  hasta ~400 km² a 10 m (o 1.600 km² a 20 m). Para zonas mayores, mejor dividirlas.
- **CHELSA mensual** llega hasta dic-2019. La temperatura de los EFAs es de 2018-2019 aunque el periodo de Sentinel-2
  sea otro.
- **Clases comparables entre zonas.** Las variables se calculan igual en todas partes, pero los cortes de las clases
  (EFTs/HFTs) deben fijarse una vez y aplicarse a todas las zonas.
