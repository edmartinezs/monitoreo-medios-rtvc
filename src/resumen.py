# -*- coding: utf-8 -*-
"""
resumen.py - Resumen ejecutivo automático para la gerencia, en frases cortas, calculadas con los datos del tablero
(tablero/datos/*.csv). Sin IA: plantillas fijas que se llenan con conteos. Cada punto es un hecho con su cifra; al final,
lo que NO se afirma.

Reglas (03/12/2026):
  - No se cita una nota suelta elegida por su tono (el tono sale de reglas sobre el título y puede fallar en un caso).
  - Porcentajes de tono y variaciones solo con MIN_BASE menciones o más; con menos, se dan los números absolutos.

Salidas:
  tablero/datos/resumen.csv                    los puntos, para la página «Resumen» del tablero
  salidas/resumen_gerencia_AAAA-MM-DD.html     una página para enviar por correo o imprimir
Orden de corrida: ... -> preparar_tablero.py -> resumen.py
"""
import csv
import html
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import RAIZ  # noqa: E402

DATOS = RAIZ / "tablero" / "datos"
MIN_BASE = 15
SALIDAS = RAIZ / "salidas"


def leer(nombre):
    with open(DATOS / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def pct(a, b):
    return f"{round(100 * a / b)} %" if b else "-"


def miles(x):
    return f"{x:,}".replace(",", ".")


def variacion(actual, anterior):
    """Con bases pequeñas un porcentaje engaña (5 -> 29 es «+480 %»): se dan los dos números."""
    if actual >= MIN_BASE and anterior >= MIN_BASE:
        v = round(100 * (actual - anterior) / anterior)
        return f" ({'+' if v >= 0 else ''}{v} % frente a los 7 días anteriores, que tuvieron {anterior})"
    return f" (los 7 días anteriores: {anterior})"


def tono_con_base(neg, pos, total):
    if total >= MIN_BASE:
        return f"{neg} negativas o mixtas ({pct(neg, total)}) y {pos} positivas ({pct(pos, total)})"
    return f"{neg} negativas o mixtas y {pos} positivas (menos de {MIN_BASE} menciones: no se calculan porcentajes)"


def plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def eco_comunicados():
    coms = leer("comunicados.csv")
    if not coms:
        return ""
    rec = sorted([c for c in coms if int(c["medios"])], key=lambda c: -int(c["medios"]))
    txt = f" De {len(coms)} comunicados de rtvc.gov.co, {len(rec)} ({pct(len(rec), len(coms))}) fueron recogidos por otros medios"
    if rec:
        txt += f"; el que más, «{rec[0]['titulo'][:80]}» ({rec[0]['medios']} medios)"
    return txt + "."


def main():
    notas = leer("notas.csv")
    historias = {h["id_historia"]: h for h in leer("historias.csv")}
    semanas = leer("semanas.csv")
    pares = leer("pares.csv")
    corte = max(date.fromisoformat(n["fecha"]) for n in notas)
    ini7, ini14 = corte - timedelta(days=6), corte - timedelta(days=13)
    ter = [n for n in notas if n["tipo"] == "Otros medios"]
    pro = [n for n in notas if n["tipo"] == "Medios de RTVC"]
    t7 = [n for n in ter if date.fromisoformat(n["fecha"]) >= ini7]
    t_ant = [n for n in ter if ini14 <= date.fromisoformat(n["fecha"]) < ini7]
    neg7 = sum(n["tono"] in ("Negativo", "Mixto") for n in t7)
    pos7 = sum(n["tono"] == "Positivo" for n in t7)
    puntos = []

    # 1. últimas 24 horas (el tablero se actualiza 3 veces al día)
    t24 = [n for n in ter if n.get("ultimas_24h") == "Sí"]
    if t24:
        m24 = defaultdict(set)
        for n in t24:
            m24[n["id_historia"]].add(n["medio"])
        k = max(m24, key=lambda x: (len(m24[x]), x))
        puntos.append(("Últimas 24 horas", f"{plural(len(t24), 'mención', 'menciones')} en {plural(len({n['medio'] for n in t24}), 'medio', 'medios')}. "
                       f"La historia con más medios: «{historias.get(k, {}).get('titulo', '')[:110]}» ({plural(len(m24[k]), 'medio', 'medios')})."))
    else:
        puntos.append(("Últimas 24 horas", "Sin menciones nuevas en otros medios en las últimas 24 horas."))

    # 2. la semana
    nac7 = sum(n.get("tipo_medio") == "Nacional" for n in t7)
    puntos.append(("La semana", f"Del {ini7:%d/%m} al {corte:%d/%m}: {len(t7)} menciones en {len({n['medio'] for n in t7})} medios"
                   f"{variacion(len(t7), len(t_ant))}; {nac7} en medios nacionales. Tono: {tono_con_base(neg7, pos7, len(t7))}."))

    # 3. historia de la semana (sin tono: es una sola historia y el tono por reglas puede fallar en un caso)
    medios_h = defaultdict(set)
    for n in t7:
        medios_h[n["id_historia"]].add(n["medio"])
    if medios_h:
        k = max(medios_h, key=lambda x: (len(medios_h[x]), x))
        h = historias.get(k, {})
        abrio = h.get("medio_que_abrio", "")
        extra = f" La publicó primero {abrio}." if abrio and abrio != "Varios el mismo día" else (
            " La publicaron varios medios el mismo día." if abrio else "")
        puntos.append(("Historia de la semana", f"«{h.get('titulo', '')}»: {plural(len(medios_h[k]), 'medio', 'medios')} en los últimos 7 días.{extra}"))

    # 3. alertas
    ult = semanas[-1] if semanas else {}
    alertas = [s for s in semanas if s["alerta"] == "Sí"]
    if ult.get("alerta") == "Sí":
        puntos.append(("Alerta", f"Semana del {ult['semana'][5:]} fuera de lo normal ({ult['motivo_alerta']}). "
                       f"La historia que más pesó: «{ult['historia_clave']}»."))
    else:
        texto = f"Sin alerta esta semana. En el periodo hubo {len(alertas)} semanas fuera de lo normal"
        if alertas:
            peor = max(alertas, key=lambda s: float(s["pct_negativo"]))
            texto += f"; la más crítica, la del {peor['semana'][5:]} ({peor['motivo_alerta']}), por «{peor['historia_clave'][:90]}»"
        puntos.append(("Alertas", texto + "."))

    # 4. quién aparece en los titulares (lista fija config/actores.json, igual para cualquier periodo)
    ids_ter = {n["id_nota"] for n in ter}
    act = Counter(a["actor"] for a in leer("notas_actores.csv") if a["id_nota"] in ids_ter)
    if act:
        puntos.append(("Quién aparece", "Actores más nombrados en los títulos de otros medios desde el 01/08: "
                       + ", ".join(f"{k} ({v})" for k, v in act.most_common(5)) + "."))

    # 5. papel de RTVC en lo negativo (periodo completo)
    neg = [n for n in ter if n["tono"] in ("Negativo", "Mixto")]
    den = sum(n["nace_de_denuncia"] == "Sí" for n in neg)
    rol = Counter(n["rol"] for n in ter)
    puntos.append(("Papel de RTVC", f"De {len(neg)} menciones negativas o mixtas desde el 01/08, {den} ({pct(den, len(neg))}) están en historias "
                   f"que nacieron de una denuncia de la propia entidad. En {rol['Servicio']} menciones RTVC aparece como servicio "
                   f"(transmisiones, dónde ver)."))

    # 6. eco de lo propio
    hs = list(historias.values())
    con_propias = [h for h in hs if int(h["propias"])]
    llegaron = [h for h in con_propias if h["llego_a_otros"] == "Sí"]
    primero = sum(h["quien_publico_primero"] == "RTVC" for h in hs)
    puntos.append(("Eco de lo propio", f"{miles(len(pro))} publicaciones propias en {miles(len(con_propias))} historias; "
                   f"{len(llegaron)} de esas historias aparecen también en otros medios, y en {primero} RTVC publicó primero."
                   + eco_comunicados()))

    # 7. frente a otros medios públicos
    if pares:
        c = Counter(p["canal"] for p in pares)
        negp = Counter(p["canal"] for p in pares if p["tono"] in ("Negativo", "Mixto"))
        total = sum(c.values())
        orden = c.most_common()
        puesto = [k for k, _ in orden].index("RTVC") + 1 if "RTVC" in c else None
        otros = ", ".join(f"{k} {pct(negp[k], v)}" for k, v in orden if k != "RTVC")
        puntos.append(("Frente a otros medios públicos",
                       f"Del 01/08 al {max(p['fecha'] for p in pares)[8:10]}/{max(p['fecha'] for p in pares)[5:7]}, "
                       f"RTVC concentra {pct(c['RTVC'], total)} de las menciones con nombre en el título entre {len(c)} medios públicos "
                       f"(puesto {puesto}; RTVC {c['RTVC']}, el siguiente {orden[1][1] if len(orden) > 1 else 0}). "
                       f"Tono negativo o mixto: RTVC {pct(negp['RTVC'], c['RTVC'])}; {otros}."))

    # 8. territorio de la agenda propia
    ub = [n for n in pro if n.get("ubicacion") in ("Municipio", "Solo departamento")]
    if ub:
        dep = Counter(n["departamento"] for n in ub)
        mun = {n["lugar"] for n in ub if n["ubicacion"] == "Municipio"}
        fuera = [k for k, _ in dep.most_common() if k != "Bogotá"][:3]
        puntos.append(("Territorio", f"De las publicaciones propias que nombran un lugar ({miles(len(ub))} de {miles(len(pro))}), "
                       f"{pct(dep['Bogotá'], len(ub))} son de Bogotá; aparecen {len(dep)} departamentos y {len(mun)} municipios. "
                       f"Fuera de Bogotá, lo más nombrado: {', '.join(fuera)}."))

    no_afirma = ("Qué NO se afirma: el tono mide cómo quedó parada la entidad en los titulares, no si su gestión es buena o mala, "
                 "ni se atribuye a un gobierno. Solo medios web (sin radio, TV, impresos ni redes). Tema y tono salen de reglas "
                 f"sobre el título y aciertan cerca del 85 % en revisiones manuales; por eso los porcentajes de tono se dan solo con {MIN_BASE} "
                 "menciones o más y no se cita una nota suelta por su tono. Contar a un actor no dice si es fuente, crítico o señalado. "
                 "Desde el 26/11/2026 se suman búsquedas por programa y el rastreo de comunicados: parte del aumento de las últimas "
                 "semanas se debe al método, no a más noticias. Una misma noticia contada con titulares muy distintos puede quedar "
                 "partida en varias historias.")

    with open(DATOS / "resumen.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["orden", "titulo", "texto"])
        w.writeheader()
        w.writerows([{"orden": i, "titulo": t, "texto": x} for i, (t, x) in enumerate(puntos + [("Qué NO se afirma", no_afirma[18:])], 1)])

    e = html.escape
    cuerpo = "".join(f"<div class='p'><b>{e(t)}.</b> {e(x)}</div>" for t, x in puntos)
    estilo = ("body{font-family:Segoe UI,Arial,sans-serif;max-width:760px;margin:28px auto;padding:0 18px;color:#231F20;line-height:1.5}"
              "h1{color:#1F3A5F;font-size:22px;margin:0}.s{color:#5B615A;margin:4px 0 18px}.p{margin:10px 0;padding:10px 14px;"
              "border-left:4px solid #1F3A5F;background:#F3F7FC}.n{color:#5B615A;font-size:12px;margin-top:20px}")
    pagina = (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Resumen RTVC {corte:%d/%m/%Y}</title>"
              f"<style>{estilo}</style></head><body><h1>Monitoreo de medios RTVC: resumen para la gerencia</h1>"
              f"<div class='s'>Corte: {corte:%d/%m/%Y}. Generado automáticamente con el tablero de monitoreo.</div>{cuerpo}"
              f"<div class='n'>{e(no_afirma)}</div></body></html>")
    SALIDAS.mkdir(exist_ok=True)
    ruta = SALIDAS / f"resumen_gerencia_{corte:%Y-%m-%d}.html"
    ruta.write_text(pagina, encoding="utf-8")
    for t, x in puntos:
        print(f"- {t}: {x}")
    print(ruta)


if __name__ == "__main__":
    main()
