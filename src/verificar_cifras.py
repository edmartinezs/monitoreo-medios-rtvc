# -*- coding: utf-8 -*-
"""
verificar_cifras.py - Recalcula por otro camino las cifras que muestra el tablero y el resumen para la gerencia,
y las compara. Si una cifra no cuadra, sale con error (código 1) y lo dice.

Camino A: lo que se le entrega a Power BI (tablero/datos/*.csv) y el texto de resumen.csv.
Camino B: se cuentan de nuevo desde data/notas.csv y data/historias.csv (salida de limpiar/clasificar/historias),
          con código escrito aparte, sin importar preparar_tablero.py.
Además revisa la calidad: enlaces repetidos, notas de dominios propios contadas como de otros medios, fechas fuera
del periodo y notas sin historia.

Salida: VERIFICACION_CIFRAS.md (se reescribe en cada corrida).
Orden de corrida: ... -> preparar_tablero.py -> resumen.py -> verificar_cifras.py
"""
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
INICIO = "2026-08-01"


def leer(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    fuente = [n for n in leer(RAIZ / "data" / "notas.csv") if n["fecha"][:10] >= INICIO]
    ter_b = [n for n in fuente if n["tipo_fuente"] == "tercero"]
    pro_b = [n for n in fuente if n["tipo_fuente"] == "propio"]
    D = RAIZ / "tablero" / "datos"
    notas_a = leer(D / "notas.csv")
    ter_a = [n for n in notas_a if n["tipo"] == "Otros medios"]
    pro_a = [n for n in notas_a if n["tipo"] == "Medios de RTVC"]
    hist_a = leer(D / "historias.csv")
    sem_a = leer(D / "semanas.csv")
    resumen = " ".join(r["texto"] for r in leer(D / "resumen.csv"))
    corte = max(date.fromisoformat(n["fecha"][:10]) for n in ter_b + pro_b)

    filas = []   # (cifra, tablero, recalculada, dónde se ve)

    def comparar(cifra, a, b, donde):
        filas.append((cifra, a, b, donde))

    def en_resumen(cifra, texto):
        filas.append((cifra, "en el texto" if texto in resumen else "NO está", "«" + texto + "»", "Resumen para la gerencia"))

    # --- volumen y tono
    comparar("Menciones en otros medios (desde 01/08)", len(ter_a), len(ter_b), "Panorama, tarjeta Menciones")
    comparar("Publicaciones propias", len(pro_a), len(pro_b), "Lo que publica RTVC")
    # un medio por dominio (sin dominio, por nombre), contado aparte
    comparar("Medios distintos que mencionan", len({n["medio"] for n in ter_a}),
             len({(n["dominio"].lower().removeprefix("www.") or n["medio"]) for n in ter_b}), "Panorama, tarjeta Medios")
    neg_b = [n for n in ter_b if n["tono"] in ("negativo", "mixto")]
    pos_b = [n for n in ter_b if n["tono"] == "positivo"]
    comparar("Menciones negativas o mixtas", sum(n["tono"] in ("Negativo", "Mixto") for n in ter_a), len(neg_b), "Panorama, Tono")
    comparar("Menciones positivas", sum(n["tono"] == "Positivo" for n in ter_a), len(pos_b), "Panorama, Tono")
    # tipo de medio, con la lista leída aquí de nuevo (solo la lista; las reglas por terminación no se repiten)
    tipos = json.loads((RAIZ / "config" / "tipos_medio.json").read_text(encoding="utf-8"))
    nacionales = set(tipos["Nacional"])
    comparar("Menciones en medios nacionales", sum(n["tipo_medio"] == "Nacional" for n in ter_a),
             sum(n["dominio"].lower().removeprefix("www.") in nacionales for n in ter_b), "Medios, tipo de medio")
    # actores, buscando de nuevo los patrones en los títulos
    import re as _re
    sys.path.insert(0, str(RAIZ / "src"))
    from comun import normalizar
    act_cfg = json.loads((RAIZ / "config" / "actores.json").read_text(encoding="utf-8"))["actores"]
    def nombra(titulo, a):
        tt = " " + normalizar(titulo) + " "
        return any(_re.search(pt, tt) for pt in a["patrones"])
    ids_ter_a = {n["id_nota"] for n in ter_a}
    act_a = Counter(r["actor"] for r in leer(D / "notas_actores.csv") if r["id_nota"] in ids_ter_a)
    for a in act_cfg[:6]:
        comparar(f"Menciones que nombran a {a['actor']}", act_a[a["actor"]], sum(nombra(n["titulo"], a) for n in ter_b), "Actores")
    comparar("Menciones con RTVC como servicio", sum(n["rol"] == "Servicio" for n in ter_a),
             sum(n["rol"] == "Servicio" for n in ter_b), "Papel de RTVC")

    # --- historias (agrupando de nuevo por id_historia)
    por_h = defaultdict(list)
    for n in ter_b + pro_b:
        por_h[n["id_historia"]].append(n)
    con_ter = [k for k, g in por_h.items() if any(x["tipo_fuente"] == "tercero" for x in g)]
    eco = [k for k, g in por_h.items() if {x["tipo_fuente"] for x in g} == {"tercero", "propio"}]
    primero = [k for k in eco if min(x["fecha"] for x in por_h[k] if x["tipo_fuente"] == "propio")
               < min(x["fecha"] for x in por_h[k] if x["tipo_fuente"] == "tercero")]
    varios = [k for k in con_ter if len({x["medio"] for x in por_h[k] if x["tipo_fuente"] == "tercero"}) >= 2]
    comparar("Historias con menciones de otros medios", sum(int(h["menciones"]) > 0 for h in hist_a), len(con_ter), "Historias")
    comparar("Historias con 2 o más medios", sum(int(h["medios"]) >= 2 for h in hist_a), len(varios), "Historias")
    comparar("Historias propias que llegaron a otros medios", sum(h["llego_a_otros"] == "Sí" for h in hist_a), len(eco),
             "Papel de RTVC, eco")
    comparar("…y en las que RTVC publicó primero", sum(h["quien_publico_primero"] == "RTVC" for h in hist_a), len(primero),
             "Papel de RTVC, eco")
    denuncia = {k for k, g in por_h.items() if any(x["rol"] == "Denunciante" for x in g)}
    neg_den = sum(n["id_historia"] in denuncia for n in neg_b)
    comparar("Negativas en historias que nacen de una denuncia de RTVC",
             sum(n["tono"] in ("Negativo", "Mixto") and n["nace_de_denuncia"] == "Sí" for n in ter_a), neg_den,
             "Papel de RTVC")

    # --- semanas y alertas (regla escrita de nuevo)
    sem = defaultdict(list)
    for n in ter_b:
        d = date.fromisoformat(n["fecha"][:10])
        sem[d - timedelta(days=d.weekday())].append(n)
    s, previas, alertas = date.fromisoformat(INICIO), [], []
    s -= timedelta(days=s.weekday())
    while s <= corte:
        g = sem.get(s, [])
        base = previas[-8:]
        sube = len(base) >= 3 and len(g) > statistics.mean(base) + 1.5 * max(statistics.pstdev(base) if len(base) > 1 else 0, 1)
        negativa = len(g) >= 15 and sum(n["tono"] in ("negativo", "mixto") for n in g) / len(g) >= 0.6
        if sube or negativa:
            alertas.append(s)
        previas.append(len(g))
        s += timedelta(days=7)
    comparar("Semanas en el periodo", len(sem_a), len(previas), "Termómetro")
    comparar("Semanas con alerta", sum(x["alerta"] == "Sí" for x in sem_a), len(alertas), "Termómetro")

    # --- territorio (geocodificación hecha de nuevo con la copia de DIVIPOLA)
    sys.path.insert(0, str(RAIZ / "src"))
    from geocodificar import Geocodificador
    g = Geocodificador(RAIZ / "data" / "referencia" / "divipola.csv")
    ubic_b = [g.ubicar(n["titulo"]) for n in pro_b]
    ubic_b = [r for r in ubic_b if r["geo_precision"] in (1, 2)]
    bog_b = sum(r["cod_dpto"] == "11" for r in ubic_b)
    ubic_a = [n for n in pro_a if n["ubicacion"] != "Sin ubicar"]
    comparar("Publicaciones propias con lugar", len(ubic_a), len(ubic_b), "Territorio")
    comparar("…de ellas en Bogotá", sum(n["departamento"] == "Bogotá" for n in ubic_a), bog_b, "Territorio")
    comparar("Departamentos nombrados", len({n["departamento"] for n in ubic_a}), len({r["cod_dpto"] for r in ubic_b}), "Territorio")

    # --- comunicados: el tablero frente a data/comunicados.csv
    com_b = [c for c in leer(RAIZ / "data" / "comunicados.csv") if INICIO <= c["fecha"] <= corte.isoformat()]         if (RAIZ / "data" / "comunicados.csv").exists() else []
    com_a = leer(D / "comunicados.csv")
    rec_b = sum(int(c["medios"]) > 0 for c in com_b)
    comparar("Comunicados buscados", len(com_a), len(com_b), "Comunicados")
    comparar("Comunicados recogidos por otros medios", sum(c["recogido"] == "Sí" for c in com_a), rec_b, "Comunicados")

    # --- alertas por marca, con la regla escrita de nuevo (14 días frente a las 8 quincenas anteriores)
    al_a = leer(D / "alertas_marca.csv")
    fechas_m = defaultdict(list)
    for n in ter_a:
        for m in n["marcas"].split("; "):
            if m and m not in ("Programas", "Comunicados"):
                fechas_m[m].append((corte - date.fromisoformat(n["fecha"])).days)
    arriba = 0
    for m, dias in fechas_m.items():
        q = [sum(14 * k <= x < 14 * (k + 1) for x in dias) for k in range(9)]
        prev = [q[k] for k in range(1, 9) if corte - timedelta(days=14 * k + 13) >= date.fromisoformat(INICIO)]
        if len(prev) >= 3 and q[0] >= 5 and q[0] > statistics.mean(prev) + 1.5 * max(statistics.pstdev(prev), 1):
            arriba += 1
    comparar("Marcas por encima de lo normal (14 días)", sum(a["alerta"] == "Por encima de lo normal" for a in al_a), arriba, "Termómetro")
    comparar("Marcas en la tabla de alertas", len(al_a), len(fechas_m), "Termómetro")

    # --- que el resumen diga lo mismo
    ini7 = corte - timedelta(days=6)
    t7 = [n for n in ter_b if date.fromisoformat(n["fecha"][:10]) >= ini7]
    en_resumen("Menciones de los últimos 7 días", f"{len(t7)} menciones en {len({n['medio'] for n in t7})} medios")
    pct = round(100 * neg_den / len(neg_b))
    en_resumen("Negativas desde 01/08 y parte que nace de denuncias", f"De {len(neg_b)} menciones negativas o mixtas desde el 01/08, {neg_den} ({pct} %)")
    en_resumen("Semanas con alerta", f"hubo {len(alertas)} semanas fuera de lo normal")
    en_resumen("Peso de Bogotá en la agenda propia", f"{round(100 * bog_b / len(ubic_b))} % son de Bogotá")
    if com_b:
        en_resumen("Comunicados recogidos", f"De {len(com_b)} comunicados de rtvc.gov.co, {rec_b} ({round(100 * rec_b / len(com_b))} %)")
    en_resumen("Eco de lo propio", f"{len(eco)} de esas historias aparecen también en otros medios, y en {len(primero)} RTVC publicó primero")

    # --- calidad
    cfg = json.loads((RAIZ / "config" / "consultas.json").read_text(encoding="utf-8"))
    propios = tuple(cfg["medios_propios"]["dominios"])
    enlaces = Counter(n["link"] for n in ter_b + pro_b)
    calidad = [
        ("Enlaces repetidos", sum(v - 1 for v in enlaces.values() if v > 1)),
        ("Menciones de otros medios con dominio de RTVC", sum(n["dominio"].removeprefix("www.").endswith(propios) for n in ter_b)),
        ("Notas fuera del periodo en el tablero", sum(n["fecha"] < INICIO for n in notas_a)),
        ("Notas sin historia", sum(not n["id_historia"] for n in notas_a)),
        ("Menciones sin el nombre en el título ni historia que lo tenga (descartadas)",
         sum(n["tipo_fuente"] == "sin_mencion" for n in leer(RAIZ / "data" / "notas.csv") if n["fecha"][:10] >= INICIO)),
    ]
    malas_calidad = [c for c, v in calidad[:4] if v]

    # --- pares: cobertura de la captura
    pares = leer(D / "pares.csv")
    ult_par = max((p["fecha"] for p in pares if p["canal"] != "RTVC"), default="-")
    c = Counter(p["canal"] for p in pares)

    malas = [f for f in filas if str(f[1]) != str(f[2]) and not (f[3] == "Resumen para la gerencia" and f[1] == "en el texto")]
    lineas = [
        "# Verificación de cifras del tablero",
        "",
        f"Generado por `src/verificar_cifras.py` el {datetime.now():%d/%m/%Y %H:%M}. Datos desde el 01/08/2026 hasta el {corte:%d/%m/%Y}.",
        "",
        "Cada cifra se calcula dos veces: (A) con lo que recibe Power BI y (B) contando de nuevo desde `data/notas.csv`, "
        "con código aparte. Si no coinciden, el script falla.",
        "",
        f"**Resultado: {'todas las cifras cuadran' if not malas and not malas_calidad else f'{len(malas)} cifras no cuadran y {len(malas_calidad)} controles de calidad fallan'}.**",
        "",
        "| Cifra | Tablero (A) | Recalculada (B) | Dónde se ve | ¿Cuadra? |",
        "|---|---|---|---|---|",
    ]
    for cifra, a, b, donde in filas:
        ok = (a == "en el texto") if donde == "Resumen para la gerencia" else str(a) == str(b)
        lineas.append(f"| {cifra} | {a} | {b} | {donde} | {'Sí' if ok else '**No**'} |")
    lineas += ["", "## Controles de calidad", "", "| Control | Resultado |", "|---|---|"]
    lineas += [f"| {k} | {v} |" for k, v in calidad]
    lineas += [
        "",
        "## Comparación con otros medios públicos",
        "",
        f"Filas: " + ", ".join(f"{k} {v}" for k, v in c.most_common()) + f". Última fecha con datos de pares: {ult_par}.",
        "",
        "Si esa fecha queda lejos del corte, el relleno de pares no ha terminado y la participación de RTVC está "
        "sobreestimada para el tramo sin pares.",
        "",
        "## Qué NO se afirma",
        "",
        "- Que las cifras cuadren no prueba que la clasificación acierte: el tono y el tema salen de reglas sobre el título "
        "(ver `AUDITORIA_FASE1.md` para las muestras revisadas a mano).",
        "- Solo medios web indexados por Google News y los RSS de RTVC; no radio, TV, impresos ni redes sociales.",
        "- La comparación con pares usa una consulta por canal; RTVC se busca por varias marcas pero solo cuentan las notas "
        "con «RTVC» o equivalente en el título, la misma regla que a los pares.",
    ]
    (RAIZ / "VERIFICACION_CIFRAS.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas[6:9 + len(filas) + 1]))
    if malas or malas_calidad:
        print("\nNO CUADRA: " + "; ".join([f[0] for f in malas] + malas_calidad))
        sys.exit(1)


if __name__ == "__main__":
    main()
