# -*- coding: utf-8 -*-
"""
capturar_gdelt.py - Histórico desde GDELT (busca en el texto completo, da el enlace real y el país del medio).

Uso:
  python src/capturar_gdelt.py --desde 2026-08-01 --hasta 2026-12-03

GDELT permite 1 consulta cada 5 segundos: se espera ~8 s entre consultas y se reintenta si responde 429.
Salida: data/crudo/gdelt.csv (sin duplicados por URL y marca).
"""
import argparse
import json
import sys
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import CRUDO, ahora, config, descargar, guardar_nuevas, registrar  # noqa: E402

CAMPOS = ["fecha", "titulo", "dominio", "pais_medio", "idioma", "link", "marca", "consulta", "capturado"]


def consulta(q, desde, hasta):
    url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode({
        "query": q, "mode": "artlist", "format": "json", "maxrecords": 250, "sort": "datedesc",
        "startdatetime": desde.replace("-", "") + "000000", "enddatetime": hasta.replace("-", "") + "000000"})
    texto = descargar(url, pausa=8.0)
    if not texto.strip().startswith("{"):
        raise RuntimeError(texto[:120])
    return json.loads(texto).get("articles", [])


def semanas(desde, hasta):
    d, fin = date.fromisoformat(desde), date.fromisoformat(hasta)
    while d < fin:
        h = min(d + timedelta(days=7), fin)
        yield d.isoformat(), h.isoformat()
        d = h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", required=True)
    ap.add_argument("--hasta", default=date.today().isoformat())
    a = ap.parse_args()
    ruta = CRUDO / "gdelt.csv"
    total = 0
    for c in config()["gdelt"]:
        for d, h in semanas(a.desde, a.hasta):
            try:
                arts = consulta(c["q"], d, h)
                filas = [{"fecha": f"{x['seendate'][:4]}-{x['seendate'][4:6]}-{x['seendate'][6:8]} "
                                   f"{x['seendate'][9:11]}:{x['seendate'][11:13]}",
                          "titulo": x.get("title", ""), "dominio": x.get("domain", ""),
                          "pais_medio": x.get("sourcecountry", ""), "idioma": x.get("language", ""),
                          "link": x.get("url", ""), "marca": c["marca"], "consulta": c["q"], "capturado": ahora()}
                         for x in arts]
                n = guardar_nuevas(ruta, filas, CAMPOS, lambda r: (r["link"], r["marca"]))
                registrar("gdelt", c["q"], f"{d}/{h}", len(filas), n)
                total += n
                print(f"  {c['marca']:<16} {d}/{h}: {len(filas):>3} traídas, {n:>3} nuevas"
                      + ("  <- tope 250" if len(filas) >= 250 else ""), flush=True)
            except Exception as e:
                registrar("gdelt", c["q"], f"{d}/{h}", 0, 0, repr(e))
                print(f"  {c['marca']:<16} {d}/{h}: ERROR {e!r}", flush=True)
    print(f"Total nuevas: {total}")


if __name__ == "__main__":
    main()
