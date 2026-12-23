#!/usr/bin/env python3
"""Series de macro argentina (INDEC, Hacienda, Trabajo, ARCA) de la API de series de datos.gob.ar -> data/datos_ar.json.
Mensuales y trimestrales. Para agregar una, sumar [clave, id de la API, nombre, grupo, unidad] a SER."""
import json, os, urllib.request, urllib.parse

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "datos_ar.json")
SER = [
    ["emae", "143.3_NO_PR_2004_A_21", "EMAE, serie original", "Actividad", "índice 2004=100"],
    ["emaed", "143.3_NO_PR_2004_A_31", "EMAE desestacionalizado", "Actividad", "índice 2004=100"],
    ["e_agro", "11.3_ISOM_2004_M_39", "EMAE · Agro (agricultura, ganadería y silvicultura)", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_pesca", "11.3_VIPAA_2004_M_5", "EMAE · Pesca", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_ind", "11.3_VMASD_2004_M_23", "EMAE · Industria manufacturera", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_egas", "11.3_ITC_2004_M_21", "EMAE · Electricidad, gas y agua", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_cons", "11.3_VMATC_2004_M_12", "EMAE · Construcción", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_com", "11.3_AGCS_2004_M_41", "EMAE · Comercio", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_hot", "11.3_P_2004_M_20", "EMAE · Hoteles y restaurantes", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_trans", "11.3_EMC_2004_M_25", "EMAE · Transporte y comunicaciones", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_fin", "11.3_IM_2004_M_25", "EMAE · Intermediación financiera", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_inm", "11.3_SEGA_2004_M_48", "EMAE · Inmobiliarias y empresariales", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_ens", "11.3_CMMR_2004_M_10", "EMAE · Enseñanza", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_salud", "11.3_HR_2004_M_24", "EMAE · Salud", "Actividad · EMAE por sector", "índice 2004=100"],
    ["e_otros", "11.3_TAC_2004_M_60", "EMAE · Servicios comunitarios y personales", "Actividad · EMAE por sector", "índice 2004=100"],
    ["ipi", "453.1_SERIE_ORIGNAL_0_0_14_46", "IPI manufacturero, serie original", "Actividad", "índice 2004=100"],
    ["ipid", "453.1_SERIE_DESEADA_0_0_24_58", "IPI manufacturero desestacionalizado", "Actividad", "índice 2004=100"],
    ["isac", "33.2_ISAC_NIVELRAL_0_M_18_63", "ISAC (construcción), nivel general", "Actividad", "índice 2004=100"],
    ["cem", "33.4_ISAC_CEMENAND_0_0_21_24", "ISAC · insumo cemento portland", "Actividad", "índice 2004=100"],
    ["ipc", "148.3_INIVELNAL_DICI_M_26", "IPC nacional, nivel general", "Precios", "índice dic-2016=100"],
    ["ipcn", "148.3_INUCLEONAL_DICI_M_19", "IPC nacional, núcleo", "Precios", "índice dic-2016=100"],
    ["ipcr", "148.3_IREGULANAL_DICI_M_22", "IPC nacional, regulados", "Precios", "índice dic-2016=100"],
    ["ipce", "148.3_IESTACINAL_DICI_M_25", "IPC nacional, estacionales", "Precios", "índice dic-2016=100"],
    ["ipim", "450.1_NIVEL_GENERAL_0_0_13_92", "Precios mayoristas (IPIM), nivel general", "Precios", "índice dic-2015=100"],
    ["expo", "74.3_IET_0_M_16", "Exportaciones de bienes", "Sector externo", "US$ M"],
    ["impo", "74.3_IIT_0_M_25", "Importaciones de bienes", "Sector externo", "US$ M"],
    ["impoe", "74.3_IICL_0_M_42", "Importaciones de combustibles y lubricantes", "Sector externo", "US$ M"],
    ["bp_cc", "160.2_TL_CUENNTE_0_T_22", "Cuenta corriente", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_byse", "160.2_CTA_CORIOS_0_T_39", "Cuenta corriente · bienes y servicios", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_bie", "160.2_CTA_CORNES_0_T_46", "Cuenta corriente · bienes", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_ser", "160.2_CTA_CORIOS_0_T_49", "Cuenta corriente · servicios", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_ck", "160.2_TL_CUENTAL_0_T_20", "Cuenta capital", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_cf", "160.2_TL_CUENERA_0_T_23", "Cuenta financiera (préstamo neto: + sale capital, − entra)", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_id", "160.2_CTA_FINCTA_0_T_41", "Cuenta financiera · inversión directa, neta", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_idp", "160.2_CFIN_PASINTAL_0_T_57", "Inversión directa recibida · participaciones de capital", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_idd", "160.2_CFIN_INUDA_0_T_52", "Inversión directa recibida · instrumentos de deuda", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_cart", "160.2_CTA_FINERA_0_T_41", "Cuenta financiera · inversión de cartera, neta", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_carp", "160.2_CTA_PAFINUDA_0_T_59", "Inversión de cartera · pasivos en títulos de deuda", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_otra", "160.2_CTA_FINION_0_T_38", "Cuenta financiera · otra inversión, neta", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_otraa", "160.2_CFIN_OTROS_0_T_59", "Otra inversión · adquisición neta de activos (incluye dólares del sector privado)", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_der", "160.2_CTA_FINROS_0_T_36", "Cuenta financiera · derivados financieros", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_res", "160.2_AVOS_RERVA_0_T_15", "Activos de reserva (variación por transacciones)", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["bp_eo", "160.2_ERES_OMTOS_0_T_23", "Errores y omisiones netos", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["pii", "144.4_PCIONETA_0_T_37", "Posición de inversión internacional neta (+ acreedora, − deudora)", "Sector externo · Balanza de pagos (INDEC, trimestral)", "US$ M"],
    ["iti", "82.2_ITI_2004_T_27", "Términos del intercambio (trimestral)", "Sector externo", "índice 2004=100"],
    ["rprim", "452.3_RESULTADO_RIO_0_M_18_54", "Resultado primario del SPN (base caja)", "Fiscal", "$ M"],
    ["rfin", "452.3_RESULTADO_ERO_0_M_20_25", "Resultado financiero del SPN (base caja)", "Fiscal", "$ M"],
    ["rec", "172.3_TL_RECAION_M_0_0_17", "Recaudación tributaria total", "Fiscal", "$ M"],
    ["sipa", "151.1_AARIADOTAC_2012_M_26", "Asalariados registrados del sector privado (SIPA, desestacionalizado)", "Empleo", "miles"],
    ["remp", "153.1_RNERACIDIO_2009_M_21", "Remuneración promedio de asalariados privados registrados", "Empleo", "$"],
    ["desoc", "42.3_EPH_PUNTUATAL_0_M_30", "Tasa de desocupación (EPH, trimestral)", "Empleo", "%", 100],
]

def main():
    try: old = json.load(open(OUT))
    except Exception: old = {}
    os_ = old.get("s", {}); s = {}
    for x in SER:  # de a una: con varias juntas la API las alinea a una sola frecuencia y recorta
        q = urllib.parse.urlencode({"ids": x[1], "limit": 1000, "start_date": "2004-01-01", "format": "json"})
        try:
            with urllib.request.urlopen(urllib.request.Request("https://apis.datos.gob.ar/series/api/series/?" + q, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r: d = json.load(r)
        except Exception as e:
            print("datos: falló", x[0], e); d = {"data": []}
        k = x[5] if len(x) > 5 else 1
        pts = [[row[0], round(row[1] * k, 4)] for row in d.get("data", []) if row[1] is not None]
        s[x[0]] = {"n": x[2], "g": x[3], "u": x[4], "id": x[1], "d": pts} if len(pts) >= 4 else os_.get(x[0])
    s = {k: v for k, v in s.items() if v}
    if s.get("bp_cc") and s.get("bp_byse"):  # la API no trae el ingreso primario ni el secundario por separado: la cuenta corriente menos bienes y servicios
        bs = dict(s["bp_byse"]["d"])
        s["bp_ips"] = {"n": "Cuenta corriente · ingreso primario y secundario (intereses, utilidades y transferencias)", "g": s["bp_cc"]["g"], "u": "US$ M", "id": "160.2_TL_CUENNTE_0_T_22 − 160.2_CTA_CORIOS_0_T_39", "d": [[f, round(v - bs[f], 4)] for f, v in s["bp_cc"]["d"] if f in bs]}
    if s.get("expo") and s.get("impo"):  # saldo comercial: exportaciones menos importaciones del ICA (la serie de saldo de la API llega un mes más tarde)
        im = dict(s["impo"]["d"])
        s["saldo"] = {"n": "Saldo comercial de bienes (exportaciones − importaciones)", "g": "Sector externo", "u": "US$ M", "id": "74.3_IET_0_M_16 − 74.3_IIT_0_M_25", "d": [[f, round(v - im[f], 4)] for f, v in s["expo"]["d"] if f in im]}
    db = {"fuente": "API de series de tiempo de datos.gob.ar (INDEC, Secretaría de Hacienda, Secretaría de Trabajo, ARCA)", "s": s}
    if old.get("s") == s: print("datos: sin cambios"); return 0
    json.dump(db, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("datos: %d series; %s" % (len(s), ", ".join("%s %s" % (k, v["d"][-1][0]) for k, v in list(s.items())[:6])))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
