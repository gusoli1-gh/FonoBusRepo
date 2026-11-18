"""
Muestra el saldo y los últimos movimientos de TU cuenta de FonoBus.
El uid se lee del propio token (no se escribe a mano), así siempre consulta tu cuenta.
Envía el resultado a Telegram si están las variables TELEGRAM_*.
"""
import base64
import json
import os
import socket
import requests
import urllib3.util.connection as _u3conn

_u3conn.allowed_gai_family = lambda: socket.AF_INET

BASE = "https://fonobus.n1servers.com.ar/api"


def uid_del_token(token):
    cuerpo = token.split(".")[1]
    cuerpo += "=" * (-len(cuerpo) % 4)
    return json.loads(base64.urlsafe_b64decode(cuerpo))["uid"]


def telegram(texto):
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if tok and chat:
        try:
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                          data={"chat_id": chat, "text": texto}, timeout=(10, 30))
        except requests.RequestException:
            pass


def main():
    token = os.environ["FONOBUS_TOKEN"]
    uid = uid_del_token(token)
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    r = requests.get(f"{BASE}/v1/movimientos/{uid}", headers=headers, timeout=(10, 30))
    r.raise_for_status()
    d = r.json()

    saldo = d.get("saldoEnFecha", "?")
    pend = d.get("cantidadDeTicketsPendientes", 0)
    movs = d.get("listadoMovimientosClientes", [])[:5]

    lineas = [f"💰 Saldo FonoBus: ${saldo}",
              f"🎫 Tickets pendientes: {pend}",
              "", "Últimos movimientos:"]
    for m in movs:
        lineas.append(f"• {m['fecha']} — {m['tipoMovimiento']} ${m['monto']}")
    texto = "\n".join(lineas)
    print(texto)
    telegram(texto)


if __name__ == "__main__":
    main()
