"""
Prueba de conexión con la API de FonoBus.
Hace UNA consulta y reporta si respondió, cuánto tardó y con qué estado.
Útil para distinguir si el problema es la app, tu red, o el servidor de FonoBus.

Uso:
    export FONOBUS_TOKEN="eyJ..."   (en PowerShell: $env:FONOBUS_TOKEN="eyJ...")
    python test_conexion.py
"""
import os
import socket
import time
from datetime import date

import requests
import urllib3.util.connection as _u3conn

_u3conn.allowed_gai_family = lambda: socket.AF_INET  # forzar IPv4

HOST = "fonobus.n1servers.com.ar"
URL = f"https://{HOST}/api/v2/servicios_futuro"


def check(nombre, fn):
    t0 = time.monotonic()
    try:
        ok, detalle = fn()
        ms = int((time.monotonic() - t0) * 1000)
        print(f"{'✅' if ok else '❌'} {nombre}: {detalle} ({ms} ms)")
        return ok
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        print(f"❌ {nombre}: {type(e).__name__} - {e} ({ms} ms)")
        return False


def dns():
    ip = socket.gethostbyname(HOST)
    return True, f"resuelve a {ip}"


def puerto():
    s = socket.create_connection((HOST, 443), timeout=10)
    s.close()
    return True, "puerto 443 abierto"


def api():
    token = os.environ.get("FONOBUS_TOKEN", "")
    if not token:
        return False, "falta FONOBUS_TOKEN (no puedo probar la API autenticada)"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    r = requests.get(URL, params={"date": date.today().isoformat(), "route": 80},
                     headers=headers, timeout=(10, 30))
    if r.status_code == 200:
        n = len(r.json().get("data", []))
        return True, f"HTTP 200, devolvió {n} servicios"
    if r.status_code in (401, 403):
        return False, f"HTTP {r.status_code}: el token venció o es inválido"
    return False, f"HTTP {r.status_code}"


def telegram(texto):
    tok = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        return
    try:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      data={"chat_id": chat, "text": texto}, timeout=(10, 30))
    except requests.RequestException:
        pass


if __name__ == "__main__":
    print(f"Prueba de conexión con FonoBus — {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    r1 = check("DNS           ", dns)
    r2 = check("Conexión TLS  ", puerto) if r1 else False
    r3 = check("API FonoBus   ", api) if r2 else False

    print()
    if r3:
        msg = "✅ FonoBus responde bien. Si la app igual falla, el problema es de la app, no del servidor."
    elif r2:
        msg = "⚠️ El servidor está accesible pero la API no respondió bien (token vencido o error del servidor)."
    elif r1:
        msg = "❌ Llego al dominio pero no abre la conexión: puede ser tu red/WiFi o FonoBus caído."
    else:
        msg = "❌ No resuelvo el dominio: problema de conexión a internet."
    print(msg)
    telegram(f"🔌 Prueba de conexión FonoBus\n{msg}")
