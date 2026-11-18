"""
Chequeo único de disponibilidad FonoBus (lo ejecuta GitHub Actions).
Recorrido 80: PADUA POR BARCALA -> 9 DE JULIO / CORRIENTES / BAJO.
Avisa por Telegram cuando un servicio entre HORA_DESDE y HORA_HASTA tiene puedeReservar=true.
Tokens: secrets FONOBUS_TOKEN, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests
import socket
import urllib3.util.connection as _u3conn

# Los runners de GitHub a veces no llegan a Telegram por IPv6: forzamos IPv4.
_u3conn.allowed_gai_family = lambda: socket.AF_INET

URL = "https://fonobus.n1servers.com.ar/api/v2/servicios_futuro"
RECORRIDO = int(os.environ.get("RECORRIDO", "80"))
HORA_DESDE = os.environ.get("HORA_DESDE", "06:00")
HORA_HASTA = os.environ.get("HORA_HASTA", "07:00")
ESTADO = "estado.json"   # ids ya avisados (persistido con actions/cache)

ART = timezone(timedelta(hours=-3))


def fecha_objetivo() -> str:
    ahora = datetime.now(ART)
    # Antes de las 7 de la mañana miramos los servicios de hoy; después, los de mañana.
    dia = ahora.date() if ahora.hour < 7 else ahora.date() + timedelta(days=1)
    return os.environ.get("FECHA") or dia.isoformat()


def avisar(texto: str) -> bool:
    """Manda el mensaje por Telegram. Reintenta 3 veces; devuelve True si salió."""
    for intento in range(1, 4):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
                data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": texto},
                timeout=(10, 40),
            )
            print(f"Telegram intento {intento}: {r.status_code} {r.text[:200]}")
            if r.ok:
                return True
        except requests.RequestException as e:
            print(f"Telegram intento {intento} falló: {e}")
        time.sleep(5 * intento)
    return False


def main() -> int:
    fecha = fecha_objetivo()
    headers = {
        "Authorization": f"Bearer {os.environ['FONOBUS_TOKEN']}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Accept-Language": "es-419,es;q=0.9",
    }
    r = requests.get(URL, params={"date": fecha, "route": RECORRIDO}, headers=headers, timeout=20)
    if r.status_code in (401, 403):
        avisar(f"⚠️ FonoBus rechazó el token ({r.status_code}). Hay que capturar uno nuevo.")
        return 1
    r.raise_for_status()

    servicios = []
    for s in r.json().get("data", []):
        h = s["hora"]
        hora = f"{h['hour']:02d}:{h['minute']:02d}"
        if HORA_DESDE <= hora <= HORA_HASTA:
            servicios.append((hora, s["id"], bool(s.get("puedeReservar")), s.get("ramal", {}).get("destino", "")))
    servicios.sort()
    print(fecha, " ".join(f"{h}{'✅' if p else '❌'}" for h, _, p, _ in servicios) or "(sin servicios en rango)")

    try:
        avisados = set(json.load(open(ESTADO)))
    except Exception:
        avisados = set()

    libres = [s for s in servicios if s[2]]
    nuevos = [s for s in libres if s[1] not in avisados]
    enviado = True
    if nuevos:
        lineas = "\n".join(f"• {h}" for h, _, _, _ in nuevos)
        enviado = avisar(f"🚌 FonoBus: ¡hay lugar! ({fecha})\nPadua → {nuevos[0][3]}\n{lineas}\nReservá ya en la app.")

    # Guardamos los que siguen libres y ya fueron avisados (si el aviso falló, se reintenta en la próxima corrida).
    # Si un servicio se llena y se libera de nuevo, vuelve a avisar.
    guardar = {s[1] for s in libres} if enviado else {s[1] for s in libres} & avisados
    json.dump(sorted(guardar), open(ESTADO, "w"))
    return 0 if enviado else 1


if __name__ == "__main__":
    sys.exit(main())
