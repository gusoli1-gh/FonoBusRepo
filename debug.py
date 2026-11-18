import json, os, socket, requests
import urllib3.util.connection as c
c.allowed_gai_family = lambda: socket.AF_INET
H = {"Authorization": f"Bearer {os.environ['FONOBUS_TOKEN']}", "Accept": "application/json"}
B = "https://fonobus.n1servers.com.ar/api/v2"
r = requests.get(f"{B}/paradas", params={"origin": "BARCALA Y JOSE MARIA PAZ", "way": 1}, headers=H, timeout=30)
print("PARADAS", r.status_code)
print(json.dumps(r.json(), ensure_ascii=False)[:4000])
