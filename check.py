"""
Chequeo único de disponibilidad FonoBus (lo ejecuta GitHub Actions).
Recorrido 80: PADUA POR BARCALA -> 9 DE JULIO / CORRIENTES / BAJO.
Avisa por Telegram cuando un servicio entre HORA_DESDE y HORA_HASTA tiene puedeReservar=true.
Tokens: secrets FONOBUS_TOKEN, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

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


def avisar(texto: str) -> None:
    r = requests.post(
        f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
        data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": texto},
        timeout=15,
    )
    print("Telegram:", r.status_code)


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
    if nuevos:
        lineas = "\n".join(f"• {h}" for h, _, _, _ in nuevos)
        avisar(f"🚌 FonoBus: ¡hay lugar! ({fecha})\nPadua → {nuevos[0][3]}\n{lineas}\nReservá ya en la app.")

    # Guardamos solo los que siguen libres: si se llenan y se liberan de nuevo, vuelve a avisar.
    json.dump(sorted(s[1] for s in libres), open(ESTADO, "w"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
