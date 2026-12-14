"""Pruebas rápidas de los métodos con series sintéticas (no requieren descargar imágenes)."""
import numpy as np
import pandas as pd
import finca_cubo as fc

FECHAS = pd.date_range("2018-01-01", "2025-12-01", freq="MS")
REF = slice("2018-01-01", "2019-05-31")


def serie(caida_desde=None, ruido=0.02, semilla=0):
    rng = np.random.default_rng(semilla)
    y = 0.75 + 0.05 * np.sin(2 * np.pi * FECHAS.month.values / 12) + rng.normal(0, ruido, len(FECHAS))
    if caida_desde:
        y[FECHAS >= caida_desde] -= 0.35
    return pd.Series(y, index=FECHAS)


def test_climatologia_y_anomalias():
    df = pd.DataFrame({1: serie(), 2: serie("2020-03-01", semilla=1)})
    clim = fc.climatologia(df, REF)
    a, z = fc.anomalias(df, clim)
    assert clim[0].shape == (12, 2)
    assert z.loc["2021", 2].median() < -2      # objeto erradicado: anomalía fuerte
    assert abs(z.loc["2021", 1].median()) < 2  # objeto estable: dentro de lo normal


def test_primera_racha_y_quiebre():
    s = serie("2020-03-01")
    df = s.to_frame(1)
    clim = fc.climatologia(df, REF)
    _, z = fc.anomalias(df, clim)
    assert fc.primera_racha(z[1]) == pd.Timestamp("2020-03-01")
    f, _, tend = fc.fechar_quiebre(s, clim[3][1], z[1], "2018-01-01", "2019-05-31", caida_min=0.10)
    assert fc.meses_entre(f, pd.Timestamp("2020-03-01")) <= 2
    assert tend is not None


def test_sin_quiebre_en_serie_estable():
    s = serie()
    clim = fc.climatologia(s.to_frame(1), REF)
    _, z = fc.anomalias(s.to_frame(1), clim)
    f, _, _ = fc.fechar_quiebre(s, clim[3][1], z[1], "2018-01-01", "2019-05-31", caida_min=0.10)
    assert pd.isna(f)


def test_aceptar_quiebre():
    t = pd.Timestamp
    assert fc.aceptar_quiebre(t("2020-03-01"), t("2020-04-01"))["regla"] == "dos sensores"
    assert fc.aceptar_quiebre(t("2019-07-01"), pd.NaT, hechos=[t("2019-06-01")])["regla"] == "hecho documentado"
    assert not fc.aceptar_quiebre(t("2022-01-01"), pd.NaT)["aceptado"]


def test_tendencias_con_fdr():
    df = pd.DataFrame({i: serie(semilla=i) for i in range(5)})
    t = fc.tendencias_con_fdr(df, df.columns)
    assert {"p", "sen", "q_fdr", "significativa"} <= set(t.columns)


def test_validacion_sintetica(tmp_path):
    import geopandas as gpd
    from shapely.geometry import box
    n = 120
    g = gpd.GeoDataFrame({"id_segmento": range(1, n + 1),
                          "categoria": np.where(np.arange(n) < 60, "pérdida abrupta", "estable")},
                         geometry=[box(i * 60, 0, i * 60 + 50, 50) for i in range(n)], crs=32618)
    m = fc.muestra_estratificada(g, n_por_clase=20, bloque_m=500)
    assert m.groupby("categoria").size().eq(20).all()
    hoja = fc.hoja_validacion(m, tmp_path / "hoja.csv", tmp_path / "hoja.kml")
    assert "categoria" not in hoja.columns          # hoja ciega
    hoja["hubo_perdida"] = np.where(m.categoria.values == "pérdida abrupta", "si", "no")
    hoja["fecha_perdida_aaaa_mm"] = np.where(hoja.hubo_perdida == "si", "2019-08", "")
    perdida = m.categoria.values == "pérdida abrupta"
    mapa = pd.DataFrame({"id_segmento": m.id_segmento.values, "aceptado": perdida,
                         "quiebre_optico": np.where(perdida, pd.Timestamp("2019-09-01"), pd.NaT),
                         "quiebre_radar": pd.NaT, "fecha_perdida": np.where(perdida, pd.Timestamp("2019-09-01"), pd.NaT)})
    r = fc.metricas_validacion(hoja, mapa)
    assert r["por_metodo"].loc["regla combinada", "precision"] == 1
    assert r["error_fecha"]["mediana"] == 1


def test_referencia_clase_por_objeto_y_metricas():
    import numpy as np
    import pandas as pd
    from finca_cubo.referencia import clase_por_objeto, comparar_estados
    seg = np.array([[1, 1, 2, 2], [1, 1, 2, 2], [0, 0, 3, 3]])
    wc = np.array([[10, 10, 30, 30], [10, 30, 30, 30], [0, 0, 0, 40]])
    co = clase_por_objeto(seg, wc, min_pix=1).set_index("id_segmento")
    assert co.loc[1, "clase"] == 10 and abs(co.loc[1, "fraccion"] - 0.75) < 1e-9
    assert co.loc[2, "clase"] == 30 and co.loc[3, "n_pix"] == 1
    cad = pd.Series({1: "leñosa", 2: "herbácea", 3: "leñosa", 4: "herbácea"})
    ref = pd.Series({1: "leñosa", 2: "herbácea", 3: "herbácea", 4: "herbácea"})
    m, me = comparar_estados(cad, ref)
    assert me["n"] == 4 and me["concordancia"] == 0.75
    assert me["precision"] == 0.5 and me["deteccion"] == 1.0
    assert abs(me["kappa"] - 0.5) < 1e-9
