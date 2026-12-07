# btc-ciclo-bot

Bot en **Python** que simula (en **modo papel**, con dinero ficticio) una estrategia de ciclo sobre Bitcoin: **acumular por tramos cuando el precio cae mucho desde su máximo histórico y vender con un trailing stop cuando ya hay ganancia.** Incluye backtest con 9 años de datos, pruebas automáticas y avisos opcionales por Telegram.

> ⚠️ **No es asesoría financiera ni garantiza ganancias.** Es un proyecto de ingeniería para practicar diseño de software, backtesting y automatización. No opera con dinero real.

## Cómo funciona

```
cada 60 min:
  1. Lee el precio actual de BTC (API pública de Binance, sin claves)
  2. Actualiza el máximo histórico (ATH) y el pico de la posición
  3. Calcula la caída desde el ATH
  4. Si hay posición con ≥ +50% y el precio cae 30% desde su pico → VENDE todo
     Si la caída cruza -30 / -40 / -50 / -60% y ese tramo no se usó → COMPRA un tramo
  5. Guarda el estado y, si hubo operación, avisa por Telegram
```

La lógica de decisión (`decidir`) y de ejecución (`aplicar`) vive en [`ciclo.py`](ciclo.py) y es **la misma** que usa el backtest, para que el bot haga exactamente lo que se probó.

## Resultados del backtest (BTCUSDT, velas diarias 2017–2026)

Evaluado desde 93 fechas de inicio distintas, con ejecución en la apertura del día siguiente y comisión de 0.1% por operación:

| | Estrategia | Comprar y mantener |
|---|---:|---:|
| Retorno mediano | +175% | +64% |
| Peor caso | −26% | −61% |
| Gana a comprar y mantener | 86% de los inicios | |

### Limitaciones (importante)

- Solo hay ~2.5 ciclos de Bitcoin en la historia: **poca evidencia estadística**.
- El resultado es sensible al parámetro del trailing (con 25% la mediana baja a +67%): hay riesgo de sobreajuste.
- Toda la historia de BTC terminó recuperándose (sesgo de supervivencia).
- Un **stop-loss no ayudó** ([`backtest_ciclos_stop.py`](backtest_ciclos_stop.py)): no reduce la caída máxima y baja el retorno.
- La estrategia **no protege de caídas grandes**: puede quedar comprada mientras el precio sigue bajando.

## Cómo usarlo

```bash
pip install -r requirements.txt
python -m pytest -q tests              # 6 pruebas
python backtest_ciclos.py              # descarga datos y corre el backtest
python ejecutar.py --una-vez           # una revisión en modo papel
python ejecutar.py                     # bucle cada 60 min
```

Opcional, avisos por Telegram (las credenciales van en el entorno, nunca en el código):

```bash
export TELEGRAM_TOKEN="..."
export TELEGRAM_CHAT_ID="..."
```

Copia `config.ejemplo.json` como `config.json` para cambiar capital, niveles o trailing.

## Estructura

| Archivo | Qué hace |
|---|---|
| `ciclo.py` | Reglas de decisión/ejecución y bot en modo papel |
| `mercado.py` | Precio y velas de Binance (API pública, solo lectura) |
| `backtest_ciclos.py` | Backtest desde muchas fechas de inicio |
| `backtest_ciclos_stop.py` | Experimento: ¿ayuda un stop-loss? |
| `notificador.py` | Avisos por Telegram (opcional) |
| `ejecutar.py` | Bucle de ejecución |
| `tests/` | Pruebas automáticas de las reglas |

## Tecnologías

Python · pandas · numpy · requests · pytest · API REST de Binance · Telegram Bot API

## Autor

Alan David López Rojas — Ingeniero en Desarrollo de Software. Hecho con asistencia de IA; las decisiones de diseño y las pruebas fueron revisadas por el autor.

## Licencia

MIT
