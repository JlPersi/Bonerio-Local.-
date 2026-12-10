"""Monedas del mundo contra el dólar (Frankfurter: tipos de referencia del BCE y otros bancos centrales), diarias desde 2020: data/fx_mundo.json."""
import json, sys, urllib.request
u = "https://api.frankfurter.dev/v1/2020-01-01..?base=USD"
try:
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "bonerio"}), timeout=60))
except Exception as e:
    print("frankfurter", e); sys.exit(0)
R = j.get("rates") or {}
D = sorted(R)
cur = sorted({c for d in D for c in R[d]})
out = {"base": "USD", "fuente": "frankfurter.dev", "d": D, "r": {c: [R[d].get(c) for d in D] for c in cur}}
json.dump(out, open("data/fx_mundo.json", "w"), separators=(",", ":"))
print(len(D), D[-1] if D else None, cur)
