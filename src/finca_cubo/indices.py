"""Índices espectrales y conversiones radiométricas."""
import numpy as np


def indice_norm(a, b):
    """(a - b) / (a + b), NaN donde la suma no es positiva. NDVI = indice_norm(B08, B04)."""
    s = a + b
    return ((a - b) / s).where(s > 0) if hasattr(a, "where") else np.where(s > 0, (a - b) / np.where(s == 0, 1, s), np.nan)


def reflectancia_s2(dn, offset):
    """DN de Sentinel-2 L2A a reflectancia. offset = 0.0 (baseline < 04.00) o -0.1 (baseline >= 04.00)."""
    dn = dn.astype("float32")
    dn = dn.where(dn > 0)
    return (dn * 0.0001 + offset).clip(min=0)


def palsar_db(dn):
    """DN de los mosaicos ALOS PALSAR (JAXA) a gamma0 en dB: 20*log10(DN) - 83."""
    dn = np.asarray(dn, dtype="float32")
    return np.where(dn > 0, 20 * np.log10(np.where(dn > 0, dn, 1)) - 83.0, np.nan).astype("float32")


def nisar_db(potencia):
    """Covarianza GCOV de NISAR (gamma0 en potencia) a dB."""
    p = np.asarray(potencia, dtype="float32")
    return np.where(p > 0, 10 * np.log10(np.where(p > 0, p, 1)), np.nan).astype("float32")
