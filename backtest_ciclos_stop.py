#!/usr/bin/env python3
"""
backtest_ciclos_stop.py — ¿Ayuda un STOP-LOSS al bot de ciclo?

Investigación (no toca el bot en vivo). Reutiliza `ciclo.decidir/aplicar`
y añade encima un stop sobre el precio medio de compra:
  - stop     : vende todo si el precio cae `stop` bajo el precio medio.
  - espera   : tras un stop NO se vuelve a comprar durante `espera` días
               (sin esto el bot recompraría de inmediato en la misma caída).
Señal con el cierre del día i, ejecución en la apertura del día i+1.

Uso: ./venv/bin/python backtest_ciclos_stop.py [csv_diario]
"""
import sys

import numpy as np
import pandas as pd

from backtest_ciclos import buy_hold, cargar, maxdd, preparar
from ciclo import FEE, NIVELES, aplicar, decidir, estado_nuevo


def simular_stop(d, i0, stop=None, espera=90, trail=0.30, capital=1000.0):
    o, c, dd = d["open"].values, d["close"].values, d["dd"].values
    n = len(d)
    est = estado_nuevo(capital)
    eq, pend, bloqueo, stops, ops = [], None, -1, 0, 0
    for i in range(i0, n):
        if pend:
            ops += aplicar(est, pend, o[i])
            pend = None
        eq.append(est["efectivo"] + est["qty"] * c[i])
        if i == n - 1:
            break
        if est["qty"] > 0 and stop is not None:
            medio = est["coste"] * (1 - FEE) / est["qty"]
            if c[i] <= medio * (1 - stop):
                pend = ("sell", 1.0)
                bloqueo = i + espera
                stops += 1
                continue
        if i < bloqueo:
            continue
        pend = decidir(est, dd[i], c[i], trail=trail, mayer_venta=None)
    return np.array(eq), stops, float(eq[-1])


def evaluar(d, paso=30, minimo=400, solo_valle=False, **kw):
    r = []
    for i0 in range(220, len(d) - minimo, paso):
        if solo_valle and not (-0.70 <= d["dd"].iloc[i0] <= -0.55):
            continue
        eq, st, fin = simular_stop(d, i0, **kw)
        r.append((fin / 1000 - 1, buy_hold(d, i0) / 1000 - 1, maxdd(eq), st))
    r = pd.DataFrame(r, columns=["e", "bh", "dd", "stops"])
    return (len(r), round(r.e.median() * 100), round(r.e.min() * 100),
            round(r.dd.min()), round((r.e < 0).mean() * 100),
            round(r.stops.mean(), 1), round(r.bh.median() * 100))


if __name__ == "__main__":
    d = preparar(cargar(sys.argv[1] if len(sys.argv) > 1 else None))
    cab = "n   mediana%  peor%  maxDD%  pierde%  stops/inicio  (bh mediana%)"
    for titulo, valle in (("TODAS las fechas de inicio", False),
                          ("Inicios en un VALLE como hoy (caída -55% a -70% del máximo)", True)):
        print(f"\n== {titulo} ==\n{'config':28s}{cab}")
        for nombre, kw in [("sin stop (bot actual)", dict(stop=None)),
                           ("stop 20%, espera 90d", dict(stop=0.20, espera=90)),
                           ("stop 25%, espera 90d", dict(stop=0.25, espera=90)),
                           ("stop 25%, espera 180d", dict(stop=0.25, espera=180)),
                           ("stop 30%, espera 90d", dict(stop=0.30, espera=90)),
                           ("stop 40%, espera 90d", dict(stop=0.40, espera=90))]:
            n, med, peor, mdd, pierde, st, bh = evaluar(d, solo_valle=valle, **kw)
            print(f"{nombre:28s}{n:<4d}{med:>8d}{peor:>8d}{mdd:>8d}{pierde:>9d}{st:>12}{bh:>14d}")
