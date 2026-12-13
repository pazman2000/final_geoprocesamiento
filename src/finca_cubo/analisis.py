"""Métodos de series de tiempo por objeto: climatología, anomalías, quiebres, tendencias y trayectorias.

Todas las funciones reciben sus parámetros de forma explícita (sin variables globales),
para que el notebook 04 solo tenga que fijar los parámetros y llamarlas.
"""
import warnings

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------- series por objeto
def series_por_objeto(da, seg, ids=None):
    """Mediana espacial de cada objeto (segmento) en cada fecha.

    Parameters
    ----------
    da : xarray.DataArray
        Variable con dimensiones (tiempo, y, x); la primera dimensión debe ser el tiempo.
    seg : numpy.ndarray
        Raster de segmentos (y, x) con el identificador de cada objeto; 0 = fuera de la finca.
    ids : array-like, optional
        Identificadores a resumir; por defecto, todos los valores > 0 de ``seg``.

    Returns
    -------
    pandas.DataFrame
        Tabla fechas x objetos con la mediana de cada objeto. NaN = fecha sin dato válido.
    """
    seg = np.asarray(seg, dtype=np.int64)
    if ids is None:
        ids = np.unique(seg[seg > 0])
    tdim = da.dims[0]
    v = np.asarray(da.values).reshape(da.sizes[tdim], -1)
    s = seg.ravel()
    orden = np.argsort(s, kind="stable")
    s_ord = s[orden]
    out = {}
    for i in ids:
        a, b = np.searchsorted(s_ord, i), np.searchsorted(s_ord, i, side="right")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out[int(i)] = np.nanmedian(v[:, orden[a:b]], axis=1)
    return pd.DataFrame(out, index=pd.DatetimeIndex(da[tdim].values))


# --------------------------------------------------------------------------- climatología y anomalías
def climatologia(df, ref, min_obs=6, iteraciones=3):
    """Comportamiento típico de cada objeto: armónico anual ajustado de forma robusta.

    Ajusta ``y = b0 + b1 cos(2πm/12) + b2 sin(2πm/12)`` solo sobre los meses observados del
    periodo de referencia, con mínimos cuadrados repesados (pesos de Huber), de modo que un
    mes con nube residual no domine el ajuste. La dispersión es ``σp = 1,4826 × MAD`` de los
    residuos.

    Parameters
    ----------
    df : pandas.DataFrame
        Series mensuales (fechas x objetos), como las de ``series_por_objeto``.
    ref : slice
        Periodo de referencia, por ejemplo ``slice("2018-01-01", "2019-05-31")``.
    min_obs : int
        Mínimo de meses observados en la referencia para ajustar un objeto.
    iteraciones : int
        Número de iteraciones del repesado robusto.

    Returns
    -------
    tuple of (pandas.DataFrame, pandas.DataFrame, pandas.DataFrame, pandas.Series)
        ``(clim, p10, p90, sigma)``: valor esperado por mes del año (12 x objetos), límites
        de la banda de lo normal (clim ∓ 1,2816 σp) y dispersión robusta de cada objeto.
    """
    d = df.loc[ref]
    w = 2 * np.pi * d.index.month.values / 12
    X = np.column_stack([np.ones(len(d)), np.cos(w), np.sin(w)])
    m12 = 2 * np.pi * np.arange(1, 13) / 12
    X12 = np.column_stack([np.ones(12), np.cos(m12), np.sin(m12)])
    clim, sig = {}, {}
    for c in d.columns:
        y = d[c].values
        ok = np.isfinite(y)
        if ok.sum() < min_obs:
            clim[c], sig[c] = np.full(12, np.nan), np.nan
            continue
        peso = np.ones(ok.sum())
        for _ in range(iteraciones):
            b = np.linalg.lstsq(X[ok] * peso[:, None], y[ok] * peso, rcond=None)[0]
            r = y[ok] - X[ok] @ b
            s = 1.4826 * np.median(np.abs(r)) or 1e-6
            peso = np.clip(1.345 * s / np.maximum(np.abs(r), 1e-12), 0, 1)
        clim[c], sig[c] = X12 @ b, 1.4826 * np.median(np.abs(r))
    clim = pd.DataFrame(clim, index=range(1, 13))
    sigma = pd.Series(sig).replace(0, np.nan)
    return clim, clim - 1.2816 * sigma, clim + 1.2816 * sigma, sigma


def anomalias(df, clim_tupla):
    """Anomalía absoluta y estandarizada de cada mes frente a la climatología del objeto.

    Parameters
    ----------
    df : pandas.DataFrame
        Series mensuales observadas (fechas x objetos).
    clim_tupla : tuple
        Salida de ``climatologia`` para esa misma variable.

    Returns
    -------
    tuple of (pandas.DataFrame, pandas.DataFrame)
        ``(a, z)`` con ``a = observado − climatología`` y ``z = a / σp``. Los meses sin
        observación quedan como NaN: nunca se calculan anomalías sobre valores rellenados.
    """
    clim, _, _, sigma = clim_tupla
    esperado = clim.loc[df.index.month].set_axis(df.index)
    a = df - esperado
    return a, a / sigma


def primera_racha(z, z_umbral=2.0, persistencia=3, hueco_max=2, signo=-1):
    """Inicio de la primera racha de anomalías persistentes de un signo.

    Parameters
    ----------
    z : pandas.Series
        Anomalías estandarizadas de un objeto, indexadas por fecha.
    z_umbral : float
        Umbral de |z| para considerar un mes anómalo.
    persistencia : int
        Meses seguidos con anomalía del mismo signo para hablar de cambio y no de evento.
    hueco_max : int
        Meses sin dato (NaN) que se toleran dentro de una racha.
    signo : int
        -1 para anomalías negativas, +1 para positivas.

    Returns
    -------
    pandas.Timestamp
        Fecha del primer mes de la racha, o ``pd.NaT`` si no hay ninguna.
    """
    ok = z * signo > z_umbral
    cuenta, inicio, huecos = 0, None, 0
    for t, val in ok.items():
        if pd.isna(z.loc[t]):
            huecos += 1
            if huecos > hueco_max:
                cuenta, inicio, huecos = 0, None, 0
            continue
        huecos = 0
        if val:
            inicio = inicio or t
            cuenta += 1
            if cuenta >= persistencia:
                return inicio
        else:
            cuenta, inicio = 0, None
    return pd.NaT


def leer_oni(inicio, fin, url="https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"):
    """Índice Oceánico de El Niño (ONI) de la NOAA, mes central de cada trimestre móvil.

    Parameters
    ----------
    inicio, fin : str or pandas.Timestamp
        Periodo a devolver.
    url : str
        Dirección del archivo de texto del ONI (NOAA Climate Prediction Center).

    Returns
    -------
    pandas.Series or None
        Anomalía de temperatura (°C) por mes; None si no se pudo descargar.
    """
    try:
        oni = pd.read_csv(url, sep=r"\s+")
    except Exception as e:  # sin internet o servidor caído
        print("No se pudo leer el ONI:", e)
        return None
    mes_central = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
                   "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}
    oni["fecha"] = pd.to_datetime(dict(year=oni.YR, month=oni.SEAS.map(mes_central), day=1))
    return oni.set_index("fecha")["ANOM"].loc[inicio:fin]


# --------------------------------------------------------------------------- quiebres
def meses_entre(a, b):
    """Número de meses (valor absoluto) entre dos fechas."""
    return abs((a.year - b.year) * 12 + a.month - b.month)


def tendencia_stl(serie, stl_trend=13):
    """Componente de tendencia de STL (robusto) sobre una serie mensual interpolada.

    La tendencia se usa para describir y fechar, no para probar significancia.

    Parameters
    ----------
    serie : pandas.Series
        Serie mensual de un objeto (puede tener huecos).
    stl_trend : int
        Ventana de tendencia de STL (impar y mayor que 12).

    Returns
    -------
    pandas.Series or None
        Tendencia mensual, o None si la serie tiene más de 40 % de huecos o menos de 30 meses.
    """
    from statsmodels.tsa.seasonal import STL
    y = serie.copy()
    if y.isna().mean() > 0.4 or y.notna().sum() < 30:
        return None
    y = y.interpolate(limit_direction="both")
    return pd.Series(STL(y, period=12, trend=stl_trend, robust=True).fit().trend, index=y.index)


def candidatos_quiebre(serie, sigma, ref_ini, ref_fin, caida_min=0.0, z_umbral=2.0,
                       persistencia=3, stl_trend=13):
    """Inicios de los tramos en que la tendencia STL cae por debajo de su nivel de referencia.

    Un tramo es candidato si, después del periodo de referencia, la tendencia queda por debajo
    del nivel de referencia en más de ``max(z_umbral × σp, caida_min)`` durante al menos
    ``persistencia`` meses.

    Parameters
    ----------
    serie : pandas.Series
        Serie mensual del objeto.
    sigma : float
        Dispersión robusta del objeto (de ``climatologia``).
    ref_ini, ref_fin : str
        Periodo de referencia.
    caida_min : float
        Caída mínima con sentido físico (p. ej. 0,10 de NDVI o 1 dB).
    z_umbral, persistencia, stl_trend
        Ver ``primera_racha`` y ``tendencia_stl``.

    Returns
    -------
    tuple of (list of pandas.Timestamp, pandas.Series or None)
        Fechas de inicio de los tramos candidatos y la tendencia STL calculada.
    """
    tend = tendencia_stl(serie, stl_trend)
    if tend is None:
        return [], None
    nivel = tend.loc[ref_ini:ref_fin].median()
    umbral = max(z_umbral * sigma, caida_min)
    bajo = (tend < nivel - umbral).astype(int)
    grupo = (bajo != bajo.shift()).cumsum()
    largo = bajo.groupby(grupo).transform("sum") * bajo
    sel = largo >= persistencia
    inicios = [g.index[0] for _, g in largo[sel].groupby(grupo[sel])]
    return [t for t in inicios if t > pd.Timestamp(ref_fin)], tend


def fechar_quiebre(serie, sigma, z, ref_ini, ref_fin, caida_min=0.0, z_umbral=2.0,
                   persistencia=3, hueco_max=2, stl_trend=13, ventana_meses=6):
    """Fecha del primer quiebre respaldado por una racha de anomalías observadas.

    Como la tendencia STL está suavizada y adelanta el cambio, la fecha se toma de la primera
    racha de anomalías negativas observadas dentro de ± ``ventana_meses`` del tramo candidato.
    Un candidato sin racha observada se descarta como ruido.

    Parameters
    ----------
    serie : pandas.Series
        Serie mensual del objeto.
    sigma : float
        Dispersión robusta del objeto.
    z : pandas.Series
        Anomalías estandarizadas del objeto.
    ref_ini, ref_fin, caida_min, z_umbral, persistencia, hueco_max, stl_trend
        Ver ``candidatos_quiebre`` y ``primera_racha``.
    ventana_meses : int
        Semiancho de la ventana para buscar la racha alrededor del candidato.

    Returns
    -------
    tuple of (pandas.Timestamp, bool, pandas.Series or None)
        ``(fecha, rellenado, tendencia)``: fecha del quiebre (NaT si no hay), si cae en un
        tramo con al menos dos meses interpolados, y la tendencia STL.
    """
    cands, tend = candidatos_quiebre(serie, sigma, ref_ini, ref_fin, caida_min, z_umbral,
                                     persistencia, stl_trend)
    for t0 in cands:
        ventana = z.loc[t0 - pd.DateOffset(months=ventana_meses): t0 + pd.DateOffset(months=ventana_meses)]
        f = primera_racha(ventana, z_umbral, persistencia, hueco_max)
        if pd.notna(f):
            rell = serie.isna().loc[f - pd.DateOffset(months=1): f + pd.DateOffset(months=1)].sum() >= 2
            return f, bool(rell), tend
    return pd.NaT, False, tend


def aceptar_quiebre(f_opt, f_rad, hechos=(), max_desfase=2, ventana_hecho=3):
    """Regla de aceptación de un quiebre (Forkel et al., 2013: mejor perder un quiebre que inventarlo).

    Se acepta si lo registran los dos sensores con a lo sumo ``max_desfase`` meses de
    diferencia, o si alguno coincide con un hecho documentado.

    Parameters
    ----------
    f_opt, f_rad : pandas.Timestamp
        Fecha del quiebre óptico y del radar (NaT si no hay).
    hechos : iterable of pandas.Timestamp
        Fechas documentadas (p. ej. la notificación de la cuarentena).
    max_desfase : int
        Diferencia máxima en meses entre sensores.
    ventana_hecho : int
        Meses de tolerancia alrededor de un hecho documentado.

    Returns
    -------
    dict
        ``aceptado`` (bool), ``regla`` ("dos sensores", "hecho documentado" o ""),
        ``fecha_perdida`` y ``desfase`` (meses, óptico menos radar).
    """
    ambos = pd.notna(f_opt) and pd.notna(f_rad) and meses_entre(f_opt, f_rad) <= max_desfase
    solo = [f for f in (f_opt, f_rad) if pd.notna(f)]
    con_hecho = any(meses_entre(f, h) <= ventana_hecho for f in solo for h in hechos)
    aceptado = ambos or con_hecho
    desfase = ((f_opt.year - f_rad.year) * 12 + f_opt.month - f_rad.month
               if pd.notna(f_opt) and pd.notna(f_rad) else np.nan)
    return {"aceptado": aceptado,
            "regla": "dos sensores" if ambos else ("hecho documentado" if con_hecho else ""),
            "fecha_perdida": min(solo) if aceptado else pd.NaT,
            "desfase": desfase}


# --------------------------------------------------------------------------- tendencias graduales
def tendencia_mk(serie, hueco_max=2):
    """Mann–Kendall con corrección de Hamed y Rao y pendiente de Sen sobre medianas anuales.

    Además repite la prueba sin el primer y el último año (sensibilidad a los bordes) y aplica
    la prueba estacional de Hirsch sobre la serie mensual.

    Parameters
    ----------
    serie : pandas.Series
        Serie mensual de un objeto.
    hueco_max : int
        Meses consecutivos que se interpolan para la prueba estacional.

    Returns
    -------
    dict
        ``p``, ``sen`` (por año), ``p_sin_bordes``, ``sen_sin_bordes`` y ``p_estacional``.
    """
    import pymannkendall as mk
    anual = serie.groupby(serie.index.year).median().dropna()
    nulo = dict(p=np.nan, sen=np.nan, p_sin_bordes=np.nan, sen_sin_bordes=np.nan, p_estacional=np.nan)
    if len(anual) < 5:
        return nulo
    r = mk.hamed_rao_modification_test(anual.values)
    rb = mk.hamed_rao_modification_test(anual.values[1:-1]) if len(anual) >= 6 else None
    try:
        pe = mk.seasonal_test(serie.interpolate(limit=hueco_max).values, period=12).p
    except Exception:
        pe = np.nan
    return dict(p=r.p, sen=r.slope, p_sin_bordes=rb.p if rb else np.nan,
                sen_sin_bordes=rb.slope if rb else np.nan, p_estacional=pe)


def tendencias_con_fdr(series, ids, alpha=0.05, hueco_max=2):
    """Aplica ``tendencia_mk`` a cada objeto y controla la tasa de falsos descubrimientos.

    Parameters
    ----------
    series : pandas.DataFrame
        Series mensuales (fechas x objetos).
    ids : iterable
        Objetos a evaluar.
    alpha : float
        Nivel de la corrección de Benjamini–Hochberg.
    hueco_max : int
        Ver ``tendencia_mk``.

    Returns
    -------
    pandas.DataFrame
        Una fila por objeto con los resultados de ``tendencia_mk`` más ``q_fdr``,
        ``significativa`` y ``mismo_signo_sin_bordes``.
    """
    from scipy.stats import false_discovery_control
    t = pd.DataFrame({i: tendencia_mk(series[i], hueco_max) for i in ids}).T
    ok = t.p.notna()
    t["q_fdr"] = np.nan
    if ok.any():
        t.loc[ok, "q_fdr"] = false_discovery_control(t.loc[ok, "p"].astype(float).values)
    t["significativa"] = t.q_fdr <= alpha
    t["mismo_signo_sin_bordes"] = np.sign(t.sen) == np.sign(t.sen_sin_bordes)
    return t


# --------------------------------------------------------------------------- trayectorias
CLASES_TRAYECTORIA = ["Suelo expuesto o en preparación", "Pastos y arvenses estacionales",
                      "Rastrojo alto o vegetación leñosa", "Banano restablecido o resembrado",
                      "Sin datos suficientes"]


def estado_anual(nd, vh, vh_ref, vh_otra=np.nan, ndvi_suelo=0.35, meses_suelo=3,
                 ndvi_p10_denso=0.52, dvh_banano=-0.5, dvh_lenoso=-1.5, amp_estacional=0.20):
    """Estado de un objeto en un año, con reglas físicas sobre su propia serie (sin clasificador).

    Parameters
    ----------
    nd : pandas.Series
        NDVI mensual del objeto en ese año (solo meses observados).
    vh : pandas.Series
        VH (dB) mensual del objeto en ese año.
    vh_ref : float
        VH mediano del objeto en el periodo de referencia.
    vh_otra : float
        VH mediano de la otra cobertura ese año (NaN si no se conoce).
    ndvi_suelo, meses_suelo, ndvi_p10_denso, dvh_banano, dvh_lenoso, amp_estacional : float
        Umbrales de las reglas (ver notebook 04, sección 10b).

    Returns
    -------
    tuple of (str, dict)
        Estado (uno de ``CLASES_TRAYECTORIA``) y las métricas usadas para decidirlo.
    """
    nd, vh = nd.dropna(), vh.dropna()
    if len(nd) < 8 or len(vh) < 6:
        return CLASES_TRAYECTORIA[4], {}
    p10, p90 = nd.quantile(.1), nd.quantile(.9)
    suelo = int((nd < ndvi_suelo).sum())
    dvh = vh.median() - vh_ref
    dvh_otra = vh.median() - vh_otra if pd.notna(vh_otra) else np.nan
    m = dict(ndvi_p10=p10, ndvi_amp=p90 - p10, meses_suelo=suelo, dvh_ref=dvh, dvh_otra=dvh_otra)
    if suelo >= meses_suelo or (pd.notna(dvh_otra) and dvh_otra <= -1.5):
        return CLASES_TRAYECTORIA[0], m
    if dvh >= dvh_banano and p10 >= ndvi_p10_denso:
        return CLASES_TRAYECTORIA[3], m
    if p10 >= ndvi_p10_denso and dvh >= dvh_lenoso:
        return CLASES_TRAYECTORIA[2], m
    estacional = (p90 - p10) >= amp_estacional or p10 < ndvi_p10_denso
    return (CLASES_TRAYECTORIA[1] if estacional else CLASES_TRAYECTORIA[2]), m
