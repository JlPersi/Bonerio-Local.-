#!/usr/bin/env python3
"""Todas las series de la API de estadísticas del BCRA (v4.0, monetarias) para el Graficador.
- data/bcra/index.json: el catálogo [{id, n (descripción), c (categoría), u (unidad), p (periodicidad), f1 (último dato)}].
- data/bcra/<id>.json: {"d": [[fecha, valor], ...]} con toda la historia de la serie.
La primera vez baja la historia entera de cada serie (de a tandas: corta a los MAX_MIN minutos y sigue en la próxima corrida);
después, los últimos 60 días de las que se actualizaron (el BCRA corrige los últimos datos). Si la API falla, no pisa nada.
Para pruebas: BCRA_MOCK=/carpeta con catalogo.json y <id>.json (misma forma que la respuesta)."""
import json, os, sys, time, urllib.request, datetime as dt

BASE = "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias"
DIR = os.path.join(os.path.dirname(__file__), "..", "data", "bcra")
MAX_MIN = float(os.environ.get("MAX_MIN", "30"))
T0 = time.time()
today = dt.date.today()
os.makedirs(DIR, exist_ok=True)


def get(url, tries=3):
    if os.environ.get("BCRA_MOCK"):
        p = url.split("/monetarias")[1].split("?")[0].strip("/") or "catalogo"
        return json.load(open(os.path.join(os.environ["BCRA_MOCK"], p + ".json")))
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            err = e
            time.sleep(2 + 3 * k)
    raise err


def pick(o, *ks):
    for k in ks:
        if o.get(k) not in (None, ""):
            return o[k]
    return None


def catalog():
    out, off = [], 0
    while True:
        r = get(BASE + "?limit=1000&offset=%d" % off)
        res = r.get("results") or []
        new = [x for x in res if pick(x, "idVariable", "id") not in {y["id"] for y in out}]
        for x in new:
            out.append({"id": int(pick(x, "idVariable", "id")), "n": str(pick(x, "descripcion", "description") or "").strip(),
                        "c": str(pick(x, "categoria", "category") or "").strip(), "u": str(pick(x, "unidadExpresion", "unidad") or "").strip(),
                        "p": str(pick(x, "periodicidad") or "").strip(), "f1": str(pick(x, "ultFechaInformada", "fecha") or "")[:10]})
        cnt = (((r.get("metadata") or {}).get("resultset") or {}).get("count")) or 0
        off += len(res)
        if not new or not res or off >= cnt:
            break
    return out


def rows(i, desde, hasta):
    """[[fecha, valor]] de la serie entre las fechas, paginando (de a 3000)."""
    got, off, seen = [], 0, set()
    while True:
        r = get(BASE + "/%d?desde=%s&hasta=%s&limit=3000&offset=%d" % (i, desde, hasta, off))
        res = r.get("results") or []
        det = res[0].get("detalle", []) if res and isinstance(res[0], dict) and "detalle" in res[0] else res
        new = 0
        for x in det:
            f, v = str(x.get("fecha", ""))[:10], x.get("valor")
            if f and isinstance(v, (int, float)) and f not in seen:
                seen.add(f); got.append([f, v]); new += 1
        cnt = (((r.get("metadata") or {}).get("resultset") or {}).get("count")) or 0
        off += len(det)
        if not new or not det or off >= cnt:
            return got


def history(i):
    """Toda la historia, de a ventanas de 8 años (por si la API no pagina)."""
    acc = {}
    y = 1990
    while y <= today.year:
        a, b = dt.date(y, 1, 1), min(today, dt.date(y + 7, 12, 31))
        for f, v in rows(i, a.isoformat(), b.isoformat()):
            acc[f] = v
        y += 8
    return acc


try:
    CAT = catalog()
except Exception as e:
    print("catálogo no disponible:", e)
    sys.exit(0)
if not CAT:
    print("catálogo vacío")
    sys.exit(0)
# solo las series que sirven, agrupadas por tema (el catálogo trae más de mil: depósitos y préstamos de cada provincia y municipio, LEBAC que ya no existen, duplicados)
R = lambda a, b: list(range(a, b + 1))
GRUPOS = {
    "Inflación e índices": [27, 28, 29, 30, 31, 40],
    "Reservas y tipo de cambio": [1, 4, 5, 74, 76, 77] + R(78, 82),
    "Dinero y base monetaria": R(15, 19) + [25] + R(46, 55) + [58, 59, 109, 197] + R(152, 155) + [158, 196],
    "Depósitos": R(21, 24) + [91] + R(94, 97) + [104, 108],
    "Préstamos": [26] + R(110, 117) + [125],
    "Tasas": [7, 8, 11, 12, 13, 14, 35, 44, 45, 135, 138, 141, 144, 145, 146, 150, 151, 160, 162, 164],
}
NOMBRES = {104: "Depósitos del sector privado (en pesos)", 108: "Depósitos del sector privado (en dólares)", 125: "Préstamos en dólares al sector privado",
           91: "Depósitos en pesos de los sectores público y privado", 35: "Tasa de interés BADLAR de bancos privados (TEA)", 45: "Tasa de interés TAMAR de bancos privados (TEA)"}
GR = {i: g for g, ids in GRUPOS.items() for i in ids}
for x in CAT:
    if x["id"] in GR:
        x["c"] = GR[x["id"]]
        x["n"] = NOMBRES.get(x["id"], x["n"]).rstrip(". ")
CAT = [x for x in CAT if x["id"] in GR]
for f in os.listdir(DIR):  # las que quedaron afuera no se guardan
    if f.endswith(".json") and f != "index.json" and f[:-5].isdigit() and int(f[:-5]) not in GR:
        os.remove(os.path.join(DIR, f))
idxp = os.path.join(DIR, "index.json")
try:
    old = {x["id"]: x for x in json.load(open(idxp))}
except Exception:
    old = {}
done = pend = 0
for x in CAT:
    if (time.time() - T0) / 60 > MAX_MIN:
        x["f1"] = old.get(x["id"], {}).get("f1", "")  # quedó para la próxima corrida
        pend += 1
        continue
    p = os.path.join(DIR, "%d.json" % x["id"])
    try:
        cur = {f: v for f, v in json.load(open(p))["d"]}
    except Exception:
        cur = None
    try:
        if cur is None:
            new = history(x["id"])
        elif old.get(x["id"], {}).get("f1") == x["f1"] and x["f1"]:
            continue  # sin dato nuevo
        else:
            new = dict(cur)
            for f, v in rows(x["id"], (today - dt.timedelta(days=60)).isoformat(), today.isoformat()):
                new[f] = v
    except Exception as e:
        print(x["id"], x["n"][:60], "falló:", e)
        x["f1"] = old.get(x["id"], {}).get("f1", "")  # que la próxima corrida la vuelva a intentar
        continue
    if new and new != cur:
        with open(p, "w") as fh:
            json.dump({"d": sorted([f, v] for f, v in new.items())}, fh, separators=(",", ":"))
        done += 1
for x in CAT:  # en el catálogo, solo las series que tienen archivo
    x["ok"] = os.path.exists(os.path.join(DIR, "%d.json" % x["id"]))
CAT = [x for x in CAT if x.pop("ok")] if any(os.path.exists(os.path.join(DIR, "%d.json" % x["id"])) for x in CAT) else []
if CAT:
    with open(idxp, "w") as fh:
        json.dump(CAT, fh, ensure_ascii=False, separators=(",", ":"))
print("series:", len(CAT), "· actualizadas:", done, "· pendientes para la próxima corrida:", pend)
