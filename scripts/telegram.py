"""Envía los titulares principales de la edición del día a un chat de Telegram.

Necesita dos secretos de GitHub: TELEGRAM_BOT_TOKEN (la clave que da @BotFather)
y TELEGRAM_CHAT_ID (el id del grupo). Si falta alguno, no hace nada.

Envía una sola vez por día: anota la fecha enviada en .telegram-enviado, que el
workflow guarda en el repositorio. Así las ejecuciones de respaldo no repiten el
mensaje en el grupo.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape, unescape
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NOTICIAS = RAIZ / "site" / "data" / "noticias.json"
MARCA = RAIZ / ".telegram-enviado"
PORTAL = "https://elparce800.github.io/GM-NOTICIAS/"
TITULARES = 10
LIMA = timezone(timedelta(hours=-5))
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


DIAS = "lunes martes miércoles jueves viernes sábado domingo".split()
NUMEROS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
LIMITE = 4096  # caracteres por mensaje de Telegram


def visible(html):
    """Texto que cuenta para el límite de Telegram: sin etiquetas ni enlaces."""
    return unescape(re.sub(r"<[^>]+>", "", html))


def armar_mensaje(edicion, hoy):
    fecha = f"{DIAS[hoy.weekday()].capitalize()} {hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"
    cabecera = ["🗞️ <b>GM NOTICIAS</b>", f"📅 {fecha}", "", "🔥 <b>Lo más importante de hoy</b>", ""]
    pie = ["━━━━━━━━━━━━━━", f'👉 <a href="{PORTAL}">Ver todas las noticias en el portal</a>']

    bloques = []
    for numero, n in zip(NUMEROS, edicion["noticias"][:TITULARES]):
        enlace = n["enlaces"][0]
        medios = len(n["enlaces"])
        fuente = escape(enlace["medio"]) + (f" y {medios - 1} medio{'s' if medios > 2 else ''} más" if medios > 1 else "")
        bloques.append(
            f'{numero} <b><a href="{escape(enlace["url"])}">{escape(n["titulo"])}</a></b>\n'
            f"      📰 <i>{fuente}</i>\n"
        )
    while bloques and len(visible("\n".join(cabecera + bloques + pie))) > LIMITE:
        bloques.pop()
    return "\n".join(cabecera + bloques + pie)


def enviar(token, chat_id, texto):
    datos = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML",
        "link_preview_options": json.dumps({"is_disabled": True}),
    }).encode()
    pedido = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=datos)
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # no se imprime la URL: lleva la clave del bot
        try:
            detalle = json.load(e).get("description", "")
        except ValueError:
            detalle = ""
        sys.exit(f"Telegram rechazó el mensaje (HTTP {e.code}): {detalle}")


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram no configurado (faltan secretos); no se envía nada.")
        return

    hoy = datetime.now(LIMA).date()
    forzar = os.environ.get("TELEGRAM_FORZAR") == "true"  # prueba manual desde Actions
    if not forzar and MARCA.exists() and MARCA.read_text().strip() == hoy.isoformat():
        print("Los titulares de hoy ya se enviaron a Telegram.")
        return
    edicion = json.loads(NOTICIAS.read_text(encoding="utf-8"))
    if edicion["actualizado"][:10] != hoy.isoformat():
        print("La edición de hoy todavía no existe; no se envía nada.")
        return

    enviar(token, chat_id, armar_mensaje(edicion, hoy))
    MARCA.write_text(hoy.isoformat() + "\n")
    print("Titulares enviados a Telegram.")


if __name__ == "__main__":
    main()
