# -*- coding: utf-8 -*-
"""
rastrear_comunicados.py - ¿Qué comunicados de RTVC recogen otros medios? (eco real de la sala de prensa)

Para cada comunicado de rtvc.gov.co (publicación propia del periodo, sin documentos administrativos) se busca en
Google News, en los 8 días siguientes, con las palabras más distintivas de su título. Cuenta como «recogido» un
resultado de un medio colombiano (no sitios .gov.co) que no es de RTVC cuyo título nombra a RTVC o una marca y comparte 3 o más palabras
distintivas, o que casi copia el título (60 % de sus palabras distintivas). La cobertura general del mismo tema (otra
entidad que alerta por falsas ofertas, la muerte de una actriz) no cuenta: se revisó a mano el 03/12/2026.

Guarda:
  data/crudo/comunicados_google_news.csv   resultados crudos (nunca se borra)
  data/comunicados.csv                     un comunicado por fila: recogidas, medios y ejemplos
Solo consulta los comunicados que aún no tienen búsqueda (o los de los últimos 8 días, que pueden sumar recogidas).
Respeta las pausas de comun.descargar: no correr a la vez que otra captura de Google News.
Uso: python src/rastrear_comunicados.py [--max 60]
"""
import argparse
import csv
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capturar import CAMPOS_GN, google_news  # noqa: E402
from comun import CRUDO, RAIZ, config, guardar_nuevas, normalizar, registrar  # noqa: E402

INICIO = "2026-08-01"
CRUDO_C = CRUDO / "comunicados_google_news.csv"
SALIDA = RAIZ / "data" / "comunicados.csv"
ADMIN = re.compile(r"estados financieros|manual de|contratacion rtvc|informe de|plan (anual|de accion|estrategico)|programa anual|"
                   r"politica de|resolucion|convocatoria|proceso de seleccion|ejecucion presupuestal|rendicion de cuentas$")
VACIAS = set("""a al ante con contra de del desde durante e el en entre es esta este hacia hasta la las lo los mas para
por que se sin sobre su sus tras un una uno y o como sera seran fue son todo toda todos todas nuevo nueva ya muy le les
ha han hay mi nos otra otro pais colombia""".split())
CAMPOS = ["fecha", "titulo", "enlace", "consulta", "consultado", "resultados", "recogidas", "medios", "ejemplos"]


def palabras(titulo):
    return [w for w in re.findall(r"[a-z0-9]+", normalizar(titulo)) if len(w) > 2 and w not in VACIAS]


def es_comunicado(n):
    return (n["tipo_fuente"] == "propio" and "rtvc.gov.co" in n["dominio"] and n["fecha"][:10] >= INICIO
            and len(palabras(n["titulo"])) >= 4 and not ADMIN.search(normalizar(n["titulo"])))


MARCAS = ["rtvc", "inravision", "sistema de medios publicos", "senal colombia", "radio nacional", "radionica",
          "canal institucional", "senal memoria", "rtvcplay", "emisoras de paz", "emisoras de la reconciliacion"]
EXTRANJEROS = (".es", ".mx", ".ar", ".pe", ".cl", ".ve", ".ec", ".uy", ".py", ".bo", ".us", ".hn", ".gt", ".sv", ".pa",
               ".cr", ".do", ".ni", ".cu", ".br")


def recoge(com, res):
    """Recogido = el titular nombra a RTVC o una marca y comparte 3+ palabras distintivas, o casi copia el título
    (60 % de sus palabras distintivas, mínimo 4). Así no cuenta la cobertura general del mismo tema."""
    a, b = set(palabras(com)), set(palabras(res))
    comun = a & b
    nombra = any(m in normalizar(res) for m in MARCAS)
    return (nombra and len(comun) >= 3) or (len(comun) >= 4 and len(comun) >= 0.6 * len(a))


def es_recogida(titulo_comunicado, r, propios, nombres):
    """Un resultado crudo de Google News recoge el comunicado: medio colombiano, no de RTVC ni del Gobierno, y titular
    que cumple `recoge()`. La usan este script y limpiar.py (las notas que recogen un comunicado cuentan como mención)."""
    dom = urlparse(r["fuente_url"]).netloc.lower().removeprefix("www.")
    fuente = normalizar(r["fuente"])
    return not (dom.endswith(propios) or dom.endswith(EXTRANJEROS) or dom.endswith(".gov.co") or "mintic" in fuente
                or any(x == fuente or x in fuente for x in nombres)) and recoge(titulo_comunicado, r["titulo"])


def leer(ruta):
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=60, help="máximo de búsquedas en esta corrida")
    args = ap.parse_args()
    propios = tuple(config()["medios_propios"]["dominios"])
    nombres = [normalizar(x) for x in config()["medios_propios"]["nombres"]]
    hoy = date.today()
    previos = {c["enlace"]: c for c in leer(SALIDA)}
    coms = [n for n in leer(RAIZ / "data" / "notas.csv") if es_comunicado(n)]
    hechas = 0
    for n in sorted(coms, key=lambda x: x["fecha"]):
        f0 = date.fromisoformat(n["fecha"][:10])
        p = previos.get(n["link"])
        if p and (p["consultado"] and date.fromisoformat(p["consultado"]) > f0 + timedelta(days=8)):
            continue   # ya buscado después de cerrada su ventana
        if hechas >= args.max:
            break
        clave = sorted(palabras(n["titulo"]), key=len, reverse=True)[:5]
        q = " ".join(clave) + f" after:{f0 - timedelta(days=1)} before:{f0 + timedelta(days=8)}"
        try:
            filas = google_news(q, "comunicado")
            for r in filas:
                r["marca"] = n["link"]   # se guarda a qué comunicado responde
            nuevas = guardar_nuevas(CRUDO_C, filas, CAMPOS_GN, lambda r: (r["marca"], normalizar(r["titulo"]), normalizar(r["fuente"])))
            registrar("google_news_comunicados", q, n["fecha"][:10], len(filas), nuevas)
        except Exception as e:
            registrar("google_news_comunicados", q, n["fecha"][:10], 0, 0, repr(e))
            print(f"  ERROR {e!r}", flush=True)
            continue
        hechas += 1
        previos[n["link"]] = {"fecha": n["fecha"][:10], "titulo": n["titulo"], "enlace": n["link"], "consulta": q,
                              "consultado": hoy.isoformat()}
        print(f"  {n['fecha'][:10]} {n['titulo'][:70]}: {len(filas)} resultados", flush=True)

    # recalcular recogidas con todo lo crudo
    por_com = {}
    for r in leer(CRUDO_C):
        por_com.setdefault(r["marca"], []).append(r)
    salida = []
    for enlace, c in previos.items():
        res = por_com.get(enlace, [])
        ok, vistos = [], set()
        for r in res:
            fuente = normalizar(r["fuente"])
            if not es_recogida(c["titulo"], r, propios, nombres):
                continue
            if (fuente, normalizar(r["titulo"])) in vistos:
                continue
            vistos.add((fuente, normalizar(r["titulo"])))
            ok.append(r)
        medios = sorted({r["fuente"] for r in ok})
        salida.append({**{k: c.get(k, "") for k in ("fecha", "titulo", "enlace", "consulta", "consultado")},
                       "resultados": len(res), "recogidas": len(ok), "medios": len(medios),
                       "ejemplos": "; ".join(medios[:6])})
    salida.sort(key=lambda x: x["fecha"])
    with open(SALIDA, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(salida)
    rec = [s for s in salida if s["recogidas"]]
    print(f"Comunicados buscados: {len(salida)} de {len(coms)}; recogidos por otros medios: {len(rec)} "
          f"({round(100 * len(rec) / len(salida)) if salida else 0} %) -> {SALIDA}")


if __name__ == "__main__":
    main()
