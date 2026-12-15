# -*- coding: utf-8 -*-
"""
preparar_tablero.py - Tablas planas que lee el tablero de Power BI (tablero/datos/*.csv).

Lee data/notas.csv, data/historias.csv, data/captura_log.csv y data/crudo/pares_google_news.csv, y escribe:
  notas.csv          una fila por nota (menciones en otros medios y publicaciones propias), sin homónimos ni ruido,
                     con rol de RTVC y si la nota está en una historia que nació de una denuncia de la propia entidad
  notas_marcas.csv   una fila por nota y marca
  historias.csv      una fila por historia con notas en el periodo: medios, duración, si sigue activa, origen
  notas_actores.csv  una fila por nota y actor nombrado en el título (config/actores.json)
  semanas.csv        termómetro semanal: menciones, % negativo (solo con base suficiente), historia que más pesó y alerta
  alertas_marca.csv  por marca: menciones de los últimos 14 días frente a lo esperado (8 quincenas anteriores), como las
                     alertas por departamento del ICBF
  pares.csv          menciones de otros medios públicos y de RTVC (búsquedas de la entidad), con el mismo método
  fechas.csv, temas.csv, tonos.csv, roles.csv, captura.csv, corte.csv
Solo notas desde INICIO. Orden de corrida: ... -> historias.py -> preparar_tablero.py -> verificar_cifras.py
"""
import csv
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clasificar import clasificar_titulo, reglas  # noqa: E402
from comun import CRUDO, RAIZ, normalizar  # noqa: E402
from geocodificar import Geocodificador  # noqa: E402

DATA = RAIZ / "data"
SALIDA = RAIZ / "tablero" / "datos"
SALIDA.mkdir(parents=True, exist_ok=True)
INICIO = "2026-08-01"
TIPO = {"tercero": "Otros medios", "propio": "Medios de RTVC"}
TONOS = [("Negativo", 1, "#C0392B"), ("Mixto", 2, "#E59866"), ("Neutro", 3, "#AAB7C4"), ("Positivo", 4, "#2E8B57")]
ROLES = [("Señalada o protagonista", 1), ("Denunciante", 2), ("Fuente", 3), ("Servicio", 4)]
MESES = ["", "Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
DIAS_ACTIVA = 3          # una historia sigue activa si tuvo una nota en los últimos 3 días
EXTRANJEROS = (".es", ".mx", ".ar", ".pe", ".cl", ".ve", ".ec", ".uy", ".py", ".bo", ".us")
MIN_BASE = 15            # con menos menciones en la semana no se calcula porcentaje de tono (muy volátil)
CRECE = 3                # una historia «crece hoy» si la publicaron 3 o más medios en las últimas 24 horas
COLOMBIA = timezone(timedelta(hours=-5))
INSTITUCIONAL = (".gov.co", ".edu.co", ".org.co", ".gov", ".org")


def leer(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def escribir(nombre, filas, campos):
    with open(SALIDA / nombre, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)


def lunes(d):
    return d - timedelta(days=d.weekday())


def semana_de(fecha_txt):
    return lunes(date.fromisoformat(fecha_txt[:10]))


def nombre_bonito(txt):
    t = txt.title().replace(", D.C.", "")
    for a, b in ((" De ", " de "), (" Del ", " del "), (" La ", " la "), (" Y ", " y ")):
        t = t.replace(a, b)
    return "San Andrés y Providencia" if t.startswith("Archipiélago") else t


# capturar_ampliada guarda el término que coincidió (minúsculas) o «Programa: X»: se lleva a la marca del tablero
TERMINO_MARCA = {"rtvc": "RTVC", "inravision": "RTVC", "sistema de medios publicos": "RTVC", "medios publicos": "RTVC",
                 "tv publica": "RTVC", "television publica": "RTVC", "radio publica": "RTVC", "radio nacional": "Radio Nacional",
                 "emisoras de paz": "Emisoras de Paz", "emisoras de la reconciliacion": "Emisoras de Paz",
                 "emisora de paz": "Emisoras de Paz", "senal colombia": "Señal Colombia", "mi senal": "Señal Colombia",
                 "frailejon": "Señal Colombia", "senal deportes": "Señal Colombia", "canal institucional": "Canal Institucional",
                 "radionica": "Radiónica", "rtvcplay": "RTVCPlay", "rtvc play": "RTVCPlay", "senal memoria": "Señal Memoria",
                 "rtvc ahora": "RTVC Noticias", "calentao": "RTVC Noticias", "angela maria mora": "Directivos",
                 "hollman morris": "Directivos"}


def etiqueta_marca(m):
    if m == "Comunicado RTVC":
        return "Comunicados"
    return "Programas" if m.startswith("Programa: ") else TERMINO_MARCA.get(m, m)


def lugar(r):
    """Municipio (o solo departamento) que nombra el título, con las reglas anti-homónimos del ICBF."""
    if r["geo_precision"] in (1, 2):
        dep = nombre_bonito(r["departamento"])
        if r["geo_precision"] == 1:
            mun = nombre_bonito(r["municipio"])
            return {"lugar": mun if mun == dep else f"{mun} ({dep})", "departamento": dep,
                    "lat": r["lat"], "lon": r["lon"], "ubicacion": "Municipio"}
        return {"lugar": f"{dep} (sin municipio)", "departamento": dep, "lat": r["lat"], "lon": r["lon"],
                "ubicacion": "Solo departamento"}
    return {"lugar": "", "departamento": "", "lat": "", "lon": "", "ubicacion": "Sin ubicar"}


class TipoMedio:
    """Tipo del medio por dominio (config/tipos_medio.json): lista fija, luego reglas por terminación."""
    def __init__(self):
        cfg = json.loads((RAIZ / "config" / "tipos_medio.json").read_text(encoding="utf-8"))
        self.mapa = {d: k for k, v in cfg.items() if isinstance(v, list) for d in v}

    def __call__(self, dominio):
        d = (dominio or "").lower().removeprefix("www.")
        if d in self.mapa:
            return self.mapa[d]
        if d.endswith(INSTITUCIONAL):
            return "Institucional u organización"
        if d.endswith(EXTRANJEROS) or d.endswith((".fr", ".cz", ".do", ".it", ".uk", ".de", ".br")):
            return "Internacional"
        return "Sin clasificar"


def actores_de(titulo, actores):
    t = " " + normalizar(titulo) + " "
    return [(a["actor"], a["grupo"]) for a in actores if any(re.search(pt, t) for pt in a["patrones"])]


def hora_colombia(n):
    """Google News entrega la hora en UTC; los RSS (propios y regionales) ya traen la hora local de Colombia."""
    if len(n["fecha"]) < 16:
        return None
    dt = datetime.strptime(n["fecha"][:16], "%Y-%m-%d %H:%M")
    fuentes = n.get("fuentes_captura", "")
    return dt - timedelta(hours=5) if ("google" in fuentes or "comunicado" in fuentes) else dt


def main():
    todas = leer(DATA / "notas.csv")
    periodo = [n for n in todas if n["fecha"] >= INICIO]
    notas = sorted([n for n in periodo if n["tipo_fuente"] in TIPO], key=lambda n: n["fecha"])
    corte = max(date.fromisoformat(n["fecha"][:10]) for n in notas)

    # un nombre por medio (como el ICBF): «Cápsulas de Carreño» y «Capsulas de Carreño» son el mismo dominio
    nombres = defaultdict(Counter)
    for n in notas:
        if n["dominio"]:
            nombres[n["dominio"].lower().removeprefix("www.")][n["medio"]] += 1
    for n in notas:
        d = n["dominio"].lower().removeprefix("www.")
        if d in nombres:
            n["medio"] = nombres[d].most_common(1)[0][0]

    # historias que nacieron de una denuncia de la propia entidad (alguna nota con rol Denunciante)
    por_h = defaultdict(list)
    for n in notas:
        por_h[n["id_historia"]].append(n)
    de_denuncia = {k for k, g in por_h.items() if any(x["rol"] == "Denunciante" for x in g)}

    geo = Geocodificador(RAIZ / "data" / "referencia" / "divipola.csv")
    tipo_medio = TipoMedio()
    actores = json.loads((RAIZ / "config" / "actores.json").read_text(encoding="utf-8"))["actores"]
    ahora_col = datetime.now(timezone.utc).astimezone(COLOMBIA).replace(tzinfo=None)
    hora_de = {}
    filas, marcas, actores_f = [], [], []
    for i, n in enumerate(notas, 1):
        nid = f"N{i:05d}"
        hc = hora_colombia(n)
        hora_de[id(n)] = hc
        reciente = hc is not None and timedelta(hours=-2) <= ahora_col - hc <= timedelta(hours=24)
        dia = hc.date() if hc else date.fromisoformat(n["fecha"][:10])
        semana_r = -1 <= (ahora_col.date() - dia).days < 7     # últimos 7 días, contando hoy (página Resumen)
        ms = list(dict.fromkeys(etiqueta_marca(m.strip()) for m in n["marcas"].split(";")
                                if m.strip() and m.strip() != "(publicación propia)"))
        filas.append({
            "id_nota": nid, "fecha": n["fecha"][:10], "hora": n["fecha"][11:16], "titulo": n["titulo"],
            "medio": n["medio"], "dominio": n["dominio"], "pais": n["pais_medio"] or "Sin dato",
            "tipo": TIPO[n["tipo_fuente"]], "tema": n["tema"] or "Otros", "tono": (n["tono"] or "neutro").capitalize(),
            "senales_tono": n["tono_senales"], "rol": n["rol"] or ROLES[0][0], "id_historia": n["id_historia"],
            "nace_de_denuncia": "Sí" if n["id_historia"] in de_denuncia else "No", "marcas": "; ".join(ms),
            "enlace": n["link"], **lugar(geo.ubicar(n["titulo"])),
            "tipo_medio": tipo_medio(n["dominio"]) if n["tipo_fuente"] == "tercero" else "Medio de RTVC",
            "hora_colombia": hc.strftime("%Y-%m-%d %H:%M") if hc else "", "ultimas_24h": "Sí" if reciente else "No",
            "ultimos_7d": "Sí" if semana_r else "No",
            "donde_menciona": ("Título" if n["mencion_titulo"] == "si" else "Cuerpo" if n.get("mencion_cuerpo") == "si"
                               else "Otra regla") if n["tipo_fuente"] == "tercero" else "Medio de RTVC",
            "frase_cuerpo": n.get("frase_cuerpo", ""),
            "cuerpo": {"leido": "Leído", "no se pudo leer": "No se pudo leer"}.get(n.get("cuerpo_estado", ""), "No hizo falta"),
        })
        marcas += [{"id_nota": nid, "marca": m} for m in ms]
        actores_f += [{"id_nota": nid, "actor": a, "grupo": g} for a, g in actores_de(n["titulo"], actores)]

    # ---- historias
    historias = []
    for h in leer(DATA / "historias.csv"):
        g = por_h.get(h["id_historia"])
        if not g:
            continue
        ter = [x for x in g if x["tipo_fuente"] == "tercero"]
        pro = [x for x in g if x["tipo_fuente"] == "propio"]
        ultima = max(x["fecha"][:10] for x in g)
        primero_rtvc = bool(pro) and (not ter or min(x["fecha"] for x in pro) < min(x["fecha"] for x in ter))
        # velocidad en DÍAS (no horas: Google News da solo la fecha de la mayoría de las notas, con hora fija 07:00/08:00).
        # Quién abrió la historia en otros medios (o «Varios el mismo día») y cuántos días tardó en llegar al 3.er medio distinto.
        orden_t = sorted(ter, key=lambda x: x["fecha"][:10])
        dia0 = orden_t[0]["fecha"][:10] if orden_t else ""
        abrieron = sorted({x["medio"] for x in orden_t if x["fecha"][:10] == dia0})
        vistos_m, dias3 = [], ""
        for x in orden_t:
            if x["medio"] not in vistos_m:
                vistos_m.append(x["medio"])
                if len(vistos_m) == 3:
                    dias3 = (date.fromisoformat(x["fecha"][:10]) - date.fromisoformat(dia0)).days
                    break
        medios24 = {x["medio"] for x in ter if hora_de.get(id(x)) and ahora_col - hora_de[id(x)] <= timedelta(hours=24)}
        historias.append({
            "id_historia": h["id_historia"], "titulo": h["titulo"], "primera": min(x["fecha"][:10] for x in g),
            "ultima": ultima, "dias": h["dias"],
            "duracion": ("1 día" if int(h["dias"]) <= 1 else "2-3 días" if int(h["dias"]) <= 3 else "4-7 días"
                         if int(h["dias"]) <= 7 else "8 días o más"),
            "orden_duracion": 1 if int(h["dias"]) <= 1 else 2 if int(h["dias"]) <= 3 else 3 if int(h["dias"]) <= 7 else 4, "menciones": len(ter), "medios": len({x["medio"] for x in ter}),
            "propias": len(pro),
            "estado": "Activa" if (corte - date.fromisoformat(ultima)).days < DIAS_ACTIVA else "Cerrada",
            "quien_publico_primero": ("RTVC" if primero_rtvc else "Otro medio") if ter else "Solo RTVC",
            "llego_a_otros": "Sí" if ter and pro else ("No" if pro else "-"),
            "nace_de_denuncia": "Sí" if h["id_historia"] in de_denuncia else "No",
            "tema": h["tema"] or "Otros", "tono": (h["tono"] or "neutro").capitalize(), "medios_principales": h["medios"],
            "medio_que_abrio": (abrieron[0] if len(abrieron) == 1 else "Varios el mismo día") if abrieron else "",
            "dias_a_3_medios": dias3,
            "medios_24h": len(medios24), "crece_hoy": "Sí" if len(medios24) >= CRECE else "No",
        })

    # ---- termómetro semanal (solo otros medios) con alerta por desvío frente a las 8 semanas anteriores
    ter = [f for f in filas if f["tipo"] == "Otros medios"]
    # Las alertas (semanales y por marca) cuentan solo menciones con RTVC en el TÍTULO: es lo que se mide igual desde el
    # 01/08. Las del cuerpo crecen desde el 26/11 por las búsquedas nuevas (programas, comunicados) y daban alertas por
    # método, no por más noticias (revisado el 15/12/2026).
    ter_t = [f for f in ter if f["donde_menciona"] == "Título"]
    sem = defaultdict(list)
    for f in ter_t:
        sem[semana_de(f["fecha"])].append(f)
    semanas, previas = [], []
    s = lunes(date.fromisoformat(INICIO))
    titulo_h = {h["id_historia"]: h["titulo"] for h in historias}
    while s <= corte:
        g = sem.get(s, [])
        neg = sum(f["tono"] in ("Negativo", "Mixto") for f in g)
        pos = sum(f["tono"] == "Positivo" for f in g)
        medios_h = defaultdict(set)
        for f in g:
            medios_h[f["id_historia"]].add(f["medio"])
        clave = max(medios_h, key=lambda k: (len(medios_h[k]), k), default="")
        base = previas[-8:]
        media = statistics.mean(base) if base else 0
        desv = statistics.pstdev(base) if len(base) > 1 else 0
        motivos = []
        if len(base) >= 3 and len(g) > media + 1.5 * max(desv, 1):
            motivos.append(f"volumen {len(g)} vs {media:.0f} habitual")
        if len(g) >= 15 and neg / len(g) >= 0.6:
            motivos.append(f"{round(100 * neg / len(g))} % críticas")
        semanas.append({
            "semana_inicio": s.isoformat(), "semana": f"Sem. {s:%d/%m}" + (" (en curso)" if s == lunes(ahora_col.date()) else ""), "orden": s.strftime("%Y%m%d"),
            "menciones": len(g), "negativas": neg, "positivas": pos,
            "pct_negativo": round(neg / len(g), 2) if len(g) >= MIN_BASE else "",
            "base_suficiente": "Sí" if len(g) >= MIN_BASE else "No",
            "medios": len({f["medio"] for f in g}),
            "historia_clave": titulo_h.get(clave, "")[:140], "medios_historia_clave": len(medios_h[clave]) if clave else 0,
            "alerta": "Sí" if motivos else "No", "motivo_alerta": "; ".join(motivos),
            "ultimas_13": "Sí" if s >= lunes(ahora_col.date()) - timedelta(weeks=12) else "No",
        })
        previas.append(len(g))
        s += timedelta(days=7)

    # ---- alertas por marca: últimos 14 días frente a las 8 quincenas anteriores (como las alertas por departamento del ICBF)
    alertas_m = []
    por_marca = defaultdict(list)
    for f in ter_t:
        for m in f["marcas"].split("; "):
            if m and m not in ("Programas", "Comunicados"):   # son formas de captura (desde 26/11), no marcas: alerta falsa
                por_marca[m].append(date.fromisoformat(f["fecha"]))
    neg_marca = Counter(m for f in ter_t if f["tono"] in ("Negativo", "Mixto") and (corte - date.fromisoformat(f["fecha"])).days < 14
                        for m in f["marcas"].split("; ") if m)
    for m, fechas_m in sorted(por_marca.items()):
        quincenas = [sum(0 <= (corte - d).days - 14 * k < 14 for d in fechas_m) for k in range(9)]
        recientes, previas_q = quincenas[0], [q for k, q in enumerate(quincenas[1:], 1)
                                              if corte - timedelta(days=14 * k + 13) >= date.fromisoformat(INICIO)]
        esperado = statistics.mean(previas_q) if previas_q else 0
        desv = statistics.pstdev(previas_q) if len(previas_q) > 1 else 0
        if len(previas_q) < 3:
            estado = "Sin base"
        elif recientes >= 5 and recientes > esperado + 1.5 * max(desv, 1):
            estado = "Por encima de lo normal"
        elif esperado >= 5 and recientes < esperado - 1.5 * max(desv, 1):
            estado = "Por debajo de lo normal"
        else:
            estado = "Normal"
        alertas_m.append({"marca": m, "recientes": recientes, "esperados": round(esperado, 1),
                          "negativas_recientes": neg_marca[m], "alerta": estado})

    # ---- comparación con otros medios públicos (mismo método: Google News, sin dominios propios, mismas reglas)
    pares, descartes_pares = [], Counter()
    hasta_pares = "0000"
    cfg = json.loads((RAIZ / "config" / "pares.json").read_text(encoding="utf-8"))
    ruta_p = CRUDO / "pares_google_news.csv"
    if ruta_p.exists():
        rg = reglas()
        propios = {p["canal"]: tuple(p["propios"]) for p in cfg["pares"]}
        alias = {p["canal"]: p["en_titulo"] for p in cfg["pares"]}
        excluir = {p["canal"]: p.get("excluir", []) for p in cfg["pares"]}   # homónimos (p. ej. Canal Trece de Argentina)
        vistos = set()
        crudo_p = leer(ruta_p)
        hasta_pares = max(r["fecha"][:10] for r in crudo_p)   # RTVC se compara solo en el tramo con captura de pares
        for r in crudo_p:
            dom = urlparse(r["fuente_url"]).netloc.lower().removeprefix("www.")
            tit, fuente = " " + normalizar(r["titulo"]) + " ", normalizar(r["fuente"])
            clave = (r["marca"], tit, fuente)
            if (r["fecha"] < INICIO or clave in vistos or dom.endswith(propios.get(r["marca"], ()))
                    or dom.endswith(EXTRANJEROS) or any(a.strip() in fuente for a in alias.get(r["marca"], []))
                    or not any(a in tit for a in alias.get(r["marca"], [])) or any(x in tit for x in cfg["ruido"])
                    or any(x in tit or x in fuente for x in excluir.get(r["marca"], []))):
                descartes_pares[r["marca"]] += 1
                continue
            vistos.add(clave)
            c = clasificar_titulo(r["titulo"], rg)
            pares.append({"canal": r["marca"], "fecha": r["fecha"][:10], "titulo": r["titulo"], "medio": r["fuente"],
                          "tema": c["tema"], "tono": c["tono"].capitalize()})
    for f in ter:   # RTVC: solo menciones de la entidad (marca «RTVC»), con el nombre en el título, como los pares
        tit = " " + normalizar(f["titulo"]) + " "
        if (f["fecha"] <= hasta_pares and "RTVC" in [m.strip() for m in f["marcas"].split(";")] and any(a in tit for a in cfg["rtvc_en_titulo"])
                and not any(x in tit for x in cfg["ruido"])):
            pares.append({"canal": "RTVC", "fecha": f["fecha"], "titulo": f["titulo"], "medio": f["medio"],
                          "tema": f["tema"], "tono": f["tono"]})

    # ---- dimensiones, captura y corte
    fechas, d = [], date.fromisoformat(INICIO)
    fin_de_mes = (corte.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    while d <= corte:
        # el mes del corte, si no ha terminado, se marca: con 4 días parece una caída al lado de meses de 30 (lección del ICBF)
        en_curso = (d.year, d.month) == (corte.year, corte.month) and corte < fin_de_mes
        fechas.append({"fecha": d.isoformat(), "mes": f"{MESES[d.month]} {d.year}" + (" (en curso)" if en_curso else ""),
                       "orden_mes": d.year * 100 + d.month,
                       "semana": f"Sem. {lunes(d):%d/%m}", "orden_semana": lunes(d).strftime("%Y%m%d")})
        d += timedelta(days=1)
    rj = json.loads((RAIZ / "config" / "temas_tono.json").read_text(encoding="utf-8"))
    temas = [{"tema": t["tema"], "orden": i} for i, t in enumerate(rj["temas"], 1)]
    temas.append({"tema": rj["tema_por_defecto"], "orden": len(temas) + 1})
    captura = []
    for c in leer(DATA / "captura_log.csv"):
        m = datetime.fromisoformat(c["momento"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-5)))
        captura.append({"momento": m.strftime("%Y-%m-%d %H:%M"), "fecha": m.strftime("%Y-%m-%d"), "fuente": c["fuente"],
                        "consulta": c["consulta"], "periodo": c["periodo"], "traidas": c["traidas"] or 0,
                        "nuevas": c["nuevas"] or 0, "estado": "Error" if c["error"] else "Bien", "error": c["error"][:120]})
    desc = Counter(n["tipo_fuente"] for n in periodo)
    corte_f = [{"fecha_corte": ahora_col.strftime("%Y-%m-%d %H:%M"), "inicio": INICIO,
                "homonimos": desc["homonimo"], "ruido": desc["ruido"], "sin_mencion": desc["sin_mencion"]}]

    escribir("notas.csv", filas, list(filas[0]))
    escribir("notas_marcas.csv", marcas, ["id_nota", "marca"])
    escribir("notas_actores.csv", actores_f, ["id_nota", "actor", "grupo"])
    escribir("historias.csv", historias, list(historias[0]))
    escribir("semanas.csv", semanas, list(semanas[0]))
    escribir("alertas_marca.csv", alertas_m, ["marca", "recientes", "esperados", "negativas_recientes", "alerta"])
    escribir("pares.csv", pares, ["canal", "fecha", "titulo", "medio", "tema", "tono"])
    escribir("fechas.csv", fechas, list(fechas[0]))
    escribir("temas.csv", temas, ["tema", "orden"])
    escribir("tonos.csv", [{"tono": t, "orden": o, "color": c} for t, o, c in TONOS], ["tono", "orden", "color"])
    escribir("roles.csv", [{"rol": r, "orden": o} for r, o in ROLES], ["rol", "orden"])
    escribir("captura.csv", captura, list(captura[0]))
    # eco de comunicados (rastrear_comunicados.py); si aún no corrió, la tabla queda vacía
    coms = [{"fecha": c["fecha"], "titulo": c["titulo"], "enlace": c["enlace"], "recogidas": c["recogidas"],
             "medios": c["medios"], "ejemplos": c["ejemplos"], "recogido": "Sí" if int(c["medios"] or 0) else "No"}
            for c in (leer(DATA / "comunicados.csv") if (DATA / "comunicados.csv").exists() else [])
            if INICIO <= c["fecha"] <= corte.isoformat()]
    escribir("comunicados.csv", coms, ["fecha", "titulo", "enlace", "recogidas", "medios", "ejemplos", "recogido"])
    escribir("corte.csv", corte_f, list(corte_f[0]))
    if descartes_pares:
        print("Pares descartados (propio canal, sin nombre en el título, loterías, duplicados): "
              + ", ".join(f"{k} {v}" for k, v in descartes_pares.most_common()))
    tc = Counter(f["tipo"] for f in filas)
    print(f"Tablero: {len(filas)} notas ({tc['Otros medios']} en otros medios, {tc['Medios de RTVC']} propias), "
          f"{len(historias)} historias, {len(semanas)} semanas ({sum(s['alerta'] == 'Sí' for s in semanas)} con alerta), "
          f"{len(pares)} filas de pares -> {SALIDA}")


if __name__ == "__main__":
    main()
