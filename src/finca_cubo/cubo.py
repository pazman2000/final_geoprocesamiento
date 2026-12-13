"""Construcción, almacenamiento y consulta del cubo de datos (xarray + Zarr).

Estructura del cubo (una sola grilla y/x en el CRS de trabajo; un eje de tiempo por sensor):
  time_s2      Sentinel-2 mensual: B03, B04, B08, B11, NDVI, NDWI_gao, NDWI_mcfeeters, n_obs_s2
  time_s1      Sentinel-1 mensual: vv_db, vh_db, vh_menos_vv_db
  time_palsar  ALOS PALSAR anual: palsar_HH_db, palsar_HV_db           (si existe)
  time_nisar   NISAR por escena: nisar_HH_db, nisar_HV_db              (si existe)
  anio         (opcional) clasificación por año: clase (uint8; 0 = fuera de la finca)
  (y, x)       segmento (id), estrato 2018 (1 = banano, 2 = otra cobertura), en_finca
"""
import os
import glob
import re
import json
import hashlib
import platform
import datetime as dt
import importlib.metadata as imd
import numpy as np
import pandas as pd
import xarray as xr
import rioxarray  # noqa: F401  (registra .rio)
import pyproj
import geopandas as gpd
import rasterio.features

from . import __version__

DICC = {
    "B03": ("reflectancia (0-1)", "Sentinel-2 verde, mediana mensual", "Sentinel-2 L2A"),
    "B04": ("reflectancia (0-1)", "Sentinel-2 rojo, mediana mensual", "Sentinel-2 L2A"),
    "B08": ("reflectancia (0-1)", "Sentinel-2 infrarrojo cercano, mediana mensual", "Sentinel-2 L2A"),
    "B11": ("reflectancia (0-1)", "Sentinel-2 infrarrojo de onda corta, mediana mensual", "Sentinel-2 L2A"),
    "NDVI": ("índice", "(B08-B04)/(B08+B04), mediana mensual", "Sentinel-2 L2A"),
    "NDWI_gao": ("índice", "(B08-B11)/(B08+B11): agua en la vegetación", "Sentinel-2 L2A"),
    "NDWI_mcfeeters": ("índice", "(B03-B08)/(B03+B08): cuerpos de agua", "Sentinel-2 L2A"),
    "n_obs_s2": ("meses", "observaciones válidas por mes (de al menos un píxel)", "Sentinel-2 L2A"),
    "vv_db": ("dB", "Sentinel-1 RTC VV gamma0, mediana mensual", "Sentinel-1 RTC"),
    "vh_db": ("dB", "Sentinel-1 RTC VH gamma0, mediana mensual", "Sentinel-1 RTC"),
    "vh_menos_vv_db": ("dB", "VH - VV", "Sentinel-1 RTC"),
    "palsar_HH_db": ("dB", "ALOS PALSAR HH gamma0, mosaico anual", "ALOS PALSAR (JAXA)"),
    "palsar_HV_db": ("dB", "ALOS PALSAR HV gamma0, mosaico anual", "ALOS PALSAR (JAXA)"),
    "nisar_HH_db": ("dB", "NISAR GCOV HHHH gamma0 por escena", "NISAR (NASA-ISRO)"),
    "nisar_HV_db": ("dB", "NISAR GCOV HVHV gamma0 por escena", "NISAR (NASA-ISRO)"),
    "clase": ("clase", "clasificación de cobertura por año (0 = fuera de la finca)", "clasificación del proyecto"),
    "segmento": ("id", "identificador del segmento (0 = fuera de la finca)", "segmentación del proyecto"),
    "anio_erradicacion": ("año", "año estimado de erradicación (0 = sin erradicación detectada)", "clasificación del proyecto"),
    "estrato": ("código", "estrato en 2018: 1 = banano, 2 = otra cobertura, 0 = fuera de la finca", "estratos_2018.csv (interpretación visual)"),
    "en_finca": ("booleano", "píxel dentro del polígono de la finca", "finca.geojson"),
}


def _grilla(ds, ref):
    """Lleva ds a la grilla espacial de ref (vecino más cercano)."""
    tol = abs(float(ref.x[1] - ref.x[0]))
    return ds.reindex(y=ref.y, x=ref.x, method="nearest", tolerance=tol)


def _ras(ruta, ref, dtype):
    da = rioxarray.open_rasterio(ruta).squeeze(drop=True).drop_vars(["band", "spatial_ref"], errors="ignore")
    if da.shape == (ref.sizes["y"], ref.sizes["x"]):
        da = da.assign_coords(y=ref.y, x=ref.x)
    else:
        da = da.reindex(y=ref.y, x=ref.x, method="nearest", tolerance=abs(float(ref.x[1] - ref.x[0])))
    da = da.fillna(0).astype(dtype)
    da.attrs.clear()
    da.encoding.clear()
    return da


def construir_cubo(p, fuente_clase=None):
    """Reúne compuestos S2/S1 (y L si existen), segmentos y estratos en un único Dataset.
    fuente_clase: None (por defecto, sin clasificación), 'auto' o 'supervisada' para versiones anteriores del proyecto."""
    ruta_s2 = p.ruta("composites_s2_mensual.nc")
    if not os.path.exists(ruta_s2):
        raise FileNotFoundError(f"Falta {ruta_s2}: ejecuta el notebook 01.")
    s2 = xr.open_dataset(ruta_s2).load()
    ruta_f = p.ruta("finca.geojson")
    aoi = gpd.read_file(ruta_f).to_crs(4326) if os.path.exists(ruta_f) else None
    crs = s2.rio.crs
    if crs is None:
        if aoi is None:
            raise ValueError("El composite no trae CRS y falta finca.geojson para estimarlo.")
        crs = aoi.estimate_utm_crs()
    crs = pyproj.CRS.from_user_input(crs)
    ref = s2[["y", "x"]]

    ds = xr.Dataset(coords={"y": s2.y, "x": s2.x})
    for v in ["B03", "B04", "B08", "B11", "NDVI", "NDWI_gao", "NDWI_mcfeeters"]:
        if v in s2:
            ds[v] = s2[v].rename(time="time_s2")
    if "n_obs" in s2:
        ds["n_obs_s2"] = s2["n_obs"].rename(time="time_s2")

    def _opt(nombre, tiempo, prefijo=""):
        ruta = p.ruta(nombre)
        if not os.path.exists(ruta):
            return
        d = _grilla(xr.open_dataset(ruta).load(), ref)
        for v in d.data_vars:
            if "time" in d[v].dims:
                ds[prefijo + v] = d[v].rename(time=tiempo)

    _opt("composites_s1_mensual.nc", "time_s1")
    _opt("composites_palsar_anual.nc", "time_palsar", "palsar_")
    _opt("composites_nisar_mensual.nc", "time_nisar", "nisar_")

    if os.path.exists(p.ruta("segmentos.tif")):
        ds["segmento"] = _ras(p.ruta("segmentos.tif"), ref, "int32")

    ruta_est = p.ruta("estratos_2018.csv")
    if "segmento" in ds and os.path.exists(ruta_est):
        est = pd.read_csv(ruta_est)
        cod = est.set_index("id_segmento")["estrato"].str.lower().map({"banano": 1, "otra": 2}).fillna(2).astype("int8")
        lut = np.zeros(int(ds["segmento"].max()) + 1, dtype="int8")
        idx = cod.index[cod.index <= len(lut) - 1]
        lut[idx.values] = cod.loc[idx].values
        seg_v = ds["segmento"].values
        ds["estrato"] = (("y", "x"), np.where(seg_v > 0, np.where(lut[seg_v] == 0, 2, lut[seg_v]), 0).astype("int8"))
        ds["estrato"].attrs["flag_values"] = [0, 1, 2]
        ds["estrato"].attrs["flag_meanings"] = "fuera_de_la_finca banano otra_cobertura"

    prefijo = {"auto": "auto_clasificacion_", "supervisada": "clasificacion_"}.get(fuente_clase)
    archivos = sorted(glob.glob(p.ruta(prefijo + "[0-9][0-9][0-9][0-9].tif"))) if prefijo else []
    if archivos:
        anios = [int(re.search(r"(\d{4})\.tif$", a).group(1)) for a in archivos]
        ds["clase"] = xr.concat([_ras(a, ref, "uint8") for a in archivos], dim=pd.Index(anios, name="anio"))
        ds["clase"].attrs["flag_values"] = list(p.clases)
        ds["clase"].attrs["flag_meanings"] = " ".join(n.replace(" ", "_").replace(",", "") for n in p.clases.values())
    ruta_e = p.ruta("auto_erradicacion_anio.tif")
    if fuente_clase == "auto" and os.path.exists(ruta_e):
        ds["anio_erradicacion"] = _ras(ruta_e, ref, "uint16")
    if aoi is not None:
        tr = s2.rio.write_crs(crs).rio.transform()
        m = rasterio.features.rasterize([(aoi.to_crs(crs).geometry.iloc[0], 1)], out_shape=(ref.sizes["y"], ref.sizes["x"]),
                                        transform=tr, fill=0, all_touched=True).astype(bool)
        ds["en_finca"] = (("y", "x"), m)

    for v in ds.data_vars:
        if v in DICC:
            u, d, f = DICC[v]
            ds[v].attrs.update({"units": u, "long_name": d, "fuente": f})
    fuentes = sorted({DICC[v][2] for v in ds.data_vars if v in DICC})
    ds = ds.rio.write_crs(crs)
    ds.attrs.update({
        "titulo": f"Cubo de datos finca {p.nombre}", "proyecto": p.nombre,
        "creado_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "epsg": int(crs.to_epsg() or 0), "resolucion_m": abs(float(s2.x[1] - s2.x[0])),
        "fuentes": "; ".join(fuentes), "version_paquete": __version__,
        "clases": json.dumps({str(k): v for k, v in p.clases.items()}, ensure_ascii=False),
    })
    return ds


def guardar_zarr(ds, ruta, chunk_xy=256, chunk_t=12):
    ch = {"y": chunk_xy, "x": chunk_xy}
    for d in ds.dims:
        if str(d).startswith("time"):
            ch[d] = chunk_t
        elif d == "anio":
            ch[d] = 1
    ds.chunk({k: v for k, v in ch.items() if k in ds.dims}).to_zarr(ruta, mode="w")
    return ruta


def abrir_cubo(ruta):
    ds = xr.open_zarr(ruta)
    if ds.rio.crs is None and ds.attrs.get("epsg"):
        ds = ds.rio.write_crs(int(ds.attrs["epsg"]))
    return ds


def diccionario_datos(ds):
    filas = []
    for v in ds.data_vars:
        da = ds[v]
        tdim = next((d for d in da.dims if str(d).startswith("time") or d == "anio"), None)
        cob = ""
        if tdim is not None:
            t = ds[tdim].values
            cob = f"{str(t.min())[:10]} a {str(t.max())[:10]} ({len(t)})"
        validos = float(da.notnull().mean().compute()) if da.dtype.kind == "f" else np.nan
        filas.append({"variable": v, "dims": ",".join(map(str, da.dims)), "dtype": str(da.dtype),
                      "unidad": da.attrs.get("units", ""), "descripcion": da.attrs.get("long_name", ""),
                      "fuente": da.attrs.get("fuente", ""), "cobertura_temporal": cob, "fraccion_valida": round(validos, 3)})
    return pd.DataFrame(filas)


def _sha256(ruta, bloque=1 << 20):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(bloque), b""):
            h.update(b)
    return h.hexdigest()


def procedencia(p, ds, extra=None):
    """Registro de dónde sale cada dato: archivos fuente con su huella, versiones de paquetes y parámetros."""
    fuentes = []
    for a in sorted(glob.glob(p.ruta("*"))):
        if a.lower().endswith((".nc", ".tif", ".geojson", ".gpkg", ".csv", ".joblib")) and os.path.isfile(a):
            fuentes.append({"archivo": os.path.basename(a), "bytes": os.path.getsize(a), "sha256": _sha256(a),
                            "modificado": dt.datetime.fromtimestamp(os.path.getmtime(a), dt.timezone.utc).isoformat(timespec="seconds")})
    vers = {}
    for pk in ["xarray", "numpy", "pandas", "rioxarray", "zarr", "geopandas", "rasterio", "scikit-learn"]:
        try:
            vers[pk] = imd.version(pk)
        except Exception:
            pass
    out = {"creado_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "python": platform.python_version(), "paquetes": vers, "version_finca_cubo": __version__,
           "proyecto": {"nombre": p.nombre, "anio_ref": p.anio_ref, "clases": p.clases},
           "dimensiones": {str(k): int(v) for k, v in ds.sizes.items()}, "archivos_fuente": fuentes}
    if extra:
        out["extra"] = extra
    return out


# ---------- consultas ----------
def serie_segmento(ds, id_seg, var="NDVI"):
    """Mediana del segmento a lo largo del tiempo."""
    return ds[var].where(ds["segmento"] == id_seg).compute().median(("y", "x"), skipna=True)


def serie_punto(ds, lon, lat, var="NDVI"):
    """Serie del píxel más cercano a (lon, lat) en WGS84."""
    x, y = pyproj.Transformer.from_crs(4326, ds.rio.crs, always_xy=True).transform(lon, lat)
    return ds[var].sel(x=x, y=y, method="nearest")


def area_por_clase(ds, clases):
    """Hectáreas por clase y año (filas = clase, columnas = año)."""
    px_ha = abs(float(ds.x[1] - ds.x[0]) * float(ds.y[1] - ds.y[0])) / 1e4
    cl = ds["clase"].compute()
    cols = {n: ((cl == k).sum(("y", "x")) * px_ha).to_series() for k, n in clases.items()}
    return pd.DataFrame(cols).T.round(2)


def perfil_por_clase(ds, anio, var, clases, tiempo="time_s2"):
    """Mediana anual de una variable dentro de cada clase del mapa del mismo año."""
    sub = ds[var].sel({tiempo: slice(f"{anio}-01-01", f"{anio}-12-31")}).median(tiempo, skipna=True).compute()
    cl = ds["clase"].sel(anio=anio).compute()
    return pd.Series({n: float(sub.where(cl == k).median(skipna=True)) for k, n in clases.items()})


def area_por_estrato(ds):
    """Hectáreas de cada estrato de 2018."""
    px_ha = abs(float(ds.x[1] - ds.x[0]) * float(ds.y[1] - ds.y[0])) / 1e4
    e = ds["estrato"].compute()
    return pd.Series({"banano": float((e == 1).sum()) * px_ha, "otra cobertura": float((e == 2).sum()) * px_ha}).round(2)


def serie_estrato(ds, var, estrato=1):
    """Mediana espacial de una variable dentro de un estrato (1 = banano, 2 = otra), mes a mes."""
    return ds[var].where(ds["estrato"] == estrato).compute().median(("y", "x"), skipna=True)


def resumen(ds):
    print(ds.attrs.get("titulo", "cubo"), "| EPSG", ds.attrs.get("epsg"), "|", ds.attrs.get("resolucion_m"), "m")
    print("dimensiones:", dict(ds.sizes))
    print("variables:", ", ".join(ds.data_vars))
