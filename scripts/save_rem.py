#!/usr/bin/env python3
"""Historia del REM del BCRA (relevamiento-expectativas-mercado-historico.xlsx) -> data/rem_hist.json: medianas por fecha de encuesta.
Para pruebas: BCRA_REM=/ruta/al/historico.xlsx."""
import datetime as dt, io, json, os, urllib.request
import openpyxl

URL = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/relevamiento-expectativas-mercado-historico.xlsx"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "rem_hist.json")
PRIN = {"Precios minoristas (IPC nivel general; INDEC): var. % i.a. : Próx. 12 meses": ("pi12", "REM: inflación esperada próximos 12 meses", "%"),
        "Precios minoristas (IPC nivel general; INDEC): var. % i.a. : Próx. 24 meses": ("pi24", "REM: inflación esperada a 12 meses dentro de 12 (próximos 24)", "%"),
        "Precios minoristas (IPC núcleo; INDEC): var. % i.a. : Próx. 12 meses": ("core12", "REM: inflación núcleo esperada próximos 12 meses", "%"),
        "Tasa de interés (TAMAR): TNA; %: Próx. 12 meses": ("tamar12", "REM: TAMAR esperada dentro de 12 meses (TNA)", "%"),
        "Tipo de cambio nominal: $/USD: Próx. 12 meses": ("tc12", "REM: dólar mayorista esperado dentro de 12 meses", "$/US$")}

def mo(d): return d.year * 12 + d.month - 1

def main():
    p = os.environ.get("BCRA_REM")
    raw = open(p, "rb").read() if p else urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    s, n = {}, {}
    R = list(wb["Indicadores Principales"].iter_rows(values_only=True)); F = R[1]
    for i, r in enumerate(R):
        k = PRIN.get(str(r[0] or "").strip())
        if not k or i + 1 >= len(R) or R[i + 1][0] != "Mediana": continue
        n[k[0]] = [k[1], k[2]]
        s[k[0]] = [[F[j].date().isoformat(), round(v, 3)] for j, v in enumerate(R[i + 1]) if j and isinstance(F[j], dt.datetime) and isinstance(v, (int, float))]
    m1, m2, f1 = {}, {}, {}  # IPC del mes en curso y del siguiente, dólar a fin del mes siguiente (base completa, mensual)
    for r in wb["Base de Datos Completa"].iter_rows(min_row=3, values_only=True):
        f, var, ref, per, med = r[0], str(r[1] or ""), str(r[2] or ""), r[3], r[4]
        if not isinstance(f, dt.datetime) or not isinstance(per, dt.datetime) or not isinstance(med, (int, float)): continue
        k = f.date().isoformat(); d = mo(per) - mo(f)
        if var == "Precios minoristas (IPC nivel general; INDEC)" and ref == "var. % mensual":
            if d == 0: m1[k] = med
            elif d == 1: m2[k] = med
        elif var == "Tipo de cambio nominal" and ref == "$/USD" and d == 1: f1[k] = med
    for key, D, nm, u in (("pim0", m1, "REM: inflación esperada del mes de la encuesta", "% mensual"), ("pim1", m2, "REM: inflación esperada del mes siguiente", "% mensual"), ("tc1", f1, "REM: dólar mayorista esperado a fin del mes siguiente", "$/US$")):
        if len(D) > 10: s[key] = [[k, round(D[k], 3)] for k in sorted(D)]; n[key] = [nm, u]
    if len(s.get("pi12", [])) < 20: print("rem: no encontré las series (%s)" % list(s)); return 0
    db = {"fuente": "BCRA, Relevamiento de Expectativas de Mercado (histórico), medianas por fecha de encuesta", "n": n, "s": s}
    try: old = json.load(open(OUT))
    except Exception: old = {}
    if old.get("s") == s: print("rem: sin cambios"); return 0
    json.dump(db, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("rem: %s" % ", ".join("%s %d (%s)" % (k, len(v), v[-1]) for k, v in s.items())); return 0

if __name__ == "__main__":
    raise SystemExit(main())
