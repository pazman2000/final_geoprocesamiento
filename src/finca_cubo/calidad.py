"""Control de calidad de la adquisición: escenas por mes, tiles duplicados y observaciones válidas."""
import numpy as np
import pandas as pd


def escenas_por_mes(tab):
    """Número de escenas y de días de adquisición distintos por mes.

    Parameters
    ----------
    tab : pandas.DataFrame
        Catálogo de escenas con columnas ``fecha`` y ``tile`` (``escenas_s2.csv``).

    Returns
    -------
    pandas.DataFrame
        Índice mensual con ``escenas`` (ítems STAC), ``dias`` (fechas únicas) y
        ``nubes_mediana`` (% de nubes de la escena completa).
    """
    t = tab.copy()
    t["fecha"] = pd.to_datetime(t["fecha"])
    t["mes"] = t.fecha.dt.to_period("M").dt.to_timestamp()
    out = t.groupby("mes").agg(escenas=("id", "size"), dias=("fecha", lambda f: f.dt.date.nunique()),
                               nubes_mediana=("nubes_escena", "median"))
    meses = pd.date_range(out.index.min(), out.index.max(), freq="MS")
    return out.reindex(meses, fill_value=0).rename_axis("mes")


def tiles_duplicados(tab):
    """Días en que la finca aparece en más de un tile MGRS (misma pasada, dos productos).

    Con ``groupby="solar_day"`` en odc-stac, esos productos se unen en un solo mosaico por día,
    de modo que la mediana mensual no cuenta dos veces la misma observación.

    Parameters
    ----------
    tab : pandas.DataFrame
        Catálogo de escenas con ``fecha`` y ``tile``.

    Returns
    -------
    pandas.DataFrame
        Una fila por día con ``tiles`` (cuántos) y ``lista`` (cuáles), solo para días con más de uno.
    """
    t = tab.copy()
    t["dia"] = pd.to_datetime(t["fecha"]).dt.date
    g = t.groupby("dia").tile.agg(tiles="nunique", lista=lambda s: ",".join(sorted(set(s))))
    return g[g.tiles > 1]


def obs_validas_por_pixel(ds_val, en_finca, var="NDVI"):
    """Número de fechas con dato válido (sin nube, sombra ni vacío) en cada píxel.

    Parameters
    ----------
    ds_val : xarray.Dataset
        Escenas diarias ya enmascaradas (NaN = no válido).
    en_finca : xarray.DataArray of bool
        Píxeles dentro de la finca.
    var : str
        Variable con la que se cuenta.

    Returns
    -------
    tuple of (xarray.DataArray, xarray.DataArray)
        Total de observaciones válidas por píxel en todo el periodo y meses con al menos
        una observación válida por píxel; ambos con NaN fuera de la finca.
    """
    ok = ds_val[var].notnull()
    total = ok.sum("time").where(en_finca).rename("obs_validas")
    meses = ok.resample(time="1MS").max().sum("time").where(en_finca).rename("meses_con_dato")
    return total, meses
