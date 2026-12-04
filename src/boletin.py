# -*- coding: utf-8 -*-
"""
boletin.py - Boletín de lo que dicen los medios de RTVC (solo terceros), agrupado por historias.

Uso:
  python src/boletin.py              # últimas 24 horas (corte: ahora)
  python src/boletin.py --dias 7     # última semana
Salida: salidas/boletin_AAAA-MM-DD.html (se abre en cualquier navegador o se pega en un correo)
"""
import argparse
import csv
import html
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import RAIZ  # noqa: E402
from historias import tono_de_grupo  # noqa: E402

DATA = RAIZ / "data"
SALIDAS = RAIZ / "salidas"
SALIDAS.mkdir(exist_ok=True)

ESTILO = """
body{font-family:Segoe UI,Arial,sans-serif;max-width:860px;margin:24px auto;padding:0 16px;color:#1f2933;line-height:1.45}
h1{font-size:22px;margin:0}.sub{color:#52606d;margin:4px 0 20px}
.cifras{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:20px}
.c{border:1px solid #d9e2ec;border-radius:8px;padding:10px 14px;min-width:150px}
.c b{display:block;font-size:24px}.c span{color:#52606d;font-size:13px}
h2{font-size:17px;border-bottom:2px solid #d9e2ec;padding-bottom:4px;margin-top:28px}
.h{margin:14px 0;padding:10px 12px;border-left:4px solid #3e7cb1;background:#f5f7fa}
.h .t{font-weight:600}.h .m{color:#52606d;font-size:13px}
ul{margin:6px 0 0 18px;padding:0}li{margin:3px 0;font-size:14px}
.etq{display:inline-block;font-size:12px;padding:1px 7px;border-radius:10px;margin-right:6px;background:#e4e7eb}
.negativo{background:#fde2e1;color:#8a1c1c}.positivo{background:#dff5e3;color:#1d6b32}.mixto{background:#fff1d6;color:#7a4b00}
.h.negativo{border-left-color:#c0392b;background:#fdf6f5}.h.positivo{border-left-color:#2e8b57;background:#f4fbf6}.h.mixto{border-left-color:#d68910}
a{color:#1f5f99}.nota{color:#7b8794;font-size:12px;margin-top:28px}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=float, default=1)
    a = ap.parse_args()
    corte = datetime.now()
    desde = corte - timedelta(days=a.dias)

    with open(DATA / "notas.csv", encoding="utf-8-sig", newline="") as f:
        notas = [n for n in csv.DictReader(f) if n["fecha"] and n["fecha"] >= desde.strftime("%Y-%m-%d %H:%M")]
    terceros = [n for n in notas if n["tipo_fuente"] == "tercero"]
    propios = [n for n in notas if n["tipo_fuente"] == "propio"]
    homonimos = [n for n in notas if n["tipo_fuente"] == "homonimo"]

    por_h = defaultdict(list)
    for n in terceros:
        por_h[n.get("id_historia") or n["titulo"]].append(n)
    grupos = sorted(por_h.values(), key=lambda g: (-len({x["medio"] for x in g}), g[0]["fecha"]))

    e = html.escape
    tonos = Counter(n.get("tono", "") for n in terceros)
    neg = tonos["negativo"] + tonos["mixto"]
    pct_neg = f"{round(100 * neg / len(terceros))}%" if terceros else "-"
    temas = Counter(n.get("tema", "") for n in terceros)
    partes = [f"<h1>Monitoreo de medios RTVC</h1><div class='sub'>Del {desde:%d/%m/%Y %H:%M} al {corte:%d/%m/%Y %H:%M}"
              " · solo medios de terceros</div>",
              "<div class='cifras'>",
              f"<div class='c'><b>{len(terceros)}</b><span>notas de otros medios</span></div>",
              f"<div class='c'><b>{len(grupos)}</b><span>historias</span></div>",
              f"<div class='c'><b>{len({n['medio'] for n in terceros})}</b><span>medios distintos</span></div>",
              f"<div class='c'><b>{pct_neg}</b><span>notas de terceros con tono negativo o mixto</span></div>",
              f"<div class='c'><b>{len(propios)}</b><span>publicaciones propias de RTVC</span></div>",
              "</div>",
              ("<p class='m'><b>Temas:</b> " + " · ".join(f"{e(k)} ({v})" for k, v in temas.most_common()) + "</p>") if temas else "", "<h2>Historias en otros medios</h2>"]
    if not grupos:
        partes.append("<p>Sin notas de otros medios en el periodo.</p>")
    for g in grupos:
        medios = Counter(x["medio"] for x in g)
        marcas = sorted({m.strip() for x in g for m in x["marcas"].split(";")})
        rep = sorted(g, key=lambda x: (x["pais_medio"] != "Colombia", x["fecha"]))[0]
        tono_h = tono_de_grupo(g)
        tema_h = Counter(x.get("tema", "") for x in g).most_common(1)[0][0]
        partes.append(f"<div class='h {tono_h}'><div class='t'>{e(rep['titulo'])}</div>"
                      f"<div class='m'><span class='etq {tono_h}'>{tono_h}</span><span class='etq'>{e(tema_h)}</span>"
                      f"{len(medios)} medio(s) · {len(g)} nota(s) · {e(', '.join(marcas))}</div><ul>")
        for x in sorted(g, key=lambda x: x["fecha"]):
            partes.append(f"<li>{e(x['fecha'][5:16].replace('-', '/'))} · <b>{e(x['medio'])}</b>: "
                          f"<a href='{e(x['link'])}'>{e(x['titulo'])}</a></li>")
        partes.append("</ul></div>")

    partes.append("<h2>Lo que publicó RTVC</h2>")
    if propios:
        partes.append("<ul>" + "".join(f"<li><b>{e(m)}</b>: {c}</li>" for m, c in
                                       Counter(n["medio"] for n in propios).most_common()) + "</ul>")
    else:
        partes.append("<p>Sin publicaciones propias capturadas en el periodo.</p>")
    partes.append(f"<div class='nota'>Fuentes: Google News, GDELT y RSS de los sitios de RTVC. Se descartaron "
                  f"{len(homonimos)} notas de medios con el mismo nombre (p. ej. Radio Televisión Canaria). "
                  "Solo medios web: no incluye radio, TV ni prensa impresa. Tema y tono se asignan con reglas sobre el "
                  "título (config/temas_tono.json); el tono es hacia RTVC como entidad, no hacia el gobierno, y es una "
                  "aproximación revisada con muestras (ver AUDITORIA_FASE1.md). Generado automáticamente.</div>")

    ruta = SALIDAS / f"boletin_{corte:%Y-%m-%d}.html"
    ruta.write_text(f"<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' "
                    f"content='width=device-width,initial-scale=1'><title>Monitoreo RTVC {corte:%d/%m/%Y}</title>"
                    f"<style>{ESTILO}</style></head><body>{''.join(partes)}</body></html>", encoding="utf-8")
    print(f"{ruta}  ({len(terceros)} notas de terceros, {len(grupos)} historias)")


if __name__ == "__main__":
    main()
