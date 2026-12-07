#!/usr/bin/env python3
"""ejecutar.py — Corre el bot de ciclo (papel) en un bucle.

Uso:
    python ejecutar.py            # revisa cada 60 min
    python ejecutar.py --una-vez  # una sola revisión y termina
"""
import argparse
import json
import os
import time

import ciclo
import notificador

HERE = os.path.dirname(os.path.abspath(__file__))


def cargar_config():
    ruta = os.path.join(HERE, "config.json")
    if not os.path.exists(ruta):
        ruta = os.path.join(HERE, "config.ejemplo.json")
    with open(ruta) as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--una-vez", action="store_true")
    args = ap.parse_args()
    config = cargar_config()
    minutos = max(int(config.get("ciclo_intervalo_min", 60)), 10)
    while True:
        try:
            for ev in ciclo.procesar_ciclo(config):
                print(ev["texto"], flush=True)
                notificador.enviar(ev["texto"])
        except Exception as e:  # un fallo de red no debe tirar el bot
            print(f"Error en el ciclo: {e}", flush=True)
        if args.una_vez:
            break
        time.sleep(minutos * 60)


if __name__ == "__main__":
    main()
