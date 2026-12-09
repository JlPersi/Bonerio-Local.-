"""Alertas de los usuarios: revisa las activas de Supabase contra los precios en vivo y avisa por mail (Resend) o notificación (web push).

Corre dentro del loop de tasas.yml durante la rueda, cada pocos minutos. Cada alerta salta una sola vez: queda pausada (activa = false)
con la hora en disparada_en, y el usuario la reactiva desde la pestaña Alertas.

Métricas (columna metrica):
  precio    precio de una especie (bono, letra, ON o acción) de data912
  var       variación del día (%) de una especie
  mep, ccl  dólar MEP (AL30/AL30D) y CCL (AL30/AL30C)
  canje     CCL / MEP - 1 (%)
  brecha    MEP / A3500 - 1 (%)
  ratio     precio de ticker / precio de ticker2
  riesgo    riesgo país en puntos básicos (data/riesgo_vivo.json)
  oficial   dólar oficial (A3500 o mayorista del día)
  brechaccl CCL / A3500 - 1 (%)
  tir, tna  TIR o TNA (%) de un bono; paridad (%) y duration (años) de un bono en dólares (scripts/metricas.py)
  spread    TIR de ticker menos TIR de ticker2, en puntos básicos
  futuro    precio de un futuro de dólar (ticker: DLR/NOV26, NOV26, o 1 y 2 para el primero y el segundo)
  implicita tasa implícita (TNA %) de ese futuro contra el oficial
  caucion   TNA (%) de la caución en pesos al plazo en días que diga ticker (1 si no dice)
  volumen   nominales operados hoy de una especie
  volinusual    señales de la tarjeta «Volumen inusual» del Inicio (hoy a esta hora y la última rueda cerrada)
  oportunidades señales de la tarjeta «Oportunidades que detecta la página»
  volx          volumen inusual con el umbral del usuario: un ticker (o el de ticker) opera valor veces o más lo normal (hoy a esta hora,
                o la última rueda cerrada contra la mediana de 20 ruedas)
  fwdz          un forward entre vencimientos seguidos (o los que incluyen al bono de ticker) a valor desvíos o más de su promedio
  rotx          una rotación que conviene (Rotación, con costos) con ventaja de valor % anual o más (o las del bono de ticker)
volinusual y oportunidades no tienen valor: avisan cada señal nueva y siguen activas. Las señales salen de la página misma (scripts/senales.js, Chrome
sin pantalla, a lo sumo una vez cada 9 minutos) y lo ya avisado queda en la columna ticker2 de la alerta ({clave de la señal: última fecha vista}).
MEP, CCL y canje usan el bono de ticker si lo trae (AL30 si no).

Secrets: SUPABASE_SERVICE_KEY (lee las alertas de todos), RESEND_API_KEY, VAPID_PRIVATE_KEY. Sin alguno, ese canal no se usa.
"""
import json, os, sys, urllib.request, urllib.error, urllib.parse, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import metricas as MT

SB = "https://sbvebxqeltvkerrarzqn.supabase.co"
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
RESEND = os.environ.get("RESEND_API_KEY", "").strip()
VAPID = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
FROM = "Bonerio Local <hola@boneriolocal.com.ar>"
SITE = "https://boneriolocal.com.ar"
NOMBRE = {"precio": "Precio", "var": "Variación del día", "mep": "Dólar MEP", "ccl": "Dólar CCL", "canje": "Canje", "brecha": "Brecha MEP vs. oficial", "ratio": "Ratio", "riesgo": "Riesgo país",
          "oficial": "Dólar oficial", "brechaccl": "Brecha CCL vs. oficial", "tir": "TIR", "tna": "TNA", "paridad": "Paridad", "dur": "Duration", "spread": "Spread de TIR",
          "futuro": "Futuro", "implicita": "Tasa implícita del futuro", "caucion": "Caución", "volumen": "Volumen",
          "volinusual": "Volumen inusual", "oportunidades": "Oportunidades que detecta la página",
          "volx": "Volumen inusual", "fwdz": "Forward fuera de rango", "rotx": "Rotación"}
SIG = {"volinusual", "oportunidades", "volx", "fwdz", "rotx"}
PCT = {"var", "canje", "brecha", "brechaccl", "tir", "tna", "paridad", "implicita", "caucion"}
CON_TK = {"precio", "var", "ratio", "tir", "tna", "paridad", "dur", "spread", "volumen"}


def http(url, data=None, method=None, headers=None, timeout=30):
    h = {"User-Agent": "Mozilla/5.0"}
    h.update(headers or {})
    body = json.dumps(data).encode() if data is not None else None
    if body is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        t = r.read()
        return json.loads(t) if t else None


def sb(path, data=None, method=None):
    h = {"apikey": KEY, "Prefer": "return=minimal", "User-Agent": "bonerio-alertas/1.0"}  # Supabase rechaza la clave secret (401) si el User-Agent parece de un navegador
    if KEY.startswith("eyJ"):  # la service_role vieja es un JWT; la secret nueva (sb_secret_) va solo en apikey
        h["Authorization"] = "Bearer " + KEY
    return http(SB + "/rest/v1/" + path, data, method, h)


def precios():
    P = {}
    for ep in ("arg_bonds", "arg_notes", "arg_corp", "arg_stocks"):
        try:
            for r in http("https://data912.com/live/" + ep) or []:
                s, c = r.get("symbol"), r.get("c")
                if s and c and c > 0:
                    P[s] = {"c": float(c), "pct": r.get("pct_change"), "v": r.get("v")}
        except Exception as e:
            print("data912", ep, e)
    return P


def oficial():
    try:
        a = json.load(open("data/dolar.json")).get("A3500") or {}
        return a[max(a)] if a else None
    except Exception:
        return None


def riesgo():
    try:
        return float(json.load(open("data/riesgo_vivo.json"))["v"])
    except Exception:
        return None


def valor(a, P, ofi, rp, B=None, F=None, CAU=None):
    c = lambda s: (P.get((s or "").upper()) or {}).get("c")
    m, tk = a["metrica"], (a.get("ticker") or "").strip().upper()
    bono = tk if m in ("mep", "ccl", "canje") and tk else "AL30"
    al, ald, alc = c(bono), c(bono + "D"), c(bono + "C")
    mep = al / ald if al and ald else None
    ccl = al / alc if al and alc else None
    if m == "precio":
        return c(tk)
    if m == "var":
        v = (P.get(tk) or {}).get("pct")
        return float(v) if v is not None else None
    if m == "volumen":
        v = (P.get(tk) or {}).get("v")
        return float(v) if v is not None else None
    if m == "mep":
        return mep
    if m == "ccl":
        return ccl
    if m == "canje":
        return (ccl / mep - 1) * 100 if mep and ccl else None
    if m == "brecha":
        return (mep / ofi - 1) * 100 if mep and ofi else None
    if m == "brechaccl":
        return (ccl / ofi - 1) * 100 if ccl and ofi else None
    if m == "oficial":
        return ofi
    if m == "ratio":
        x, y = c(tk), c(a.get("ticker2"))
        return x / y if x and y else None
    if m == "riesgo":
        return rp
    if m in ("tir", "tna", "paridad", "dur", "spread") and B:
        def met(t, n):
            sp = B.busca(t)[2]
            x = B.calc(sp, c(sp)).get(n) if sp else None
            return x
        if m == "spread":
            x, y = met(tk, "tir"), met(a.get("ticker2"), "tir")
            return (x - y) * 1e4 if x is not None and y is not None else None
        x = met(tk, {"paridad": "par"}.get(m, m))
        return None if x is None else x if m in ("paridad", "dur") else x * 100
    if m in ("futuro", "implicita") and F is not None:
        k = MT.futuro(F, tk)
        return None if not k else F[k]["p"] if m == "futuro" else F[k]["tna"]
    if m == "caucion" and CAU is not None:
        return CAU.get(int(tk) if tk.isdigit() else 1)
    return None


def fmt(v, m):
    if v is None:
        return "—"
    d = 2 if m in PCT or m in ("mep", "ccl", "precio", "oficial", "futuro", "dur") else 4 if m == "ratio" else 0
    s = f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s + ("%" if m in PCT else " pb" if m in ("riesgo", "spread") else " años" if m == "dur" else "")


def titulo(a):
    t = NOMBRE.get(a["metrica"], a["metrica"])
    m, tk = a["metrica"], (a.get("ticker") or "").upper()
    if m in ("ratio", "spread"):
        t += " " + tk + (" / " if m == "spread" else "/") + (a.get("ticker2") or "").upper()
    elif m in CON_TK and tk:
        t += " de " + tk
    elif m in ("futuro", "implicita"):
        t += " " + (tk if not tk.isdigit() else ("1.er" if tk == "1" else "2.º") + " contrato") if tk else " 1.er contrato"
    elif m == "caucion":
        t += " a " + (tk or "1") + " día" + ("" if (tk or "1") == "1" else "s")
    elif m in ("mep", "ccl", "canje") and tk:
        t += " (" + tk + ")"
    return t


def mail(a, v):
    if not RESEND or not a.get("email"):
        return False
    t, cond = titulo(a), ("superó" if a["op"] == ">" else "bajó de")
    html = (
        '<div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:auto;padding:24px;color:#18181b">'
        '<p style="font-size:13px;color:#71717a;margin:0 0 6px">Alerta de Bonerio Local</p>'
        f'<h2 style="margin:0 0 14px;font-size:20px">{t} {cond} {fmt(a["valor"], a["metrica"])}</h2>'
        f'<p style="font-size:15px;margin:0 0 6px">Valor ahora: <b>{fmt(v, a["metrica"])}</b></p>'
        + (f'<p style="font-size:14px;color:#52525b;margin:0 0 6px">Tu nota: {a["nota"]}</p>' if a.get("nota") else "")
        + f'<p style="margin:22px 0"><a href="{SITE}/#alert" style="background:#18181b;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-size:14px">Ver mis alertas</a></p>'
        '<p style="font-size:12px;color:#a1a1aa">La alerta quedó pausada. La podés reactivar desde la pestaña Alertas.</p></div>'
    )
    try:
        http("https://api.resend.com/emails", {"from": FROM, "to": [a["email"]], "subject": f"{t}: {fmt(v, a['metrica'])}", "html": html},
             headers={"Authorization": "Bearer " + RESEND})
        return True
    except urllib.error.HTTPError as e:
        print("resend", e.code, e.read()[:300])
    except Exception as e:
        print("resend", e)
    return False


def push(a, v, subs):
    if not VAPID or not subs:
        return False
    try:
        from pywebpush import webpush, WebPushException
    except Exception as e:
        print("pywebpush", e)
        return False
    msg = json.dumps({"title": titulo(a) + ": " + fmt(v, a["metrica"]),
                      "body": ("Superó " if a["op"] == ">" else "Bajó de ") + fmt(a["valor"], a["metrica"]) + (". " + a["nota"] if a.get("nota") else ""),
                      "url": "/#alert", "tag": "alerta-" + str(a["id"])})
    ok = False
    for s in subs:
        try:
            webpush(subscription_info=s["sub"], data=msg, vapid_private_key=VAPID, vapid_claims={"sub": "mailto:hola@boneriolocal.com.ar"}, ttl=3600)
            ok = True
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            print("push", code)
            if code in (404, 410):  # la suscripción ya no existe (desinstaló o borró los permisos)
                try:
                    sb("push_subs?endpoint=eq." + urllib.parse.quote(s["endpoint"], safe=""), method="DELETE")
                except Exception:
                    pass
        except Exception as e:
            print("push", e)
    return ok


def senales():
    """Las señales de las tarjetas del Inicio, leídas de la página (cache de 9 minutos en /tmp)."""
    import subprocess, time, re
    cache = "/tmp/bl_senales.json"
    try:
        if time.time() - os.path.getmtime(cache) < 540:
            return json.load(open(cache))
    except Exception:
        pass
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1"], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1)
        r = subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "senales.js"), "http://127.0.0.1:8765/index.html"],
                           capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            print("senales.js", r.returncode, r.stderr[-400:])
            return None
        d = json.loads(r.stdout)
        if not d.get("listo"):
            print("senales: la página no terminó de calcular")
            return None
        json.dump(d, open(cache, "w"))
        return d
    except Exception as e:
        print("senales", e)
        return None
    finally:
        srv.kill()


def clave(m, x):
    """Qué identifica una señal: sin los números que cambian a cada rato (σ, pb, %), para avisarla una sola vez."""
    import re
    if m == "volinusual":
        tk = x["t"].split(":")[0].strip()
        hoy = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%d/%m")
        return (hoy if x["tag"].strip().lower() == "hoy" else x["tag"].strip()) + ":" + tk
    return x["tag"].strip() + ":" + re.sub(r"\s+", " ", re.sub(r"\(.*?\)|(?<![A-Za-z0-9])[-+]?\d[\d.,]*\s*%?", "", x["t"])).strip()


def aviso_senales(a, nuevas, subs):
    """Un solo aviso con todas las señales nuevas de esa alerta."""
    m = a["metrica"]
    n = len(nuevas)
    tit = (NOMBRE[m] + ": " + (nuevas[0]["t"] if n == 1 else f"{n} señales nuevas"))
    lineas = [x["t"] for x in nuevas]
    sent = False
    canal = a.get("canal") or "ambos"
    if canal in ("push", "ambos") and VAPID and subs:
        try:
            from pywebpush import webpush, WebPushException
            msg = json.dumps({"title": tit, "body": " · ".join(lineas[:4]) + (f" (y {n - 4} más)" if n > 4 else ""), "url": "/#home", "tag": "senal-" + m})
            for s in subs:
                try:
                    webpush(subscription_info=s["sub"], data=msg, vapid_private_key=VAPID, vapid_claims={"sub": "mailto:hola@boneriolocal.com.ar"}, ttl=3600)
                    sent = True
                except WebPushException as e:
                    code = getattr(e.response, "status_code", None)
                    print("push", code)
                    if code in (404, 410):
                        try:
                            sb("push_subs?endpoint=eq." + urllib.parse.quote(s["endpoint"], safe=""), method="DELETE")
                        except Exception:
                            pass
        except Exception as e:
            print("push", e)
    if canal == "mail" and RESEND and a.get("email"):  # las señales van por notificación; por mail solo si eligió «Solo mail»
        import html as H
        li = "".join(f'<li style="margin:0 0 10px"><b>{H.escape(x["tag"])}</b> · {H.escape(x["t"])}<br><span style="color:#71717a;font-size:13px">{H.escape(x.get("d") or "")}</span></li>' for x in nuevas)
        body = ('<div style="font-family:Inter,Arial,sans-serif;max-width:560px;margin:auto;padding:24px;color:#18181b">'
                '<p style="font-size:13px;color:#71717a;margin:0 0 6px">Alerta de Bonerio Local</p>'
                f'<h2 style="margin:0 0 14px;font-size:20px">{H.escape(NOMBRE[m])}: {"una señal nueva" if n == 1 else f"{n} señales nuevas"}</h2>'
                f'<ul style="padding-left:18px;font-size:15px">{li}</ul>'
                f'<p style="margin:22px 0"><a href="{SITE}/#home" style="background:#18181b;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-size:14px">Ver en la página</a></p>'
                '<p style="font-size:12px;color:#a1a1aa">No son recomendaciones de inversión. La alerta sigue activa: la podés borrar desde la pestaña Alertas o con la campanita de la tarjeta.</p></div>')
        try:
            http("https://api.resend.com/emails", {"from": FROM, "to": [a["email"]], "subject": tit, "html": body}, headers={"Authorization": "Bearer " + RESEND})
            sent = True
        except Exception as e:
            print("resend", e)
    return sent


def num(v, d=1):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def propias(a, raw):
    """Las señales con el umbral de la alerta (volx, fwdz, rotx), armadas con los datos crudos de la página (window.HMSIGF)."""
    m, th, tk = a["metrica"], a.get("valor"), (a.get("ticker") or "").strip().upper()
    if th is None or not raw:
        return []
    out = []
    if m == "volx":
        for x in raw.get("vh") or []:
            if x.get("r", 0) >= th and (not tk or x["k"] == tk):
                out.append({"tag": "Hoy", "t": f'{x["k"]}: {num(x["r"])}x lo normal a esta hora', "d": f'$ {num(x["v"] / 1e6, 0)} M operados hoy, contra $ {num(x["n"] / 1e6, 0)} M de promedio hasta esta hora (20 ruedas).'})
        d = raw.get("vd") or ""
        for x in raw.get("vs") or []:
            if x.get("r", 0) >= th and (not tk or x["k"] == tk):
                out.append({"tag": d[8:10] + "/" + d[5:7] if d else "Última rueda", "t": f'{x["k"]}: {num(x["r"])}x su volumen habitual', "d": f'$ {num(x["v"] / 1e6, 0)} M operados, contra $ {num(x["md"] / 1e6, 0)} M de mediana en las 20 ruedas anteriores.'})
    elif m == "fwdz":
        for x in raw.get("fw") or []:
            if abs(x.get("z", 0)) >= th and (not tk or tk in (x["a"], x["b"])):
                up = x["z"] > 0
                out.append({"tag": "Forward", "t": (f'Estirar: de {x["a"]} a {x["b"]}' if up else f'Acortar: de {x["b"]} a {x["a"]}') + f' ({"+" if up else "−"}{num(abs(x["z"]))}σ)',
                            "d": f'La forward {x["a"]} → {x["b"]} está en {num(x["last"], 2)}%, contra {num(x["mu"], 2)}% de promedio.'})
    elif m == "rotx":
        for x in raw.get("rot") or []:
            if x.get("ann", 0) * 100 >= th and (not tk or tk in (x["a"], x["b"])):
                out.append({"tag": "Rotación", "t": f'Vender {x["a"]} → comprar {x["b"]}', "d": f'Ventaja neta de {num(x["adv"] * 100, 2)}% en {int(x["H"])} días ({num(x["ann"] * 100)}% anual), después de costos.'})
    return out


def revisar_senales(AS, SUBS):
    S = senales()
    if not S:
        return 0
    hoy = dt.date.today().isoformat()
    n = 0
    for a in AS:
        m = a["metrica"]
        L = propias(a, S.get("raw")) if m in ("volx", "fwdz", "rotx") else S.get("vol" if m == "volinusual" else "opp") or []
        try:
            vistas = json.loads(a.get("ticker2") or "{}")
            if not isinstance(vistas, dict):
                vistas = {}
        except Exception:
            vistas = {}
        ult = vistas.pop("_u", None) or []  # los últimos avisos, para la campanita y el Inicio de la página
        lim = (dt.date.today() - dt.timedelta(days=3)).isoformat()  # una señal que vuelve después de 3 días sin verse se avisa de nuevo
        nuevas, ks = [], {}
        for x in L:
            k = clave(m, x)
            if k in ks:
                continue
            ks[k] = 1
            if vistas.get(k, "") < lim:
                nuevas.append(x)
        for k in ks:
            vistas[k] = hoy
        vistas = {k: d for k, d in vistas.items() if isinstance(d, str) and d >= (dt.date.today() - dt.timedelta(days=10)).isoformat()}
        ahora = dt.datetime.now(dt.timezone.utc).isoformat()
        if nuevas:
            ult = ([{"ts": ahora[:16] + "Z", "tag": x["tag"], "t": x["t"], "d": x.get("d") or ""} for x in nuevas[:6]] + ult)[:15]
        vistas["_u"] = ult
        upd = {"ticker2": json.dumps(vistas, ensure_ascii=False, separators=(",", ":"))}
        if nuevas:
            aviso_senales(a, nuevas, SUBS.get(a["user_id"]))  # aunque no tenga notificaciones ni mail, queda en la página
            upd["disparada_en"] = ahora
            n += 1
        try:
            sb("alertas?id=eq." + a["id"], upd, "PATCH")
        except Exception as e:
            print("supabase", e)
    return n


def main():
    P, B = None, None
    try:  # la foto de TIR, futuros y caución para la pestaña: va siempre, haya alertas o no
        P, B = precios(), MT.Bonos()
        if P:
            MT.foto(P, B)
    except Exception as e:
        print("metricas", e)
    if not KEY:
        print("sin SUPABASE_SERVICE_KEY")
        return
    try:
        AL = sb("alertas?activa=eq.true&select=*") or []
    except Exception as e:
        print("supabase", e, "| clave:", "sb_secret" if KEY.startswith("sb_secret_") else "JWT service_role/anon" if KEY.startswith("eyJ") else "sb_publishable (no sirve)" if KEY.startswith("sb_publishable_") else "formato desconocido", len(KEY), "caracteres")  # para ver qué se cargó sin mostrarla
        return
    if not AL:
        print("sin alertas activas")
        return
    AS = [a for a in AL if a.get("metrica") in SIG]
    AL = [a for a in AL if a.get("metrica") not in SIG]
    P, ofi, rp = P or precios(), MT.oficial() or oficial(), riesgo()
    F, CAU = MT.futuros(), MT.caucion()
    SUBS = {}
    if VAPID:
        try:
            for s in sb("push_subs?select=endpoint,user_id,sub") or []:
                SUBS.setdefault(s["user_id"], []).append(s)
        except Exception as e:
            print("push_subs", e)
    n = revisar_senales(AS, SUBS) if AS else 0
    for a in AL:
        v = valor(a, P, ofi, rp, B, F, CAU)
        if v is None or a.get("valor") is None:
            continue
        if not ((a["op"] == ">" and v > a["valor"]) or (a["op"] == "<" and v < a["valor"])):
            continue
        canal = a.get("canal") or "ambos"
        sent = False
        if canal in ("push", "ambos"):
            sent = push(a, v, SUBS.get(a["user_id"])) or sent
        if canal in ("mail", "ambos") or not sent:  # si no tiene notificaciones activas, le llega igual por mail
            sent = mail(a, v) or sent
        if sent:
            sb("alertas?id=eq." + a["id"], {"activa": False, "disparada_en": dt.datetime.now(dt.timezone.utc).isoformat()}, "PATCH")
            n += 1
    print(f"{len(AL)} alertas activas, {n} disparadas")


if __name__ == "__main__":
    main()
