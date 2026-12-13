"""Configuración del proyecto: rutas y clases en un solo lugar."""
import os
from dataclasses import dataclass, field

def en_colab():
    """Indica si el código corre en Google Colab.

    Returns
    -------
    bool
        True dentro de Colab, False en cualquier otro entorno.
    """
    try:
        import google.colab  # noqa: F401
        return True
    except ImportError:
        return False


def carpeta_trabajo(nombre="Don_Marce", montar_drive=True):
    """Devuelve (y crea) la carpeta donde se guardan todas las salidas del proyecto.

    En Colab es ``MiUnidad/geoprocesamiento/finca_<nombre>`` dentro de Google Drive,
    para que las salidas sobrevivan a la sesión. En un computador local es la
    carpeta ``salidas/`` en la raíz del proyecto.

    Parameters
    ----------
    nombre : str
        Nombre de la finca; define el nombre de la carpeta en Drive.
    montar_drive : bool
        Si es True y el código corre en Colab, monta Google Drive.

    Returns
    -------
    str
        Ruta absoluta de la carpeta de trabajo, con las subcarpetas
        ``figuras/`` y ``tablas/`` ya creadas.
    """
    if en_colab():
        if montar_drive:
            from google.colab import drive
            drive.mount("/content/drive")
        carpeta = f"/content/drive/MyDrive/geoprocesamiento/finca_{nombre.lower()}"
    else:
        raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        carpeta = os.path.join(raiz, "salidas")
    for sub in ("", "figuras", "tablas"):
        os.makedirs(os.path.join(carpeta, sub), exist_ok=True)
    return carpeta


CLASES_DEFECTO = {
    1: "Banano denso (sano)",
    2: "Banano afectado o en declive",
    3: "Suelo desnudo, seco o erradicado",
    4: "Vegetación baja o regeneración",
    5: "Agua y otros",
}


@dataclass
class Proyecto:
    nombre: str = "Don_Marce"
    carpeta: str = ""
    clases: dict = field(default_factory=lambda: dict(CLASES_DEFECTO))
    anio_ref: int = 2021

    def __post_init__(self):
        if not self.carpeta:
            self.carpeta = carpeta_trabajo(self.nombre)

    def ruta(self, *partes):
        return os.path.join(self.carpeta, *partes)
