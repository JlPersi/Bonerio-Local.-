"""Spreads (OAS) de los índices ICE BofA desde FRED, para comparar las ONs con sus pares internacionales.

Escribe data/fred_spreads.json: {"generado": ..., "s": {id: {fecha: pb}}}. Usa el CSV público de FRED (sin clave);
si hay FRED_API_KEY en el entorno, usa la API. Si una serie falla, conserva lo que ya había.
"""
import csv, io, json, os, sys, urllib.request, datetime

DIR = os.path.join(os.path.dirname(__file__), "..", "data")
OUT = os.path.join(DIR, "fred_spreads.json")
SERIES = ["BAMLEMHBHYCRPIOAS", "BAMLH0A2HYB", "BAMLEMRLCRPILAOAS", "BAMLH0A3HYC", "BAMLEMPBPUBSICRPIOAS",
          "BAMLC0A0CM", "BAMLH0A0HYM2", "BAMLH0A1HYBB", "BAMLEMCBPIOAS", "BAMLEMIBHGCRPIOAS"]  # el último: emisores del sector público de emergentes (cuasi soberanos), proxy del riesgo soberano de los pares
# macro de EEUU para el graficador: data/fred/<id>.json = {"d": [[fecha, valor]]}, en las unidades de FRED (las diarias desde 2000)
MACRO = ["CPIAUCSL", "CPILFESL", "PCEPILFE", "DFF", "DGS3MO", "DGS5", "DGS30", "T10Y2Y", "T10YIE", "T5YIE", "T5YIFR", "DFII10", "UNRATE", "PAYEMS",
         "A191RL1Q225SBEA", "INDPRO", "UMCSENT", "WALCL", "M2SL", "DTWEXBGS", "SP500", "NASDAQCOM", "VIXCLS", "DCOILWTICO", "DCOILBRENTEU", "MORTGAGE30US",
         # índices de bonos ICE BofA, total return (para la frontera eficiente del graficador): grado de inversión y high yield por calificación y plazo, emergentes
         "BAMLCC0A0CMTRIV", "BAMLCC0A1AAATRIV", "BAMLCC0A2AATRIV", "BAMLCC0A3ATRIV", "BAMLCC0A4BBBTRIV", "BAMLCC1A013YTRIV", "BAMLCC2A035YTRIV", "BAMLCC3A057YTRIV", "BAMLCC4A0710YTRIV", "BAMLCC7A01015YTRIV", "BAMLCC8A015PYTRIV",
         "BAMLHYH0A0HYM2TRIV", "BAMLHYH0A1BBTRIV", "BAMLHYH0A2BTRIV", "BAMLHYH0A3CMTRIV", "BAMLEMCBPITRIV", "BAMLEMIBHGCRPITRIV", "BAMLEMHBHYCRPITRIV", "BAMLEMRLCRPILATRIV",
         # rendimiento efectivo (yield, %) de los índices corporativos: para comparar la TIR de una ON
         "BAMLEMRLCRPILAEY", "BAMLEMCBPIEY", "BAMLEMIBHGCRPIEY", "BAMLEMHBHYCRPIEY", "BAMLC0A0CMEY", "BAMLC0A4CBBBEY", "BAMLH0A0HYM2EY", "BAMLH0A1HYBBEY", "BAMLH0A2HYBEY"]
MDIR = os.path.join(DIR, "fred")


MUERTO = [0]


def get(url, tries=3):
    err = None
    if MUERTO[0] >= 3:  # tres series seguidas sin respuesta: FRED está bloqueando, no tiene sentido esperar las demás
        raise RuntimeError("FRED no responde, salteada")
    for k in range(tries):  # FRED a veces no contesta a los runners de GitHub: reintenta con headers de navegador
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36", "Accept": "text/csv,application/json,*/*", "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=40) as r:
                MUERTO[0] = 0
                return r.read().decode("utf-8")
        except Exception as e:
            err = e
    MUERTO[0] += 1
    raise err


def serie(sid, desde=None, k=100):
    key = os.environ.get("FRED_API_KEY")
    out = {}
    if key:
        j = json.loads(get("https://api.stlouisfed.org/fred/series/observations?series_id=%s&api_key=%s&file_type=json%s" % (sid, key, "&observation_start=" + desde if desde else "")))
        for o in j.get("observations", []):
            if o["value"] not in (".", ""):
                out[o["date"]] = round(float(o["value"]) * k, 4)
    else:
        rows = list(csv.reader(io.StringIO(get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + sid + ("&cosd=" + desde if desde else "")))))
        for r in rows[1:]:
            if len(r) >= 2 and r[1] not in (".", ""):
                out[r[0]] = round(float(r[1]) * k, 4)
    return out


def main():
    try:
        prev = json.load(open(OUT))
    except Exception:
        prev = {"s": {}}
    s = prev.get("s", {})
    ok = 0
    for sid in SERIES:
        try:
            old = s.get(sid, {})
            v = serie(sid, (datetime.date.today() - datetime.timedelta(days=120)).isoformat() if len(old) > 500 else None)  # con historia, solo los últimos meses (menos para bajar)
            if len(v) > (20 if len(old) > 500 else 50):
                s[sid] = {**s.get(sid, {}), **v}
                ok += 1
                print(sid, len(v), "datos, último", max(v))
        except Exception as e:
            print("falló", sid, e, file=sys.stderr)
    os.makedirs(MDIR, exist_ok=True)
    for sid in MACRO:
        f = os.path.join(MDIR, sid + ".json")
        try:
            old = dict(map(tuple, json.load(open(f))["d"]))
        except Exception:
            old = {}
        try:
            v = serie(sid, (datetime.date.today() - datetime.timedelta(days=400)).isoformat() if len(old) > 40 else "2000-01-01", 1)
            if v:
                old.update(v)
                json.dump({"d": sorted([d, x] for d, x in old.items())}, open(f, "w"), separators=(",", ":"))
                ok += 1
                print(sid, len(v), "datos, último", max(v))
        except Exception as e:
            print("falló", sid, e, file=sys.stderr)
    if not ok:
        sys.exit("FRED no respondió")
    json.dump({"generado": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "s": s}, open(OUT, "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
