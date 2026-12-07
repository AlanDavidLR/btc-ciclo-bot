#!/usr/bin/env python3
"""
ciclo.py — Bot de CICLO: acumula BTC por tramos cuando el precio cae mucho
desde su máximo histórico (ATH) y vende cuando, ya con ganancia, el precio
retrocede desde su pico (trailing).

Reglas (validadas en backtest_ciclos.py, 2017-2026, 93 fechas de inicio):
  ENTRADA : el capital se reparte en N tramos iguales, uno por cada nivel de
            caída desde el ATH (por defecto -30%, -40%, -50%, -60%). Cada nivel
            se usa UNA vez por ciclo.
  SALIDA  : si el valor de la posición ya es >= +50% sobre el coste y el precio
            cae 30% desde el pico alcanzado, vende todo y re-arma los niveles.

Modo PAPEL (único modo): dinero ficticio, estado en estado_papel.json.
La lógica de decisión (`decidir`) y de ejecución (`aplicar`) es la MISMA que usa
backtest_ciclos.py, para que el bot haga exactamente lo que se probó.
"""
import json
import os
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVO = os.path.join(HERE, "estado_papel.json")

FEE = 0.001  # 0.1% por operación (taker spot)
NIVELES = (-0.30, -0.40, -0.50, -0.60)


# --------------------------------------------------------------------------
# Lógica pura (compartida con backtest_ciclos.py)
# --------------------------------------------------------------------------
def estado_nuevo(capital):
    """Estado inicial: todo el capital en efectivo, sin posición."""
    return {"efectivo": float(capital), "qty": 0.0, "coste": 0.0,
            "pico": 0.0, "usados": [], "m_half": False,
            "capital_inicial": float(capital)}


def decidir(est, dd, precio, niveles=NIVELES, trail=0.30, ganancia_min=0.5,
            mayer=None, mayer_venta=None):
    """Decide qué hacer con el precio actual. No modifica nada salvo el pico.

    dd     : caída actual desde el ATH (negativa, p.ej. -0.45).
    Devuelve ("sell", fraccion) | ("buy", [indices_de_nivel]) | None.
    """
    if est["qty"] > 0:
        est["pico"] = max(est["pico"], precio)
        if mayer_venta and mayer is not None:
            if mayer >= mayer_venta[1]:
                return ("sell", 1.0)
            if mayer >= mayer_venta[0] and not est["m_half"]:
                return ("sell", 0.5)
        if (trail is not None and est["coste"] > 0
                and est["qty"] * precio >= (1 + ganancia_min) * est["coste"]
                and precio <= est["pico"] * (1 - trail)):
            return ("sell", 1.0)
    nuevos = [k for k, nv in enumerate(niveles)
              if k not in est["usados"] and dd <= nv]
    if nuevos and est["efectivo"] > 1:
        return ("buy", nuevos)
    return None


def aplicar(est, orden, px, niveles=NIVELES, fee=FEE):
    """Ejecuta `orden` al precio `px` sobre `est` (lo modifica).
    Devuelve el nº de operaciones realizadas (0 si no se hizo nada)."""
    tipo, x = orden
    tramo = est["capital_inicial"] / len(niveles)
    ops = 0
    if tipo == "buy":
        for k in x:
            if est["efectivo"] <= 1:
                break
            gasto = min(tramo, est["efectivo"])
            est["qty"] += gasto * (1 - fee) / px
            est["coste"] += gasto
            est["efectivo"] -= gasto
            est["pico"] = max(est["pico"], px)
            est["usados"].append(k)
            ops += 1
    elif tipo == "sell" and est["qty"] > 0:
        v = est["qty"] * x
        est["efectivo"] += v * px * (1 - fee)
        est["coste"] *= (1 - x)
        est["qty"] -= v
        if x < 1.0:
            est["m_half"] = True
        ops = 1
        if est["qty"] <= 1e-12:  # ciclo cerrado: se re-arman los niveles
            est.update(qty=0.0, coste=0.0, pico=0.0, usados=[], m_half=False)
    return ops


# --------------------------------------------------------------------------
# Bot en vivo (papel)
# --------------------------------------------------------------------------
def _cfg(config, clave, default):
    v = config.get(clave) if config else None
    return default if v is None else v


def _cargar(config):
    if os.path.exists(ARCHIVO):
        try:
            with open(ARCHIVO) as f:
                return json.load(f)
        except Exception:
            pass
    d = estado_nuevo(float(_cfg(config, "ciclo_capital_usdt", 1000.0)))
    d.update(ath=0.0, operaciones=[],
             inicio=datetime.now().isoformat(timespec="seconds"))
    return d


def _guardar(d):
    tmp = ARCHIVO + ".tmp"  # escritura atómica: tolera cortes abruptos
    with open(tmp, "w") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    os.replace(tmp, ARCHIVO)


def _ath_historico(simbolo, actual):
    """Máximo histórico de cierre (solo se descarga la 1ª vez; luego el
    estado lo mantiene al día con cada precio visto)."""
    import mercado
    return max(float(mercado.velas_diarias(simbolo)["close"].max()), actual)


def _precio(simbolo):
    import mercado
    return mercado.precio_actual(simbolo)


def procesar_ciclo(config):
    """Un ciclo del bot (cada ~60 min). Devuelve eventos [{tipo, texto}]
    solo cuando compra o vende; si no hay nada que hacer, devuelve []."""
    if not _cfg(config, "ciclo_bot_activo", False):
        return []
    simbolo = str(_cfg(config, "ciclo_bot_simbolo", "BTCUSDT"))
    d = _cargar(config)
    try:
        precio = _precio(simbolo)
        if not d.get("ath"):
            d["ath"] = _ath_historico(simbolo, precio)
    except Exception:
        return []  # sin datos: no operar; se reintenta el próximo ciclo
    d["ath"] = max(float(d["ath"]), precio)
    dd = precio / d["ath"] - 1.0

    niveles = tuple(float(x) for x in _cfg(config, "ciclo_niveles", NIVELES))
    orden = decidir(d, dd, precio, niveles=niveles,
                    trail=float(_cfg(config, "ciclo_trailing", 0.30)),
                    ganancia_min=float(_cfg(config, "ciclo_ganancia_min", 0.5)))
    d["ultimo_precio"] = precio
    d["ultima_revision"] = datetime.now().isoformat(timespec="seconds")
    eventos = []
    if orden:
        antes = dict(d)
        n = aplicar(d, orden, precio, niveles=niveles)
        if n:
            ahora = datetime.now().isoformat(timespec="seconds")
            if orden[0] == "buy":
                gastado = antes["efectivo"] - d["efectivo"]
                txt = (f"🟢 CICLO (papel): COMPRÉ {n} tramo(s) de BTC a "
                       f"{precio:,.0f} (caída {abs(dd)*100:.0f}% desde el máximo "
                       f"{d['ath']:,.0f}). Gasté {gastado:.2f} USDT; "
                       f"precio medio {d['coste']*(1-FEE)/d['qty']:,.0f}.")
            else:
                ganancia = d["efectivo"] / d["capital_inicial"] - 1
                txt = (f"🔴 CICLO (papel): VENDÍ la posición a {precio:,.0f} "
                       f"(cayó {float(_cfg(config, 'ciclo_trailing', 0.30))*100:.0f}% "
                       f"desde su pico con ganancia). Resultado del ciclo: "
                       f"{ganancia*100:+.1f}% sobre el capital. "
                       f"Si fuera dinero real: vende ahora.")
            d["operaciones"].append({"fecha": ahora, "tipo": orden[0],
                                     "precio": round(precio, 2),
                                     "dd": round(dd, 4), "texto": txt})
            eventos.append({"tipo": orden[0], "texto": txt})
    _guardar(d)
    return eventos


def texto(config=None):
    """Resumen legible del bot (para el comando /ciclo de Telegram)."""
    d = _cargar(config)
    precio = float(d.get("ultimo_precio") or 0)
    valor = d["efectivo"] + d["qty"] * precio
    cap = d["capital_inicial"]
    lineas = ["🔄 BOT DE CICLO BTC (PAPEL, dinero ficticio):",
              f"   💰 Valor: {valor:.2f} USDT (capital {cap:.0f} → "
              f"{(valor/cap-1)*100:+.1f}%)"]
    if d["qty"] > 0:
        pm = d["coste"] * (1 - FEE) / d["qty"]
        lineas.append(f"   📈 BTC: {d['qty']:.6f} @ precio medio {pm:,.0f} · "
                      f"tramos usados {len(d['usados'])}/{len(NIVELES)}")
        lineas.append(f"   🔝 Pico: {d['pico']:,.0f} (vende si cae 30% con "
                      f"+50% de ganancia)")
    else:
        lineas.append("   ⏳ Sin posición: esperando una caída desde el máximo.")
    if precio and d.get("ath"):
        lineas.append(f"   📉 Precio {precio:,.0f} · caída desde el máximo "
                      f"{(precio/d['ath']-1)*100:.1f}% (máx {d['ath']:,.0f})")
    lineas.append(f"   🗓 Operaciones: {len(d['operaciones'])}")
    return "\n".join(lineas)
