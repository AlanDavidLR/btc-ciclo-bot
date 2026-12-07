"""mercado.py — Datos públicos de Binance (sin clave de API).

Solo lectura: precio actual y velas diarias. Usa el espejo de datos públicos
y, si falla, el endpoint principal.
"""
import time

import pandas as pd
import requests

BASES = ("https://data-api.binance.vision", "https://api.binance.com")


def _get(ruta, params):
    ultimo = None
    for base in BASES:
        try:
            r = requests.get(base + ruta, params=params, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # probar el siguiente espejo
            ultimo = e
    raise RuntimeError(f"No se pudo consultar Binance: {ultimo}")


def precio_actual(simbolo="BTCUSDT"):
    """Último precio del símbolo."""
    return float(_get("/api/v3/ticker/price", {"symbol": simbolo})["price"])


def velas_diarias(simbolo="BTCUSDT", desde="2017-08-17", hasta=None):
    """Velas diarias CERRADAS entre `desde` y `hasta` (paginado de 1000 en 1000).

    Devuelve un DataFrame con índice de fecha y columnas open, high, low,
    close, volume.
    """
    ini = int(pd.Timestamp(desde).timestamp() * 1000)
    fin = int((pd.Timestamp(hasta) if hasta else pd.Timestamp.now()).timestamp() * 1000)
    filas = []
    while ini < fin:
        lote = _get("/api/v3/klines", {"symbol": simbolo, "interval": "1d",
                                       "startTime": ini, "endTime": fin, "limit": 1000})
        if not lote:
            break
        filas += lote
        ini = int(lote[-1][0]) + 1
        if len(lote) < 1000:
            break
        time.sleep(0.2)
    df = pd.DataFrame(filas, columns=["t", "open", "high", "low", "close", "volume",
                                      "cierre_t", "qv", "n", "tb", "tq", "x"])
    ahora = time.time() * 1000
    df = df[df["cierre_t"].astype(float) < ahora]  # descarta la vela en formación
    df.index = pd.to_datetime(df["t"], unit="ms")
    return df[["open", "high", "low", "close", "volume"]].astype(float)
