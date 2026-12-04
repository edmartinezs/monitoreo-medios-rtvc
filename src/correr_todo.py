# -*- coding: utf-8 -*-
"""
correr_todo.py - Una corrida completa: captura reciente -> limpieza -> tema y tono -> historias -> boletín de 24 h -> datos del tablero -> verificación de cifras.
Es lo que se programa 3 veces al día (hoy en el equipo local; más adelante en GitHub Actions).
Si un paso falla, los demás archivos quedan como estaban.
"""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
PASOS = [["capturar.py"], ["capturar_pares.py"], ["capturar_ampliada.py"], ["rastrear_comunicados.py", "--max", "15"], ["limpiar.py"], ["leer_cuerpo.py"], ["clasificar.py"], ["historias.py"], ["boletin.py", "--dias", "1"], ["preparar_tablero.py"], ["verificar_cifras.py"]]

for paso in PASOS:
    print(f"== {' '.join(paso)}", flush=True)
    r = subprocess.run([sys.executable, "-I", str(SRC / paso[0]), *paso[1:]])
    if r.returncode != 0:
        print(f"Falló {paso[0]} (código {r.returncode}); se detiene la corrida.")
        sys.exit(r.returncode)
