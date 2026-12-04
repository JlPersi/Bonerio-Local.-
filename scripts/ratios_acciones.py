#!/usr/bin/env python3
"""Ratios fundamentales a partir de los balances cargados en data/acciones/balances/<TICKER>.json y los precios de
data/acciones/<TICKER>.json -> data/acciones/ratios.json. El formato de los balances está en data/acciones/balances/README.md.

Ratios (con el último balance publicado a cada fecha):
- P/E TTM = capitalización / resultado neto atribuible a la controlante de los últimos 12 meses
- P/VL = capitalización / patrimonio neto de la controlante
  (P/E y P/VL con el balance en moneda de su cierre, sin reexpresar a hoy: la convención del mercado)
- EV/EBITDA TTM, con EV = capitalización + deuda financiera − caja e inversiones y EBITDA = resultado operativo + depreciaciones
- ROE TTM, margen EBITDA y margen neto
Inflación (NIC 29): cada balance está en moneda de su fecha de cierre. Para sumar trimestres (TTM) y para comparar con el precio de
hoy se reexpresa todo con el CER (aproximación del IPC, que va unos 45 días atrás) hasta la fecha del cálculo.
Las empresas con moneda funcional dólar ("moneda_funcional": "USD", como YPF y Pampa) presentan en pesos convertidos al tipo de
cambio del cierre: a esas se las lleva a la fecha con el A3500 (data/dolar.json) en vez del CER.
TTM con estados acumulados: acumulado actual + último anual − mismo acumulado del año anterior (cada uno reexpresado).
Además, por empresa:
- "ultimo": EV, deuda neta, EBITDA, ventas y resultado de los últimos 12 meses en pesos de hoy, earnings yield y deuda neta / EBITDA
- "trim": cada trimestre suelto (ventas, EBITDA y resultado neto, en dólares: pesos del cierre / CCL de ese día, o el A3500 si la
  moneda funcional es el dólar) y el patrimonio neto, para las variaciones interanuales y contra el trimestre anterior.
"""
import json, os, re, statistics, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DIR = os.path.join(ROOT, "data", "acciones")
BAL = os.path.join(DIR, "balances")
D0 = dt.date(1970, 1, 1)


def dnum(s):
    return (dt.date.fromisoformat(s) - D0).days


def load_cer():
    """CER diario: la serie larga de index.html (desde 2003) y encima data/indices.json (lo último del BCRA)."""
    cer = {}
    try:
        html = open(os.path.join(ROOT, "index.html"), encoding="utf8").read()
        m = re.search(r'"CER":\{"s":(\d+),"v":\[([^\]]*)\]', html)
        if m:
            s = int(m.group(1))
            for k, x in enumerate(m.group(2).split(",")):
                cer[s + k] = float(x)
    except Exception as e:
        print("CER de index.html no disponible:", e)
    try:
        for d, v in json.load(open(os.path.join(ROOT, "data", "indices.json")))["CER"].items():
            cer[dnum(d)] = float(v)
    except Exception:
        pass
    keys = sorted(cer)
    def at(d):
        t = dnum(d) if isinstance(d, str) else d
        if not keys:
            return None
        if t >= keys[-1]:
            return cer[keys[-1]]
        while t not in cer and t > keys[0]:
            t -= 1
        return cer.get(t)
    return at


def load_fx():
    """A3500 diario (data/dolar.json y lo último de data/indices.json), con la misma interfaz que load_cer."""
    fx = {}
    for fn, key in (("acciones/ccl.json", "oficial"), ("dolar.json", "A3500"), ("indices.json", "FX")):  # el oficial histórico (desde 2002) y encima el A3500 más reciente
        try:
            for d, v in json.load(open(os.path.join(ROOT, "data", fn)))[key].items():
                fx[dnum(d)] = float(v)
        except Exception:
            pass
    keys = sorted(fx)
    def at(d):
        t = dnum(d) if isinstance(d, str) else d
        if not keys:
            return None
        if t >= keys[-1]:
            return fx[keys[-1]]
        while t not in fx and t > keys[0]:
            t -= 1
        return fx.get(t)
    return at


def ttm(per, i, key, cer):
    """Flujo de los últimos 12 meses del período i, en moneda de su cierre."""
    p = per[i]; v = p.get("resultados", {}).get(key)
    if v is None:
        return None
    m = p.get("acumulado_meses", 12)
    if m == 12:
        return v
    y = int(p["cierre"][:4])
    ann = [q for q in per if q.get("acumulado_meses", 12) == 12 and q["cierre"] < p["cierre"] and q["cierre"] >= "%d-%s" % (y - 1, p["cierre"][5:])]
    same = [q for q in per if q.get("acumulado_meses") == m and q["cierre"][:4] == str(y - 1) and q["cierre"][5:7] == p["cierre"][5:7]]
    if not ann or not same:
        return None
    a, s = ann[-1], same[-1]
    va, vs = a.get("resultados", {}).get(key), s.get("resultados", {}).get(key)
    if va is None or vs is None:
        return None
    c0, ca, cs = cer(p["cierre"]), cer(a["cierre"]), cer(s["cierre"])
    if not (c0 and ca and cs):  # sin índice para esas fechas (balances viejos)
        return None
    return v + va * c0 / ca - vs * c0 / cs


def load_ccl():
    """CCL histórico (data/acciones/ccl.json, desde 2013) y el oficial antes, con la misma interfaz que load_cer."""
    fx = {}
    try:
        h = json.load(open(os.path.join(DIR, "ccl.json")))
        c0 = min(h.get("ccl", {}) or {"9999": 0})
        for d, v in h.get("oficial", {}).items():
            if d < c0:
                fx[dnum(d)] = float(v)
        for d, v in h.get("ccl", {}).items():
            fx[dnum(d)] = float(v)
    except Exception as e:
        print("CCL histórico no disponible:", e)
    keys = sorted(fx)
    def at(d):
        t = dnum(d) if isinstance(d, str) else d
        if not keys or t < keys[0]:
            return None
        if t >= keys[-1]:
            return fx[keys[-1]]
        while t not in fx:
            t -= 1
        return fx[t]
    return at


def quarter(per, i, key, cer):
    """Flujo del trimestre que cierra en el período i, en moneda de su cierre (acumulado − acumulado anterior del mismo ejercicio)."""
    p = per[i]; v = p.get("resultados", {}).get(key); m = p.get("acumulado_meses", 12)
    if v is None:
        return None
    if m == 3:
        return v
    prev = [q for q in per[:i] if q.get("acumulado_meses") == m - 3 and 80 < dnum(p["cierre"]) - dnum(q["cierre"]) < 100]
    if not prev:
        return None
    vq = prev[-1].get("resultados", {}).get(key)
    c0, c1 = cer(p["cierre"]), cer(prev[-1]["cierre"])
    if vq is None or not (c0 and c1):
        return None
    return v - vq * c0 / c1


def publicado(p):
    if p.get("publicado"):
        return p["publicado"]
    extra = 70 if p.get("acumulado_meses", 12) == 12 else 42  # plazos de presentación a la CNV
    return (dt.date.fromisoformat(p["cierre"]) + dt.timedelta(days=extra)).isoformat()


def div(a, b):
    return round(a / b, 4) if a is not None and b not in (None, 0) else None



def normalizar(per):
    """Arregla la escala de los balances viejos que bajaron de la CNV corridos: montos o acciones ×1000 (o acciones ×10),
    y acciones sueltas mal leídas. Se camina del último balance (el confiable) hacia atrás comparando con el siguiente."""
    import math, copy, statistics
    per = copy.deepcopy(per)
    ref = lambda p: (p.get("situacion") or {}).get("patrimonio_neto") or (p.get("resultados") or {}).get("ventas")
    for i in range(len(per) - 2, -1, -1):
        a, b = ref(per[i]), ref(per[i + 1])
        if a and b and a * b > 0:
            r, m = abs(a / b), 1
            while r * m > 60: m /= 1000
            while r * m < 1 / 60: m *= 1000
            if m != 1:
                for g in ("resultados", "situacion"):
                    for k, v in (per[i].get(g) or {}).items():
                        if isinstance(v, (int, float)): per[i][g][k] = v * m
        x, y = per[i].get("acciones"), per[i + 1].get("acciones")
        if x and y:
            e = round(math.log10(x / y))
            if abs(math.log10(x / y)) > 0.8 and e: per[i]["acciones"] = x / 10 ** e
    for i in range(1, len(per)):  # un acumulado idéntico al del trimestre anterior del mismo ejercicio es un dato repetido por error (HSAT jul-26)
        a, c = per[i - 1], per[i]
        if c.get("acumulado_meses", 12) > a.get("acumulado_meses", 12):
            for k, v in (c.get("resultados") or {}).items():
                if v and v == (a.get("resultados") or {}).get(k):
                    c["resultados"][k] = None
    ac = [p.get("acciones") for p in per]
    for i, x in enumerate(ac):  # una acción suelta que no cuadra con sus vecinas (±2 balances): la mediana
        w = [v for v in ac[max(0, i - 2): i + 3] if v]
        if x and len(w) >= 3:
            md = statistics.median(w)
            if abs(x / md - 1) > 0.2: per[i]["acciones"] = md
    return per

def calidad(calc):
    """DuPont del último balance y del de un año antes, y un score de salud estilo Piotroski (cada punto: True, False o None si falta el dato)."""
    c = calc[-1]
    prev = [a for a in calc if 330 <= dnum(c["cierre"]) - dnum(a["cierre"]) <= 400]
    a = prev[-1] if prev else None
    def dup(x):
        if not x:
            return None
        return {"cierre": x["cierre"], "roe": div(x["ni"], x["pn"]) if x["pn"] and x["pn"] > 0 else None, "mn": div(x["ni"], x["ventas"]),
                "rot": div(x["ventas"], x["activo"]), "apal": div(x["activo"], x["pn"]) if x["pn"] and x["pn"] > 0 else None,
                "roa": div(x["ni"], x["activo"]), "me": div(x["ebitda"], x["ventas"]), "dta": div(x["deuda"], x["activo"]),
                "liq": div(x["ac"], x["pc"]), "ocf": x["ocf"], "ni": x["ni"], "acc": x["acc0"]}
    d, e = dup(c), dup(a)
    gt = lambda x, y: None if x is None or y is None else x > y
    lt = lambda x, y: None if x is None or y is None else x < y
    if d["rot"] is None:  # bancos: el flujo operativo mueve depósitos y préstamos, no dice nada de la calidad de la ganancia
        d["ocf"] = None
    pts = [["ROA de 12 meses positivo", gt(d["roa"], 0)],
           ["Flujo de caja operativo de 12 meses positivo", gt(d["ocf"], 0)],
           ["El ROA subió contra un año antes", gt(d["roa"], e and e["roa"])],
           ["El flujo operativo supera a la ganancia", gt(d["ocf"], d["ni"])],
           ["Bajó la deuda sobre el activo", lt(d["dta"], e and e["dta"])],
           ["Subió la liquidez corriente", gt(d["liq"], e and e["liq"])],
           ["No emitió acciones en el año", None if not (e and e["acc"] and d["acc"]) else d["acc"] <= e["acc"] * 1.001],
           ["Subió el margen EBITDA", gt(d["me"], e and e["me"])],
           ["Subió la rotación del activo", gt(d["rot"], e and e["rot"])]]
    return {"hoy": d, "antes": e, "puntos": pts}


def main():
    if not os.path.isdir(BAL):
        print("sin carpeta de balances"); return
    cer_idx, fx_idx, ccl_idx = load_cer(), load_fx(), load_ccl()
    out = {"generado": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "t": {}}
    for fn in sorted(os.listdir(BAL)):
        if not fn.endswith(".json") or fn.startswith("plantilla"):
            continue
        b = json.load(open(os.path.join(BAL, fn)))
        cer = fx_idx if b.get("moneda_funcional") == "USD" else cer_idx  # índice con que se lleva cada balance a la fecha
        t = b["t"]; esc = b.get("escala", 1)  # multiplicador de los montos (1e6 si están en millones de pesos)
        per = normalizar(sorted(b.get("periodos", []), key=lambda p: p["cierre"]))
        if not per:
            continue
        calc = []
        for i, p in enumerate(per):
            r, s = p.get("resultados", {}), p.get("situacion", {})
            ni = ttm(per, i, "resultado_neto_controlante", cer)
            if ni is None:
                ni = ttm(per, i, "resultado_neto", cer)
            ebit, da, ven = ttm(per, i, "resultado_operativo", cer), ttm(per, i, "depreciaciones", cer), ttm(per, i, "ventas", cer)
            pn = s.get("patrimonio_neto_controlante", s.get("patrimonio_neto"))
            calc.append({"cierre": p["cierre"], "pub": publicado(p), "acciones": p.get("acciones") or b.get("acciones"),
                         "ni": ni, "ebitda": (ebit + da) if ebit is not None and da is not None else None, "ventas": ven,
                         "pn": pn, "deuda": s.get("deuda_financiera"), "caja": s.get("caja_inversiones"), "activo": s.get("activo_total"),
                         "ebit": ebit, "ocf": ttm(per, i, "flujo_operativo", cer), "ac": s.get("activo_corriente"), "pc": s.get("pasivo_corriente"), "acc0": p.get("acciones")})
        # si a un balance le falta el TTM (no está el mismo período del año anterior), se usa el del balance previo
        # reexpresado, siempre que sea de hasta ~6 meses antes
        for i in range(1, len(calc)):
            a, c = calc[i - 1], calc[i]
            if dnum(c["cierre"]) - dnum(a["cierre"]) > 200:
                continue
            for key in ("ni", "ebitda", "ventas"):
                if c[key] is None and a[key] is not None and cer(c["cierre"]) and cer(a["cierre"]):
                    c[key] = a[key] * cer(c["cierre"]) / cer(a["cierre"])
        try:
            px = [(r[0], r[4]) for r in json.load(open(os.path.join(DIR, t + ".json")))["r"] if r[4]]
        except Exception:
            px = []
        serie, last = [], None
        splits = list(b.get("splits", []))
        # splits que no están cargados en el balance (solo aviso): una baja de un día a 1/N del precio (N entero de 3 a 20, ±5%) que se sostiene
        # las 5 ruedas siguientes (MIRG 10:1 del 03/08/26). Los precios de la historia no vienen ajustados.
        conoc, sosp = {sp["fecha"] for sp in splits}, []  # no se aplican (un cambio de unidad de cotización se ve igual): se avisan en la ficha
        for i in range(6, len(px) - 5):  # desde 3:1, para no confundir un derrumbe de 50% con un split 2:1; estable antes y después (no un precio mal cargado)
            r = px[i - 1][1] / px[i][1]
            n = round(r)
            if 3 <= n <= 20 and abs(r / n - 1) < 0.05 and all(abs(px[i + q][1] / px[i][1] - 1) < 0.35 for q in range(1, 6)) \
                    and all(abs(px[i - 1 - q][1] / px[i - 1][1] - 1) < 0.35 for q in range(1, 6)) and px[i][0] not in conoc:
                sosp.append({"fecha": px[i][0], "factor": n})
                print("posible split sin confirmar", t, px[i][0], n)
        for d, price in px:
            av = [c for c in calc if c["pub"] <= d]
            if not av:
                continue
            c = av[-1]
            if not c["acciones"]:
                continue
            if not (cer(d) and cer(c["cierre"])):
                continue
            f = cer(d) / cer(c["cierre"]) * esc  # balance reexpresado a moneda del día del precio
            k = 1  # splits posteriores al cierre del balance (los precios no vienen ajustados)
            for sp in splits:  # "ajustado": la historia de precios ya viene dividida, así que cuenta para cualquier fecha
                if sp.get("vn"):  # "vn": las acciones del balance ya vienen en la unidad nueva (la CNV informa el capital a VN $1): antes del split había factor veces menos
                    if d < sp["fecha"]:
                        k /= sp["factor"]
                    continue
                # cuenta si las acciones del balance siguen en unidades de antes del split: balances cerrados antes, o posteriores
                # que todavía informan la cantidad vieja (YPF sep-26 informó 392 M después del split 10:1 de ago-26)
                pre = [a["acc0"] for a in calc if a.get("acc0") and a["cierre"] < sp["fecha"]]
                viejo = c["cierre"] < sp["fecha"] or (pre and c["acciones"] < statistics.median(pre) * sp["factor"] / 2)
                if viejo and (sp.get("ajustado") or sp["fecha"] <= d):
                    k *= sp["factor"]
            mcap = price * c["acciones"] * k
            ev = mcap + ((c["deuda"] or 0) - (c["caja"] or 0)) * f if c["deuda"] is not None or c["caja"] is not None else None
            # P/E y P/VL como los informa el mercado (IEB, brokers): precio de hoy contra el último balance en su moneda de cierre,
            # sin llevarlo por CER a la fecha (si no, el patrimonio crece con la inflación y el múltiplo da 4% a 6% más bajo)
            row = {"d": d, "pe": div(mcap, c["ni"] * esc if c["ni"] is not None else None),
                   "pvl": div(mcap, c["pn"] * esc if c["pn"] is not None else None),
                   "ev_ebitda": div(ev, c["ebitda"] * f if c["ebitda"] is not None else None)}
            serie.append([d, row["pe"], row["pvl"], row["ev_ebitda"]]); last = (row, c, mcap)
        res = {"balances": len(per), "serie_cols": ["d", "pe", "pvl", "ev_ebitda"], "serie": serie}
        if sosp: res["aviso_split"] = sosp[-1]
        if last:
            row, c, mcap = last
            f = cer(row["d"]) / cer(c["cierre"]) * esc
            hoy = lambda v: round(v * f) if v is not None else None
            dn = ((c["deuda"] or 0) - (c["caja"] or 0)) if c["deuda"] is not None or c["caja"] is not None else None
            res["ultimo"] = dict(row, cierre_balance=c["cierre"], capitalizacion=round(mcap),
                                 roe=div(c["ni"], c["pn"]) if c["pn"] and c["pn"] > 0 else None, roa=div(c["ni"], c["activo"]), margen_ebitda=div(c["ebitda"], c["ventas"]), margen_neto=div(c["ni"], c["ventas"]),
                                 ev=round(mcap + dn * f) if dn is not None else None, deuda_neta=hoy(dn), deuda=hoy(c["deuda"]), caja=hoy(c["caja"]),
                                 ebitda=hoy(c["ebitda"]), ventas=hoy(c["ventas"]), ni=hoy(c["ni"]), pn=hoy(c["pn"]),
                                 ey=div(c["ni"] * esc if c["ni"] is not None else None, mcap), dn_ebitda=div(dn, c["ebitda"]), ebit=hoy(c["ebit"]))
        res["calidad"] = calidad(calc)
        # trimestres sueltos en dólares
        usd = fx_idx if b.get("moneda_funcional") == "USD" else ccl_idx
        trim = []
        for i, p in enumerate(per):
            fx = usd(p["cierre"])
            if not fx:
                continue
            q = lambda k: quarter(per, i, k, cer)
            ebit, da = q("resultado_operativo"), q("depreciaciones")
            ni = q("resultado_neto_controlante")
            if ni is None:
                ni = q("resultado_neto")
            u = lambda v: round(v * esc / fx / 1e6, 1) if v is not None else None  # millones de dólares
            s = p.get("situacion", {}); pn = s.get("patrimonio_neto_controlante", s.get("patrimonio_neto"))
            trim.append([p["cierre"], u(q("ventas")), u(ebit + da if ebit is not None and da is not None else None), u(ni), u(pn),
                         u(s.get("deuda_financiera")), u(s.get("caja_inversiones")), u(s.get("activo_total")), publicado(p)])
        res["trim_cols"] = ["cierre", "ventas", "ebitda", "ni", "pn", "deuda", "caja", "activo", "pub"]
        res["trim"] = trim[-16:]
        out["t"][t] = res
    json.dump(out, open(os.path.join(DIR, "ratios.json"), "w"), separators=(",", ":"))
    print("ratios de %d empresas" % len(out["t"]))


if __name__ == "__main__":
    main()
