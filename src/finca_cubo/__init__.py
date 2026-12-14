"""finca_cubo: funciones reutilizables del proyecto de geoprocesamiento (cubo de datos y análisis por segmento)."""
__version__ = "0.2.0"

from .config import Proyecto, CLASES_DEFECTO, carpeta_trabajo, en_colab
from .salidas import guardar_fig, guardar_tabla
from .segmentacion import norm01, segmentar_slic, mediana_por_objeto, umbral, estirar_rgb, kml_estratos, leer_kml
from .validacion import muestra_estratificada, hoja_validacion, metricas_validacion, mcnemar
from .calidad import escenas_por_mes, tiles_duplicados, obs_validas_por_pixel
from .analisis import (series_por_objeto, climatologia, anomalias, primera_racha, leer_oni, meses_entre,
                       tendencia_stl, candidatos_quiebre, fechar_quiebre, aceptar_quiebre, tendencia_mk,
                       tendencias_con_fdr, estado_anual, CLASES_TRAYECTORIA)
from .referencia import (cargar_worldcover, clase_por_objeto, comparar_estados, tabla_metricas,
                         WORLDCOVER_CLASES, WORLDCOVER_GRUPO, ESTADO_GRUPO)
from .io_utils import leer_vector, a_id_clase
from .indices import indice_norm, reflectancia_s2, palsar_db, nisar_db
from .zonal import zonal_mean, zonal_std
from .cubo import (construir_cubo, guardar_zarr, abrir_cubo, diccionario_datos, procedencia,
                   serie_segmento, serie_punto, area_por_clase, perfil_por_clase, area_por_estrato, serie_estrato, resumen)
