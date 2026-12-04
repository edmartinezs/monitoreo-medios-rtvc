# -*- coding: utf-8 -*-
"""
historias.py - Agrupa en «historias» las notas que hablan de lo mismo.

Dos notas van a la misma historia si sus títulos se parecen (TF-IDF, coseno >= UMBRAL) y se publicaron
con menos de VENTANA_DIAS de diferencia. Los grupos se forman encadenando pares (componentes conexas),
así las notas de reacción se unen si se parecen a alguna nota de la historia.
Lección del ICBF: preferir separar de más que unir de más; se audita a mano.

Entrada: data/notas.csv (de limpiar.py). Se excluyen los homónimos.
Salida:  data/notas.csv con la columna id_historia
         data/historias.csv  una fila por historia
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import config, RAIZ, normalizar  # noqa: E402

DATA = RAIZ / "data"
UMBRAL = 0.35
VENTANA_DIAS = 10
# Palabras que aparecen en casi todo y no distinguen historias
VACIAS = ("de la el en y a los las del se por con para un una que su al es lo como mas o sus rtvc colombia "
          "nacional radio senal sistema medios publicos canal noticias inravision").split()


def tono_de_grupo(ns):
    """Tono de una historia a partir del de sus notas (las de terceros si hay).
    negativo/positivo si ese lado domina y pesa al menos un tercio; mixto si los dos pesan un tercio; si no, neutro."""
    c = Counter(x.get("tono", "") for x in ns)
    neg, pos, total = c["negativo"] + c["mixto"], c["positivo"] + c["mixto"], len(ns) or 1
    if neg * 3 >= total and pos * 3 >= total:
        return "mixto"
    if neg > pos and neg * 3 >= total:
        return "negativo"
    if pos > neg and pos * 3 >= total:
        return "positivo"
    return "neutro"


def fecha(s):
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d")
    except ValueError:
        return None


def main():
    import argparse
    global UMBRAL, VENTANA_DIAS
    ap = argparse.ArgumentParser()
    ap.add_argument("--umbral", type=float, default=UMBRAL)
    ap.add_argument("--ventana", type=int, default=VENTANA_DIAS)
    a = ap.parse_args()
    UMBRAL, VENTANA_DIAS = a.umbral, a.ventana
    with open(DATA / "notas.csv", encoding="utf-8-sig", newline="") as f:
        notas = list(csv.DictReader(f))
    campos = list(notas[0].keys())
    if "id_historia" not in campos:
        campos.append("id_historia")

    idx = [i for i, n in enumerate(notas) if n["tipo_fuente"] != "homonimo" and fecha(n["fecha"])]
    textos = [re.sub(r"\d+", " ", normalizar(notas[i]["titulo"])) for i in idx]
    vec = TfidfVectorizer(stop_words=VACIAS, ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    m = vec.fit_transform(textos)
    sim = cosine_similarity(m, dense_output=False).tocoo()

    padre = list(range(len(idx)))

    def raiz(a):
        while padre[a] != a:
            padre[a] = padre[padre[a]]
            a = padre[a]
        return a

    fechas = [fecha(notas[i]["fecha"]) for i in idx]
    for a, b, s in zip(sim.row, sim.col, sim.data):
        if a < b and s >= UMBRAL and abs((fechas[a] - fechas[b]).days) <= VENTANA_DIAS:
            padre[raiz(a)] = raiz(b)

    grupos = defaultdict(list)
    for k in range(len(idx)):
        grupos[raiz(k)].append(idx[k])

    # Menciones sin el nombre en el título: solo cuentan si su historia tiene otra nota que nombra a RTVC (o es de RTVC)
    # o si el título tiene un término de contexto (config/consultas.json -> contexto_rtvc). Si no, 'sin_mencion'.
    ctx = config()["contexto_rtvc"]["terminos"]
    for g in grupos.values():
        ancla = any(notas[i]["tipo_fuente"] == "propio" or notas[i]["mencion_titulo"] == "si" for i in g)
        for i in g:
            n = notas[i]
            if n["tipo_fuente"] in ("tercero", "sin_mencion") and n["mencion_titulo"] == "no":
                salvada = (ancla or any(term in normalizar(n["titulo"]) for term in ctx)
                           or "Programa: " in n["marcas"]            # programa de la lista fija en el título (capturar_ampliada)
                           or "Comunicado RTVC" in n["marcas"]       # recoge un comunicado de rtvc.gov.co
                           or n.get("mencion_resumen") == "si"       # RTVC en el resumen del feed regional
                           or n.get("mencion_cuerpo") == "si")       # RTVC en el cuerpo de la nota (leer_cuerpo.py)
                n["tipo_fuente"] = "tercero" if salvada else "sin_mencion"
                if not salvada:
                    n["motivo"] = "sin nombre en el título ni historia que lo tenga"

    # Numerar por fecha de la primera nota
    ordenados = sorted(grupos.values(), key=lambda g: min(notas[i]["fecha"] for i in g))
    historias = []
    for n_h, g in enumerate(ordenados, 1):
        hid = f"H{n_h:05d}"
        for i in g:
            notas[i]["id_historia"] = hid
        ns = [notas[i] for i in g]
        terceros = [x for x in ns if x["tipo_fuente"] == "tercero"]
        propios = [x for x in ns if x["tipo_fuente"] == "propio"]
        # Título representativo: el de un tercero colombiano si hay, si no el más antiguo
        rep = sorted(terceros or ns, key=lambda x: (x["pais_medio"] != "Colombia", x["fecha"]))[0]
        f0, f1 = min(x["fecha"] for x in ns), max(x["fecha"] for x in ns)
        historias.append({
            "id_historia": hid, "titulo": rep["titulo"], "primera": f0[:10], "ultima": f1[:10],
            "dias": (fecha(f1) - fecha(f0)).days + 1, "notas": len(ns),
            "notas_terceros": len(terceros), "medios_terceros": len({x["medio"] for x in terceros}),
            "notas_propias": len(propios),
            "origen": "propio" if propios and min(x["fecha"] for x in propios) == f0 else ("tercero" if terceros else "propio"),
            "marcas": "; ".join(sorted({mm.strip() for x in ns for mm in x["marcas"].split(";")} - {"(publicación propia)"})),
            "tema": Counter(x.get("tema", "") for x in (terceros or ns)).most_common(1)[0][0],
            "tono": tono_de_grupo(terceros or ns),
            "pct_negativo_terceros": round(100 * sum(x.get("tono") in ("negativo", "mixto") for x in terceros) / len(terceros)) if terceros else "",
            "medios": "; ".join(m for m, _ in Counter(x["medio"] for x in terceros).most_common(8)),
        })
    for n in notas:
        n.setdefault("id_historia", "")

    with open(DATA / "notas.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(notas)
    with open(DATA / "historias.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(historias[0].keys()))
        w.writeheader()
        w.writerows(historias)

    con_terceros = [h for h in historias if h["notas_terceros"]]
    print(f"Historias: {len(historias)} ({len(con_terceros)} con notas de terceros)")
    print("Más cubiertas por terceros:")
    for h in sorted(con_terceros, key=lambda h: -h["medios_terceros"])[:15]:
        print(f"  {h['id_historia']} {h['primera']} {h['medios_terceros']:>3} medios {h['notas']:>3} notas | {h['titulo'][:90]}")


if __name__ == "__main__":
    main()
