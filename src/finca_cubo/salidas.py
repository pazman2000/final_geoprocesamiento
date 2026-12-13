"""Guardado uniforme de figuras y tablas del informe."""
import os


def guardar_fig(nombre, carpeta, fig=None, dpi=200, mostrar=True):
    """Guarda una figura de matplotlib en ``<carpeta>/figuras/<nombre>.png``.

    Parameters
    ----------
    nombre : str
        Nombre del archivo, sin extensión.
    carpeta : str
        Carpeta de trabajo del proyecto (ver ``carpeta_trabajo``).
    fig : matplotlib.figure.Figure, optional
        Figura a guardar; por defecto, la figura activa.
    dpi : int
        Resolución de la imagen.
    mostrar : bool
        Si es True, muestra la figura después de guardarla.

    Returns
    -------
    str
        Ruta del archivo PNG guardado.
    """
    import matplotlib.pyplot as plt
    fig = fig or plt.gcf()
    ruta = os.path.join(carpeta, "figuras", nombre + ".png")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    fig.savefig(ruta, dpi=dpi, bbox_inches="tight")
    print("Figura guardada:", ruta)
    if mostrar:
        plt.show()
    return ruta


def guardar_tabla(df, nombre, carpeta):
    """Guarda un DataFrame en ``<carpeta>/tablas/<nombre>.csv`` (UTF-8 con BOM, legible en Excel).

    Parameters
    ----------
    df : pandas.DataFrame
        Tabla a guardar.
    nombre : str
        Nombre del archivo, sin extensión.
    carpeta : str
        Carpeta de trabajo del proyecto.

    Returns
    -------
    pandas.DataFrame
        La misma tabla, para poder encadenar o mostrarla en el notebook.
    """
    ruta = os.path.join(carpeta, "tablas", nombre + ".csv")
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    df.to_csv(ruta, encoding="utf-8-sig")
    print("Tabla guardada:", ruta)
    return df
