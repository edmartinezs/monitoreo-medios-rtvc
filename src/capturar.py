# -*- coding: utf-8 -*-
"""
capturar.py - Captura noticias sobre RTVC y sus marcas.

Fuentes:
  - Google News RSS (titulares de todos los medios) -> data/crudo/google_news.csv
  - RSS de los sitios de RTVC (publicaciones propias) -> data/crudo/propios_rss.csv

Uso:
  python src/capturar.py                                  # lo reciente (para correr 3 veces al día)
  python src/capturar.py --desde 2026-08-01 --hasta 2026-12-03   # relleno por semanas (Google News)

Google News solo entrega ~100 notas por búsqueda; por eso el relleno va semana por semana.
Todo lo capturado se agrega sin duplicar; nunca se borra.
"""
import argparse
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from comun import CRUDO, ahora, config, descargar, guardar_nuevas, normalizar, registrar  # noqa: E402

CAMPOS_GN = ["fecha", "titulo", "fuente", "fuente_url", "link", "marca", "consulta", "capturado"]
CAMPOS_RSS = ["fecha", "titulo", "medio", "link", "resumen", "capturado"]


def fecha_iso(texto):
    try:
        return parsedate_to_datetime(texto).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def google_news(q, marca, periodo=""):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": "es-419", "gl": "CO", "ceid": "CO:es-419"})
    xml = descargar(url)
    filas = []
    for it in ET.fromstring(xml).iter("item"):
        src = it.find("source")
        titulo = it.findtext("title", "")
        fuente = src.text if src is not None else ""
        # Google agrega " - Medio" al final del título
        if fuente and titulo.endswith(" - " + fuente):
            titulo = titulo[: -len(" - " + fuente)]
        filas.append({
            "fecha": fecha_iso(it.findtext("pubDate", "")),
            "titulo": titulo.strip(),
            "fuente": (fuente or "").strip(),
            "fuente_url": src.get("url", "") if src is not None else "",
            "link": it.findtext("link", ""),
            "marca": marca, "consulta": q, "capturado": ahora(),
        })
    return filas


def clave_gn(r):
    return (normalizar(r["titulo"]), normalizar(r["fuente"]), r["marca"])


def capturar_google(consultas, ventana=None):
    ruta = CRUDO / "google_news.csv"
    total = 0
    for c in consultas:
        q = c["q"] + (f" after:{ventana[0]} before:{ventana[1]}" if ventana else " when:2d")
        periodo = f"{ventana[0]}/{ventana[1]}" if ventana else "ultimos 2 dias"
        try:
            filas = google_news(q, c["marca"])
            n = guardar_nuevas(ruta, filas, CAMPOS_GN, clave_gn)
            registrar("google_news", c["q"], periodo, len(filas), n)
            total += n
            print(f"  {c['marca']:<20} {periodo}: {len(filas):>3} traídas, {n:>3} nuevas"
                  + ("  <- tope de 100, partir la ventana" if len(filas) >= 100 else ""))
        except Exception as e:  # una consulta caída no tumba las demás
            registrar("google_news", c["q"], periodo, 0, 0, repr(e))
            print(f"  {c['marca']:<20} {periodo}: ERROR {e!r}")
    return total


def capturar_propios(feeds):
    ruta = CRUDO / "propios_rss.csv"
    total = 0
    for f in feeds:
        try:
            xml = descargar(f["url"], pausa=1.0)
            filas = []
            for it in ET.fromstring(xml.encode("utf-8")).iter("item"):
                resumen = re.sub(r"<[^>]+>", " ", it.findtext("description", "") or "")
                filas.append({"fecha": fecha_iso(it.findtext("pubDate", "")),
                              "titulo": (it.findtext("title", "") or "").strip(),
                              "medio": f["medio"], "link": (it.findtext("link", "") or "").strip(),
                              "resumen": " ".join(resumen.split())[:500], "capturado": ahora()})
            n = guardar_nuevas(ruta, filas, CAMPOS_RSS, lambda r: r["link"] or normalizar(r["titulo"]))
            registrar("rss_propio", f["medio"], "feed", len(filas), n)
            total += n
            print(f"  {f['medio']:<28} {len(filas):>3} traídas, {n:>3} nuevas")
        except Exception as e:
            registrar("rss_propio", f["medio"], "feed", 0, 0, repr(e))
            print(f"  {f['medio']:<28} ERROR {e!r}")
    return total


def semanas(desde, hasta, paso=7):
    d = date.fromisoformat(desde)
    fin = date.fromisoformat(hasta)
    while d < fin:
        h = min(d + timedelta(days=paso), fin)
        yield d.isoformat(), h.isoformat()
        d = h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde")
    ap.add_argument("--hasta")
    ap.add_argument("--paso", type=int, default=7, help="días por ventana (bajar si una búsqueda llega al tope de 100)")
    ap.add_argument("--solo", help="solo las consultas cuyo texto sea exactamente este (p. ej. RTVC)")
    a = ap.parse_args()
    cfg = config()
    if a.desde:
        print(f"Relleno Google News {a.desde} -> {a.hasta}")
        total = 0
        consultas = [c for c in cfg["google_news"] if not a.solo or c["q"] == a.solo]
        for v in semanas(a.desde, a.hasta or date.today().isoformat(), a.paso):
            total += capturar_google(consultas, v)
        print(f"Total nuevas: {total}")
    else:
        print("Google News (últimos 2 días)")
        n1 = capturar_google(cfg["google_news"])
        print("RSS propios")
        n2 = capturar_propios(cfg["rss_propios"])
        print(f"Nuevas: {n1} de Google News, {n2} propias")


if __name__ == "__main__":
    main()
