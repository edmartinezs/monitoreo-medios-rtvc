# -*- coding: utf-8 -*-
"""
leer_cuerpo.py - Lee el cuerpo de las notas cuyo TÍTULO no nombra a RTVC y busca ahí a RTVC o sus marcas (04/12/2026).

Por qué: Google News encuentra las notas por el texto completo, pero el monitoreo decide con el título. Notas como
«Programa de tv anunció su final…» (Pulzo) nombran a RTVC solo en el cuerpo y se descartaban.

Pasos por nota: 1) enlace real (Google News no lo da: se pide con la firma de su página, método no oficial);
2) texto con trafilatura; 3) busca los términos fuertes de config/consultas.json -> cuerpo, frase por frase;
4) clasifica: «cuerpo» (cuenta), «credito» (crédito de foto o video: no cuenta), «homonimo», «ninguna».

Guarda en data/crudo/cuerpo_notas.csv (caché: cada nota se lee una vez; los errores se reintentan hasta 3 veces).
El repositorio es público: se guarda solo la frase de la mención, no el texto completo.
Luego escribe en data/notas.csv las columnas mencion_cuerpo (si / credito / homonimo / no), frase_cuerpo y cuerpo_estado.

Orden: limpiar.py -> leer_cuerpo.py -> clasificar.py -> historias.py
Uso: python src/leer_cuerpo.py [--max 20]   (--max 0: solo pasa a notas.csv lo que ya está en la caché)
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import CRUDO, RAIZ, ahora, config, normalizar, registrar  # noqa: E402

DATA = RAIZ / "data"
CACHE = CRUDO / "cuerpo_notas.csv"
CAMPOS = ["link", "url", "estado", "intentos", "tipo", "terminos", "frase", "error", "leido"]
INICIO = "2026-08-01"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}


def pedir(url, datos=None, cabeceras=None):
    req = urllib.request.Request(url, data=datos, headers={**UA, **(cabeceras or {})})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "ignore")


def enlace_real(link):
    """Google News da un enlace propio; el real se pide con la firma (data-n-a-sg) y la hora (data-n-a-ts) de su página."""
    if "news.google.com" not in link:
        return link
    gid = link.split("/articles/")[1].split("?")[0]
    html = pedir(f"https://news.google.com/articles/{gid}")
    sg = re.search(r'data-n-a-sg="([^"]+)"', html).group(1)
    ts = re.search(r'data-n-a-ts="([^"]+)"', html).group(1)
    interno = json.dumps(["garturlreq", [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
                                         "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0], gid, int(ts), sg])
    cuerpo = urllib.parse.urlencode({"f.req": json.dumps([[["Fbv4je", interno, None, "generic"]]])}).encode()
    r = pedir("https://news.google.com/_/DotsSplashUi/data/batchexecute", cuerpo,
              {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    return json.loads(json.loads(r.split("\n\n")[1])[0][2])[1]


def analizar(texto, cfg_c, homonimos):
    """Busca los términos fuertes frase por frase. Devuelve (tipo, términos, frase)."""
    fuertes, credito = cfg_c["terminos_fuertes"], cfg_c["credito"]
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+|\n+", texto) if f.strip()]
    encontrados, frase_mencion, solo_credito = [], "", False
    for f in frases:
        fn = " " + normalizar(f) + " "
        hits = [t for t in fuertes if f" {t} " in fn or f" {t}," in fn or f" {t}." in fn or f" {t}:" in fn]
        if not hits:
            continue
        i = fn.find(hits[0])
        es_credito = any(c in fn[max(0, i - 25):i] for c in credito) and len(f) < 160
        encontrados += hits
        if es_credito:
            solo_credito = solo_credito or not frase_mencion
            continue
        if not frase_mencion:
            frase_mencion = f if len(f) <= 220 else f[max(0, f.lower().find(hits[0].split()[0]) - 100):][:220]
    if not encontrados:
        return "ninguna", "", ""
    tn = " " + normalizar(texto) + " "
    if any(h in tn for h in homonimos) and set(encontrados) <= {"rtvc", "canal institucional"}:
        return "homonimo", "; ".join(sorted(set(encontrados))), frase_mencion
    if frase_mencion:
        return "cuerpo", "; ".join(sorted(set(encontrados))), frase_mencion
    return "credito", "; ".join(sorted(set(encontrados))), ""


def leer_cache():
    if not CACHE.exists():
        return {}
    with open(CACHE, encoding="utf-8", newline="") as f:
        return {r["link"]: r for r in csv.DictReader(f)}


def guardar_cache(cache):
    with open(CACHE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(cache.values())


def main():
    ap = argparse.ArgumentParser()
    cfg = config()
    ap.add_argument("--max", type=int, default=cfg["cuerpo"]["max_por_corrida"])
    a = ap.parse_args()
    import trafilatura

    with open(DATA / "notas.csv", encoding="utf-8-sig", newline="") as f:
        notas = list(csv.DictReader(f))
    candidatas = [n for n in notas if n["tipo_fuente"] in ("tercero", "sin_mencion") and n["mencion_titulo"] == "no"
                  and n["fecha"][:10] >= INICIO and n["link"]]
    cache = leer_cache()
    pendientes = [n for n in sorted(candidatas, key=lambda n: n["fecha"], reverse=True)
                  if n["link"] not in cache or (cache[n["link"]]["estado"] == "error" and int(cache[n["link"]]["intentos"] or 0) < 3)]
    homonimos = [normalizar(h) for h in cfg["homonimos"]["textos"]]
    leidas, errores, bloqueo = 0, 0, ""
    for n in pendientes[:a.max]:
        previo = cache.get(n["link"], {})
        fila = {"link": n["link"], "url": previo.get("url", ""), "intentos": int(previo.get("intentos") or 0) + 1, "leido": ahora()}
        try:
            fila["url"] = fila["url"] or enlace_real(n["link"])
            time.sleep(1.5)
            texto = trafilatura.extract(pedir(fila["url"])) or ""
            if len(texto) < 200:
                raise ValueError("texto vacío o muy corto (muro de pago o página sin artículo)")
            tipo, terms, frase = analizar(texto, cfg["cuerpo"], homonimos)
            fila.update(estado="leido", tipo=tipo, terminos=terms, frase=frase, error="")
            leidas += 1
        except urllib.error.HTTPError as e:
            fila.update(estado="error", tipo="", terminos="", frase="", error=f"HTTP {e.code}")
            errores += 1
            if e.code == 429:
                bloqueo = "Google News bloqueó (429): se sigue en la próxima corrida"
                cache[n["link"]] = fila
                break
        except Exception as e:
            fila.update(estado="error", tipo="", terminos="", frase="", error=repr(e)[:150])
            errores += 1
        cache[n["link"]] = fila
        time.sleep(4)   # Google News bloquea (429) si se le piden enlaces seguido: con 1,5 s bloqueó a las ~20 notas
    guardar_cache(cache)
    registrar("lectura_cuerpo", "notas sin RTVC en el título", f"{len(pendientes)} pendientes", leidas,
              sum(1 for n in pendientes[:a.max] if cache.get(n["link"], {}).get("tipo") == "cuerpo"), bloqueo)

    # escribir en notas.csv lo que dice el cuerpo (desde la caché: también lo leído en corridas anteriores)
    campos = list(notas[0].keys())
    for c in ("mencion_cuerpo", "frase_cuerpo", "cuerpo_estado"):
        if c not in campos:
            campos.append(c)
    ids_cand = {id(n) for n in candidatas}
    for n in notas:
        r = cache.get(n["link"]) if id(n) in ids_cand else None
        if not r:
            n.update(mencion_cuerpo="", frase_cuerpo="", cuerpo_estado="")
        elif r["estado"] == "leido":
            n.update(mencion_cuerpo={"cuerpo": "si", "ninguna": "no"}.get(r["tipo"], r["tipo"]), frase_cuerpo=r["frase"],
                     cuerpo_estado="leido")
        else:
            n.update(mencion_cuerpo="", frase_cuerpo="", cuerpo_estado="no se pudo leer")
    with open(DATA / "notas.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(notas)
    from collections import Counter
    c = Counter(cache[n["link"]].get("tipo") or "error" for n in candidatas if n["link"] in cache)
    print(f"Candidatas {len(candidatas)}; leídas en esta corrida {leidas}, errores {errores}. {bloqueo}")
    print("En la caché: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))


if __name__ == "__main__":
    main()
