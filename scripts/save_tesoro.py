#!/usr/bin/env python3
"""Depósitos del Tesoro: data/tesoro.json.
- TN y NAC: depósitos en pesos en bancos de la Administración Central nacional (el Tesoro) y del sector público nacional, saldos a fin de mes en millones de pesos (BCRA, Boletín Estadístico, cuadro XVIII-1, perser_pub.xls).
- BP y BU: depósitos del Gobierno en el BCRA, en moneda nacional y en moneda extranjera (expresada en pesos), diarios en millones de pesos (BCRA, cuadro V, diar_bas.xls).
Se corre con el cierre diario; si algo falla, deja lo que había. Para pruebas: BCRA_PUB y BCRA_BAS con rutas locales."""
import json, os, sys, tempfile, urllib.request, datetime as dt

BASE = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "tesoro.json")


def bajar(nombre, env):
    p = os.environ.get(env)
    if p: return p
    fd, p = tempfile.mkstemp(suffix=".xls"); os.close(fd)
    req = urllib.request.Request(BASE + nombre, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r, open(p, "wb") as f:
        f.write(r.read())
    return p


def bancos(xlrd):
    sh = xlrd.open_workbook(bajar("perser_pub.xls", "BCRA_PUB")).sheet_by_name("Series")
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
        if isinstance(row[c15], float): tn[k] = round(row[c15] / 1000, 1)  # la planilla está en miles
        if isinstance(row[c14], float): nac[k] = round(row[c14] / 1000, 1)
    return {"TN": tn, "NAC": nac} if len(tn) > 100 else {}


def en_bcra(xlrd):
    wb = xlrd.open_workbook(bajar("diar_bas.xls", "BCRA_BAS")); sh = wb.sheet_by_name("Serie_diaria")
    cp = cu = None; bp = {}; bu = {}
    for i in range(sh.nrows):
        row = sh.row_values(i)
        if cp is None:
            if "bas42" in row and row[row.index("bas42") + 1] == "bas43": cp = row.index("bas42"); cu = cp + 1  # "bas43" también aparece antes, en otra columna
            continue
        d = row[0]
        if not isinstance(d, float) or d < 36000: continue
        k = dt.date(*xlrd.xldate_as_tuple(d, wb.datemode)[:3])
        if k < dt.date(2010, 1, 1): continue
        p, u = row[cp], row[cu]
        if isinstance(p, float) and isinstance(u, float) and (p or u): bp[k.isoformat()] = round(p, 1); bu[k.isoformat()] = round(u, 1)
    return {"BP": bp, "BU": bu} if len(bp) > 100 else {}


def main():
    import xlrd
    try: old = json.load(open(OUT))
    except Exception: old = {}
    db = {"fuente": "BCRA: TN y NAC, depósitos en pesos en bancos del Tesoro (Administración Central) y del sector público nacional, fin de mes (perser_pub.xls); BP y BU, depósitos del Gobierno en el BCRA en moneda nacional y extranjera expresada en pesos, diarios (diar_bas.xls). Millones de pesos."}
    for f in (bancos, en_bcra):
        try: db.update(f(xlrd))
        except Exception as e: print("tesoro:", f.__name__, e)
    for k in ("TN", "NAC", "BP", "BU"):
        if k not in db and k in old: db[k] = old[k]
    if all(old.get(k) == db.get(k) for k in ("TN", "NAC", "BP", "BU")): print("tesoro: sin cambios"); return 0
    json.dump(db, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("tesoro:", {k: (len(db[k]), max(db[k])) for k in ("TN", "NAC", "BP", "BU") if db.get(k)})
    return 0


if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as e:
        print("tesoro: error", e); sys.exit(0)
