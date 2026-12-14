# Anomalías ópticas y de radar en la finca Don Marce (Dibulla, La Guajira), 2018–2025

Proyecto final de **Geoprocesamiento** · Maestría en Geomática · Universidad Nacional de Colombia
Profesora: Liliana Castillo Villamor
Equipo: Raúl A. Posada Maldonado, Luis A. Bautista Bautista, Karen L. Polanía Hincapié

El proyecto estudia qué pasó con el cultivo de banano de la finca Don Marce tras la llegada de *Fusarium* raza 4 tropical (Foc R4T) en 2019. Se combinan Sentinel-2 (óptico) y Sentinel-1 (radar) para:

1. establecer el comportamiento **típico** de cada lote,
2. identificar las **anomalías** en cada sensor y compararlas,
3. **fechar** la pérdida del cultivo y estimar tendencias graduales, y
4. describir **qué ocupó los lotes** después de la erradicación.

No hay clasificación supervisada: el análisis llega hasta la segmentación por objetos y desde ahí trabaja con las series de cada objeto.

## Documentos

- Artículo: [`docs/articulo_final.pdf`](docs/articulo_final.pdf)
- Presentación final: [`docs/presentacion_final.pdf`](docs/presentacion_final.pdf)

## Estructura del repositorio

```
final_geoprocesamiento/
├── notebooks/            cuadernos 01 a 05, ejecutados y con sus salidas
├── src/finca_cubo/       paquete con todas las funciones (los cuadernos solo lo llaman)
│   ├── config.py         rutas de trabajo (Colab o local)
│   ├── io_utils.py       lectura y escritura de capas y rásteres
│   ├── indices.py        NDVI, NDWI y conversión a dB
│   ├── calidad.py        escenas por mes, tiles duplicados, observaciones válidas por píxel
│   ├── segmentacion.py   SLIC, estadísticas por objeto, umbral de Otsu, KML de revisión
│   ├── zonal.py          estadísticas zonales
│   ├── cubo.py           cubo de datos xarray/Zarr con diccionario y procedencia
│   ├── analisis.py       climatología, anomalías z, quiebres, Mann–Kendall, trayectorias
│   ├── validacion.py     muestra estratificada, hoja ciega y métricas de validación
│   ├── referencia.py     comparación con ESA WorldCover: clase por objeto, concordancia, kappa y F1
│   └── salidas.py        guardar figuras y tablas
├── tests/                pruebas con series sintéticas (pytest)
├── datos/                límite de la finca (GeoJSON y KML)
├── salidas/              figuras, tablas y resultados de la corrida
├── docs/                 artículo y presentación en PDF
└── requirements.txt      versiones de las librerías usadas
```

Los archivos pesados (imágenes descargadas, compuestos `.nc`, cubo `.zarr` y rásteres `.tif`, unos 2 GB) no están en el repositorio: se regeneran al correr los cuadernos. Sí se incluyen los tres mapas de resultado del cuaderno 04 (`anom_categoria.tif`, `anom_fecha_perdida.tif` y `anom_sen_NDVI_fdr.tif`), que son GeoTIFF optimizados para la nube (COG) de pocos kilobytes.

## Cuadernos (en este orden)

| # | Cuaderno | Qué hace | Abrir |
|---|---|---|---|
| 01 | `01_adquisicion_preprocesamiento.ipynb` | Polígono de la finca, búsqueda STAC en Planetary Computer, corrección de la línea base 04.00, máscara de nubes (SCL), NDVI y NDWI, calidad de las observaciones, compuestos mensuales S2 y S1 | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pazman2000/final_geoprocesamiento/blob/main/notebooks/01_adquisicion_preprocesamiento.ipynb) |
| 02 | `02_segmentacion_estratificacion.ipynb` | Segmentación SLIC y estratos de 2018 (banano / otra cobertura) con NDVI p10 + VH y umbral de Otsu; mapa de revisión y corrección con polígonos dibujados | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pazman2000/final_geoprocesamiento/blob/main/notebooks/02_segmentacion_estratificacion.ipynb) |
| 03 | `03_cubo_de_datos.ipynb` | Cubo de datos (xarray + Zarr) con diccionario de datos y registro de procedencia | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pazman2000/final_geoprocesamiento/blob/main/notebooks/03_cubo_de_datos.ipynb) |
| 04 | `04_anomalias_y_cambios.ipynb` | Climatología (armónico robusto), anomalías *z*, ENSO, quiebres con STL y regla de dos sensores, Mann–Kendall + Sen con FDR, integral anual, trayectorias después de la pérdida, síntesis y paquete de resultados | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pazman2000/final_geoprocesamiento/blob/main/notebooks/04_anomalias_y_cambios.ipynb) |
| 05 | `05_comparacion_worldcover.ipynb` | Comparación por objeto con ESA WorldCover 2020 y 2021: control, pérdida abrupta frente a banano estable y estado después de la pérdida; concordancia, kappa y F1 | [![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pazman2000/final_geoprocesamiento/blob/main/notebooks/05_comparacion_worldcover.ipynb) |

Los cuadernos se guardaron **ejecutados**, así que se pueden leer en GitHub con todas sus figuras y tablas sin correrlos.

## Cómo reproducir los resultados

No se necesita cuenta en Planetary Computer ni en Copernicus. El polígono de la finca ya está dentro del cuaderno 01.

### Opción A: Google Colab

1. Abra cada cuaderno con el botón de la tabla y haga **Archivo → Guardar una copia en Drive**.
2. Ejecute **Entorno de ejecución → Ejecutar todas**. La primera celda instala las librerías que Colab no trae y la segunda clona este repositorio para tener el paquete `finca_cubo`. Autorice el acceso a Google Drive cuando lo pida.
3. Las salidas quedan en `MiUnidad/geoprocesamiento/finca_Don_Marce/`.

### Opción B: computador local

```bash
git clone https://github.com/pazman2000/final_geoprocesamiento.git
cd final_geoprocesamiento
python3.11 -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate
pip install -r requirements.txt jupyterlab
jupyter lab notebooks/             # o abra los cuadernos en VS Code
```

Las salidas quedan en `salidas/`. Corra los cuadernos **en orden**: cada uno usa lo que produjo el anterior.

### Tiempos y descarga

El cuaderno 01 descarga solo lo que cae sobre la finca, año por año. En la corrida de referencia la descarga completa tardó alrededor de hora y media; los cuadernos 02 a 04 tardan menos de un minuto cada uno.

- Cada año descargado se guarda en `salidas/cache/`. Si la descarga se interrumpe, al volver a correr el cuaderno se leen los años que ya estaban y solo se descarga lo que falta.
- Las URL firmadas de Planetary Computer vencen. Antes de cada año el cuaderno pide un token nuevo y, si una descarga falla, la reintenta hasta tres veces.

### Pruebas

```bash
PYTHONPATH=src python -m pytest -q tests
```

Las pruebas generan series sintéticas con una pérdida conocida y comprueban que la climatología, las anomalías, el fechado de quiebres, la regla de aceptación y las métricas de validación den el resultado esperado.

## Qué produce cada cuaderno

- **01:** `composites_s2_mensual.nc`, `composites_s1_mensual.nc`, `serie_finca_s2.csv`, `escenas_s2.csv`, `obs_validas_por_pixel.tif`, `finca.geojson`
- **02:** `segmentos.tif/.gpkg`, `estratos_2018_propuesta.gpkg/.kml`, `estratos_2018_final.gpkg`, `estratos_2018.csv`, `figuras/mapa_revision_estratos.html`
- **03:** `cubo_finca.zarr`, `cubo_diccionario_datos.csv`, `cubo_procedencia.json`
- **04:** `anom_objetos.csv`, `anom_*.tif`, `tablas/tab0*.csv`, `tablas/tray_*.csv`, `resultados_resumen.md` y `paquete_resultados.zip`
- **05:** `tablas/tab09_worldcover_por_categoria.csv`, `tablas/tab10_metricas_worldcover.csv` y sus matrices de confusión, `figuras/fig18_worldcover_por_categoria.png`, `figuras/fig19_mapa_proyecto_vs_worldcover.png`

Todas las figuras quedan en `salidas/figuras/` y las tablas en `salidas/tablas/`.

## Resultados principales

> **Provisionales.** Los estratos de 2018 salen del umbral de Otsu y todavía no tienen la revisión visual del equipo, y la validación por fotointerpretación está en curso. La comparación con ESA WorldCover (cuaderno 05) mide concordancia con un producto independiente, no exactitud frente a la verdad de campo. Las cifras pueden cambiar.

- La finca se dividió en 2.821 objetos (mediana 0,30 ha). En 2018, 1.573 objetos (483,6 ha) eran banano.
- **Pérdida abrupta** confirmada en 513 objetos (162,5 ha, 34 % del banano); **cambio sin confirmar** en 846 (254,7 ha, 53 %); **estable** en 214 (66,3 ha, 14 %).
- La fecha mediana de la pérdida es noviembre de 2019 (rango intercuartílico: septiembre de 2019 a enero de 2020).
- El radar registra la pérdida antes que el óptico: cuando los dos sensores la registran, el NDVI cae una mediana de 4 meses después que el VH.
- Ningún mes muestra anomalía negativa de NDVI en los dos estratos a la vez, por lo que el clima regional no explica las anomalías del banano.
- **Comparación con ESA WorldCover 2020:** al separar la pérdida abrupta del banano estable, la cadena y WorldCover coinciden en el 95 % de 665 objetos (kappa = 0,88; F1 = 0,96). El estado después de la pérdida coincide en el 98,6 % de los objetos en 2020 y en el 84,8 % en 2021 (kappa = 0,44).
- Después de la pérdida dominan los pastos (2020–2021) y luego el rastrojo alto o la vegetación leñosa (2023–2024); entre el 7 % y el 10 % de los lotes vuelve a parecerse al banano.

![Anomalías por estrato y ONI](salidas/figuras/fig10_anomalias_comunes_enso.png)

![Categoría de cambio, fecha de la pérdida y pendiente de Sen](salidas/figuras/fig14_mapas_resultado.png)

## Para practicar

Cada cuaderno tiene, después de cada figura, un bloque **"Cómo leer este resultado"**. Algunas preguntas para explorar cambiando parámetros:

1. **Segmentación (02):** cambie `SEG_TAMANO_PX` (15, 30, 60). ¿Los objetos siguen mejor los límites de los lotes? ¿Cambia el número de pérdidas en el 04?
2. **Estratos (02):** fije `UMBRAL_NDVI_P10` en 0,60 y `UMBRAL_VH = None`. ¿Cuánto banano aparece? ¿Por qué el radar ayuda a separar el banano de otras coberturas verdes?
3. **Radar (01):** fije `S1_ORBITA = "descending"` y repita la cadena. ¿Cambian los quiebres de VH?
4. **Anomalías (04):** pruebe `Z_UMBRAL` en 1,5 y 2,5 y `PERSISTENCIA` en 2 y 4. ¿Cómo cambia la tabla de concordancia óptico–radar?
5. **Regla de aceptación (04):** suba `MAX_DESFASE` a 4 meses. ¿Cuántos "cambios sin confirmar" pasan a "pérdida abrupta"? ¿Es razonable?
6. **Trayectorias (04, sección 10b):** cambie `NDVI_SUELO` y `DVH_BANANO`. ¿Qué estado es más sensible a los umbrales?
7. **Trampas (04):** compare las anomalías de un año La Niña (2021) con las de El Niño (2023–2024). ¿Qué estrato responde al clima y cuál a la erradicación?

## Datos y referencias principales

- ESA WorldCover 10 m 2020 v100 y 2021 v200 (Zanaga et al., 2021, 2022), servido por Planetary Computer.
- Sentinel-2 L2A y Sentinel-1 RTC (Copernicus), servidos por [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/).
- Índice Oceánico de El Niño (ONI), NOAA Climate Prediction Center.
- Métodos: STL (Cleveland et al., 1990), BFAST (Verbesselt et al., 2010), Mann–Kendall con corrección de Hamed y Rao (1998), pendiente de Sen (1968), FDR de Benjamini y Hochberg (1995), regla de aceptación de quiebres (Forkel et al., 2013), umbral de Otsu (1979).

Las referencias completas están en el documento del proyecto.

## Uso de inteligencia artificial

Se usó Claude (Anthropic) como asistente para reorganizar el código de los cuadernos en el paquete `finca_cubo`, escribir pruebas y documentación, ejecutar los cuadernos y revisar la consistencia entre el texto y el código. Las decisiones del análisis y la interpretación de los resultados son del equipo, que revisó el contenido y responde por él.
