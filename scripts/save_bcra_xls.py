#!/usr/bin/env python3
"""Balance cambiario (anexo del Mercado de cambios) e Informe sobre bancos (indicadores y mora por línea) del BCRA -> data/bcra_xls.json.
Mensuales. Para pruebas: BCRA_BC=/ruta/anexo-balance.xlsx BCRA_IB=/ruta/informe-bancos-anexo.xlsx."""
import datetime as dt, io, json, os, urllib.request
import openpyxl

B = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "bcra_xls.json")
G1, G2, G3 = "Sector externo · Balance cambiario", "Bancos · Liquidez y solvencia", "Bancos · Mora"
# balance cambiario: código de la fila de códigos -> (clave, nombre, signo)
BC = {"bal002": ("cc", "Cuenta corriente cambiaria", 1), "bal003": ("expo", "Cobros de exportaciones de bienes", 1), "bal004": ("impo", "Pagos de importaciones de bienes", 1),
      "bal005": ("serv", "Servicios, neto", 1), "bal008": ("ip", "Ingreso primario (intereses y utilidades), neto", 1),
      "bal031": ("prest", "Préstamos financieros, títulos de deuda y líneas, neto", 1), "bal040": ("fae", "Compra neta de dólares del sector privado no financiero (billetes y transferencias)", -1),
      "bal042": ("faeb", "Compras brutas de dólares del sector privado no financiero", 1), "bal050": ("res", "Variación de reservas por transacciones del balance cambiario", 1),
      "viajes026": ("viaj", "Viajes, pasajes y tarjetas: resultado neto estimado", 1)}
IB = {"Indicadores": {"1.- Liquidez amplia": ("liqa", "Liquidez amplia del sistema financiero (% de depósitos)"), "3.- Liquidez": ("liq", "Liquidez del sistema financiero (% de depósitos)"),
                      "5.- Crédito al sector privado": ("cpriv", "Crédito al sector privado (% del activo)"), "4.- Crédito al sector público": ("cpub", "Crédito al sector público (% del activo)"),
                      "8b.- ROA (acumulado anual - Considera ajuste por inflación)": ("roa", "ROA del sistema financiero (acumulado anual)"), "9b.- ROE (acumulado anual - Considera ajuste por inflación)": ("roe", "ROE del sistema financiero (acumulado anual)"),
                      "11a.- Integración de capital": ("cap", "Integración de capital (% de activos ponderados por riesgo)")},
      "Calidad de Cartera (por líneas)": {"Cartera irregular total": ("mora", "Mora: cartera irregular del sector privado"), "Adelantos": ("m_adel", "Mora: adelantos"), "Documentos": ("m_doc", "Mora: documentos"),
                      "Con garantía hipotecaria": ("m_hip", "Mora: hipotecarios"), "Con garantía prendaria": ("m_pre", "Mora: prendarios"), "Personales": ("m_per", "Mora: préstamos personales"), "Tarjetas de crédito": ("m_tar", "Mora: tarjetas de crédito")}}

def wb(env, url):
    p = os.environ.get(env)
    raw = open(p, "rb").read() if p else urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
    return openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)

def main():
    s = {}
    try:
        W = wb("BCRA_BC", B + "anexo-estadistico-mercado-cambios-balance-cambiario.xlsx")
        for sh in ("Balance Cambiario", "Anexo tarjetas y viajes"):
            col = {}
            for r in W[sh].iter_rows(values_only=True):
                if not col:
                    for j, x in enumerate(r):
                        if str(x or "").strip() in BC: col[j] = BC[str(x).strip()]
                    continue
                if not r or not isinstance(r[0], dt.datetime): continue
                for j, (k, n, sg) in col.items():
                    v = r[j] if j < len(r) else None
                    if isinstance(v, (int, float)): s.setdefault(k, {"n": n, "g": G1, "u": "US$ M", "d": []})["d"].append([r[0].date().isoformat()[:8] + "01", round(v * sg, 2)])
    except Exception as e: print("bcra_xls: sin balance cambiario:", e)
    try:
        W = wb("BCRA_IB", B + "informe-bancos-anexo.xlsx")
        for sh, M in IB.items():
            D = list(W[sh].iter_rows(values_only=True)); hd = None
            for r in D[:40]:  # solo el primer bloque (sistema financiero)
                if r and any(isinstance(x, dt.datetime) for x in r[1:]): hd = r; continue
                lab = str(r[0] or "").strip() if r else ""
                if hd is None or lab not in M or M[lab][0] in s: continue
                k, n = M[lab]; pts = [[hd[j].date().isoformat()[:8] + "01", round(v, 3)] for j, v in enumerate(r) if j and j < len(hd) and isinstance(hd[j], dt.datetime) and isinstance(v, (int, float))]
                if len(pts) > 12: s[k] = {"n": n, "g": G3 if k.startswith("m") else G2, "u": "%", "d": pts}
    except Exception as e: print("bcra_xls: sin informe sobre bancos:", e)
    try: old = json.load(open(OUT))
    except Exception: old = {}
    for k, v in (old.get("s") or {}).items(): s.setdefault(k, v)
    if len(s) < 5: print("bcra_xls: muy pocas series (%d)" % len(s)); return 0
    if old.get("s") == s: print("bcra_xls: sin cambios"); return 0
    json.dump({"fuente": "BCRA: anexo del Mercado de cambios y balance cambiario, e Informe sobre bancos (anexo)", "s": s}, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("bcra_xls: %d series; %s" % (len(s), ", ".join("%s %s" % (k, v["d"][-1]) for k, v in s.items()))); return 0

if __name__ == "__main__":
    raise SystemExit(main())
