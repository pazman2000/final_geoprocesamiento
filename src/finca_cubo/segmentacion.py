"""Segmentación en objetos (SLIC) y estratificación provisional de 2018 (Otsu)."""
import os
import zipfile

import numpy as np
import pandas as pd


def norm01(a, mask):
    """Escala una capa a [0, 1] con los percentiles 2 y 98 de los píxeles de la finca.

    Parameters
    ----------
    a : numpy.ndarray
        Capa 2D.
    mask : numpy.ndarray of bool
        Píxeles dentro de la finca.

    Returns
    -------
    numpy.ndarray
        Capa escalada; los NaN se reemplazan por la mediana de la finca para que SLIC no falle.
    """
    v = a[mask & np.isfinite(a)]
    lo, hi = np.percentile(v, [2, 98])
    b = np.clip((a - lo) / (hi - lo + 1e-9), 0, 1)
    return np.where(np.isfinite(b), b, np.nanmedian(b[mask & np.isfinite(b)]))


def segmentar_slic(capas, mask, tamano_px=30, compacidad=0.2, sigma=1):
    """Divide la finca en objetos homogéneos con SLIC sobre una pila de capas normalizadas.

    Parameters
    ----------
    capas : list of numpy.ndarray
        Capas 2D (p. ej. percentiles de NDVI, NDWI, B08, B11 y VH medianos).
    mask : numpy.ndarray of bool
        Píxeles dentro de la finca; fuera queda 0.
    tamano_px : int
        Tamaño objetivo del segmento en píxeles (30 px de 10 m = 0,3 ha).
    compacidad : float
        Mayor = segmentos más regulares; menor = siguen más los bordes espectrales.
    sigma : float
        Suavizado gaussiano previo.

    Returns
    -------
    numpy.ndarray
        Raster de segmentos con etiquetas consecutivas 1..N y 0 fuera de la finca.
    """
    from skimage.segmentation import slic
    img = np.dstack([norm01(c, mask) for c in capas]).astype("float32")
    n_seg = max(int(mask.sum() / tamano_px), 10)
    seg = slic(img, n_segments=n_seg, compactness=compacidad, sigma=sigma, channel_axis=-1,
               convert2lab=False, mask=mask, start_label=1, enforce_connectivity=True)
    ids, inv = np.unique(seg, return_inverse=True)
    return inv.reshape(seg.shape) + (0 if ids[0] == 0 else 1)


def mediana_por_objeto(arr2d, seg):
    """Mediana de una capa 2D dentro de cada objeto.

    Parameters
    ----------
    arr2d : array-like
        Capa 2D con la misma forma que ``seg``.
    seg : numpy.ndarray
        Raster de segmentos (0 = fuera).

    Returns
    -------
    pandas.Series
        Mediana por identificador de objeto.
    """
    s = np.asarray(seg).ravel()
    v = np.asarray(arr2d).ravel()
    ok = (s > 0) & np.isfinite(v)
    return pd.Series(v[ok]).groupby(s[ok]).median()


def umbral(x, u):
    """Umbral de estratificación: Otsu calculado sobre los datos o un valor fijo.

    Parameters
    ----------
    x : pandas.Series
        Rasgo por objeto (p. ej. NDVI_p10).
    u : {"otsu", float, None}
        "otsu" para calcularlo, un número para fijarlo, None para no usar el rasgo.

    Returns
    -------
    float or None
    """
    if u is None:
        return None
    if u == "otsu":
        from skimage.filters import threshold_otsu
        return round(float(threshold_otsu(x.dropna().values)), 3)
    return float(u)


def estirar_rgb(bandas, mask):
    """Compuesto de color estirado entre los percentiles 2 y 98 de la finca.

    Parameters
    ----------
    bandas : list of numpy.ndarray
        Tres capas 2D en el orden (R, G, B) de la visualización.
    mask : numpy.ndarray of bool
        Píxeles de la finca.

    Returns
    -------
    numpy.ndarray
        Imagen (y, x, 3) en [0, 1]; los NaN quedan en 0.
    """
    out = []
    for x in bandas:
        lo, hi = np.nanpercentile(x[mask], [2, 98])
        out.append(np.clip((x - lo) / (hi - lo + 1e-9), 0, 1))
    img = np.dstack(out)
    return np.where(np.isfinite(img), img, 0)


def kml_estratos(gdf, ruta, campos=(), columna="estrato_propuesto"):
    """Escribe un KML coloreado por estrato para revisarlo en Google Earth Pro.

    Parameters
    ----------
    gdf : geopandas.GeoDataFrame
        Objetos con ``id_segmento``, la columna de estrato y la geometría.
    ruta : str
        Archivo .kml de salida.
    campos : iterable of str
        Rasgos que se escriben en la descripción de cada objeto.
    columna : str
        Columna con el estrato ("banano" u "otra").
    """
    est = {"banano": "8033b3e3", "otra": "80d57b3a"}      # aabbggrr
    g4 = gdf.to_crs(4326)

    def anillos(geom):
        polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        for pol in polys:
            yield " ".join(f"{x:.6f},{y:.6f},0" for x, y in pol.exterior.coords)

    with open(ruta, "w", encoding="utf8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2">'
                '<Document><name>Estratos 2018 (propuesta)</name>\n')
        for k, c in est.items():
            f.write(f'<Style id="{k}"><LineStyle><color>ff{c[2:]}</color><width>1.2</width></LineStyle>'
                    f'<PolyStyle><color>{c}</color></PolyStyle></Style>\n')
        for k in est:
            f.write(f"<Folder><name>{k}</name>\n")
            for _, r in g4[g4[columna] == k].iterrows():
                desc = " | ".join(f"{c}={float(r[c]):.3f}" for c in campos if c in r)
                f.write(f"<Placemark><name>{r.id_segmento}</name><description>{desc}</description>"
                        f"<styleUrl>#{k}</styleUrl><MultiGeometry>")
                for a in anillos(r.geometry):
                    f.write(f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{a}</coordinates>"
                            "</LinearRing></outerBoundaryIs></Polygon>")
                f.write("</MultiGeometry></Placemark>\n")
            f.write("</Folder>\n")
        f.write("</Document></kml>\n")


def leer_kml(ruta, tmp="/tmp/kmz_corr"):
    """Lee los polígonos de un KML o KMZ dibujado en Google Earth (todas sus capas).

    Parameters
    ----------
    ruta : str
        Archivo .kml o .kmz.
    tmp : str
        Carpeta donde se descomprime un KMZ.

    Returns
    -------
    geopandas.GeoDataFrame
        Polígonos en EPSG:4326, en 2D y con la geometría reparada.
    """
    import geopandas as gpd
    import pyogrio
    if ruta.lower().endswith(".kmz"):
        with zipfile.ZipFile(ruta) as z:
            k = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            z.extract(k, tmp)
        ruta = os.path.join(tmp, k)
    capas = [c for c, _ in pyogrio.list_layers(ruta)]
    g = pd.concat([gpd.read_file(ruta, layer=c) for c in capas], ignore_index=True)
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326)
    g = g[g.geometry.notna()].copy()
    g.geometry = g.geometry.force_2d().buffer(0)
    return g[g.geom_type.isin(["Polygon", "MultiPolygon"])]
