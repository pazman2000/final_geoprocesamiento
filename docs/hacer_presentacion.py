"""Genera la presentación final sobre la plantilla de la Facultad de Ciencias Agrarias (UNAL).

Uso:  python docs/hacer_presentacion.py  [plantilla.pptx]  [salida.pptx]
Las figuras se toman de salidas/figuras/ y las cifras de docs/cifras_presentacion.json;
lo que todavía no exista queda marcado como pendiente.
"""
import copy, json, os, sys
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLANTILLA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, "docs", "Plantilla presentacion FCA.pptx")
SALIDA = sys.argv[2] if len(sys.argv) > 2 else os.path.join(RAIZ, "docs", "presentacion_final.pptx")
FIG = os.path.join(RAIZ, "salidas", "figuras")
ruta_cifras = os.path.join(RAIZ, "docs", "cifras_presentacion.json")
N = json.load(open(ruta_cifras, encoding="utf8")) if os.path.exists(ruta_cifras) else {}
def n(clave): return str(N.get(clave, "[__]"))

AZUL, GRIS, NEGRO = RGBColor(0x17, 0x2B, 0x7E), RGBColor(0x59, 0x59, 0x59), RGBColor(0x26, 0x26, 0x26)
TIT, CUE = "Arial", "Calibri"
X0, ANCHO = Emu(838200), Emu(10515600)          # márgenes de la plantilla
Y_CUERPO, Y_FIN = Emu(1480000), Emu(5900000)      # zona útil sobre la franja azul

prs = Presentation(PLANTILLA)
S = list(prs.slides)
portada, base, gracias = S[1], S[2], S[9]
layout = base.slide_layout

def texto(slide, x, y, w, h, parrafos, tam=18, fuente=CUE, color=NEGRO, ancla=MSO_ANCHOR.TOP):
    """parrafos: lista de str o (str, opciones) con opciones: b, i, tam, color, viñeta, nivel, alin, antes."""
    caja = slide.shapes.add_textbox(x, y, w, h); tf = caja.text_frame
    tf.word_wrap = True; tf.vertical_anchor = ancla
    tf.margin_left = tf.margin_right = Emu(0); tf.margin_top = tf.margin_bottom = Emu(0)
    for k, p in enumerate(parrafos):
        t, o = (p, {}) if isinstance(p, str) else p
        par = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        par.alignment = o.get("alin", PP_ALIGN.LEFT)
        par.space_before = Pt(o.get("antes", 6 if k else 0))
        if o.get("viñeta"):
            pPr = par._p.get_or_add_pPr()
            nivel = o.get("nivel", 0)
            pPr.set("marL", str(285750 + nivel * 285750)); pPr.set("indent", "-228600")
            bu = pPr.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buChar", {"char": "•" if nivel == 0 else "–"})
            pPr.append(bu)
        r = par.add_run(); r.text = t
        f = r.font; f.name = o.get("fuente", fuente); f.size = Pt(o.get("tam", tam))
        f.bold = o.get("b", False); f.italic = o.get("i", False); f.color.rgb = o.get("color", color)
    return caja

def titulo(slide, t):
    texto(slide, X0, Emu(430000), Emu(9900000), Emu(800000), [(t, {"b": True})], tam=28, fuente=TIT, color=AZUL, ancla=MSO_ANCHOR.MIDDLE)

def figura(slide, nombre, x, y, w, h, pie):
    """Inserta la figura ajustada a la caja (sin deformarla) y su pie; si no existe, un recuadro pendiente."""
    ruta = os.path.join(FIG, nombre + ".png")
    alto_pie = Emu(330000); h_img = h - alto_pie
    if os.path.exists(ruta):
        iw, ih = Image.open(ruta).size
        esc = min(w / iw, h_img / ih); ww, hh = int(iw * esc), int(ih * esc)
        slide.shapes.add_picture(ruta, x + (w - ww) // 2, y + (h_img - hh) // 2, ww, hh)
    else:
        r = slide.shapes.add_shape(1, x, y, w, h_img)
        r.fill.background(); r.line.color.rgb = RGBColor(0xA6, 0xA6, 0xA6); r.line.dash_style = 4
        tf = r.text_frame; tf.text = f"Figura pendiente: {nombre}"
        for run in tf.paragraphs[0].runs:
            run.font.size = Pt(14); run.font.color.rgb = GRIS; run.font.name = CUE; run.font.italic = True
    texto(slide, x, y + h_img + Emu(60000), w, alto_pie, [(pie, {"i": True})], tam=12, color=GRIS)

def tabla(slide, x, y, w, filas, anchos, tam=14):
    t = slide.shapes.add_table(len(filas), len(filas[0]), x, y, w, Emu(320000 * len(filas))).table
    tbl = t._tbl; tbl.tblPr.set("firstRow", "1"); tbl.tblPr.set("bandRow", "0")
    style = tbl.tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")
    if style is not None: style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"   # sin estilo, con cuadrícula
    for j, a in enumerate(anchos): t.columns[j].width = Emu(int(w * a))
    for i, fila in enumerate(filas):
        for j, val in enumerate(fila):
            c = t.cell(i, j); c.text = str(val); c.fill.background()
            c.margin_left = c.margin_right = Emu(70000); c.margin_top = c.margin_bottom = Emu(30000)
            for p in c.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
                for r in p.runs:
                    r.font.size = Pt(tam); r.font.name = CUE; r.font.bold = (i == 0); r.font.color.rgb = NEGRO
    return t

def notas(slide, t): slide.notes_slide.notes_text_frame.text = t

def nueva(t):
    s = prs.slides.add_slide(layout)
    for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
    titulo(s, t); return s

# ---------------------------------------------------------------- portada
for sh in list(portada.shapes):
    if sh.has_text_frame and sh.text_frame.text.strip() == "Seminario experiencia ICA":
        sh.left, sh.width = Emu(1500000), Emu(9192000)
        p = sh.text_frame.paragraphs[0]; r = p.runs[0]
        r.text = "Anomalías ópticas y de radar en la finca Don Marce, Dibulla (La Guajira), 2018–2025"
        r.font.size = Pt(28); r.font.name = TIT; r.font.bold = True
    elif sh.has_text_frame and sh.shape_id == 92:
        sh.left, sh.width, sh.top = Emu(1500000), Emu(9192000), Emu(2300000)
        tf = sh.text_frame
        lineas = [("Raúl A. Posada Maldonado · Luis A. Bautista Bautista · Karen L. Polanía Hincapié", 16, False),
                  ("Proyecto final de Geoprocesamiento · Maestría en Geomática, 2026-II", 14, False),
                  ("Profesora: Liliana Castillo Villamor", 14, False)]
        for k, (t, tam, b) in enumerate(lineas):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph(); p.alignment = PP_ALIGN.CENTER
            p.space_before = Pt(4 if k else 0); r = p.add_run(); r.text = t
            r.font.size = Pt(tam); r.font.name = CUE; r.font.color.rgb = NEGRO; r.font.bold = b
    elif sh.has_text_frame and sh.shape_id == 91:
        sh._element.getparent().remove(sh._element)
notas(portada, "Habla: [integrante 1] (20 s). Presentar al grupo y el tema: qué le pasó, mes a mes, a una finca bananera de Dibulla después de la llegada del Fusarium R4T, visto con un sensor óptico y uno de radar.")

# ---------------------------------------------------------------- 1. problema
s = nueva("Problema y pregunta de investigación")
texto(s, X0, Y_CUERPO, Emu(5300000), Emu(2900000), [
    ("En 2019 se detectó por primera vez Foc R4T en Colombia, en fincas bananeras de La Guajira (García-Bastidas et al., 2020).", {"viñeta": True}),
    ("Hasta 2022 se declararon 13 fincas en cuarentena y se erradicaron cerca de 207 ha de banano (Barrero-León y Matheus, 2022).", {"viñeta": True}),
    ("Los estudios con sensores remotos se han centrado en detectar la enfermedad; lo que ocurre en los lotes después de la erradicación casi no se ha documentado.", {"viñeta": True}),
], tam=16)
texto(s, X0, Emu(4600000), Emu(5300000), Emu(1250000), [
    ("Pregunta", {"b": True, "color": AZUL}),
    ("¿Qué anomalías muestran las series de Sentinel-2 y Sentinel-1 de la finca Don Marce entre 2018 y 2025, y en qué se diferencian los dos sensores al registrar la erradicación del banano?", {"i": True, "antes": 4}),
], tam=16)
figura(s, "fig01_finca_y_franja", Emu(6500000), Y_CUERPO, Emu(4850000), Emu(4350000),
       "Figura 1. Finca Don Marce (Dibulla) y franja de 100 m usada en la descarga.")
notas(s, "Habla: [integrante 1] (1 min). El hongo persiste años en el suelo, así que la respuesta fue erradicar y poner fincas en cuarentena. Leer la pregunta y las hipótesis en una frase: el óptico registra la caída del verdor; el radar registra la pérdida de estructura del dosel y no depende de las nubes.")

# ---------------------------------------------------------------- 2. datos
s = nueva("Datos, preprocesamiento y cubo de datos")
texto(s, X0, Y_CUERPO, Emu(4700000), Emu(4400000), [
    ("Sentinel-2 L2A", {"b": True}),
    (f"1.090 escenas en 510 días (2018–2025)", {"viñeta": True}),
    ("Máscara de nubes con SCL y corrección del desfase de la línea base 04.00", {"viñeta": True}),
    ("Sentinel-1 RTC", {"b": True, "antes": 12}),
    ("VV, VH y VH − VV en dB; desde diciembre de 2021 solo Sentinel-1A", {"viñeta": True}),
    ("Cubo de datos", {"b": True, "antes": 12}),
    ("Compuestos mensuales (mediana), 96 meses, 10 m, EPSG:32618", {"viñeta": True}),
    ("xarray/Zarr con segmentos, estratos y registro de procedencia", {"viñeta": True}),
], tam=17)
figura(s, "fig02b_calidad_observaciones", Emu(5800000), Y_CUERPO, Emu(5550000), Emu(4400000),
       "Figura 2. Observaciones válidas por píxel y días con dato por mes (Sentinel-2).")
notas(s, "Habla: [integrante 2] (1 min). Por qué series mensuales y por qué dos sensores: la nubosidad de septiembre a noviembre deja huecos en el óptico que el radar cubre. Mencionar la línea base 04.00: sin corregirla aparece una caída falsa en enero de 2022. Señalar en la figura dónde hay menos observaciones válidas.")

# ---------------------------------------------------------------- 3. método
s = nueva("Método: cada objeto frente a su comportamiento típico")
texto(s, X0, Y_CUERPO, Emu(5200000), Emu(4400000), [
    ("1.  Segmentación con SLIC y estrato de 2018 (banano u otra cobertura), propuesto con Otsu; la revisión visual está en curso.", {}),
    ("2.  Comportamiento típico: armónico anual robusto en el periodo de referencia (enero de 2018 a mayo de 2019); σ = 1,4826 × MAD.", {"antes": 8}),
    ("3.  Anomalía estandarizada z; un cambio exige |z| > 2 durante tres meses seguidos.", {"antes": 8}),
    ("4.  Quiebres con STL; se aceptan si los registran los dos sensores o si coinciden con un hecho documentado.", {"antes": 8}),
    ("5.  Tendencias graduales con Mann–Kendall y pendiente de Sen (Hamed-Rao, FDR).", {"antes": 8}),
    ("El estrato de otra cobertura y el ONI sirven de contraste: lo que cae en ambos estratos a la vez es efecto de la zona, no de la erradicación.", {"antes": 12, "i": True, "color": GRIS}),
], tam=15)
figura(s, "fig09_tipico_vs_observado", Emu(6300000), Y_CUERPO, Emu(5050000), Emu(4400000),
       "Figura 3. Comportamiento típico (banda p10–p90) y valores observados de un objeto.")
notas(s, "Habla: [integrante 2] (1 min 30 s). No es una clasificación: cada objeto se compara consigo mismo. Explicar la regla de aceptación de Forkel et al. (2013): es preferible perder un quiebre que inventarlo. Todo el código está en el paquete finca_cubo y se ejecuta con los cuatro cuadernos.")

# ---------------------------------------------------------------- 4. resultado temporal
s = nueva("El radar registra la pérdida desde comienzos de 2020")
figura(s, "fig10_anomalias_comunes_enso", X0, Y_CUERPO, Emu(7300000), Emu(4400000),
       "Figura 4. Anomalía z mediana por estrato (NDVI y VH) y ONI, 2018–2025.")
texto(s, Emu(8400000), Y_CUERPO, Emu(2950000), Emu(4400000), [
    ("El VH del banano cae por debajo de z = −2 a comienzos de 2020 y no se recupera; el de la otra cobertura sigue cerca de 0.", {"viñeta": True}),
    ("El NDVI cae una mediana de 4 meses después que el VH.", {"viñeta": True}),
    ("Ningún mes tiene anomalía de NDVI en los dos estratos a la vez: el clima no explica la pérdida.", {"viñeta": True}),
], tam=16)
notas(s, "Habla: [integrante 3] (2 min; es la diapositiva central). Señalar el periodo de referencia, luego el mes en que el banano sale de su banda y no regresa, y si la otra cobertura se mueve igual (clima) o no (erradicación). Decir qué sensor lo registró primero y en qué meses solo había dato de radar.")

# ---------------------------------------------------------------- 5. mapas
s = nueva("La mayor parte de la pérdida ocurrió a finales de 2019")
figura(s, "fig14_mapas_resultado", X0, Y_CUERPO, Emu(6900000), Emu(4400000),
       "Figura 5. Categoría de cambio, fecha de la pérdida y pendiente de Sen significativa.")
tabla(s, Emu(8000000), Y_CUERPO, Emu(3350000), [
    ["Categoría", "ha", "%"],
    ["Pérdida abrupta", "162,5", "34"],
    ["Cambio sin confirmar", "254,7", "53"],
    ["Declive gradual", "0,0", "0"],
    ["Estable", "66,3", "14"]], [0.56, 0.22, 0.22], tam=14)
texto(s, Emu(8000000), Emu(3300000), Emu(3350000), Emu(2400000), [
    ("Porcentaje de las 483,6 ha de banano de 2018. Cifras provisionales: los estratos aún no tienen revisión visual.", {"i": True, "color": GRIS, "tam": 12}),
    ("Fecha mediana de la pérdida: noviembre de 2019.", {"antes": 12}),
    ("Quiebre en los dos sensores: 986 objetos; solo radar: 351; solo óptico: 22.", {"antes": 6}),
], tam=16)
notas(s, "Habla: [integrante 3] (1 min). Recorrer el mapa: dónde empezó la pérdida y si avanzó en pocos trimestres (erradicación planificada) o de forma escalonada. Mencionar qué ocupó después los lotes: suelo, pastos, rastrojo o resiembra.")

# ---------------------------------------------------------------- 6. validación
s = nueva("Validación")
texto(s, X0, Y_CUERPO, Emu(10500000), Emu(500000), [
    ("Prueba por simulación: se aplicó la cadena completa a un cubo sintético de 96 meses con pérdidas de fecha conocida.", {}),
], tam=17)
tabla(s, X0, Emu(2150000), Emu(6200000), [
    ["Indicador", "Resultado"],
    ["Pérdidas simuladas detectadas", "510 de 520 (98 %)"],
    ["Falsas alarmas en objetos sin cambio", "0 de 1.072"],
    ["Error mediano en la fecha", "0 meses"]], [0.62, 0.38], tam=15)
texto(s, X0, Emu(3750000), Emu(10500000), Emu(2000000), [
    ("Fotointerpretación en Google Earth Pro", {"b": True}),
    ("Muestra estratificada por categoría, con bloques espaciales de 500 m.", {"viñeta": True}),
    ("Precisión, detección y error de fecha por método (óptico, radar y regla combinada), con prueba de McNemar.", {"viñeta": True}),
    (f"Resultados: {N.get('validacion', 'en curso; se presentan cuando el equipo termine la fotointerpretación')}.", {"viñeta": True}),
], tam=17)
notas(s, "Habla: [integrante 1] (1 min). La simulación prueba que el método recupera un cambio conocido; no valida la finca. La validación de la finca es la fotointerpretación de la muestra. Si no se completa a tiempo, presentarla como limitación.")

# ---------------------------------------------------------------- 7. conclusiones
s = nueva("Conclusiones y limitaciones")
texto(s, X0, Y_CUERPO, Emu(5100000), Emu(4400000), [
    ("Conclusiones", {"b": True, "color": AZUL}),
    ("Al menos un tercio del banano de 2018 se perdió de forma abrupta, sobre todo entre septiembre de 2019 y enero de 2020.", {"viñeta": True}),
    ("El radar registra la pérdida antes y con más claridad que el óptico, cuyo NDVI se recupera con los pastos y el rastrojo.", {"viñeta": True}),
    ("Los lotes pasaron a pastos y luego a rastrojo o vegetación leñosa; solo el 7–10 % volvió a parecerse al banano.", {"viñeta": True}),
], tam=17)
texto(s, Emu(6250000), Y_CUERPO, Emu(5100000), Emu(4400000), [
    ("Limitaciones", {"b": True, "color": AZUL}),
    ("Periodo de referencia corto: 17 meses antes de la cuarentena.", {"viñeta": True}),
    ("Límite de la finca y fechas de erradicación por confirmar con fuentes oficiales.", {"viñeta": True}),
    ("Menos datos de radar desde la salida de Sentinel-1B (diciembre de 2021).", {"viñeta": True}),
    ("El 53 % del banano queda sin confirmar: la regla exige 2 meses entre sensores y el desfase típico es de 4.", {"viñeta": True}),
], tam=17)
texto(s, X0, Emu(5500000), Emu(10500000), Emu(350000), [
    ("Código, datos y resultados: github.com/pazman2000/final_geoprocesamiento", {"i": True, "color": GRIS}),
], tam=13)
notas(s, "Habla: [integrante 2] (1 min). Responder la pregunta en una frase, decir qué hipótesis se sostiene (H1, H2 o H0) y cerrar con las limitaciones. Abrir espacio para preguntas.")

# ---------------------------------------------------------------- orden y limpieza
lista = prs.slides._sldIdLst
ids = list(lista)
quitar = [ids[0]] + ids[2:9]                        # portada institucional y diapositivas vacías de la plantilla
for el in quitar:
    rid = el.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    prs.part.drop_rel(rid); lista.remove(el)
g = [e for e in lista if prs.part.related_part(e.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")) is gracias.part][0]
lista.remove(g); lista.append(g)
prs.save(SALIDA)
print("Guardado:", SALIDA, "|", len(prs.slides._sldIdLst), "diapositivas")
