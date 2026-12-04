# -*- coding: utf-8 -*-
"""
capturar_pares.py - Captura en Google News las menciones de otros medios públicos (config/pares.json), para comparar
a RTVC con sus pares con el mismo método. Guarda en data/crudo/pares_google_news.csv (nunca se borra).

Uso:
  python src/capturar_pares.py                         # últimos 2 días (para la corrida diaria)
  python src/capturar_pares.py --desde 2026-08-01 --hasta 2026-12-04   # relleno semana por semana
Respeta las pausas de comun.descargar: no correr a la vez que otra captura de Google News.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capturar import CAMPOS_GN, clave_gn, google_news, semanas  # noqa: E402
from comun import CRUDO, RAIZ, guardar_nuevas, registrar  # noqa: E402

RUTA = CRUDO / "pares_google_news.csv"


def capturar(pares, ventana=None):
    total = 0
    for par in pares:
        q = par["q"] + (f" after:{ventana[0]} before:{ventana[1]}" if ventana else " when:2d")
        periodo = f"{ventana[0]}/{ventana[1]}" if ventana else "ultimos 2 dias"
        try:
            filas = google_news(q, par["canal"])
            n = guardar_nuevas(RUTA, filas, CAMPOS_GN, clave_gn)
            registrar("google_news_pares", par["q"], periodo, len(filas), n)
            total += n
            print(f"  {par['canal']:<15} {periodo}: {len(filas):>3} traídas, {n:>3} nuevas"
                  + ("  <- tope de 100" if len(filas) >= 100 else ""), flush=True)
        except Exception as e:
            registrar("google_news_pares", par["q"], periodo, 0, 0, repr(e))
            print(f"  {par['canal']:<15} {periodo}: ERROR {e!r}", flush=True)
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde")
    ap.add_argument("--hasta")
    a = ap.parse_args()
    pares = json.loads((RAIZ / "config" / "pares.json").read_text(encoding="utf-8"))["pares"]
    if a.desde and a.hasta:
        total = sum(capturar(pares, v) for v in semanas(a.desde, a.hasta))
    else:
        total = capturar(pares)
    print(f"Pares: {total} notas nuevas")


if __name__ == "__main__":
    main()
