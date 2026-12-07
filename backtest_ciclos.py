#!/usr/bin/env python3
"""
backtest_ciclos.py — Estrategia de CICLO: acumular en caídas profundas y
vender en euforia (en lugar de predecir la próxima vela).

Idea:
  ENTRADA  : comprar por tramos cuando el precio cae X% desde su máximo
             histórico (ATH) — p.ej. -30%, -40%, -50%, -60%.
  SALIDA   : vender por tramos en euforia (múltiplo de Mayer = close/SMA200
             alto) o con trailing stop sobre el pico cuando ya hay ganancia.

Honestidad metodológica:
  - Las señales se calculan con el cierre del día i y se EJECUTAN en la
    apertura del día i+1 (sin mirar el futuro). Comisión 0.1% por lado.
  - Hay muy pocos ciclos de BTC (2018, 2022...). Para no engañarnos se evalúa
    desde MUCHAS fechas de inicio y se reporta la distribución (mediana,
    peor caso, % de veces que supera a comprar y mantener), no un solo número.

Uso:
  ./venv/bin/python backtest_ciclos.py [archivo_csv_diario]
"""
import sys

import numpy as np
import pandas as pd

from ciclo import FEE, NIVELES, aplicar, decidir, estado_nuevo


def cargar(csv=None):
    """Velas diarias BTCUSDT. Si no se da CSV, descarga desde 2017-08."""
    if csv:
        return pd.read_csv(csv, index_col=0, parse_dates=True)
    import mercado
    return mercado.velas_diarias("BTCUSDT", desde="2017-08-17")


def preparar(df):
    d = df.copy()
    d["ma200"] = d["close"].rolling(200).mean()
    d["mayer"] = d["close"] / d["ma200"]
    d["ath"] = d["close"].cummax()
    d["dd"] = d["close"] / d["ath"] - 1.0
    return d


def simular(d, i0, niveles=NIVELES, mayer_venta=(2.0, 2.8), trail=None,
            capital=1000.0, fee=FEE, ganancia_min=0.5):
    """Simula desde la fila i0 con `capital` en efectivo.

    Usa EXACTAMENTE `ciclo.decidir/aplicar` (la misma lógica del bot en
    vivo). La señal se calcula con el cierre del día i y se ejecuta en la
    apertura del día i+1. Devuelve (curva_equity, n_ops, equity_final).
    """
    o = d["open"].values
    c = d["close"].values
    dd = d["dd"].values
    my = d["mayer"].values
    n = len(d)
    est = estado_nuevo(capital)
    ops = 0
    eq = []
    pend = None
    for i in range(i0, n):
        if pend:
            ops += aplicar(est, pend, o[i], niveles=niveles, fee=fee)
            pend = None
        eq.append(est["efectivo"] + est["qty"] * c[i])
        if i == n - 1:
            break
        m = my[i] if np.isfinite(my[i]) else None
        pend = decidir(est, dd[i], c[i], niveles=niveles, trail=trail,
                       ganancia_min=ganancia_min, mayer=m,
                       mayer_venta=mayer_venta)
    return np.array(eq), ops, float(eq[-1])


def buy_hold(d, i0, capital=1000.0, fee=FEE):
    o = d["open"].values[i0 + 1]
    q = capital * (1 - fee) / o
    return q * d["close"].values[-1]


def maxdd(eq):
    return float((eq / np.maximum.accumulate(eq) - 1).min() * 100)


def evaluar(d, params, paso=30, minimo=400):
    """Evalúa desde muchas fechas de inicio y resume la distribución."""
    res = []
    for i0 in range(220, len(d) - minimo, paso):
        eq, ops, fin = simular(d, i0, **params)
        bh = buy_hold(d, i0)
        res.append({"ini": d.index[i0].date(), "estr": fin / 1000 - 1,
                    "bh": bh / 1000 - 1, "dd": maxdd(eq), "ops": ops})
    r = pd.DataFrame(res)
    return {
        "inicios": len(r),
        "estr_mediana_%": round(r["estr"].median() * 100, 1),
        "estr_peor_%": round(r["estr"].min() * 100, 1),
        "bh_mediana_%": round(r["bh"].median() * 100, 1),
        "bh_peor_%": round(r["bh"].min() * 100, 1),
        "maxdd_peor_%": round(r["dd"].min(), 1),
        "gana_a_bh_%": round((r["estr"] > r["bh"]).mean() * 100, 0),
        "pierde_dinero_%": round((r["estr"] < 0).mean() * 100, 0),
    }, r


if __name__ == "__main__":
    d = preparar(cargar(sys.argv[1] if len(sys.argv) > 1 else None))
    print(f"Datos: {d.index[0].date()} → {d.index[-1].date()} "
          f"({len(d)} días) | último {d['close'].iloc[-1]:,.0f} | "
          f"ATH {d['ath'].iloc[-1]:,.0f} | caída {d['dd'].iloc[-1]*100:.1f}%")
    variantes = {
        "A) caídas + Mayer(2.0/2.8)": dict(),
        "B) caídas + trailing 30%": dict(mayer_venta=None, trail=0.30),
        "C) caídas + Mayer + trailing 30%": dict(trail=0.30),
        "D) niveles -20/-35/-50/-65 + Mayer": dict(niveles=(-0.20, -0.35, -0.50, -0.65)),
        "E) niveles -40/-50/-60 + Mayer": dict(niveles=(-0.40, -0.50, -0.60)),
        "F) caídas + Mayer(1.8/2.4)": dict(mayer_venta=(1.8, 2.4)),
        "G) caídas, SIN vender (solo acumular)": dict(mayer_venta=None),
    }
    for nombre, p in variantes.items():
        r, _ = evaluar(d, p)
        print(f"\n{nombre}\n  {r}")
