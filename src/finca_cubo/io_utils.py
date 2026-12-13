"""Lectura de vectores (KML, KMZ, zip de shapefile, GeoJSON, GPKG) y conversión de clases."""
import os
import zipfile
import numpy as np
import pandas as pd
import geopandas as gpd
import pyogrio


def leer_vector(ruta, tmp="/tmp/kmz_finca"):
    ruta = str(ruta)
    bajo = ruta.lower()
    if bajo.endswith(".kmz"):
        with zipfile.ZipFile(ruta) as z:
            kml = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            z.extract(kml, tmp)
        ruta, bajo = os.path.join(tmp, kml), "x.kml"
    if bajo.endswith(".zip"):
        ruta = "zip://" + ruta
    if bajo.endswith(".kml"):
        capas = [c for c, _ in pyogrio.list_layers(ruta)]
        g = pd.concat([gpd.read_file(ruta, layer=c) for c in capas], ignore_index=True)
        return gpd.GeoDataFrame(g, geometry="geometry", crs=4326)   # KML siempre es WGS84
    return gpd.read_file(ruta)


def a_id_clase(v, clases):
    """Convierte un valor (número o nombre de clase) al id de clase; None si no se reconoce."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    s = str(v).strip().lower()
    s = s[:-2] if s.endswith(".0") else s
    for k, nombre in clases.items():
        if s == str(k) or s == nombre.lower():
            return k
    return None
