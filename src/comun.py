# -*- coding: utf-8 -*-
"""comun.py - Utilidades compartidas: rutas, descarga con pausas y guardado incremental sin duplicados."""
import csv
import json
import os
import random
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "config" / "consultas.json"
CRUDO = RAIZ / "data" / "crudo"
CRUDO.mkdir(parents=True, exist_ok=True)
LOG_CAPTURA = RAIZ / "data" / "captura_log.csv"

AGENTE = "Mozilla/5.0 (monitoreo-medios-publicos; uso no comercial)"


def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def ahora():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalizar(texto):
    """Minúsculas, sin tildes y sin espacios repetidos (para comparar títulos)."""
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return " ".join(t.lower().split())


def descargar(url, pausa=8.0, reintentos=4):
    """GET con pausa previa y espera creciente si el servidor responde 429 (demasiadas consultas)."""
    espera = 60
    for intento in range(reintentos):
        time.sleep(pausa + random.uniform(0, 2))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 429 and intento < reintentos - 1:
                print(f"    429: espero {espera} s")
                time.sleep(espera)
                espera *= 2
                continue
            raise
        except urllib.error.URLError:
            if intento < reintentos - 1:
                time.sleep(15)
                continue
            raise
    return ""


def guardar_nuevas(ruta, filas, campos, clave):
    """Agrega al CSV solo las filas cuya clave no está. Devuelve cuántas se agregaron."""
    vistas = set()
    if ruta.exists():
        with open(ruta, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                vistas.add(clave(r))
    nuevas = []
    for r in filas:
        k = clave(r)
        if k not in vistas:
            vistas.add(k)
            nuevas.append(r)
    nuevo_archivo = not ruta.exists()
    with open(ruta, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        if nuevo_archivo:
            w.writeheader()
        w.writerows(nuevas)
    return len(nuevas)


def registrar(fuente, consulta, periodo, traidas, nuevas, error=""):
    """Bitácora de cada consulta: sirve para la página «Salud de la captura»."""
    campos = ["momento", "fuente", "consulta", "periodo", "traidas", "nuevas", "error"]
    nuevo = not LOG_CAPTURA.exists()
    with open(LOG_CAPTURA, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        if nuevo:
            w.writeheader()
        w.writerow({"momento": ahora(), "fuente": fuente, "consulta": consulta, "periodo": periodo,
                    "traidas": traidas, "nuevas": nuevas, "error": error[:200]})
