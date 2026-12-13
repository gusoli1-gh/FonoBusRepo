"""Lista los recorridos de FonoBus para una fecha (para descubrir ramales)."""
import os, json, socket, requests
import urllib3.util.connection as c
c.allowed_gai_family = lambda: socket.AF_INET
URL = "https://fonobus.n1servers.com.ar/api/v2/servicios_futuro"
H = {"Authorization": f"Bearer {os.environ['FONOBUS_TOKEN']}", "Accept": "application/json"}
fecha = os.environ.get("FECHA", "2026-12-14")
primero = True
RECS = [int(x) for x in os.environ["RECORRIDOS"].split(",")] if os.environ.get("RECORRIDOS") else range(1, 301)
for rec in RECS:
    try:
        r = requests.get(URL, params={"date": fecha, "route": rec}, headers=H, timeout=20)
    except Exception as e:
        print(rec, "ERR", e); continue
    if not r.ok:
        continue
    data = r.json().get("data", [])
    if not data:
        continue
    if primero:
        print("EJEMPLO:", json.dumps(data[0], ensure_ascii=False)[:3000]); primero = False
    hs = []
    for s in data:
        h = s["hora"]; hs.append(f"{h['hour']:02d}:{h['minute']:02d}{'✅' if s.get('puedeReservar') else '❌'}")
    ram = data[0].get("ramal", {})
    print(f"REC {rec} | {json.dumps(ram, ensure_ascii=False)[:400]} | {' '.join(sorted(hs))}")
