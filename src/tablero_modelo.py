# -*- coding: utf-8 -*-
"""
tablero_modelo.py - Escribe el modelo de datos (TMDL) del tablero de Power BI «Monitoreo de medios RTVC».

Crea el proyecto .pbip si no existe (con el script del skill powerbi-tablero-pbip) y reescribe todo el modelo:
tablas que leen tablero/datos/*.csv mediante el parámetro «Carpeta de datos», relaciones y medidas.
Idempotente. Requisito: Power BI CERRADO (si está abierto, al guardar pisa estos archivos).
Uso: python src/tablero_modelo.py   (después: python src/tablero_paginas.py)
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NOMBRE = "Monitoreo_RTVC"
PROYECTO = RAIZ / "tablero" / NOMBRE
DATOS = RAIZ / "tablero" / "datos"
SKILL = Path(r"C:/Users/ELVIS/.claude/skills/powerbi-tablero-pbip/scripts")
DEF = PROYECTO / f"{NOMBRE}.SemanticModel" / "definition"
GITHUB_DATOS = "https://raw.githubusercontent.com/edmartinezs/monitoreo-medios-rtvc/main/tablero/datos/"

# tabla: (archivo, [(columna_csv, Nombre, tipo)])  tipos: text, int, num, pct, date, url
TABLAS = {
    "Notas": ("notas.csv", [
        ("id_nota", "Id nota", "text"), ("fecha", "Fecha", "date"), ("hora", "Hora", "text"), ("titulo", "Título", "text"),
        ("medio", "Medio", "text"), ("dominio", "Dominio", "text"), ("pais", "País del medio", "text"),
        ("tipo", "Tipo", "text"), ("tema", "Tema", "text"), ("tono", "Tono", "text"),
        ("senales_tono", "Señales de tono", "text"), ("rol", "Rol", "text"), ("id_historia", "Id historia", "text"),
        ("nace_de_denuncia", "Nace de denuncia", "text"), ("marcas", "Marcas", "text"),
        ("enlace", "Enlace", "url"), ("lugar", "Lugar", "text"), ("departamento", "Departamento", "text"),
        ("lat", "Latitud", "lat"), ("lon", "Longitud", "lon"), ("ubicacion", "Ubicación", "text"),
        ("tipo_medio", "Tipo de medio", "text"), ("hora_colombia", "Hora (Colombia)", "text"),
        ("ultimas_24h", "Últimas 24 horas", "text"), ("ultimos_7d", "Últimos 7 días", "text"), ("donde_menciona", "Dónde menciona", "text"),
        ("frase_cuerpo", "Frase del cuerpo", "text"), ("cuerpo", "Lectura del cuerpo", "text")]),
    "Marcas": ("notas_marcas.csv", [("id_nota", "Id nota", "text"), ("marca", "Marca", "text")]),
    "Actores": ("notas_actores.csv", [("id_nota", "Id nota", "text"), ("actor", "Actor", "text"), ("grupo", "Grupo de actor", "text")]),
    "Historias": ("historias.csv", [
        ("id_historia", "Id historia", "text"), ("titulo", "Historia", "text"), ("primera", "Primera nota", "date"),
        ("ultima", "Última nota", "date"), ("dias", "Días", "int"), ("duracion", "Duración", "text"),
        ("orden_duracion", "Orden duración", "int"), ("menciones", "Menciones de la historia", "int"),
        ("medios", "Medios de la historia", "int"), ("propias", "Propias de la historia", "int"), ("estado", "Estado", "text"),
        ("quien_publico_primero", "Quién publicó primero", "text"), ("llego_a_otros", "Llegó a otros medios", "text"),
        ("nace_de_denuncia", "Historia nace de denuncia", "text"),
        ("tema", "Tema de la historia", "text"), ("tono", "Tono de la historia", "text"),
        ("medios_principales", "Medios principales", "text"), ("medio_que_abrio", "Medio que abrió", "text"),
        ("dias_a_3_medios", "Días hasta 3 medios", "int"), ("medios_24h", "Medios en 24 h", "int"), ("crece_hoy", "Crece hoy", "text")]),
    "Semanas": ("semanas.csv", [
        ("semana_inicio", "Inicio de semana", "date"), ("semana", "Semana del termómetro", "text"), ("orden", "Orden", "int"),
        ("menciones", "Menciones semana", "int"), ("negativas", "Críticas semana", "int"), ("positivas", "Positivas semana", "int"),
        ("pct_negativo", "Porcentaje crítico semana", "pct"), ("base_suficiente", "Base suficiente", "text"),
        ("medios", "Medios semana", "int"), ("historia_clave", "Historia que más pesó", "text"),
        ("medios_historia_clave", "Medios de la historia clave", "int"), ("alerta", "Alerta", "text"),
        ("motivo_alerta", "Motivo de la alerta", "text"), ("ultimas_13", "Últimas 13 semanas", "text")]),
    "AlertasMarca": ("alertas_marca.csv", [("marca", "Marca con alerta", "text"), ("recientes", "Últimos 14 días", "int"),
                                           ("esperados", "Esperado en 14 días", "num1"), ("negativas_recientes", "Críticas (14 días)", "int"),
                                           ("alerta", "Estado de la marca", "text")]),
    "Pares": ("pares.csv", [("canal", "Canal", "text"), ("fecha", "Fecha", "date"), ("titulo", "Título", "text"),
                            ("medio", "Medio", "text"), ("tema", "Tema", "text"), ("tono", "Tono", "text")]),
    "Comunicados": ("comunicados.csv", [("fecha", "Fecha", "date"), ("titulo", "Comunicado", "text"), ("enlace", "Enlace", "url"),
                                        ("recogidas", "Notas que lo recogen", "int"), ("medios", "Medios que lo recogen", "int"),
                                        ("ejemplos", "Medios (ejemplos)", "text"), ("recogido", "Recogido", "text")]),
    "Roles": ("roles.csv", [("rol", "Rol", "text"), ("orden", "Orden", "int")]),
    "Fechas": ("fechas.csv", [("fecha", "Fecha", "date"), ("mes", "Mes", "text"), ("orden_mes", "Orden mes", "int"),
                              ("semana", "Semana", "text"), ("orden_semana", "Orden semana", "int")]),
    "Temas": ("temas.csv", [("tema", "Tema", "text"), ("orden", "Orden", "int")]),
    "Tonos": ("tonos.csv", [("tono", "Tono", "text"), ("orden", "Orden", "int"), ("color", "Color", "text")]),
    "Captura": ("captura.csv", [
        ("momento", "Momento", "text"), ("fecha", "Fecha de consulta", "date"), ("fuente", "Fuente", "text"),
        ("consulta", "Consulta", "text"), ("periodo", "Periodo", "text"), ("traidas", "Traídas", "int"),
        ("nuevas", "Nuevas", "int"), ("estado", "Estado", "text"), ("error", "Error", "text")]),
    "Corte": ("corte.csv", [("fecha_corte", "Fecha de corte", "text"), ("inicio", "Inicio", "date"),
                            ("homonimos", "Homónimos descartados", "int"), ("ruido", "Ruido descartado", "int"),
                            ("sin_mencion", "Sin mención descartadas", "int")]),
}
ORDEN = {("Fechas", "Mes"): "Orden mes", ("Fechas", "Semana"): "Orden semana", ("Temas", "Tema"): "Orden",
         ("Tonos", "Tono"): "Orden", ("Semanas", "Semana del termómetro"): "Orden", ("Roles", "Rol"): "Orden",
         ("Historias", "Duración"): "Orden duración"}
OCULTAS = {("Notas", "Id nota"), ("Marcas", "Id nota"), ("Actores", "Id nota"), ("Fechas", "Orden mes"), ("Fechas", "Orden semana"),
           ("Temas", "Orden"), ("Tonos", "Orden"), ("Tonos", "Color"), ("Notas", "Tema"), ("Notas", "Tono"),
           ("Notas", "Fecha"), ("Historias", "Id historia"), ("Semanas", "Orden"), ("Roles", "Orden"),
           ("Historias", "Orden duración"), ("Notas", "Rol"), ("Pares", "Fecha"), ("Comunicados", "Fecha")}
RELACIONES = [  # (desde tabla, columna, hacia tabla, columna, ambas direcciones)
    ("Notas", "Fecha", "Fechas", "Fecha", False),
    ("Notas", "Tema", "Temas", "Tema", False),
    ("Notas", "Tono", "Tonos", "Tono", False),
    ("Notas", "Id historia", "Historias", "Id historia", True),   # el periodo y las marcas filtran las historias
    ("Notas", "Rol", "Roles", "Rol", False),
    ("Pares", "Fecha", "Fechas", "Fecha", False),
    ("Comunicados", "Fecha", "Fechas", "Fecha", False),
    ("Marcas", "Id nota", "Notas", "Id nota", True),   # el filtro de marca baja a las notas
    ("Actores", "Id nota", "Notas", "Id nota", True),  # el filtro de actor baja a las notas
]
M_TIPO = {"num1": "type number", "lat": "type number", "lon": "type number", "date": "type date", "int": "Int64.Type", "num": "type number", "pct": "type number", "num2": "type number"}
TMDL_TIPO = {"num1": "double", "lat": "double", "lon": "double", "date": "dateTime", "int": "int64", "num": "double", "pct": "double", "text": "string", "url": "string",
             "num2": "double"}
FORMATO = {"num1": "0.0", "date": "dd/mm/yyyy", "num": "#,0", "pct": "0%", "int": "#,0", "num2": "0.00"}

TER = 'Notas[Tipo] = "Otros medios"'
PRO = 'Notas[Tipo] = "Medios de RTVC"'
NEG = 'Notas[Tono] IN {"Negativo", "Mixto"}'
MEDIDAS = [  # (nombre, DAX, formato)
    ("Menciones", f"CALCULATE(COUNTROWS(Notas), {TER})", "#,0"),
    ("Publicaciones propias", f"CALCULATE(COUNTROWS(Notas), {PRO})", "#,0"),
    ("Medios que mencionan", f"CALCULATE(DISTINCTCOUNT(Notas[Medio]), {TER})", "#,0"),
    ("Historias con menciones", f"CALCULATE(DISTINCTCOUNT(Notas[Id historia]), {TER})", "#,0"),
    ("Notas críticas", f"CALCULATE([Menciones], {NEG})", "#,0"),
    ("Menciones positivas", 'CALCULATE([Menciones], Notas[Tono] = "Positivo")', "#,0"),
    ("Porcentaje de notas críticas", "DIVIDE([Notas críticas], [Menciones])", "0%"),
    ("Porcentaje positivo", "DIVIDE([Menciones positivas], [Menciones])", "0%"),
    ("Medios propios activos", f"CALCULATE(DISTINCTCOUNT(Notas[Medio]), {PRO})", "#,0"),
    ("Primera mención", f"CALCULATE(MIN(Notas[Fecha]), {TER})", "dd/mm/yyyy"),
    ("Última mención", f"CALCULATE(MAX(Notas[Fecha]), {TER})", "dd/mm/yyyy"),
    ("Participación en menciones",
     "DIVIDE([Menciones], CALCULATE([Menciones], REMOVEFILTERS(Temas), REMOVEFILTERS(Notas[Tema])))", "0%"),
    ("Participación en publicaciones propias",
     "DIVIDE([Publicaciones propias], CALCULATE([Publicaciones propias], REMOVEFILTERS(Temas), REMOVEFILTERS(Notas[Tema])))", "0%"),
    ("Texto periodo", '"Del " & FORMAT(MIN(Fechas[Fecha]), "dd/mm/yyyy") & " al " & FORMAT(MAX(Fechas[Fecha]), "dd/mm/yyyy")', None),
    ("Texto corte", '"Datos al " & SELECTEDVALUE(Corte[Fecha de corte])', None),
    ("Texto menciones", '"en " & FORMAT([Historias con menciones], "#,0") & " historias"', None),
    ("Texto negativas", 'FORMAT([Notas críticas], "#,0") & " notas críticas"', None),
    ("Texto medios", '"medios distintos fuera de RTVC"', None),
    ("Texto propias", 'FORMAT([Medios propios activos], "#,0") & " medios de RTVC"', None),
    ("Texto positivas", 'FORMAT([Menciones positivas], "#,0") & " positivas (" & FORMAT([Porcentaje positivo], "0%") & ")"', None),
    ("Consultas", "COUNTROWS(Captura)", "#,0"),
    ("Consultas con error", 'CALCULATE(COUNTROWS(Captura), Captura[Estado] = "Error")', "#,0"),
    ("Notas traídas", "SUM(Captura[Traídas])", "#,0"),
    ("Homónimos descartados", "MAX(Corte[Homónimos descartados])", "#,0"),
    ("Sin mención descartadas", "MAX(Corte[Sin mención descartadas])", "#,0"),
    ("Texto descartes", '", " & FORMAT(MAX(Corte[Ruido descartado]), "#,0") & " de ruido y " & FORMAT(MAX(Corte[Sin mención descartadas]), "#,0") & " sin mención de RTVC"', None),
    ("Texto errores", '"de " & FORMAT([Consultas], "#,0") & " consultas registradas"', None),
    ("Notas en el periodo", "COUNTROWS(Notas)", "#,0"),
    # para la gerencia
    # % de tono solo con base suficiente (15 menciones); con menos, los números absolutos
    ("Notas críticas (con base)",
     'IF([Menciones] < 15, FORMAT([Notas críticas], "#,0") & " de " & FORMAT([Menciones], "#,0"), '
     'FORMAT([Porcentaje de notas críticas], "0%") & " (" & FORMAT([Notas críticas], "#,0") & " de " & FORMAT([Menciones], "#,0") & ")")', None),
    ("Menciones 24 h", 'CALCULATE([Menciones], Notas[Últimas 24 horas] = "Sí")', "#,0"),
    ("Medios 24 h", 'CALCULATE([Medios que mencionan], Notas[Últimas 24 horas] = "Sí")', "#,0"),
    ("Publicaciones propias 24 h", 'CALCULATE([Publicaciones propias], Notas[Últimas 24 horas] = "Sí")', "#,0"),
    ("Historias que crecen hoy", 'CALCULATE(COUNTROWS(Historias), Historias[Crece hoy] = "Sí") + 0', "#,0"),
    # página Resumen (últimos 7 días, contando hoy). Nota crítica = tono negativo o mixto (tiene críticas a RTVC).
    ("Menciones 7 días", 'CALCULATE([Menciones], Notas[Últimos 7 días] = "Sí")', "#,0"),
    ("Notas críticas 7 días", 'CALCULATE([Notas críticas], Notas[Últimos 7 días] = "Sí") + 0', "#,0"),
    ("Publicaciones propias 7 días", 'CALCULATE([Publicaciones propias], Notas[Últimos 7 días] = "Sí") + 0', "#,0"),
    ("Medios 7 días", 'CALCULATE([Medios que mencionan], Notas[Últimos 7 días] = "Sí") + 0', "#,0"),
    ("Marcas en alerta", '[Marcas por encima de lo normal] + 0', "#,0"),
    ("Título 24 h",
     '"Últimas 24 horas: " & FORMAT(CALCULATE([Menciones], Notas[Últimas 24 horas] = "Sí", Notas[Dónde menciona] = "Título") + 0, "#,0") '
     '& " con RTVC en el título" & VAR c = CALCULATE([Menciones], Notas[Últimas 24 horas] = "Sí", Notas[Dónde menciona] <> "Título") + 0 '
     'RETURN IF(c > 0, " (y " & FORMAT(c, "#,0") & " más que la nombran solo dentro de la nota)", "")', None),
    ("Menciones en medios nacionales", 'CALCULATE([Menciones], Notas[Tipo de medio] = "Nacional")', "#,0"),
    ("Porcentaje en medios nacionales", "DIVIDE([Menciones en medios nacionales], [Menciones])", "0%"),
    ("Medios sin clasificar", 'CALCULATE([Medios que mencionan], Notas[Tipo de medio] = "Sin clasificar")', "#,0"),
    ("Historias de 3 o más medios", "CALCULATE(COUNTROWS(Historias), Historias[Medios de la historia] >= 3)", "#,0"),
    ("Días hasta 3 medios (mediana)", "MEDIAN(Historias[Días hasta 3 medios])", "0"),
    ("Actores nombrados", f"CALCULATE(DISTINCTCOUNT(Actores[Actor]), {TER})", "#,0"),
    ("Menciones con algún actor", f"CALCULATE(DISTINCTCOUNT(Actores[Id nota]), {TER})", "#,0"),
    ("Menciones en el cuerpo", 'CALCULATE([Menciones], Notas[Dónde menciona] = "Cuerpo")', "#,0"),
    ("Cuerpos sin leer", 'CALCULATE(COUNTROWS(Notas), Notas[Lectura del cuerpo] = "No se pudo leer")', "#,0"),
    # títulos que dicen qué quedó por fuera (como el ICBF)
    ("Título tipo de medio",
     '"Menciones por tipo de medio (" & FORMAT(DIVIDE(CALCULATE([Menciones], Notas[Tipo de medio] = "Sin clasificar"), [Menciones]), "0%") & " sin clasificar)"', None),
    ("Título territorio",
     '"Por departamento, 10 principales (" & FORMAT(DIVIDE([Publicaciones propias] - [Publicaciones con lugar], [Publicaciones propias]), "0%") & " de lo propio no nombra lugar)"', None),
    ("Marcas por encima de lo normal", 'CALCULATE(COUNTROWS(AlertasMarca), AlertasMarca[Estado de la marca] = "Por encima de lo normal")', "#,0"),
    ("Críticas que nacen de denuncias", 'CALCULATE([Notas críticas], Notas[Nace de denuncia] = "Sí")', "#,0"),
    ("Porcentaje de críticas que nacen de denuncias", "DIVIDE([Críticas que nacen de denuncias], [Notas críticas])", "0%"),
    ("Menciones como servicio", 'CALCULATE([Menciones], Notas[Rol] = "Servicio")', "#,0"),
    ("Historias activas", 'CALCULATE(COUNTROWS(Historias), Historias[Estado] = "Activa", Historias[Menciones de la historia] > 0)', "#,0"),
    ("Historias de varios medios", "CALCULATE(COUNTROWS(Historias), Historias[Medios de la historia] >= 2)", "#,0"),
    ("Número de historias", "COUNTROWS(Historias)", "#,0"),
    ("Días promedio de historias de varios medios",
     "CALCULATE(AVERAGE(Historias[Días]), Historias[Medios de la historia] >= 2)", "0.0"),
    ("Semanas con alerta", 'CALCULATE(COUNTROWS(Semanas), Semanas[Alerta] = "Sí")', "#,0"),
    ("Menciones de pares", "COUNTROWS(Pares)", "#,0"),
    ("Participación entre medios públicos", "DIVIDE(COUNTROWS(Pares), CALCULATE(COUNTROWS(Pares), REMOVEFILTERS(Pares[Canal])))", "0%"),
    ("Participación de RTVC entre medios públicos",
     'DIVIDE(CALCULATE(COUNTROWS(Pares), Pares[Canal] = "RTVC"), CALCULATE(COUNTROWS(Pares), REMOVEFILTERS(Pares[Canal])))', "0%"),
    ("Porcentaje crítico de pares", 'DIVIDE(CALCULATE(COUNTROWS(Pares), Pares[Tono] IN {"Negativo", "Mixto"}), COUNTROWS(Pares))', "0%"),
    ("Medios públicos comparados", "DISTINCTCOUNT(Pares[Canal])", "#,0"),
    ("Comunicados", "COUNTROWS(Comunicados)", "#,0"),
    ("Comunicados recogidos", 'CALCULATE(COUNTROWS(Comunicados), Comunicados[Recogido] = "Sí")', "#,0"),
    ("Porcentaje de comunicados recogidos", "DIVIDE([Comunicados recogidos], [Comunicados])", "0%"),
    ("Medios que recogen por comunicado", "AVERAGE(Comunicados[Medios que lo recogen])", "0.0"),
    ("Publicaciones con lugar", f'CALCULATE([Publicaciones propias], Notas[Ubicación] <> "Sin ubicar")', "#,0"),
    ("Municipios en la agenda propia", f'CALCULATE(DISTINCTCOUNT(Notas[Lugar]), {PRO}, Notas[Ubicación] = "Municipio")', "#,0"),
    ("Departamentos en la agenda propia", f'CALCULATE(DISTINCTCOUNT(Notas[Departamento]), {PRO}, Notas[Ubicación] <> "Sin ubicar")', "#,0"),
    ("Peso de Bogotá en lo ubicado", 'DIVIDE(CALCULATE([Publicaciones con lugar], Notas[Departamento] = "Bogotá"), [Publicaciones con lugar])', "0%"),
]


def q(s):
    return f"'{s}'" if re.search(r"[^A-Za-z0-9_]", s) else s


def tabla_tmdl(nombre, archivo, cols):
    ren = ",".join('{"%s","%s"}' % (a, b) for a, b, _ in cols)
    tip = ",".join('{"%s", %s}' % (b, M_TIPO[k]) for a, b, k in cols if k in M_TIPO)
    out = [f"table {q(nombre)}", ""]
    for a, b, k in cols:
        out.append(f"\tcolumn {q(b)}")
        out.append(f"\t\tdataType: {TMDL_TIPO[k]}")
        if k in FORMATO:
            out.append(f"\t\tformatString: {FORMATO[k]}")
        if (nombre, b) in OCULTAS:
            out.append("\t\tisHidden")
        if k == "url":
            out.append("\t\tdataCategory: WebUrl")
        if k in ("lat", "lon"):
            out.append("\t\tdataCategory: " + ("Latitude" if k == "lat" else "Longitude"))
        out.append("\t\tsummarizeBy: none")
        out.append(f"\t\tsourceColumn: {b}")
        if (nombre, b) in ORDEN:
            out.append(f"\t\tsortByColumn: {q(ORDEN[(nombre, b)])}")
        out.append("")
    out += [f"\tpartition {q(nombre)} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f'\t\t\t\t    Fuente = Csv.Document(if Text.StartsWith(#"Carpeta de datos", "http") then Web.Contents(#"Carpeta de datos", [RelativePath = "{archivo}"]) else File.Contents(#"Carpeta de datos" & "{archivo}"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            "\t\t\t\t    Enc = Table.PromoteHeaders(Fuente, [PromoteAllScalars=true]),",
            f"\t\t\t\t    Nom = Table.RenameColumns(Enc, {{{ren}}}),",
            f'\t\t\t\t    Tipos = Table.TransformColumnTypes(Nom, {{{tip}}}, "en-US")',
            "\t\t\t\tin", "\t\t\t\t    Tipos", ""]
    return "\n".join(out)


def medidas_tmdl():
    out = ["table Medidas", ""]
    for nombre, expr, fmt in MEDIDAS:
        out.append(f"\tmeasure {q(nombre)} = {expr}")
        if fmt:
            fmt_t = fmt if re.fullmatch(r"[#,0.%/dmy]+", fmt) else '"' + fmt.replace('"', '""') + '"'
            out.append(f"\t\tformatString: {fmt_t}")
        out.append("")
    out += ["\tcolumn Nota", "\t\tdataType: string", "\t\tisHidden", "\t\tsourceColumn: Nota", "",
            "\tpartition Medidas = m", "\t\tmode: import", '\t\tsource = #table(type table [Nota = text], {{""}})', ""]
    return "\n".join(out)


def revisar_csv():
    """Una columna que falte en un CSV bloquea TODA la actualización en Power BI: se revisa antes."""
    faltan = []
    for nombre, (archivo, cols) in TABLAS.items():
        ruta = DATOS / archivo
        if not ruta.exists():
            faltan.append(f"{archivo} no existe (correr src/preparar_tablero.py)")
            continue
        enc = ruta.read_text(encoding="utf-8").splitlines()[0].split(",")
        faltan += [f"{archivo}: falta la columna {a}" for a, _, _ in cols if a not in enc]
    if faltan:
        sys.exit("No se escribe el modelo:\n  " + "\n  ".join(faltan))


def main():
    revisar_csv()
    if not (PROYECTO / f"{NOMBRE}.pbip").exists():
        subprocess.run([sys.executable, str(SKILL / "crear_pbip.py"), str(PROYECTO), NOMBRE], check=True)
    tablas = DEF / "tables"
    if tablas.exists():
        shutil.rmtree(tablas)
    tablas.mkdir(parents=True)
    for nombre, (archivo, cols) in TABLAS.items():
        (tablas / f"{nombre}.tmdl").write_text(tabla_tmdl(nombre, archivo, cols), encoding="utf-8")
    (tablas / "Medidas.tmdl").write_text(medidas_tmdl(), encoding="utf-8")

    # Local por defecto; con --github lee los CSV que publica GitHub Actions (cuenta personal edmartinezs)
    carpeta = GITHUB_DATOS if "--github" in sys.argv else str(DATOS).replace("/", "\\") + "\\"
    (DEF / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n", encoding="utf-8")
    (DEF / "expressions.tmdl").write_text(
        f'expression \'Carpeta de datos\' = "{carpeta}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
        "\tannotation PBI_ResultType = Text\n", encoding="utf-8")
    refs = "\n".join(f"ref table {q(t)}" for t in [*TABLAS, "Medidas"])
    (DEF / "model.tmdl").write_text(
        f"model {NOMBRE}\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n"
        "\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        "annotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        f"annotation PBI_QueryOrder = {[*TABLAS, 'Medidas', 'Carpeta de datos']}\n\n".replace("'", '"')
        + refs + "\n", encoding="utf-8")
    rel = []
    for a, ca, b, cb, ambas in RELACIONES:
        rel += [f"relationship {a}_{b}", f"\tfromColumn: {q(a)}.{q(ca)}", f"\ttoColumn: {q(b)}.{q(cb)}"]
        if ambas:
            rel.append("\tcrossFilteringBehavior: bothDirections")
        rel.append("")
    (DEF / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")
    nombres = [n for n, _, _ in MEDIDAS]
    assert len(nombres) == len(set(nombres)), "medidas repetidas"
    print(f"Modelo: {len(TABLAS) + 1} tablas, {len(RELACIONES)} relaciones, {len(MEDIDAS)} medidas -> {DEF}")


if __name__ == "__main__":
    main()
