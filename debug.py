import os, socket, requests, json
import urllib3.util.connection as c
c.allowed_gai_family = lambda: socket.AF_INET
H={"Authorization":f"Bearer {os.environ['FONOBUS_TOKEN']}","Accept":"application/json"}
B="https://fonobus.n1servers.com.ar/api/v2"
# Descubrir paradas/recorridos para la vuelta desde Corrientes 316
for origin in ["CORRIENTES 316","AV CORRIENTES 316","CORRIENTES Y ALEM","CORRIENTES"]:
  for way in (2,1):
    r=requests.get(f"{B}/paradas",params={"origin":origin,"way":way},headers=H,timeout=30)
    try: d=r.json()
    except: d=r.text[:200]
    print(f"PARADAS origin='{origin}' way={way} -> {r.status_code} {json.dumps(d, ensure_ascii=False)[:600]}")
