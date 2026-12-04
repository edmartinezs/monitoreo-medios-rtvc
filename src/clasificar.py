# -*- coding: utf-8 -*-
"""
clasificar.py - Tema, tono y rol de cada nota, con reglas transparentes (config/temas_tono.json).

Tema: todas las reglas que coinciden (columna `temas`) y la primera según la prioridad (`tema`).
Tono hacia la entidad: positivo / negativo / mixto / neutro, con las palabras que lo activaron
(`tono_senales`) para poder auditar cada decisión.
Rol de RTVC en la nota: Servicio (transmite, dónde ver), Denunciante (la entidad denuncia o revela),
Fuente (otros la citan) o Señalada o protagonista (por defecto).
Se calcula también para las notas propias, pero en el tablero se lee aparte: es lo que RTVC dice de sí misma.

Se trabaja sobre el título. Sin texto completo, el tono es una aproximación: se audita con muestras.
`clasificar_titulo()` se usa también para los otros medios públicos (preparar_tablero.py), con las mismas reglas.
Orden de corrida: limpiar.py -> clasificar.py -> historias.py
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import RAIZ, normalizar  # noqa: E402

DATA = RAIZ / "data"
REGLAS = RAIZ / "config" / "temas_tono.json"
POR_DEFECTO_ROL = "Señalada o protagonista"


def compilar(lista):
    return [(p, re.compile(p)) for p in lista]


def coincidencias(texto, patrones):
    return [p for p, rx in patrones if rx.search(texto)]


def reglas():
    r = json.loads(REGLAS.read_text(encoding="utf-8"))
    return {
        "temas": [(t["tema"], compilar(t["patrones"])) for t in r["temas"]],
        "defecto": r["tema_por_defecto"],
        "neg": compilar(r["tono"]["negativo"]),
        "pos": compilar(r["tono"]["positivo"]),
        "roles": [(nombre, compilar(r["rol"][nombre])) for nombre in r["rol"]["orden"]],
    }


def clasificar_titulo(titulo, rg):
    """Devuelve dict con tema, temas, tono, tono_senales y rol para un título."""
    t = " " + normalizar(titulo) + " "
    hallados = [nombre for nombre, pats in rg["temas"] if coincidencias(t, pats)]
    sn, sp = coincidencias(t, rg["neg"]), coincidencias(t, rg["pos"])
    tono = "mixto" if sn and sp else "negativo" if sn else "positivo" if sp else "neutro"
    return {
        "tema": hallados[0] if hallados else rg["defecto"],
        "temas": "; ".join(hallados),
        "tono": tono,
        "tono_senales": " ".join([f"-{p}" for p in sn] + [f"+{p}" for p in sp]).replace("\\b", ""),
        "rol": next((nombre for nombre, pats in rg["roles"]
                     if coincidencias(t, pats) and not (nombre == "Servicio" and tono in ("negativo", "mixto"))), POR_DEFECTO_ROL),
    }


def main():
    rg = reglas()
    with open(DATA / "notas.csv", encoding="utf-8-sig", newline="") as f:
        notas = list(csv.DictReader(f))
    campos = list(notas[0].keys())
    for c in ("tema", "temas", "tono", "tono_senales", "rol"):
        if c not in campos:
            campos.insert(campos.index("marcas"), c)

    for n in notas:
        if n["tipo_fuente"] in ("homonimo", "ruido"):
            n.update(tema="", temas="", tono="", tono_senales="", rol="")
        else:
            n.update(clasificar_titulo(n["titulo"], rg))
            if n.get("mencion_titulo") == "no" and n.get("mencion_cuerpo") == "si" and n.get("frase_cuerpo"):
                # RTVC solo en el cuerpo: el título habla de otra cosa, así que su tono no es hacia RTVC. Tampoco se saca de la
                # frase suelta (probado el 04/12/2026: «un hallazgo permitió recuperar material» salía negativo). Tono neutro;
                # el papel (servicio, fuente) sí sale de la frase. El tema sigue saliendo del título.
                c = clasificar_titulo(n["frase_cuerpo"], rg)
                n.update(tono="neutro", rol=c["rol"], tono_senales="solo en el cuerpo (sin tono)")

    with open(DATA / "notas.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(notas)

    for tipo in ("tercero", "propio"):
        ns = [n for n in notas if n["tipo_fuente"] == tipo]
        if not ns:
            continue
        tonos = Counter(n["tono"] for n in ns)
        print(f"{tipo}s ({len(ns)}): tono " + ", ".join(f"{k} {v} ({v * 100 // len(ns)}%)" for k, v in tonos.most_common()))
        print("   rol: " + ", ".join(f"{k} {v}" for k, v in Counter(n["rol"] for n in ns).most_common()))
        print("   temas: " + ", ".join(f"{k} {v}" for k, v in Counter(n["tema"] for n in ns).most_common()))


if __name__ == "__main__":
    main()
