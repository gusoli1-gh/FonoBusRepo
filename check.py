"""
Chequeo único de disponibilidad FonoBus (lo ejecuta GitHub Actions).
Recorridos desde Padua por Barcala (parada Barcala y José María Paz), cualquier destino.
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
# Recorridos que pasan por Barcala y José María Paz (Padua por Barcala): 80 = 9 de Julio/Corrientes/Bajo,
# 135 = 9 de Julio, 136 = Bajo Porteño.
RECORRIDOS = [int(x) for x in os.environ.get("RECORRIDOS", "80,135,136").split(",")]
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


def consultas():
    """Lista de (fecha, recorridos, desde, hasta). Si hay CONSULTAS (JSON) la usa; si no, el modo simple."""
    if os.environ.get("CONSULTAS"):
        out = []
        for c in json.loads(os.environ["CONSULTAS"]):
            for f in c["fechas"]:
                out.append((f, c["recorridos"], c["desde"], c["hasta"]))
        return out
    return [(fecha_objetivo(), RECORRIDOS, HORA_DESDE, HORA_HASTA)]


def main() -> int:
    headers = {
        "Authorization": f"Bearer {os.environ['FONOBUS_TOKEN']}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Accept-Language": "es-419,es;q=0.9",
    }
    ahora = datetime.now(ART).strftime("%Y-%m-%d %H:%M")
    servicios = []   # (fecha, hora, clave, libre, descripcion)
    for fecha, recs, desde, hasta in consultas():
        if f"{fecha} {hasta}" < ahora:
            continue   # esa franja ya pasó
        for rec in recs:
            r = requests.get(URL, params={"date": fecha, "route": rec}, headers=headers, timeout=30)
            if r.status_code in (401, 403):
                avisar(f"⚠️ FonoBus rechazó el token ({r.status_code}). Hay que capturar uno nuevo.")
                return 1
            if not r.ok:
                print(f"{fecha} recorrido {rec}: HTTP {r.status_code}, lo salteo")
                continue
            for s in r.json().get("data", []):
                h = s["hora"]
                hora = f"{h['hour']:02d}:{h['minute']:02d}"
                if desde <= hora <= hasta and f"{fecha} {hora}" >= ahora:
                    ram = s.get("ramal", {})
                    desc = f"{ram.get('origen', '?').title()} → {ram.get('destino', str(rec)).title()}"
                    servicios.append((fecha, hora, f"{fecha}:{s['id']}", bool(s.get("puedeReservar")), desc))
    servicios.sort()
    print(ahora, " ".join(f"{f[5:]} {h}{'✅' if p else '❌'}" for f, h, _, p, _ in servicios) or "(sin servicios en rango)")

    try:
        avisados = set(json.load(open(ESTADO)))
    except Exception:
        avisados = set()

    libres = [s for s in servicios if s[3]]
    nuevos = [s for s in libres if s[2] not in avisados]
    enviado = True
    if nuevos:
        dias = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
        lineas = "\n".join(
            f"• {dias[datetime.fromisoformat(f).weekday()]} {f[8:]}/{f[5:7]} {h} | {d}" for f, h, _, _, d in nuevos)
        # Telegram acepta hasta 4096 caracteres por mensaje: partimos en varios si hace falta.
        enviado = True
        bloque = ""
        for linea in lineas.split("\n"):
            if len(bloque) + len(linea) > 3500:
                enviado = avisar(f"🚌 FonoBus: ¡hay lugar!\n{bloque}") and enviado
                bloque = ""
            bloque += linea + "\n"
        if bloque:
            enviado = avisar(f"🚌 FonoBus: ¡hay lugar!\n{bloque}Reservá ya en la app.") and enviado

    guardar = {s[2] for s in libres} if enviado else {s[2] for s in libres} & avisados
    json.dump(sorted(guardar), open(ESTADO, "w"))
    return 0 if enviado else 1


if __name__ == "__main__":
    sys.exit(main())
