"""Validación con fotointerpretación: muestra estratificada por bloques espaciales y métricas.

Flujo:
1. ``muestra_estratificada`` elige objetos por categoría del mapa, repartidos en bloques
   espaciales para que los puntos no queden amontonados (autocorrelación espacial).
2. ``hoja_validacion`` escribe la hoja (CSV + KML) que el equipo llena mirando imágenes de alta
   resolución (Google Earth Pro, historial de imágenes) sin ver la categoría del mapa.
3. ``metricas_validacion`` compara la hoja llena con el mapa: precisión, detección (recall),
   error de fecha y prueba de McNemar entre óptico solo, radar solo y la regla combinada.
"""
import numpy as np
import pandas as pd


def muestra_estratificada(objetos, columna="categoria", n_por_clase=30, bloque_m=500, semilla=42):
    """Muestra estratificada por categoría con a lo sumo un objeto por bloque espacial y categoría.

    Parameters
    ----------
    objetos : geopandas.GeoDataFrame
        Objetos con ``id_segmento``, la categoría del mapa y la geometría en un CRS métrico.
    columna : str
        Columna con la categoría del mapa (estrato de la muestra).
    n_por_clase : int
        Objetos por categoría (si la categoría tiene menos, se toman todos).
    bloque_m : float
        Lado del bloque espacial en metros.
    semilla : int
        Semilla del generador aleatorio, para que la muestra sea reproducible.

    Returns
    -------
    geopandas.GeoDataFrame
        Objetos elegidos con las columnas ``bloque`` y ``peso`` (inverso de la probabilidad de
        inclusión, para estimar proporciones de toda la finca).
    """
    rng = np.random.default_rng(semilla)
    g = objetos.copy()
    c = g.geometry.representative_point()
    g["bloque"] = ((c.x // bloque_m).astype(int).astype(str) + "_" + (c.y // bloque_m).astype(int).astype(str))
    elegidos = []
    for clase, sub in g.groupby(columna):
        # un objeto al azar por bloque; luego bloques al azar hasta completar n
        uno = sub.groupby("bloque", group_keys=False).apply(lambda d: d.sample(1, random_state=int(rng.integers(1e9))))
        uno = uno.sample(frac=1, random_state=int(rng.integers(1e9)))
        if len(uno) < n_por_clase:   # pocos bloques: completa con otros objetos de la categoría
            resto = sub.drop(uno.index)
            extra = resto.sample(min(len(resto), n_por_clase - len(uno)), random_state=int(rng.integers(1e9)))
            uno = pd.concat([uno, extra])
        sel = uno.head(n_por_clase).copy()
        sel["peso"] = len(sub) / len(sel)
        elegidos.append(sel)
    return pd.concat(elegidos)


def hoja_validacion(muestra, ruta_csv, ruta_kml=None, anios=range(2018, 2026)):
    """Escribe la hoja ciega de fotointerpretación.

    La hoja NO incluye la categoría del mapa: quien interpreta solo ve el número del objeto.

    Parameters
    ----------
    muestra : geopandas.GeoDataFrame
        Salida de ``muestra_estratificada``.
    ruta_csv : str
        Hoja a llenar (una fila por objeto).
    ruta_kml : str, optional
        KML con los objetos numerados para abrir en Google Earth Pro.
    anios : iterable of int
        Años para los que se anota la cobertura observada.

    Returns
    -------
    pandas.DataFrame
        La hoja vacía.
    """
    hoja = pd.DataFrame({"id_segmento": muestra.id_segmento.values})
    hoja["banano_2018"] = ""            # si / no / no se ve
    hoja["hubo_perdida"] = ""           # si / no / no se ve
    hoja["fecha_perdida_aaaa_mm"] = ""  # primera imagen sin banano (aproximada)
    hoja["imagen_antes"] = ""           # fecha de la última imagen con banano
    hoja["imagen_despues"] = ""         # fecha de la primera imagen sin banano
    for a in anios:
        hoja[f"cobertura_{a}"] = ""     # banano / suelo / pasto / rastrojo / otra / no se ve
    hoja["confianza"] = ""              # alta / media / baja
    hoja["interprete"] = ""
    hoja["notas"] = ""
    hoja.to_csv(ruta_csv, index=False, encoding="utf-8-sig")
    if ruta_kml:
        g = muestra.to_crs(4326)
        with open(ruta_kml, "w", encoding="utf8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
                    '<name>Muestra de validación</name><Style id="m"><LineStyle><color>ff00ffff</color><width>2</width>'
                    '</LineStyle><PolyStyle><fill>0</fill></PolyStyle></Style>\n')
            for _, r in g.iterrows():
                polys = r.geometry.geoms if r.geometry.geom_type == "MultiPolygon" else [r.geometry]
                f.write(f"<Placemark><name>{r.id_segmento}</name><styleUrl>#m</styleUrl><MultiGeometry>")
                for p in polys:
                    co = " ".join(f"{x:.6f},{y:.6f},0" for x, y in p.exterior.coords)
                    f.write(f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{co}</coordinates>"
                            "</LinearRing></outerBoundaryIs></Polygon>")
                f.write("</MultiGeometry></Placemark>\n")
            f.write("</Document></kml>\n")
    return hoja


def _si(x):
    return str(x).strip().lower() in {"si", "sí", "s", "yes", "1", "true"}


def _no(x):
    return str(x).strip().lower() in {"no", "n", "0", "false"}


def mcnemar(a_ok, b_ok):
    """Prueba de McNemar (exacta, binomial) entre dos métodos evaluados sobre los mismos objetos.

    Parameters
    ----------
    a_ok, b_ok : array-like of bool
        Si cada método acertó en cada objeto.

    Returns
    -------
    dict
        ``b`` (acierta A y falla B), ``c`` (falla A y acierta B) y ``p`` (bilateral).
    """
    from scipy.stats import binomtest
    a_ok, b_ok = np.asarray(a_ok, bool), np.asarray(b_ok, bool)
    b = int((a_ok & ~b_ok).sum())
    c = int((~a_ok & b_ok).sum())
    p = binomtest(b, b + c, 0.5).pvalue if b + c else 1.0
    return {"b": b, "c": c, "p": p}


def metricas_validacion(hoja, mapa, pesos=None):
    """Compara la fotointerpretación con el mapa.

    Parameters
    ----------
    hoja : pandas.DataFrame
        Hoja llena (``hoja_validacion``); se usan ``id_segmento``, ``hubo_perdida`` y
        ``fecha_perdida_aaaa_mm``. Las filas con "no se ve" se excluyen.
    mapa : pandas.DataFrame
        Una fila por objeto con ``id_segmento``, ``aceptado`` (bool, regla combinada),
        ``quiebre_optico``, ``quiebre_radar`` y ``fecha_perdida``.
    pesos : pandas.Series, optional
        Peso de cada objeto (inverso de la probabilidad de inclusión), indexado por id.

    Returns
    -------
    dict
        ``tabla`` (matriz de confusión), ``por_metodo`` (precisión, detección, exactitud y
        n para óptico solo, radar solo y regla combinada), ``error_fecha`` (meses, mapa menos
        referencia) y ``mcnemar`` (combinada frente a cada sensor solo).
    """
    h = hoja.copy()
    h = h[h.hubo_perdida.map(lambda x: _si(x) or _no(x))]
    d = h.merge(mapa, on="id_segmento", how="inner")
    ref = d.hubo_perdida.map(_si).values
    w = d.id_segmento.map(pesos).fillna(1).values if pesos is not None else np.ones(len(d))
    metodos = {"óptico solo": d.quiebre_optico.notna().values,
               "radar solo": d.quiebre_radar.notna().values,
               "regla combinada": d.aceptado.astype(bool).values}
    filas = {}
    for k, pred in metodos.items():
        vp = (w * (pred & ref)).sum(); fp = (w * (pred & ~ref)).sum(); fn = (w * (~pred & ref)).sum()
        filas[k] = {"precision": vp / (vp + fp) if vp + fp else np.nan,
                    "deteccion": vp / (vp + fn) if vp + fn else np.nan,
                    "exactitud": (w * (pred == ref)).sum() / w.sum(),
                    "n": len(d)}
    tabla = pd.crosstab(pd.Series(metodos["regla combinada"], name="mapa: pérdida"),
                        pd.Series(ref, name="referencia: pérdida"))
    f_ref = pd.to_datetime(d.fecha_perdida_aaaa_mm.astype(str).str.strip(), format="%Y-%m", errors="coerce")
    f_map = pd.to_datetime(d.fecha_perdida)
    ok = f_ref.notna() & f_map.notna() & metodos["regla combinada"] & ref
    err = ((f_map[ok].dt.year - f_ref[ok].dt.year) * 12 + f_map[ok].dt.month - f_ref[ok].dt.month)
    error_fecha = {"n": int(ok.sum()), "mediana": float(err.median()) if len(err) else np.nan,
                   "mediana_abs": float(err.abs().median()) if len(err) else np.nan,
                   "dentro_3_meses": float((err.abs() <= 3).mean()) if len(err) else np.nan}
    acierto = {k: v == ref for k, v in metodos.items()}
    return {"tabla": tabla,
            "por_metodo": pd.DataFrame(filas).T,
            "error_fecha": error_fecha,
            "mcnemar": {f"combinada vs {k}": mcnemar(acierto["regla combinada"], acierto[k])
                        for k in ("óptico solo", "radar solo")}}
