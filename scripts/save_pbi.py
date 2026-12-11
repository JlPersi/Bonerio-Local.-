"""PBI trimestral de Argentina (INDEC, por la API de series de datos.gob.ar): a precios corrientes y a precios de 2004, en millones de pesos: data/pbi.json."""
import json, sys, urllib.request
u = "https://apis.datos.gob.ar/series/api/series/?ids=4.4_OGP_2004_T_17,4.2_OGP_2004_T_17&format=json&limit=1000"
try:
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "bonerio"}), timeout=60))
except Exception as e:
    print("pbi", e); sys.exit(0)
d = [[r[0], r[1], r[2]] for r in j.get("data") or [] if r[1] is not None]
if len(d) < 40:
    print("pbi: pocos datos", len(d)); sys.exit(0)
json.dump({"fuente": "INDEC (datos.gob.ar)", "u": "millones de $", "cols": ["trimestre", "corriente", "constante 2004"], "d": d}, open("data/pbi.json", "w"), separators=(",", ":"))
print(len(d), d[-1])
