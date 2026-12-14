#!/usr/bin/env python3
"""Actualiza data/monetario.json con el M2 diario (millones de pesos) de las «Series principales» del BCRA (series.xlsm, hoja DEPOSITOS).
Es el denominador del ratio cobertura cambiaria / M2 (futuros de dólar + dollar linked). Se corre con el cierre diario; si falla no pisa nada.
Para pruebas: BCRA_XLSM=/ruta/a/series.xlsm.
"""
import json, os, sys, tempfile, urllib.request, datetime as dt

URL = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/series.xlsm"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "monetario.json")
DESDE = dt.datetime(2024, 1, 1)


def main():
    import openpyxl
    path = os.environ.get("BCRA_XLSM")
    if not path:
        fd, path = tempfile.mkstemp(suffix=".xlsm"); os.close(fd)
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
            f.write(r.read())
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["DEPOSITOS"]
    rows = ws.iter_rows(values_only=True)
    col = typ = None; m2 = {}
    for r in rows:
        if col is None:  # la fila de títulos: «M2(6) (expresado en Pesos)» y «Tipo de serie» (D = diaria)
            for i, x in enumerate(r):
                s = str(x or "").replace("\n", " ")
                if s.startswith("M2(") and col is None: col = i
                if s.startswith("Tipo") and "serie" in s: typ = i
            continue
        d = r[0]
        if not isinstance(d, dt.datetime) or d < DESDE: continue
        if typ is not None and r[typ] != "D": continue  # sin los promedios mensuales ni las variaciones
        v = r[col] if col < len(r) else None
        if isinstance(v, (int, float)) and v > 0: m2[d.date().isoformat()] = round(v, 1)
    otr = {}
    try:  # pasivos remunerados del BCRA, rubro «Otros (13)» de la hoja INSTRUMENTOS DEL BCRA: el proxy de lo que el BCRA toma (+) o presta (−) a los bancos por REPO y pases
        oc = None
        for r in wb["INSTRUMENTOS DEL BCRA"].iter_rows(values_only=True):
            if oc is None:
                for i, x in enumerate(r):
                    if str(x or "").replace("\n", " ").strip().startswith("Otros") and "(13)" in str(x): oc = i
                continue
            d = r[0]
            if not isinstance(d, dt.datetime) or d < DESDE or oc >= len(r): continue
            v = r[oc]
            if isinstance(v, (int, float)): otr[d.date().isoformat()] = round(v, 1)
    except Exception as e:
        print("monetario: sin «Otros» de los pasivos remunerados:", e)
    tm = {"PT": {}, "PM": {}, "CT": {}, "CM": {}}
    try:  # hoja TASAS DE MERCADO: pases entre terceros a 1 día (REPO interbancario, TNA y monto) y call total (TNA y monto)
        hc = {}
        for r in wb["TASAS DE MERCADO"].iter_rows(values_only=True):
            if not hc:
                for i, x in enumerate(r):
                    x = str(x or "").replace("\n", " ")
                    if x.startswith("Pases - Entre Terceros - 1 d"): hc["PT"] = i
                    elif x.startswith("Pases - Entre Terceros - Monto"): hc["PM"] = i
                    elif x.startswith("Call en Pesos") and "Total - Tasa" in x: hc["CT"] = i
                    elif x.startswith("Call en Pesos") and "Total - Monto" in x: hc["CM"] = i
                continue
            d = r[0]
            if not isinstance(d, dt.datetime) or d < DESDE: continue
            for k, i in hc.items():
                v = r[i] if i < len(r) else None
                if isinstance(v, (int, float)) and v > 0: tm[k][d.date().isoformat()] = round(v, 2)
    except Exception as e:
        print("monetario: sin pases entre terceros ni call:", e)
    if col is None or len(m2) < 100:
        print("monetario: no encontré el M2 (col %s, %d datos)" % (col, len(m2))); return 0
    try: old = json.load(open(OUT))
    except Exception: old = {}
    db = {"fuente": "BCRA, Series principales: M2 (hoja DEPOSITOS) pasivos remunerados, rubro Otros (hoja INSTRUMENTOS DEL BCRA), en millones de pesos; pases entre terceros a 1 día y call total (hoja TASAS DE MERCADO), TNA en % y montos en millones de pesos", "M2": dict(sorted(m2.items()))}
    db["OTR"] = dict(sorted(otr.items())) if len(otr) > 50 else old.get("OTR", {})
    for k, v in tm.items(): db[k] = dict(sorted(v.items())) if len(v) > 50 else old.get(k, {})
    if all(old.get(k) == db[k] for k in ["M2", "OTR"] + list(tm)): print("monetario: sin cambios"); return 0
    json.dump(db, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("monetario: %d días, último %s; Otros: %d días, último %s; pases entre terceros: %d días" % (len(m2), max(m2), len(db["OTR"]), max(db["OTR"]) if db["OTR"] else "-", len(db["PT"])))
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as e:
        print("monetario: error", e); sys.exit(0)
