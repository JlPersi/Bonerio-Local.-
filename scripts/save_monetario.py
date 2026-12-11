#!/usr/bin/env python3
"""Actualiza data/monetario.json con el M2 diario (millones de pesos) de las «Series principales» del BCRA (series.xlsm, hoja DEPOSITOS).
Es el denominador del ratio cobertura cambiaria / M2 (futuros de dólar + dollar linked). Se corre con el cierre diario; si falla no pisa nada.
Para pruebas: BCRA_XLSM=/ruta/a/series.xlsm.
"""
import json, os, sys, tempfile, urllib.request, datetime as dt

URL = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/series.xlsm"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "monetario.json")
PUB = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/perser_pub.xls"
DESDE = dt.datetime(2024, 1, 1)


def tesoro():
    """Depósitos en moneda nacional del sector público nacional en las entidades financieras, por fin de mes (miles de pesos en la planilla): per015 = Administración Central (el Tesoro), per014 = total nacional."""
    try:
        import xlrd
        path = os.environ.get("BCRA_PUB")
        if not path:
            fd, path = tempfile.mkstemp(suffix=".xls"); os.close(fd)
            req = urllib.request.Request(PUB, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
                f.write(r.read())
        sh = xlrd.open_workbook(path).sheet_by_name("Series")
        c15 = c14 = None; tn = {}; nac = {}
        for i in range(sh.nrows):
            row = sh.row_values(i)
            if c15 is None:
                if "per015" in row: c15, c14 = row.index("per015"), row.index("per014")
                continue
            ym = row[0]
            if not isinstance(ym, float): continue
            y, m = int(ym), int(round((ym - int(ym)) * 100))
            if not 1 <= m <= 12: continue
            k = "%04d-%02d" % (y, m)
            if isinstance(row[c15], float): tn[k] = round(row[c15] / 1000, 1)
            if isinstance(row[c14], float): nac[k] = round(row[c14] / 1000, 1)
        if len(tn) < 100: print("tesoro: pocos datos", len(tn)); return None
        print("tesoro: %d meses, último %s" % (len(tn), max(tn)))
        return {"TN": tn, "NAC": nac}
    except Exception as e:
        print("tesoro: error", e); return None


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
    if col is None or len(m2) < 100:
        print("monetario: no encontré el M2 (col %s, %d datos)" % (col, len(m2))); return 0
    try: old = json.load(open(OUT))
    except Exception: old = {}
    db = {"fuente": "BCRA, Series principales (hoja DEPOSITOS): M2 en millones de pesos. TN y NAC: depósitos en pesos en bancos de la Administración Central nacional (el Tesoro) y del sector público nacional, saldos a fin de mes en millones (perser_pub.xls, cuadro XVIII-1)", "M2": dict(sorted(m2.items()))}
    tn = tesoro()
    if tn: db.update(tn)
    elif old.get("TN"): db["TN"], db["NAC"] = old["TN"], old.get("NAC", {})
    if all(old.get(x) == db.get(x) for x in ("M2", "TN", "NAC")): print("monetario: sin cambios"); return 0
    json.dump(db, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("monetario: %d días, último %s" % (len(m2), max(m2)))
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as e:
        print("monetario: error", e); sys.exit(0)
