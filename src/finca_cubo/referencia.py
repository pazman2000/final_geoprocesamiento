"""Comparación con un producto de referencia independiente: ESA WorldCover (10 m, 2020 y 2021).

WorldCover no tiene una clase "banano" ni existe para 2018, así que la comparación no valida la
fecha de la pérdida. Lo que sí permite es contrastar, objeto por objeto, el **estado** que la cadena
asigna a cada lote en 2020 y 2021 con la cobertura que WorldCover mapea en esos mismos años, usando
dos grupos que los dos productos separan bien:

* ``herbácea``: vegetación baja o suelo (WorldCover 30 pastizal, 40 cultivo, 60 suelo desnudo);
* ``leñosa``: vegetación alta o arbórea (WorldCover 10 cobertura arbórea, 20 arbustal).

Flujo:
1. ``cargar_worldcover`` lee WorldCover desde Planetary Computer en la grilla de los segmentos.
2. ``clase_por_objeto`` resume cada objeto con la clase de WorldCover más frecuente.
3. ``comparar_estados`` cruza los dos productos y calcula concordancia, kappa e índice F1.
"""
import numpy as np
import pandas as pd

WORLDCOVER_CLASES = {
    10: "Cobertura arbórea", 20: "Arbustal", 30: "Pastizal", 40: "Cultivo",
    50: "Construido", 60: "Suelo desnudo", 70: "Nieve y hielo", 80: "Agua",
    90: "Humedal herbáceo", 95: "Manglar", 100: "Musgo y liquen",
}
#: Clases de WorldCover agrupadas en los dos grupos de la comparación.
WORLDCOVER_GRUPO = {10: "leñosa", 20: "leñosa", 30: "herbácea", 40: "herbácea", 60: "herbácea"}
#: Estados de la trayectoria (cuaderno 04) agrupados igual.
ESTADO_GRUPO = {
    "Suelo expuesto o en preparación": "herbácea",
    "Pastos y arvenses estacionales": "herbácea",
    "Rastrojo alto o vegetación leñosa": "leñosa",
    "Banano restablecido o resembrado": "leñosa",
}
#: Versión de WorldCover por año.
WORLDCOVER_VERSION = {2020: "1.0.0", 2021: "2.0.0"}


def cargar_worldcover(ref_raster, anios=(2020, 2021), ruta_cache=None):
    """Lee ESA WorldCover desde Planetary Computer en la grilla exacta de un ráster de referencia.

    Parameters
    ----------
    ref_raster : str
        Ruta de un GeoTIFF (por ejemplo ``segmentos.tif``) que define CRS, extensión y resolución.
    anios : iterable of int
        Años de WorldCover a leer (2020 y/o 2021).
    ruta_cache : str, optional
        Archivo ``.npz`` donde se guarda lo leído; si ya existe, se lee de ahí y no se descarga.

    Returns
    -------
    dict
        ``{anio: numpy.ndarray}`` con el código de clase de WorldCover en cada píxel de la grilla
        (vecino más cercano, porque son clases), y 0 donde no hay dato.
    """
    import os
    if ruta_cache and os.path.exists(ruta_cache):
        guardado = np.load(ruta_cache)
        return {int(k): guardado[k] for k in guardado.files}
    import planetary_computer
    import pystac_client
    import rasterio
    from rasterio.warp import Resampling, reproject, transform_bounds

    with rasterio.open(ref_raster) as r:
        crs, transform, shape = r.crs, r.transform, r.shape
        bbox = transform_bounds(r.crs, "EPSG:4326", *r.bounds)
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",
                                    modifier=planetary_computer.sign_inplace)
    salida = {}
    for anio in anios:
        items = cat.search(collections=["esa-worldcover"], bbox=bbox,
                           query={"esa_worldcover:product_version": {"eq": WORLDCOVER_VERSION[anio]}}).item_collection()
        destino = np.zeros(shape, dtype="uint8")
        for it in items:
            with rasterio.open(it.assets["map"].href) as src:
                tmp = np.zeros(shape, dtype="uint8")
                reproject(rasterio.band(src, 1), tmp, dst_transform=transform, dst_crs=crs,
                          resampling=Resampling.nearest, dst_nodata=0)
                destino = np.where(destino == 0, tmp, destino)
        salida[anio] = destino
    if ruta_cache:
        os.makedirs(os.path.dirname(ruta_cache) or ".", exist_ok=True)
        np.savez_compressed(ruta_cache, **{str(k): v for k, v in salida.items()})
    return salida


def clase_por_objeto(segmentos, clases, min_pix=3):
    """Clase más frecuente de un ráster categórico dentro de cada objeto.

    Parameters
    ----------
    segmentos : numpy.ndarray
        Ráster de etiquetas de los objetos (0 = fuera de la finca).
    clases : numpy.ndarray
        Ráster categórico en la misma grilla (0 = sin dato).
    min_pix : int
        Píxeles válidos mínimos para asignar una clase al objeto.

    Returns
    -------
    pandas.DataFrame
        Una fila por objeto con ``id_segmento``, ``clase`` (moda), ``fraccion`` (proporción de
        píxeles del objeto con esa clase) y ``n_pix``.
    """
    m = (segmentos > 0) & (clases > 0)
    df = pd.DataFrame({"id_segmento": segmentos[m].astype(int), "clase": clases[m].astype(int)})
    cuenta = df.groupby(["id_segmento", "clase"]).size().rename("n").reset_index()
    total = cuenta.groupby("id_segmento")["n"].sum().rename("n_pix")
    moda = cuenta.sort_values("n", ascending=False).drop_duplicates("id_segmento").set_index("id_segmento")
    out = moda.join(total)
    out["fraccion"] = out["n"] / out["n_pix"]
    out = out[out["n_pix"] >= min_pix].drop(columns="n").reset_index()
    return out


def comparar_estados(estados, referencia, positiva="leñosa"):
    """Matriz de confusión y métricas entre los grupos de la cadena y los de WorldCover.

    Parameters
    ----------
    estados : pandas.Series
        Grupo asignado por la cadena a cada objeto (índice = ``id_segmento``).
    referencia : pandas.Series
        Grupo según WorldCover para los mismos objetos (índice = ``id_segmento``).
    positiva : str
        Grupo tratado como clase positiva para precisión, detección y F1.

    Returns
    -------
    tuple
        ``(matriz, metricas)``: la matriz de confusión (filas = cadena, columnas = WorldCover) y un
        diccionario con ``n``, ``concordancia``, ``kappa``, ``precision``, ``deteccion`` y ``f1``.
    """
    d = pd.concat([estados.rename("cadena"), referencia.rename("ref")], axis=1).dropna()
    matriz = pd.crosstab(d["cadena"], d["ref"])
    n = len(d)
    po = float((d["cadena"] == d["ref"]).mean())
    pe = sum((d["cadena"] == k).mean() * (d["ref"] == k).mean() for k in set(d["cadena"]) | set(d["ref"]))
    kappa = (po - pe) / (1 - pe) if pe < 1 else np.nan
    tp = int(((d["cadena"] == positiva) & (d["ref"] == positiva)).sum())
    fp = int(((d["cadena"] == positiva) & (d["ref"] != positiva)).sum())
    fn = int(((d["cadena"] != positiva) & (d["ref"] == positiva)).sum())
    prec = tp / (tp + fp) if tp + fp else np.nan
    det = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * prec * det / (prec + det) if prec + det else np.nan
    return matriz, {"n": n, "concordancia": po, "kappa": kappa, "precision": prec, "deteccion": det, "f1": f1}


def tabla_metricas(filas):
    """Reúne varias comparaciones en una tabla legible.

    Parameters
    ----------
    filas : list of tuple
        ``(comparacion, anio, metricas)``, donde ``metricas`` es el diccionario que devuelve
        ``comparar_estados``.

    Returns
    -------
    pandas.DataFrame
        Una fila por comparación con n, concordancia, kappa, precisión, detección y F1 redondeados.
    """
    out = pd.DataFrame([{"comparacion": c, "anio_worldcover": a, **m} for c, a, m in filas])
    return out.round({"concordancia": 3, "kappa": 3, "precision": 3, "deteccion": 3, "f1": 3})
