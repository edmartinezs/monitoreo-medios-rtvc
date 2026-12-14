# -*- coding: utf-8 -*-
"""
limpiar.py - Une lo capturado y clasifica cada nota.

Entrada: data/crudo/google_news.csv, gdelt.csv, propios_rss.csv, programas_google_news.csv, regionales_rss.csv,
         comunicados_google_news.csv (solo las notas que recogen un comunicado, con data/comunicados.csv)
Salida:
  data/notas.csv   una fila por nota (sin duplicados entre fuentes), con:
                   tipo_fuente = propio | tercero | homonimo
                   marcas (todas las que la trajeron), fuentes_captura (google_news, gdelt, rss_propio)
  data/medios.csv  una fila por medio (clave = dominio), con nombre, país estimado y n.º de notas
  data/resumen_limpieza.txt

Reglas en config/consultas.json (medios_propios, homonimos). Ante la duda, una nota queda como tercero
y se marca `revisar`.
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import CRUDO, RAIZ, config, normalizar  # noqa: E402
from rastrear_comunicados import es_recogida  # noqa: E402

DATA = RAIZ / "data"

TLD_PAIS = {"co": "Colombia", "es": "España", "mx": "México", "ar": "Argentina", "pe": "Perú", "cl": "Chile",
            "ve": "Venezuela", "ec": "Ecuador", "uy": "Uruguay", "bo": "Bolivia", "py": "Paraguay",
            "pa": "Panamá", "cr": "Costa Rica", "gt": "Guatemala", "hn": "Honduras", "sv": "El Salvador",
            "do": "República Dominicana", "cu": "Cuba", "pr": "Puerto Rico", "ni": "Nicaragua", "br": "Brasil"}
GDELT_PAIS = {"Colombia": "Colombia", "Spain": "España", "Mexico": "México", "Argentina": "Argentina",
              "Peru": "Perú", "Chile": "Chile", "Venezuela": "Venezuela", "Ecuador": "Ecuador",
              "United States": "Estados Unidos"}


def leer(nombre):
    ruta = CRUDO / nombre
    if not ruta.exists():
        return []
    with open(ruta, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def dominio(url):
    host = urlparse(url if "//" in url else "//" + url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def pais_por_dominio(d):
    if d.endswith(".gov.co") or d.endswith(".com.co") or d.endswith(".co"):
        return "Colombia"
    return TLD_PAIS.get(d.rsplit(".", 1)[-1], "")


PERFIL_PAIS = {"colombia": "Colombia", "exterior": "Exterior", "mixto": "Mixto"}
# Marcas con nombre genérico: fuera de Colombia casi siempre son otra cosa
# (p. ej. el Canal Institucional del Congreso de México)
MARCAS_GENERICAS = {"RTVC", "Canal Institucional", "Radiónica", "Señal Memoria", "Señal Colombia"}


def perfil_medios():
    ruta = DATA / "referencia" / "perfil_medios_icbf.csv"
    if not ruta.exists():
        return {}
    with open(ruta, encoding="utf-8", newline="") as f:
        return {normalizar(r["fuente"]): PERFIL_PAIS.get(r["pais_medio"], "") for r in csv.DictReader(f)}


def main():
    cfg = config()
    perfil = perfil_medios()
    prop_dom = set(cfg["medios_propios"]["dominios"])
    prop_nom = {normalizar(n) for n in cfg["medios_propios"]["nombres"]}
    hom_dom = set(cfg["homonimos"]["dominios"])
    hom_nom = {normalizar(n) for n in cfg["homonimos"]["nombres"]}
    hom_txt = [normalizar(t) for t in cfg["homonimos"]["textos"]]
    terminos = [normalizar(t) for t in cfg["terminos_marca"]]

    filas = []
    for r in leer("google_news.csv"):
        d = dominio(r["fuente_url"])
        filas.append({"fecha": r["fecha"], "titulo": r["titulo"], "medio": r["fuente"], "dominio": d,
                      "pais_medio": pais_por_dominio(d), "link": r["link"], "marca": r["marca"],
                      "fuente_captura": "google_news"})
    for r in leer("gdelt.csv"):
        filas.append({"fecha": r["fecha"], "titulo": r["titulo"], "medio": r["dominio"], "dominio": r["dominio"],
                      "pais_medio": GDELT_PAIS.get(r["pais_medio"], r["pais_medio"]) or pais_por_dominio(r["dominio"]),
                      "link": r["link"], "marca": r["marca"], "fuente_captura": "gdelt"})
    # búsquedas por programa: solo las notas con el nombre del programa en el título (Google trae mucho ruido)
    for r in leer("programas_google_news.csv"):
        prog = normalizar(r["marca"].removeprefix("Programa: "))
        if prog not in normalizar(r["titulo"]):
            continue
        d = dominio(r["fuente_url"])
        filas.append({"fecha": r["fecha"], "titulo": r["titulo"], "medio": r["fuente"], "dominio": d,
                      "pais_medio": pais_por_dominio(d), "link": r["link"], "marca": r["marca"],
                      "fuente_captura": "google_news_programa"})
    # notas que recogen un comunicado de rtvc.gov.co (rastrear_comunicados.py): cuentan como mención aunque el
    # titular no diga «RTVC». Así entran solos los programas nuevos que RTVC anuncia (Kalimán, Los pecados de Inés...)
    ruta_com = DATA / "comunicados.csv"
    if ruta_com.exists():
        with open(ruta_com, encoding="utf-8-sig", newline="") as f:
            titulo_com = {c["enlace"]: c["titulo"] for c in csv.DictReader(f)}
        prop_t, nombres_n = tuple(cfg["medios_propios"]["dominios"]), [normalizar(x) for x in cfg["medios_propios"]["nombres"]]
        for r in leer("comunicados_google_news.csv"):
            if r["marca"] in titulo_com and es_recogida(titulo_com[r["marca"]], r, prop_t, nombres_n):
                d = dominio(r["fuente_url"])
                filas.append({"fecha": r["fecha"], "titulo": r["titulo"], "medio": r["fuente"], "dominio": d,
                              "pais_medio": pais_por_dominio(d), "link": r["link"], "marca": "Comunicado RTVC",
                              "fuente_captura": "comunicado_recogido"})
    # medios regionales por RSS (ya filtrados por marca o programa en título o resumen)
    for r in leer("regionales_rss.csv"):
        d = dominio(r["link"])
        filas.append({"fecha": r["fecha"], "titulo": r["titulo"], "medio": r["medio"], "dominio": d,
                      "pais_medio": "Colombia", "link": r["link"], "marca": r["marca"], "fuente_captura": "rss_regional",
                      "mencion_resumen": r["mencion_en"] == "resumen"})
    for r in leer("propios_rss.csv"):
        d = dominio(r["link"])
        filas.append({"fecha": r["fecha"], "titulo": r["titulo"], "medio": r["medio"], "dominio": d,
                      "pais_medio": "Colombia", "link": r["link"], "marca": "(publicación propia)",
                      "fuente_captura": "rss_propio"})

    # Unir duplicados: mismo título normalizado y mismo dominio (o mismo medio si no hay dominio), o MISMO ENLACE.
    # Lo segundo desde el 14/12/2026: cuando el medio corrige el título después de publicar («Atacanca ravana» ->
    # «Atacan Caravana»), la nota volvía a entrar con el título nuevo y el mismo enlace, y verificar_cifras.py
    # detenía la corrida por «Enlaces repetidos». Se queda el título más reciente (el corregido).
    grupos = defaultdict(list)
    clave_de_link = {}
    for r in filas:
        k = (normalizar(r["titulo"]), r["dominio"] or normalizar(r["medio"]))
        if r["link"]:
            k = clave_de_link.setdefault(r["link"], k)
        grupos[k].append(r)

    notas = []
    for (tnorm, _), rs in grupos.items():
        if not tnorm:
            continue
        titulo_final = rs[-1]["titulo"]          # el último capturado: si el medio corrigió el título, el corregido
        tnorm = normalizar(titulo_final)
        base = sorted(rs, key=lambda r: (r["fuente_captura"] != "google_news", r["fecha"]))[0]
        marcas = sorted({r["marca"] for r in rs})
        fuentes = sorted({r["fuente_captura"] for r in rs})
        d, medio_n = base["dominio"], normalizar(base["medio"])
        pais = next((r["pais_medio"] for r in rs if r["pais_medio"]), "") or perfil.get(medio_n, "")
        link_real = next((r["link"] for r in rs if r["fuente_captura"] != "google_news"), base["link"])

        motivo = ""
        if d in prop_dom or any(d.endswith("." + p) for p in prop_dom) or medio_n in prop_nom \
                or "rss_propio" in fuentes:
            tipo = "propio"
        elif d in hom_dom or medio_n in hom_nom:
            tipo, motivo = "homonimo", "medio homónimo"
        elif any(t in tnorm for t in hom_txt):
            tipo, motivo = "homonimo", "texto del título"
        elif any(t in medio_n for t in hom_txt):
            tipo, motivo = "homonimo", "nombre del medio"
        elif set(marcas) <= MARCAS_GENERICAS and pais and pais not in ("Colombia", "Mixto"):
            # «RTVC» o «Canal Institucional» solos, en un medio extranjero: casi siempre otro medio
            # (Radio Televisión Canaria, Canal Institucional de México...)
            tipo, motivo = "homonimo", f"marca genérica y medio de {pais}"
        else:
            tipo = "tercero"
        en_titulo = any(t in tnorm for t in terminos)
        if tipo == "tercero" and not en_titulo and set(marcas) <= {"Canal Institucional"}:
            # Google encontró «canal institucional» en el cuerpo: casi siempre la frase genérica
            # («por el canal institucional del ministerio»), no el canal de RTVC
            tipo, motivo = "ruido", "«canal institucional» genérico, sin mención en el título"
        revisar = tipo == "tercero" and (pais not in ("Colombia", "") or not en_titulo)
        notas.append({
            "fecha": base["fecha"][:16], "titulo": titulo_final, "medio": base["medio"], "dominio": d,
            "pais_medio": pais or "Sin dato", "tipo_fuente": tipo, "motivo": motivo,
            "mencion_titulo": "si" if en_titulo else "no",
            "revisar": "si" if revisar else "", "marcas": "; ".join(marcas),
            "fuentes_captura": "; ".join(fuentes), "link": link_real,
            "mencion_resumen": "si" if any(r.get("mencion_resumen") for r in rs) and not en_titulo else "",
        })
    notas.sort(key=lambda r: r["fecha"], reverse=True)

    campos = ["fecha", "titulo", "medio", "dominio", "pais_medio", "tipo_fuente", "motivo", "mencion_titulo",
              "revisar", "marcas", "fuentes_captura", "link", "mencion_resumen"]
    with open(DATA / "notas.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(notas)

    # Medios
    por_medio = defaultdict(list)
    for n in notas:
        por_medio[n["dominio"] or normalizar(n["medio"])].append(n)
    medios = []
    for clave, ns in por_medio.items():
        nombres = Counter(n["medio"] for n in ns)
        medios.append({"clave": clave, "medio": nombres.most_common(1)[0][0], "pais_medio": ns[0]["pais_medio"],
                       "tipo_fuente": Counter(n["tipo_fuente"] for n in ns).most_common(1)[0][0],
                       "notas": len(ns), "escrituras": len(nombres)})
    medios.sort(key=lambda m: -m["notas"])
    with open(DATA / "medios.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(medios[0].keys()))
        w.writeheader()
        w.writerows(medios)

    # Resumen
    tipos = Counter(n["tipo_fuente"] for n in notas)
    terceros = [n for n in notas if n["tipo_fuente"] == "tercero"]
    lineas = [f"Filas capturadas: {len(filas)}  ->  notas únicas: {len(notas)}",
              "Por tipo de fuente: " + ", ".join(f"{k} {v} ({v * 100 // len(notas)}%)" for k, v in tipos.most_common()),
              "Motivos de homónimo: " + ", ".join(f"{k} {v}" for k, v in
                                                Counter(n["motivo"] for n in notas if n["motivo"]).most_common()),
              f"Terceros por revisar (medio extranjero): {sum(1 for n in notas if n['revisar'])}",
              "Terceros por país del medio: " + ", ".join(f"{k} {v}" for k, v in
                                                       Counter(n["pais_medio"] for n in terceros).most_common(8)),
              "Terceros por mes: " + ", ".join(f"{k} {v}" for k, v in
                                               sorted(Counter(n["fecha"][:7] for n in terceros).items())),
              "Medios de terceros más frecuentes: " + ", ".join(
                  f"{m['medio']} {m['notas']}" for m in medios if m["tipo_fuente"] == "tercero")[:600]]
    texto = "\n".join(lineas)
    (DATA / "resumen_limpieza.txt").write_text(texto + "\n", encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
