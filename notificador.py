"""notificador.py — Avisos por Telegram (opcional).

Lee TELEGRAM_TOKEN y TELEGRAM_CHAT_ID del entorno. Si faltan, no hace nada.
Las credenciales NUNCA se guardan en el código ni en el repositorio.
"""
import os

import requests


def enviar(texto):
    token = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": texto}, timeout=15)
        return r.ok
    except requests.RequestException:
        return False
