# -*- coding: utf-8 -*-
"""
capturar_ampliada.py - Lo que la búsqueda por marca no trae (comparación con el proveedor del 03/12/2026).

1. Lista fija de programas (config/consultas.json -> programas -> fijos), para lanzamientos excepcionales.
   Se buscan en Google News -> data/crudo/programas_google_news.csv. Los programas nuevos no necesitan lista:
   entran por los comunicados de rtvc.gov.co (rastrear_comunicados.py), y las notas que los recogen cuentan como mención.
2. RSS de medios regionales (APAGADO el 03/12/2026: un medio por ciudad no escala) (config -> rss_regionales). Solo se guardan las notas que
   nombran a RTVC, una marca o un programa activo, en el título o en el resumen del feed
   -> data/crudo/regionales_rss.csv (columna `mencion_en`: titulo / resumen).

Uso:
  python src/capturar_ampliada.py                                  # últimos 2 días + feeds
  python src/capturar_ampliada.py --desde 2026-11-20 --hasta 2026-12-04   # relleno de programas (los feeds no guardan historia)
Respeta las pausas de comun.descargar: no correr a la vez que otra captura de Google News.
"""
import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capturar import CAMPOS_GN, clave_gn, fecha_iso, google_news, semanas  # noqa: E402
from comun import CRUDO, RAIZ, ahora, config, descargar, guardar_nuevas, normalizar, registrar  # noqa: E402

RUTA_PROG = CRUDO / "programas_google_news.csv"
RUTA_REG = CRUDO / "regionales_rss.csv"
ACTIVOS = RAIZ / "data" / "programas_activos.json"
CAMPOS_REG = ["fecha", "titulo", "medio", "link", "resumen", "marca", "mencion_en", "capturado"]


def programas_activos(cfg):
    """Solo la lista fija de config/consultas.json -> programas (lanzamientos excepcionales).
    La detección por comillas se quitó el 03/12/2026: casi ningún título propio usa comillas, dejaba por fuera
    programas nuevos (Kalimán) y metía cosas que no son programas («El Pensador» de Rodin). Los programas nuevos
    entran por los comunicados (rastrear_comunicados.py)."""
    activos = list(dict.fromkeys(cfg["programas"]["fijos"]))
    ACTIVOS.write_text(json.dumps({"fecha": date.today().isoformat(), "terminos": activos}, ensure_ascii=False, indent=2),
                       encoding="utf-8")
    return activos


def buscar_programas(activos, ventana=None):
    total = 0
    for t in activos:
        q = f'"{t}"' + (f" after:{ventana[0]} before:{ventana[1]}" if ventana else " when:2d")
        periodo = f"{ventana[0]}/{ventana[1]}" if ventana else "ultimos 2 dias"
        try:
            filas = google_news(q, f"Programa: {t}")
            n = guardar_nuevas(RUTA_PROG, filas, CAMPOS_GN, clave_gn)
            registrar("google_news_programas", q, periodo, len(filas), n)
            total += n
            print(f"  {t[:40]:<40} {periodo}: {len(filas):>3} traídas, {n:>3} nuevas", flush=True)
        except Exception as e:
            registrar("google_news_programas", q, periodo, 0, 0, repr(e))
            print(f"  {t[:40]:<40} ERROR {e!r}", flush=True)
    return total


def leer_regionales(cfg, activos):
    marcas = [(normalizar(m), m) for m in cfg["terminos_marca"]] + [(normalizar(a), f"Programa: {a}") for a in activos]
    total = 0
    for fd in cfg["rss_regionales"]["feeds"]:
        try:
            xml = descargar(fd["url"], pausa=1.0)
            filas, items = [], list(ET.fromstring(xml.encode("utf-8")).iter("item"))
            for it in items:
                titulo = (it.findtext("title", "") or "").strip()
                resumen = " ".join(re.sub(r"<[^>]+>", " ", it.findtext("description", "") or "").split())[:800]
                tt, tr = " " + normalizar(titulo) + " ", " " + normalizar(resumen) + " "
                en_t = [et for nm, et in marcas if nm in tt]
                en_r = [et for nm, et in marcas if nm in tr]
                if not (en_t or en_r):
                    continue
                filas.append({"fecha": fecha_iso(it.findtext("pubDate", "")), "titulo": titulo, "medio": fd["medio"],
                              "link": (it.findtext("link", "") or "").strip(), "resumen": resumen,
                              "marca": (en_t or en_r)[0], "mencion_en": "titulo" if en_t else "resumen", "capturado": ahora()})
            n = guardar_nuevas(RUTA_REG, filas, CAMPOS_REG, lambda r: r["link"] or normalizar(r["titulo"]))
            registrar("rss_regional", fd["medio"], "feed", len(items), n)
            total += n
            print(f"  {fd['medio']:<18} {len(items):>3} en el feed, {len(filas):>2} con RTVC o programa, {n:>2} nuevas", flush=True)
        except Exception as e:
            registrar("rss_regional", fd["medio"], "feed", 0, 0, repr(e))
            print(f"  {fd['medio']:<18} ERROR {e!r}", flush=True)
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde")
    ap.add_argument("--hasta")
    a = ap.parse_args()
    cfg = config()
    activos = programas_activos(cfg)
    print("Programas activos: " + "; ".join(activos))
    if a.desde:
        n = sum(buscar_programas(activos, v) for v in semanas(a.desde, a.hasta or date.today().isoformat()))
        print(f"Programas: {n} nuevas")
        return
    n1 = buscar_programas(activos)
    n2 = 0
    if cfg["rss_regionales"].get("activo", True):   # apagado el 03/12/2026: un feed por ciudad no escala
        print("RSS regionales")
        n2 = leer_regionales(cfg, activos)
    print(f"Nuevas: {n1} por programas, {n2} de medios regionales")


if __name__ == "__main__":
    main()
