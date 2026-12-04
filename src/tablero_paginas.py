# -*- coding: utf-8 -*-
"""
tablero_paginas.py - Escribe las páginas (PBIR) del tablero «Monitoreo de medios RTVC».

Diseño copiado del tablero de monitoreo de medios del ICBF (Monitoreo_Medios_Fn_v5, revisado el 03/12/2026):
  - encabezado blanco con sombra, título centrado; barra lateral blanca con los filtros apilados y una pregunta guía;
  - dos botones de sección y, debajo, el navegador de páginas que muestra solo las páginas de esa sección;
  - tarjetas blancas con sombra, gráficos con sombra interior, tablas con fondo claro; páginas de 1280 x 720.
Solo cambian los colores (PALETA, abajo) y los textos.

Secciones:
  «Lo que dicen de RTVC» (otros medios): Panorama · Historias · Marcas · Temas y tono · Medios · Detalle
  «Lo que publica RTVC»: Agenda propia · Publicaciones
  En las dos: Salud de la captura · Guía
Requisitos: Power BI CERRADO; haber corrido preparar_tablero.py y tablero_modelo.py.
Uso: python src/tablero_paginas.py   (luego: python <skill>/scripts/validar_pbir.py tablero/Monitoreo_RTVC)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"C:/Users/ELVIS/.claude/skills/powerbi-tablero-pbip/scripts")
from pbir import (Pagina, col, color, colores_por_valor, escribir_reporte, filtro_valores, lit, med, proj, ref,  # noqa: E402
                  txt)

RAIZ = Path(__file__).resolve().parent.parent
REPORTE = RAIZ / "tablero" / "Monitoreo_RTVC" / "Monitoreo_RTVC.Report"

# ---------------------------------------------------------------- colores (equivalencia con el ICBF)
PALETA = {
    "principal": "#1F3A5F",   # ICBF #4F8245: título, botón activo, encabezados de filtros
    "claro": "#C9DAEE",       # ICBF lima claro: botón inactivo, navegador, fondo de tablas
    "filtro": "#9FB7D3",      # ICBF #BFF088: fondo de los filtros (con transparencia)
    "items": "#F3F7FC",       # ICBF #F8FBF1: fondo de las opciones de los filtros
    "sombra": "#8FA6C1",      # ICBF lima oscuro: sombra interior de los gráficos
    "acento": "#D9822B",      # segundo color (lo propio de RTVC)
    "texto": "#231F20", "gris": "#5B615A",
}
P = PALETA
TONOS = [("Negativo", "#C0392B"), ("Mixto", "#E59866"), ("Neutro", "#AAB7C4"), ("Positivo", "#2E8B57")]
TIPOS = [("Otros medios", P["principal"]), ("Medios de RTVC", P["acento"])]


def L(v):
    return {"expr": {"Literal": {"Value": v}}}


def C(hx):
    return {"solid": {"color": L(f"'{hx}'")}}


# ---------------------------------------------------------------- piezas comunes (formato del ICBF)
def caja_texto(p, x, y, w, h, parrafos, oculto=False):
    """parrafos = [([(texto, tam, color, negrita)], alineación)]"""
    pars = [{"textRuns": [{"value": t, "textStyle": {"fontSize": tam, "color": c, **({"fontWeight": "bold"} if b else {})}}
                          for t, tam, c, b in runs], **({"horizontalTextAlignment": al} if al else {})} for runs, al in parrafos]
    vco = {"background": [{"properties": {"show": L("false")}}], "border": [{"properties": {"show": L("false")}}]}
    return p.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": pars}}]}, vco=vco, oculto=oculto)


def forma(p, x, y, w, h, sombra):
    obj = {"shape": [{"properties": {"tileShape": L("'rectangle'")}}],
           "fill": [{"properties": {"fillColor": C("#FFFFFF")}, "selector": {"id": "default"}}],
           "outline": [{"properties": {"show": L("false")}}]}
    vco = {"dropShadow": [{"properties": {"show": L("true" if sombra else "false"), "color": C(P["sombra"])}}]}
    return p.add("shape", x, y, w, h, objects=obj, vco=vco)


def boton_seccion(p, x, etiqueta, destino, activo):
    d = {"id": "default"}
    obj = {"icon": [{"properties": {"show": L("false")}}, {"properties": {"shapeType": L("'blank'")}, "selector": d}],
           "shape": [{"properties": {"tileShape": L("'rectangleRounded'")}, "selector": d}],
           "text": [{"properties": {"show": L("true")}},
                    {"properties": {"text": L("'" + etiqueta + "'"), "fontColor": C("#FFFFFF" if activo else P["texto"]),
                                    "fontSize": L("10D"), "bold": L("true")}, "selector": d}],
           "fill": [{"properties": {"show": L("true")}},
                    {"properties": {"fillColor": C(P["principal"] if activo else P["claro"]), "transparency": L("0D")}, "selector": d}],
           "outline": [{"properties": {"show": L("false")}}], "shadow": [{"properties": {"show": L("false")}}]}
    vco = {"visualLink": [{"properties": {"show": L("true"), "type": L("'PageNavigation'"), "navigationSection": L(f"'{destino}'")}}]}
    return p.add("actionButton", x, 65, 190, 27, objects=obj, vco=vco)


def navegador(p, ocultar):
    obj = {"shape": [{"properties": {"tileShape": L("'rectangleRounded'")}, "selector": {"id": "default"}}],
           "shadow": [{"properties": {"show": L("true")}}],
           "fill": [{"properties": {"fillColor": C(P["claro"])}, "selector": {"id": "default"}}],
           "text": [{"properties": {"bold": L("true")}, "selector": {"id": "default"}}],
           "pages": [{"properties": {"showPage": L("false")}, "selector": {"id": pid}} for pid in ocultar]}
    return p.add("pageNavigator", 141, 94, 1125, 38, objects=obj)


def filtro_lateral(p, y, campo, encabezado, h=71, buscar=False):
    obj = {"data": [{"properties": {"mode": L("'Dropdown'")}}],
           "header": [{"properties": {"fontColor": C(P["principal"]), "bold": L("true"), "outlineStyle": L("4D"),
                                      "text": L("'" + encabezado + "'"), "textSize": L("9D")}}],
           "items": [{"properties": {"bold": L("false"), "outlineStyle": L("0D"), "textSize": L("9D"), "background": C(P["items"])}}],
           "selection": [{"properties": {"selectAllCheckboxEnabled": L("true")}}]}
    if buscar:
        obj["general"] = [{"properties": {"selfFilterEnabled": L("true")}}]
    vco = {"background": [{"properties": {"color": C(P["filtro"]), "transparency": L("53D")}}],
           "border": [{"properties": {"show": L("true"), "color": C(P["principal"])}}],
           "dropShadow": [{"properties": {"show": L("true")}}]}
    grupo = {"syncGroup": {"groupName": encabezado, "fieldChanges": True, "filterChanges": True}}
    return p.add("slicer", 6, y, 129, h, query={"Values": {"projections": [proj(campo)]}}, objects=obj, vco=vco, extra=grupo)


def periodo_lateral(p, y):
    obj = {"data": [{"properties": {"mode": L("'Between'")}}],
           "header": [{"properties": {"fontColor": C(P["principal"]), "bold": L("true"), "outlineStyle": L("4D"),
                                      "text": L("'Periodo'"), "textSize": L("9D")}}],
           "date": [{"properties": {"background": C(P["items"])}}]}
    vco = {"background": [{"properties": {"color": C(P["filtro"]), "transparency": L("53D")}}],
           "border": [{"properties": {"show": L("true"), "color": C(P["principal"])}}],
           "dropShadow": [{"properties": {"show": L("true")}}]}
    return p.add("slicer", 6, y, 129, 144, query={"Values": {"projections": [proj(col("Fechas", "Fecha"))]}}, objects=obj, vco=vco,
                 extra={"syncGroup": {"groupName": "Periodo", "fieldChanges": True, "filterChanges": True}})


def tarjeta(p, x, y, w, medida, etiqueta, h=78):
    obj = {"labels": [{"properties": {"fontSize": L("20D"), "bold": L("true"), "labelDisplayUnits": L("1D"),
                                      "color": C(P["principal"])}}],
           "categoryLabels": [{"properties": {"show": L("false")}}]}
    vco = {"title": [{"properties": {"show": L("true"), "text": L("'" + etiqueta + "'"), "alignment": L("'center'"), "bold": L("true")}}],
           "background": [{"properties": {"color": C("#FFFFFF")}}], "border": [{"properties": {"show": L("false")}}],
           "dropShadow": [{"properties": {"show": L("true")}}]}
    return p.add("card", x, y, w, h, query={"Values": {"projections": [proj(medida, etiqueta)]}}, objects=obj, vco=vco)


def vco_grafico(titulo_txt):
    """titulo_txt: texto fijo, o una medida (dict) para un título que cambia con los datos."""
    texto_t = {"expr": titulo_txt} if isinstance(titulo_txt, dict) else L("'" + titulo_txt.replace("'", "''") + "'")
    return {"title": [{"properties": {"show": L("true"), "text": texto_t}}],
            "dropShadow": [{"properties": {"show": L("true"), "position": L("'Inner'"), "color": C(P["sombra"])}}]}


def obj_grafico(leyenda=False, etiquetas=True, pos_etiqueta=None):
    lab = {"show": L("true" if etiquetas else "false")}
    if pos_etiqueta:
        lab["labelPosition"] = L(f"'{pos_etiqueta}'")
    return {"labels": [{"properties": lab}],
            "categoryAxis": [{"properties": {"showAxisTitle": L("false"), "maxMarginFactor": L("45D")}}],
            "valueAxis": [{"properties": {"showAxisTitle": L("false")}}],
            "legend": [{"properties": {"show": L("true" if leyenda else "false"), "position": L("'Top'")}}]}


def barras(p, tipo, x, y, w, h, cat, val, titulo_txt, color_barra=None, filtros=None, orden=True):
    obj = obj_grafico(pos_etiqueta="OutsideEnd")
    obj["dataPoint"] = [{"properties": {"fill": C(color_barra or P["principal"])}}]
    q = {"Category": {"projections": [proj(cat)]}, "Y": {"projections": [proj(val)]}}
    if orden:
        q["sortDefinition"] = {"sort": [{"field": val, "direction": "Descending"}]}
    return agregar(p, tipo, x, y, w, h, q, objects=obj, vco=vco_grafico(titulo_txt), filtros=filtros)


def barras_series(p, tipo, x, y, w, h, cat, serie, val, titulo_txt, pares, orden=None, etiquetas=True):
    obj = obj_grafico(leyenda=True, etiquetas=etiquetas)
    obj["dataPoint"] = colores_por_valor(serie, pares)
    q = {"Category": {"projections": [proj(cat)]}, "Series": {"projections": [proj(serie)]}, "Y": {"projections": [proj(val)]}}
    if orden:
        q["sortDefinition"] = {"sort": [{"field": orden, "direction": "Descending"}]}
    return agregar(p, tipo, x, y, w, h, q, objects=obj, vco=vco_grafico(titulo_txt))


def barras_medidas(p, x, y, w, h, cat, medidas, titulo_txt, colores):
    obj = obj_grafico(leyenda=True)
    obj["dataPoint"] = [{"properties": {"fill": C(c)}, "selector": {"metadata": ref(m)}} for m, c in zip(medidas, colores)]
    q = {"Category": {"projections": [proj(cat)]}, "Y": {"projections": [proj(m) for m in medidas]}}
    return p.add("clusteredBarChart", x, y, w, h, query=q, objects=obj, vco=vco_grafico(titulo_txt))


def tabla(p, x, y, w, h, columnas, titulo_txt, orden=None, filtros=None):
    """columnas = [(campo, nombre, ancho o None)]"""
    anchos = [{"properties": {"value": L(f"{a}D")}, "selector": {"metadata": ref(f)}} for f, _, a in columnas if a]
    obj = {"values": [{"properties": {"fontSize": L("9D"), "wordWrap": L("true"), "urlIcon": L("true")}}],
           "columnHeaders": [{"properties": {"fontSize": L("9D"), "wordWrap": L("true"), "bold": L("true")}}],
           "total": [{"properties": {"totals": L("false")}}]}
    if anchos:
        obj["columnWidth"] = anchos
    vco = {"title": [{"properties": {"show": L("true"), "text": L("'" + titulo_txt + "'")}}],
           "background": [{"properties": {"color": C(P["claro"]), "transparency": L("40D")}}],
           "dropShadow": [{"properties": {"show": L("true"), "position": L("'Inner'"), "color": C(P["sombra"])}}]}
    q = {"Values": {"projections": [proj(f, n) for f, n, _ in columnas]}}
    if orden:
        q["sortDefinition"] = {"sort": [{"field": orden[0], "direction": orden[1]}]}
    return agregar(p, "tableEx", x, y, w, h, q, objects=obj, vco=vco, filtros=filtros)


def matriz(p, x, y, w, h, filas, columnas, valor, titulo_txt):
    obj = {"values": [{"properties": {"fontSize": L("9D")}}],
           "subTotals": [{"properties": {"rowSubtotals": L("false"), "columnSubtotals": L("false")}}],
           "columnHeaders": [{"properties": {"fontSize": L("9D"), "bold": L("true")}}],
           "rowHeaders": [{"properties": {"fontSize": L("9D")}}]}
    vco = {"title": [{"properties": {"show": L("true"), "text": L("'" + titulo_txt + "'")}}],
           "background": [{"properties": {"color": C(P["claro"]), "transparency": L("40D")}}],
           "dropShadow": [{"properties": {"show": L("true"), "position": L("'Inner'"), "color": C(P["sombra"])}}]}
    q = {"Rows": {"projections": [proj(f) for f in filas]}, "Columns": {"projections": [proj(f) for f in columnas]},
         "Values": {"projections": [proj(valor)]}}
    return p.add("pivotTable", x, y, w, h, query=q, objects=obj, vco=vco)


def agregar(p, tipo, x, y, w, h, q, **kw):
    """Como p.add, pero saca 'sortDefinition' de la consulta y lo pone donde lo pide el esquema (visual.query)."""
    orden = q.pop("sortDefinition", None)
    nombre = p.add(tipo, x, y, w, h, query=q, **kw)
    if orden:
        p.visuales[-1]["visual"]["query"]["sortDefinition"] = orden
    return nombre


def top_n(nombre, tabla_, campo, medida, n=10):
    """Filtro «N principales» por una medida (como el ICBF): evita la barra de desplazamiento en gráficos largos."""
    c = {"Column": {"Expression": {"SourceRef": {"Source": "b"}}, "Property": campo}}
    sub = {"Version": 2, "From": [{"Name": "b", "Entity": tabla_, "Type": 0}, {"Name": "m", "Entity": "Medidas", "Type": 0}],
           "Select": [{**c, "Name": "field"}],
           "OrderBy": [{"Direction": 2, "Expression": {"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": medida}}}],
           "Top": n}
    return [{"name": nombre, "field": col(tabla_, campo), "type": "TopN",
             "filter": {"Version": 2, "From": [{"Name": "subquery", "Expression": {"Subquery": {"Query": sub}}, "Type": 2},
                                               {"Name": "b", "Entity": tabla_, "Type": 0}],
                        "Where": [{"Condition": {"In": {"Expressions": [c], "Table": {"SourceRef": {"Source": "subquery"}}}}}]}}]


def filtro_visual(nombre, tabla_, columna, valores):
    return [{"name": nombre, "field": col(tabla_, columna), "type": "Categorical",
             "filter": filtro_valores(tabla_, columna, valores)}]


# ---------------------------------------------------------------- secciones y páginas
SEC0 = [("resumen", "Resumen"), ("hoy", "Últimas 24 horas"), ("termometro", "Termómetro"), ("pares", "Frente a pares"),
        ("papel", "Papel de RTVC")]
SEC1 = [("panorama", "Panorama"), ("historias", "Historias"), ("seguimiento", "Seguimiento"), ("marcas", "Marcas"),
        ("temas", "Temas y tono"), ("medios", "Medios"), ("actores", "Actores"), ("detalle", "Detalle")]
SEC2 = [("agenda", "Agenda propia"), ("territorio", "Territorio"), ("comunicados", "Comunicados"), ("publicaciones", "Publicaciones")]
COMUNES = [("captura", "Captura"), ("guia", "Guía")]
TODAS = SEC0 + SEC1 + SEC2 + COMUNES
IDS = {0: {i for i, _ in SEC0}, 1: {i for i, _ in SEC1}, 2: {i for i, _ in SEC2}}
SUBS = {0: "Lo esencial para la gerencia, en una mirada", 1: "Lo que dicen los medios digitales de RTVC y sus marcas",
        2: "Lo que publican los medios de RTVC"}


def nueva(pid, seccion, pregunta, detalle, filtros_lat):
    """Página con encabezado, barra lateral, botones de sección y navegador (todo como en el ICBF)."""
    nombre = dict(TODAS)[pid]
    p = Pagina(pid, nombre)
    forma(p, 0, 0, 1281, 65, sombra=True)                       # franja del encabezado
    forma(p, 0, 56, 141, 664, sombra=False)                     # barra lateral
    caja_texto(p, 9, 6, 126, 52, [([("RTVC", "24pt", P["principal"], True)], "center")])
    caja_texto(p, 209, 0, 898, 89, [([("Monitoreo de Medios RTVC", "20pt", P["principal"], True)], "center"),
                                    ([(SUBS[seccion], "14pt", P["principal"], True)], "center")])
    caja_texto(p, 1116, 6, 164, 52, [([("Sistema de Medios", "8pt", P["acento"], True)], "center"),
                                     ([("Públicos", "8pt", P["acento"], True)], "center")])
    boton_seccion(p, 141, "Para la gerencia", SEC0[0][0], seccion == 0)
    boton_seccion(p, 339, "Lo que dicen de RTVC", SEC1[0][0], seccion == 1)
    boton_seccion(p, 537, "Lo que publica RTVC", SEC2[0][0], seccion == 2)
    navegador(p, set().union(*(v for k, v in IDS.items() if k != seccion)))
    y = 150
    for f in filtros_lat:
        if f == "periodo":
            periodo_lateral(p, y)
            y += 152
        else:
            campo, enc, buscar = f
            filtro_lateral(p, y, campo, enc, buscar=buscar)
            y += 79
    y = max(y, 470)
    caja_texto(p, 6, y, 129, 712 - y - 30, [([(pregunta + " ", "8pt", P["gris"], True), (detalle, "8pt", P["gris"], False)], None)])
    obj = {"labels": [{"properties": {"fontSize": L("8D"), "color": C(P["gris"])}}], "categoryLabels": [{"properties": {"show": L("false")}}]}
    vco = {"title": [{"properties": {"show": L("false")}}], "background": [{"properties": {"show": L("false")}}],
           "border": [{"properties": {"show": L("false")}}]}
    p.add("card", 2, 684, 137, 34, query={"Values": {"projections": [proj(med("Texto corte"), "Corte")]}}, objects=obj, vco=vco)
    return p


MARCA = (col("Marcas", "Marca"), "Marca", False)
TEMA = (col("Temas", "Tema"), "Tema", False)
TONO = (col("Tonos", "Tono"), "Tono", False)
MEDIO = (col("Notas", "Medio"), "Medio", True)
SOLO_OTROS = filtro_visual("fo", "Notas", "Tipo", ["'Otros medios'"])
SOLO_PROPIOS = filtro_visual("fp", "Notas", "Tipo", ["'Medios de RTVC'"])
X0, W = 150, 1120   # área de contenido, como en el ICBF

# ---- 1. Panorama
p1 = nueva("panorama", 1, "¿Cuánto y cómo se habla de RTVC?",
           "Menciones = notas de medios que no son de RTVC y nombran a RTVC o a una de sus marcas. El tono se da en % solo "
           "con 15 menciones o más. Una caída brusca puede ser una falla de captura: ver «Captura».", [MARCA, TEMA, "periodo"])
for i, (m, et) in enumerate([("Menciones", "Menciones"), ("Medios que mencionan", "Medios que mencionan"),
                             ("Historias con menciones", "Historias"), ("Negativo o mixto (con base)", "Negativo o mixto"),
                             ("Publicaciones propias", "Publicaciones propias")]):
    tarjeta(p1, X0 + i * 226, 142, 216, med(m), et)
barras_series(p1, "columnChart", X0, 230, 560, 232, col("Fechas", "Semana"), col("Tonos", "Tono"), med("Menciones"),
              "Menciones por semana y tono", TONOS, etiquetas=False)
barras(p1, "clusteredBarChart", 720, 230, 550, 232, col("Notas", "Medio"), med("Menciones"), "Medios que más mencionan a RTVC (10 principales)",
       filtros=top_n("t10p", "Notas", "Medio", "Menciones"))
tabla(p1, X0, 472, 740, 238, [(col("Historias", "Historia"), "Historia", 380), (med("Primera mención"), "Primera", 70),
                              (col("Historias", "Tono de la historia"), "Tono", 70), (med("Menciones"), "Menciones", 70),
                              (med("Medios que mencionan"), "Medios", 60)],
      "Historias con más medios", orden=(med("Medios que mencionan"), "Descending"))
barras(p1, "clusteredBarChart", 900, 472, 370, 238, col("Marcas", "Marca"), med("Menciones"), "Menciones por marca")

# ---- 2. Historias
p2 = nueva("historias", 1, "¿Qué historias pesan y cuánto duran?",
           "Una historia agrupa las notas sobre lo mismo (titulares parecidos en fechas cercanas). Ordenadas por número de medios.",
           [MARCA, (col("Historias", "Tono de la historia"), "Tono de la historia", False), "periodo"])
tabla(p2, X0, 142, W, 568, [(col("Historias", "Historia"), "Historia", 420), (col("Historias", "Tema de la historia"), "Tema", 130),
                            (col("Historias", "Tono de la historia"), "Tono", 70), (med("Primera mención"), "Primera", 72),
                            (med("Última mención"), "Última", 72), (med("Menciones"), "Menciones", 70),
                            (med("Medios que mencionan"), "Medios", 60), (col("Historias", "Medios principales"), "Medios principales", 190)],
      "Historias con menciones en otros medios", orden=(med("Medios que mencionan"), "Descending"))

# ---- 3. Marcas
p3 = nueva("marcas", 1, "¿De qué marca se habla y cómo?",
           "Señal Colombia, Radio Nacional, Radiónica, Emisoras de Paz, RTVCPlay, Señal Memoria y Canal Institucional. "
           "Una nota puede nombrar varias marcas.", [TEMA, TONO, "periodo"])
barras_series(p3, "barChart", X0, 142, 540, 568, col("Marcas", "Marca"), col("Tonos", "Tono"), med("Menciones"),
              "Menciones por marca y tono", TONOS, orden=med("Menciones"))
matriz(p3, 700, 142, 570, 568, [col("Marcas", "Marca")], [col("Tonos", "Tono")], med("Menciones"), "Menciones por marca y tono (tabla)")

# ---- 4. Temas y tono
p4 = nueva("temas", 1, "¿De qué se habla bien y de qué mal?",
           "Tema y tono salen de reglas sobre el título. El tono es hacia RTVC como entidad, no hacia el gobierno. "
           "Aciertan cerca del 85 % en revisiones manuales.", [MARCA, TONO, "periodo"])
barras_series(p4, "barChart", X0, 142, 560, 568, col("Temas", "Tema"), col("Tonos", "Tono"), med("Menciones"),
              "Menciones por tema y tono", TONOS, orden=med("Menciones"))
barras_series(p4, "hundredPercentStackedColumnChart", 720, 142, 550, 280, col("Fechas", "Mes"), col("Tonos", "Tono"),
              med("Menciones"), "Tono por mes (% de las menciones)", TONOS)
matriz(p4, 720, 432, 550, 278, [col("Temas", "Tema")], [col("Fechas", "Mes")], med("Menciones"), "Menciones por tema y mes")

# ---- 5. Medios
p5 = nueva("medios", 1, "¿Quién habla de RTVC y quién abre las historias?",
           "Tipo de medio: lista fija (config/tipos_medio.json), sin cifras de audiencia. «Abre» la historia el primer medio que no es "
           "de RTVC en publicarla (por fecha; si fueron varios el mismo día, «Varios el mismo día»).", [MARCA, TEMA, "periodo"])
barras(p5, "clusteredBarChart", X0, 142, 360, 220, col("Notas", "Tipo de medio"), med("Menciones"), med("Título tipo de medio"))
barras(p5, "clusteredBarChart", X0, 372, 360, 338, col("Historias", "Medio que abrió"), med("Historias de 3 o más medios"),
       "Quién abre las historias de 3+ medios (10 principales)", filtros=top_n("t10a", "Historias", "Medio que abrió", "Historias de 3 o más medios"))
tabla(p5, 520, 142, 750, 568, [(col("Notas", "Medio"), "Medio", 190), (col("Notas", "Tipo de medio"), "Tipo", 130),
                               (col("Notas", "País del medio"), "País", 80),
                               (med("Menciones"), "Menciones", 75), (med("Historias con menciones"), "Historias", 70),
                               (med("Porcentaje negativo"), "% negativo o mixto", 100)],
      "Medios que mencionan a RTVC", orden=(med("Menciones"), "Descending"))

# ---- Actores (sección 1)
pa = nueva("actores", 1, "¿Quién aparece en los titulares sobre RTVC?",
           "Lista fija de directivos, autoridades, políticos e instituciones (config/actores.json), igual para cualquier gobierno. "
           "Contar a un actor no dice si es fuente, crítico o señalado: hay que leer los títulos.", [MARCA, TEMA, "periodo"])
barras(pa, "clusteredBarChart", X0, 142, 420, 568, col("Actores", "Actor"), med("Menciones"), "Menciones que nombran a cada actor (15 principales)",
       filtros=top_n("t15x", "Actores", "Actor", "Menciones", 15))
matriz(pa, 580, 142, 690, 250, [col("Actores", "Grupo de actor")], [col("Fechas", "Mes")], med("Menciones"), "Menciones por grupo y mes")
tabla(pa, 580, 402, 690, 308, [(col("Fechas", "Fecha"), "Fecha", 70), (col("Actores", "Actor"), "Actor", 120),
                               (col("Notas", "Medio"), "Medio", 110), (col("Notas", "Título"), "Título", 330),
                               (col("Notas", "Enlace"), "Enlace", 40)],
      "Títulos (filtre un actor en el gráfico)", orden=(col("Fechas", "Fecha"), "Descending"), filtros=SOLO_OTROS)

# ---- 6. Detalle (otros medios)
p6 = nueva("detalle", 1, "Cada mención, una por una.",
           "«Palabras del tono» muestra qué palabras del título dieron el tono, para revisar cada caso. "
           "Use «Exportar datos» (menú …) para descargar.", [MARCA, TONO, MEDIO, "periodo"])
tabla(p6, X0, 142, W, 568, [(col("Fechas", "Fecha"), "Fecha", 70), (col("Notas", "Medio"), "Medio", 130),
                            (col("Notas", "Título"), "Título", 430), (col("Temas", "Tema"), "Tema", 130),
                            (col("Tonos", "Tono"), "Tono", 65), (col("Notas", "Señales de tono"), "Palabras del tono", 120),
                            (col("Notas", "Enlace"), "Enlace", 50)],
      "Menciones en otros medios", orden=(col("Fechas", "Fecha"), "Descending"), filtros=SOLO_OTROS)

# ---- 7. Agenda propia
p7 = nueva("agenda", 2, "¿De qué habla RTVC en sus medios?",
           "Publicaciones de RTVC Noticias, Radio Nacional, Señal Colombia, Radiónica y rtvc.gov.co. La brecha compara el peso "
           "de cada tema en lo propio y en lo que dicen los demás.", [TEMA, "periodo"])
for i, (m, et) in enumerate([("Publicaciones propias", "Publicaciones propias"), ("Medios propios activos", "Medios de RTVC activos"),
                             ("Menciones", "Menciones en otros medios")]):
    tarjeta(p7, X0 + i * 376, 142, 366, med(m), et)
barras(p7, "clusteredBarChart", X0, 230, 360, 480, col("Notas", "Medio"), med("Publicaciones propias"), "Publicaciones por medio",
       color_barra=P["acento"], filtros=SOLO_PROPIOS)
barras_medidas(p7, 520, 230, 430, 480, col("Temas", "Tema"),
               [med("Participación en publicaciones propias"), med("Participación en menciones")],
               "Brecha de agenda: peso de cada tema", [P["acento"], P["principal"]])
barras(p7, "columnChart", 960, 230, 310, 480, col("Fechas", "Semana"), med("Publicaciones propias"), "Publicaciones por semana",
       color_barra=P["acento"], orden=False)

# ---- 8. Publicaciones (detalle propio)
p8 = nueva("publicaciones", 2, "Cada publicación de RTVC.",
           "Autorreporte: es lo que RTVC dice de sí misma y de la actualidad. Use «Exportar datos» (menú …) para descargar.",
           [TEMA, MEDIO, "periodo"])
tabla(p8, X0, 142, W, 568, [(col("Fechas", "Fecha"), "Fecha", 70), (col("Notas", "Medio"), "Medio", 130),
                            (col("Notas", "Título"), "Título", 560), (col("Temas", "Tema"), "Tema", 150),
                            (col("Tonos", "Tono"), "Tono", 65), (col("Notas", "Enlace"), "Enlace", 50)],
      "Publicaciones de los medios de RTVC", orden=(col("Fechas", "Fecha"), "Descending"), filtros=SOLO_PROPIOS)

# ---- 9. Salud de la captura
p9 = nueva("captura", 1, "¿La captura está funcionando?",
           "Una caída en las notas puede ser una falla (bloqueo de la fuente, red de la entidad) y no ausencia de noticias. "
           "Revise el registro de consultas.", ["periodo"])
for i, (m, et) in enumerate([("Notas en el periodo", "Notas en el periodo"), ("Consultas con error", "Consultas con error"),
                             ("Homónimos descartados", "Homónimos descartados"),
                             ("Sin mención descartadas", "Sin mención de RTVC (descartadas)")]):
    tarjeta(p9, X0 + i * 282, 142, 272, med(m), et)
barras_series(p9, "columnChart", X0, 230, W, 220, col("Fechas", "Fecha"), col("Notas", "Tipo"), med("Notas en el periodo"),
              "Notas capturadas por día", TIPOS, etiquetas=False)
tabla(p9, X0, 460, W, 250, [(col("Captura", "Momento"), "Momento", 110), (col("Captura", "Fuente"), "Fuente", 90),
                            (col("Captura", "Consulta"), "Consulta", 300), (col("Captura", "Periodo"), "Periodo", 160),
                            ({"Aggregation": {"Expression": col("Captura", "Traídas"), "Function": 0}}, "Traídas", 60),
                            ({"Aggregation": {"Expression": col("Captura", "Nuevas"), "Function": 0}}, "Nuevas", 60),
                            (col("Captura", "Estado"), "Estado", 60), (col("Captura", "Error"), "Error", 200)],
      "Registro de consultas (más recientes primero)", orden=(col("Captura", "Momento"), "Descending"))

# ---- 10. Guía
p10 = nueva("guia", 1, "Cómo leer este tablero.", "Método y revisiones: AUDITORIA_FASE0.md y AUDITORIA_FASE1.md.", [])
BLOQUES = [
    ("Qué es", "Un monitoreo de lo que publican los medios digitales sobre RTVC y sus marcas, separado de lo que RTVC "
     "publica de sí misma (sección «Lo que publica RTVC»)."),
    ("Palabras", "Mención: nota de un medio que no es de RTVC y nombra a RTVC o una marca. Publicación propia: nota de un "
     "medio de RTVC. Historia: notas sobre lo mismo. Homónimo: nota sobre otra entidad con el mismo nombre (p. ej. Radio "
     "Televisión Canaria), descartada."),
    ("Fuentes", "Google News (RSS, varias búsquedas por marca) y los RSS de los sitios de RTVC. Se captura varias veces al "
     "día; el histórico desde el 01/08/2026 se rellenó por ventanas de pocos días."),
    ("Tema y tono", "Reglas sobre el título (config/temas_tono.json). El tono es hacia RTVC como entidad: una irregularidad o "
     "investigación en RTVC es negativa sin importar quién la denuncie. Aciertan cerca del 85 % en revisiones manuales."),
    ("Qué NO se afirma", "Un tono negativo alto no significa que RTVC trabaje mal: refleja lo que cubrió la prensa, incluidos "
     "hallazgos que denunció la propia entidad. El tono no se atribuye a un gobierno. Sin radio, TV, impresos ni redes."),
    ("Para la gerencia", "Tono: % de menciones negativas o mixtas, solo con 15 menciones o más (con menos, los números). Alerta: "
     "semana con volumen 1,5 desviaciones sobre las 8 anteriores, o con 60 % o más negativo. Últimas 24 horas: por hora de "
     "publicación; Google News da solo la fecha de muchas notas. Pares: mismas reglas para todos."),
    ("Listas fijas", "Tipo de medio (config/tipos_medio.json) y actores (config/actores.json): se definen antes de ver resultados. "
     "Lugar: municipio o departamento del título (DIVIPOLA). Comunicado recogido: otro medio publica en 8 días un título con "
     "buena parte de las mismas palabras."),
    ("Cifras verificadas", "Cada actualización recalcula por otro camino las cifras del tablero y del resumen, y revisa enlaces "
     "repetidos y dominios propios mal contados (VERIFICACION_CIFRAS.md). Si algo no cuadra, la actualización se detiene."),
]
for i, (tt, cuerpo) in enumerate(BLOQUES):
    x, y = X0 + (i % 2) * 565, 142 + (i // 2) * 143
    tarjeta_fondo = forma(p10, x, y, 555, 135, sombra=True)
    caja_texto(p10, x + 8, y + 4, 539, 128, [([(tt, "11pt", P["principal"], True)], None), ([(cuerpo, "9pt", P["texto"], False)], None)])

# ================================================================ Para la gerencia
def linea(p, x, y, w, h, cat, val, titulo_txt, color_linea=None):
    obj = obj_grafico(etiquetas=True)
    obj["dataPoint"] = [{"properties": {"fill": C(color_linea or P["principal"])}}]
    q = {"Category": {"projections": [proj(cat)]}, "Y": {"projections": [proj(val)]}}
    return agregar(p, "lineChart", x, y, w, h, q, objects=obj, vco=vco_grafico(titulo_txt))


def dispersion(p, x, y, w, h, detalle, eje_x, eje_y, titulo_txt, filtros=None):
    obj = {"categoryAxis": [{"properties": {"showAxisTitle": L("true")}}], "valueAxis": [{"properties": {"showAxisTitle": L("true")}}],
           "dataPoint": [{"properties": {"fill": C(P["principal"])}}], "legend": [{"properties": {"show": L("false")}}]}
    q = {"Category": {"projections": [proj(detalle)]}, "X": {"projections": [proj(eje_x, "Días que duró")]},
         "Y": {"projections": [proj(eje_y, "Medios")]}}
    return agregar(p, "scatterChart", x, y, w, h, q, objects=obj, vco=vco_grafico(titulo_txt), filtros=filtros)


SUMA = lambda t, c: {"Aggregation": {"Expression": col(t, c), "Function": 0}}  # noqa: E731

# ---- Resumen
g1 = nueva("resumen", 0, "Lo esencial en una mirada.",
           "Los puntos se escriben solos con cada actualización, a partir de los mismos datos del tablero. También salen como "
           "página para enviar por correo (salidas/resumen_gerencia_*.html).", ["periodo"])
for i, (m, et) in enumerate([("Menciones", "Menciones en otros medios"), ("Negativo o mixto (con base)", "Negativo o mixto"),
                             ("Menciones 24 h", "Menciones últimas 24 h"), ("Semanas con alerta", "Semanas con alerta")]):
    tarjeta(g1, X0 + i * 282, 142, 272, med(m), et)

# ---- Últimas 24 horas: lo del día (el tablero se actualiza a las 6:00, 12:00 y 18:00)
gh = nueva("hoy", 0, "¿Qué salió en las últimas 24 horas?",
           "Notas publicadas en las 24 horas antes de la última actualización (6:00, 12:00 y 18:00). Google News da solo la fecha "
           "de muchas notas: esas se cuentan desde las 2:00 de ese día. Una historia «crece» si la publican 3 o más medios en 24 horas.", [])
SOLO_24 = filtro_visual("f24", "Notas", "Últimas 24 horas", ["'Sí'"])
for i, (m, et) in enumerate([("Menciones 24 h", "Menciones en otros medios"), ("Medios 24 h", "Medios distintos"),
                             ("Historias que crecen hoy", "Historias que crecen (3+ medios)"),
                             ("Publicaciones propias 24 h", "Publicaciones propias")]):
    tarjeta(gh, X0 + i * 282, 142, 272, med(m), et)
tabla(gh, X0, 230, W, 300, [(col("Notas", "Hora (Colombia)"), "Hora (Colombia)", 100), (col("Notas", "Medio"), "Medio", 130),
                            (col("Notas", "Tipo de medio"), "Tipo", 100), (col("Notas", "Título"), "Título", 470),
                            (col("Temas", "Tema"), "Tema", 120), (col("Tonos", "Tono"), "Tono", 60), (col("Notas", "Enlace"), "Enlace", 45)],
      "Menciones en otros medios, últimas 24 horas", orden=(col("Notas", "Hora (Colombia)"), "Descending"),
      filtros=SOLO_OTROS + SOLO_24)
tabla(gh, X0, 540, W, 170, [(col("Historias", "Historia"), "Historia", 560), (med("Medios que mencionan"), "Medios en 24 h", 90),
                            (col("Historias", "Medio que abrió"), "La abrió", 150), (med("Primera mención"), "Desde", 75),
                            (col("Historias", "Crece hoy"), "Crece", 55)],
      "Historias con notas en las últimas 24 horas", orden=(med("Medios que mencionan"), "Descending"), filtros=SOLO_24)
t_res = tabla(g1, X0, 230, W, 480, [(col("Resumen", "Punto"), "Punto", 170), (col("Resumen", "Qué dicen los datos"), "Qué dicen los datos", 900)],
              "Resumen automático para la gerencia", orden=(col("Resumen", "Punto"), "Ascending"))
for v in g1.visuales:
    if v["name"] == t_res:
        v["visual"]["objects"]["values"][0]["properties"]["fontSize"] = L("11D")
        v["visual"]["objects"]["columnHeaders"][0]["properties"]["fontSize"] = L("11D")

# ---- Termómetro
g2 = nueva("termometro", 0, "¿Cómo va la cobertura semana a semana?",
           "% negativo o mixto solo en semanas con 15 menciones o más (con menos, un par de notas mueve mucho el porcentaje). "
           "Alerta si el volumen o el tono negativo se salen de lo normal; la tabla dice qué historia la explica. Por marca: "
           "lo esperado es el promedio de las 8 quincenas anteriores. "
           "Desde el 26/11/2026 hay más fuentes: parte del aumento es por método.", [])
linea(g2, X0, 142, 560, 250, col("Semanas", "Semana del termómetro"), SUMA("Semanas", "Porcentaje negativo semana"),
      "% negativo o mixto por semana (semanas con 15+ menciones)")
tabla(g2, 720, 142, 550, 250, [(col("AlertasMarca", "Marca con alerta"), "Marca", 130), (SUMA("AlertasMarca", "Últimos 14 días"), "Últimos 14 días", 85),
                               ({"Aggregation": {"Expression": col("AlertasMarca", "Esperado en 14 días"), "Function": 0}}, "Esperado", 70),
                               (SUMA("AlertasMarca", "Negativas o mixtas (14 días)"), "Negativas o mixtas", 85),
                               (col("AlertasMarca", "Estado de la marca"), "Estado", 140)],
      "Alertas por marca: últimos 14 días frente a lo esperado", orden=(SUMA("AlertasMarca", "Últimos 14 días"), "Descending"))
tabla(g2, X0, 402, W, 308, [(col("Semanas", "Semana del termómetro"), "Semana", 80), (SUMA("Semanas", "Menciones semana"), "Menciones", 70),
                            (SUMA("Semanas", "Porcentaje negativo semana"), "% negativo", 70),
                            (col("Semanas", "Alerta"), "Alerta", 55),
                            (col("Semanas", "Motivo de la alerta"), "Por qué", 190),
                            (col("Semanas", "Historia que más pesó"), "Historia que más pesó", 590)],
      "Semana a semana: qué historia explica cada cambio", orden=(col("Semanas", "Semana del termómetro"), "Descending"))

# ---- Frente a pares
g3 = nueva("pares", 0, "¿Cómo está RTVC frente a otros medios públicos?",
           "Teleantioquia, Telecaribe, Telepacífico, Canal Capital, Canal Trece, Telecafé, Teleislas y Canal TRO, con la misma "
           "fuente y las mismas reglas. Para RTVC se cuentan solo las búsquedas de la entidad, no las de sus marcas.", ["periodo"])
for i, (m, et) in enumerate([("Participación de RTVC entre medios públicos", "Participación de RTVC"),
                             ("Medios públicos comparados", "Medios públicos comparados"), ("Menciones de pares", "Menciones en total")]):
    tarjeta(g3, X0 + i * 376, 142, 366, med(m), et)
barras(g3, "clusteredBarChart", X0, 230, 360, 480, col("Pares", "Canal"), med("Menciones de pares"), "Menciones por medio público")
barras_series(g3, "hundredPercentStackedBarChart", 520, 230, 400, 480, col("Pares", "Canal"), col("Pares", "Tono"),
              med("Menciones de pares"), "Tono de la cobertura (%)", TONOS)
tabla(g3, 930, 230, 340, 480, [(col("Pares", "Canal"), "Canal", 90), (col("Pares", "Título"), "Título", 220)],
      "Titulares (filtre un canal)", orden=(col("Pares", "Canal"), "Ascending"))

# ---- Papel de RTVC
g4 = nueva("papel", 0, "¿Qué papel juega RTVC en lo que se publica?",
           "Señalada o protagonista: la nota es sobre RTVC. Denunciante: la entidad denuncia o revela algo. Servicio: transmite o "
           "es dónde ver. Una historia «nace de denuncia» si alguna de sus notas muestra a la entidad denunciando.", ["periodo"])
for i, (m, et) in enumerate([("Porcentaje de negativas que nacen de denuncias", "Negativas que nacen de denuncias de RTVC"),
                             ("Menciones como servicio", "Menciones como servicio"), ("Menciones negativas o mixtas", "Negativas o mixtas")]):
    tarjeta(g4, X0 + i * 376, 142, 366, med(m), et)
barras_series(g4, "barChart", X0, 230, 540, 480, col("Roles", "Rol"), col("Tonos", "Tono"), med("Menciones"),
              "Menciones por papel de RTVC y tono", TONOS)
tabla(g4, 700, 230, 570, 480, [(col("Historias", "Historia"), "Historia", 330), (med("Medios que mencionan"), "Medios", 60),
                               (med("Primera mención"), "Primera", 75)],
      "Historias que nacieron de una denuncia de la entidad", orden=(med("Medios que mencionan"), "Descending"),
      filtros=filtro_visual("fd", "Historias", "Historia nace de denuncia", ["'Sí'"]))

# ---- Seguimiento de historias (sección 1)
s1 = nueva("seguimiento", 1, "¿Cuánto duran las historias y cuáles siguen vivas?",
           "Una historia sigue activa si tuvo una nota en los últimos 3 días. Cada punto del gráfico es una historia: más arriba, "
           "más medios; más a la derecha, más días en los medios.", [MARCA, TEMA, "periodo"])
for i, (m, et) in enumerate([("Historias con menciones", "Historias con menciones"), ("Historias de varios medios", "De 2 o más medios"),
                             ("Historias activas", "Activas hoy"), ("Días hasta 3 medios (mediana)", "Días hasta llegar a 3 medios")]):
    tarjeta(s1, X0 + i * 282, 142, 272, med(m), et)
dispersion(s1, X0, 230, 560, 480, col("Historias", "Historia"), SUMA("Historias", "Días"), SUMA("Historias", "Medios de la historia"),
           "Cada historia: medios y días en los medios",
           filtros=filtro_visual("fm", "Historias", "Quién publicó primero", ["'RTVC'", "'Otro medio'"]))
barras(s1, "columnChart", 720, 230, 550, 200, col("Historias", "Duración"), med("Historias con menciones"),
       "¿Cuántos días duran? (historias con menciones)", orden=False)
tabla(s1, 720, 440, 550, 270, [(col("Historias", "Historia"), "Historia", 250), (med("Medios que mencionan"), "Medios", 55),
                               (col("Historias", "Medio que abrió"), "La abrió", 110), (med("Última mención"), "Última", 75)],
      "Historias activas", orden=(med("Medios que mencionan"), "Descending"),
      filtros=filtro_visual("fa", "Historias", "Estado", ["'Activa'"]))

# ---- Territorio (sección 2): a qué municipios llega la agenda propia
t1 = nueva("territorio", 2, "¿A qué territorios llega la agenda de RTVC?",
           "Lugar que nombra el título de cada publicación propia (DIVIPOLA del DANE, con reglas para no confundir Madrid "
           "o Cartagena del exterior). Solo cuenta lo que el título dice: muchas notas no nombran un lugar.", [TEMA, MEDIO, "periodo"])
for i, (m, et) in enumerate([("Publicaciones con lugar", "Publicaciones con lugar"), ("Municipios en la agenda propia", "Municipios nombrados"),
                             ("Departamentos en la agenda propia", "Departamentos"), ("Peso de Bogotá en lo ubicado", "Peso de Bogotá")]):
    tarjeta(t1, X0 + i * 282, 142, 272, med(m), et)
SIN_UBICAR = [{"name": "fu", "field": col("Notas", "Ubicación"), "type": "Categorical",
               "filter": {"Version": 2, "From": [{"Name": "n", "Entity": "Notas", "Type": 0}],
                          "Where": [{"Condition": {"Not": {"Expression": {"In": {
                              "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "n"}}, "Property": "Ubicación"}}],
                              "Values": [[{"Literal": {"Value": "'Sin ubicar'"}}]]}}}}}]}}]
q_mapa = {"Category": {"projections": [proj(col("Notas", "Lugar"))]}, "Size": {"projections": [proj(med("Publicaciones propias"))]},
          "X": {"projections": [proj({"Aggregation": {"Expression": col("Notas", "Longitud"), "Function": 1}}, "Longitud")]},
          "Y": {"projections": [proj({"Aggregation": {"Expression": col("Notas", "Latitud"), "Function": 1}}, "Latitud")]}}
agregar(t1, "map", X0, 230, 560, 480, q_mapa, objects={"legend": [{"properties": {"show": L("false")}}],
        "dataPoint": [{"properties": {"fill": C(P["acento"])}}]},
        vco=vco_grafico("Publicaciones propias por lugar (el tamaño indica cuántas)"), filtros=SIN_UBICAR)
barras(t1, "clusteredBarChart", 720, 230, 270, 480, col("Notas", "Departamento"), med("Publicaciones propias"),
       med("Título territorio"), color_barra=P["acento"], filtros=SIN_UBICAR + top_n("t10d", "Notas", "Departamento", "Publicaciones propias"))
tabla(t1, 1000, 230, 270, 480, [(col("Notas", "Lugar"), "Lugar", 150), (med("Publicaciones propias"), "Publicaciones", 70)],
      "Lugares nombrados", orden=(med("Publicaciones propias"), "Descending"), filtros=SIN_UBICAR)

# ---- Comunicados (sección 2): eco real de la sala de prensa
c1 = nueva("comunicados", 2, "¿Qué comunicados recogen otros medios?",
           "Cada comunicado de rtvc.gov.co se busca en Google News en los 8 días siguientes. Cuenta como recogido si un medio "
           "que no es de RTVC publica un título con buena parte de las mismas palabras (aunque no nombre a RTVC).", ["periodo"])
for i, (m, et) in enumerate([("Comunicados", "Comunicados buscados"), ("Comunicados recogidos", "Recogidos por otros medios"),
                             ("Porcentaje de comunicados recogidos", "Porcentaje recogido"),
                             ("Medios que recogen por comunicado", "Medios por comunicado (promedio)")]):
    tarjeta(c1, X0 + i * 282, 142, 272, med(m), et)
barras_series(c1, "columnChart", X0, 230, W, 200, col("Fechas", "Mes"), col("Comunicados", "Recogido"), med("Comunicados"),
              "Comunicados por mes: recogidos y no recogidos", [("Sí", P["principal"]), ("No", P["filtro"])])
tabla(c1, X0, 440, W, 270, [(col("Comunicados", "Fecha"), "Fecha", 70), (col("Comunicados", "Comunicado"), "Comunicado", 520),
                            (SUMA("Comunicados", "Medios que lo recogen"), "Medios", 55),
                            (col("Comunicados", "Medios (ejemplos)"), "Quién lo recogió", 360), (col("Comunicados", "Enlace"), "Enlace", 50)],
      "Comunicados y quién los recogió", orden=(SUMA("Comunicados", "Medios que lo recogen"), "Descending"))

paginas = [g1, gh, g2, g3, g4, p1, p2, s1, p3, p4, p5, pa, p6, p7, t1, c1, p8, p9, p10]
escribir_reporte(str(REPORTE), paginas)

# Como en el ICBF: todas las páginas menos la primera ocultas en la barra de Power BI; se navega con botones y el navegador.
for p in paginas[1:]:
    ruta = REPORTE / "definition" / "pages" / p.id / "page.json"
    pj = json.loads(ruta.read_text(encoding="utf-8"))
    pj["visibility"] = "HiddenInViewMode"
    ruta.write_text(json.dumps(pj, ensure_ascii=False, indent=2), encoding="utf-8")

# ---------------------------------------------------------------- tema (como el ICBF: base CY23SU04 + tema propio con Montserrat)
TEMA = {
    "name": "RTVC monitoreo",
    "textClasses": {k: {"fontFace": "'Montserrat', wf_segoe-ui_normal, helvetica, arial, sans-serif"}
                    for k in ("label", "callout", "title", "header")},
    "dataColors": [P["principal"], P["acento"], "#4A6C94", "#9FB7D3", "#2E8B57", "#C0392B", "#E59866", "#AAB7C4",
                   "#5B615A", "#6C8EBF", "#F2C14E", "#7D5BA6"],
}
d = REPORTE / "definition"
reg = REPORTE / "StaticResources" / "RegisteredResources"
reg.mkdir(parents=True, exist_ok=True)
(reg / "RTVC_tema.json").write_text(json.dumps(TEMA, ensure_ascii=False, indent=2), encoding="utf-8")
base = REPORTE / "StaticResources" / "SharedResources" / "BaseThemes"
base.mkdir(parents=True, exist_ok=True)
(base / "CY23SU04.json").write_bytes((RAIZ / "tablero" / "recursos" / "CY23SU04.json").read_bytes())
rep = json.loads((d / "report.json").read_text(encoding="utf-8"))
version = {"visual": "1.8.80", "report": "2.0.80", "page": "1.3.80"}
rep["themeCollection"] = {"baseTheme": {"name": "CY23SU04", "reportVersionAtImport": version, "type": "SharedResources"},
                          "customTheme": {"name": "RTVC_tema.json", "reportVersionAtImport": version, "type": "RegisteredResources"}}
rep["resourcePackages"] = [
    {"name": "SharedResources", "type": "SharedResources",
     "items": [{"name": "CY23SU04", "path": "BaseThemes/CY23SU04.json", "type": "BaseTheme"}]},
    {"name": "RegisteredResources", "type": "RegisteredResources",
     "items": [{"name": "RTVC_tema.json", "path": "RTVC_tema.json", "type": "CustomTheme"}]}]
(d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
print("Tema: base CY23SU04 + RTVC_tema.json (Montserrat)")
