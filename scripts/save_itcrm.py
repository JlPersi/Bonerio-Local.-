#!/usr/bin/env python3
"""Tipo de cambio real multilateral (ITCRM) y bilaterales del BCRA (ITCRMSerie.xlsx, hoja diaria) -> data/itcrm.json.
Para pruebas: BCRA_ITCRM=/ruta/a/ITCRMSerie.xlsx."""
import datetime as dt, io, json, os, urllib.request
import openpyxl

URL = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/ITCRMSerie.xlsx"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "itcrm.json")
COLS = {"ITCRM": ("m", "Tipo de cambio real multilateral (ITCRM)"), "Brasil": ("br", "Tipo de cambio real bilateral con Brasil"),
        "Estados Unidos": ("us", "Tipo de cambio real bilateral con EE.UU."), "China": ("cn", "Tipo de cambio real bilateral con China"),
        "Zona Euro": ("eu", "Tipo de cambio real bilateral con la zona euro")}

def main():
    p = os.environ.get("BCRA_ITCRM")
    raw = open(p, "rb").read() if p else urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
    ws = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)["ITCRM y bilaterales"]
    hc, s = {}, {}
    for r in ws.iter_rows(values_only=True):
        if not hc:
            if r and str(r[0] or "").strip() == "Período":
                for i, x in enumerate(r):
                    x = str(x or "").strip(); x = "ITCRM" if x == "ITCRM" else x.replace("ITCRB ", "")
                    if x in COLS: hc[COLS[x][0]] = i
            continue
        d = r[0]
        if not isinstance(d, dt.datetime) or d.year < 2010 or d.weekday() > 4: continue
        for k, i in hc.items():
            v = r[i] if i < len(r) else None
            if isinstance(v, (int, float)): s.setdefault(k, []).append([d.date().isoformat(), round(v, 3)])
    if len(s.get("m", [])) < 1000: print("itcrm: no encontré la serie (%s)" % list(hc)); return 0
    db = {"fuente": "BCRA, Índice de tipo de cambio real multilateral (ITCRMSerie.xlsx), base 17-12-15=100, diario", "n": {v[0]: v[1] for v in COLS.values()}, "s": s}
    try: old = json.load(open(OUT))
    except Exception: old = {}
    if old.get("s") == s: print("itcrm: sin cambios"); return 0
    json.dump(db, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("itcrm: %d días, último %s %s" % (len(s["m"]), s["m"][-1][0], s["m"][-1][1])); return 0

if __name__ == "__main__":
    raise SystemExit(main())
