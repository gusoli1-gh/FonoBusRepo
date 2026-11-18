import os, socket, requests
import urllib3.util.connection as c
c.allowed_gai_family = lambda: socket.AF_INET
H = {"Authorization": f"Bearer {os.environ['FONOBUS_TOKEN']}", "Accept": "application/json"}
B = "https://fonobus.n1servers.com.ar/api/v2"
for rec in (80, 135, 136, 111):
    r = requests.get(f"{B}/servicios_futuro", params={"date": "2026-11-18", "route": rec}, headers=H, timeout=30)
    d = r.json().get("data", [])
    dest = d[0]["ramal"]["origen"] + " -> " + d[0]["ramal"]["destino"] if d else "-"
    hs = sorted((f"{s['hora']['hour']:02d}:{s['hora']['minute']:02d}", s["puedeReservar"]) for s in d)
    print(f"REC {rec} {r.status_code} {dest} | " + " ".join(f"{h}{'OK' if p else 'x'}" for h, p in hs if "06:00" <= h <= "07:30"))
