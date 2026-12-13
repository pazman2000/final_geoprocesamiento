"""Estadísticos por segmento a partir de un ráster de etiquetas (0 = fuera, 1..N = segmentos)."""
import numpy as np


def zonal_mean(lab, arr, n=None):
    n = int(lab.max()) if n is None else n
    ok = np.isfinite(arr) & (lab > 0)
    cnt = np.bincount(lab[ok], minlength=n + 1)
    suma = np.bincount(lab[ok], weights=arr[ok].astype("float64"), minlength=n + 1)
    return np.where(cnt > 0, suma / np.maximum(cnt, 1), np.nan)[1:]


def zonal_std(lab, arr, n=None):
    m = zonal_mean(lab, arr, n)
    m2 = zonal_mean(lab, arr.astype("float64") ** 2, n)
    return np.sqrt(np.clip(m2 - m ** 2, 0, None))
