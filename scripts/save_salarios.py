"""Salarios para el Graficador, de la API de series de tiempo de datos.gob.ar (INDEC y Secretaría de Trabajo).

Escribe data/salarios.json: {"generado": ..., "s": {clave: {"n": nombre, "u": unidad, "d": [[fecha, valor]]}}}.
Cada serie se busca primero por su id; si el id cambió, por texto en el buscador de la API. Si una serie falla, conserva lo que ya había.
"""
import json, os, sys, urllib.parse, urllib.request, datetime

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "salarios.json")
API = "https://apis.datos.gob.ar/series/api/"
# clave: (nombre, unidad, ids conocidos, búsqueda de respaldo)
SER = {
    "is_tot": ("Índice de salarios · total", "índice (en $)", ["149.1_TL_INDIIOS_OCTU_0_21"], "indice de salarios total"),
    "is_reg": ("Índice de salarios · registrados", "índice (en $)", ["149.1_TL_REGIADO_OCTU_0_16"], "indice de salarios registrado"),
    "is_priv": ("Índice de salarios · privados registrados", "índice (en $)", ["149.1_SOR_PRIADO_OCTU_0_25"], "indice de salarios sector privado registrado"),
    "is_pub": ("Índice de salarios · sector público", "índice (en $)", ["149.1_SOR_PUBICO_OCTU_0_14"], "indice de salarios sector publico"),
    "is_nreg": ("Índice de salarios · no registrados (privados)", "índice (en $)", ["149.1_SOR_PRIADO_OCTU_0_28"], "indice de salarios no registrado"),
    "ripte": ("RIPTE (salario promedio de los trabajadores estables)", "$", ["158.1_REPTE_0_0_5"], "ripte"),
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (bonerio-graficador)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def serie(i):
    o = get(API + "series/?" + urllib.parse.urlencode({"ids": i, "format": "json", "limit": 5000}))
    d = [[r[0][:10], r[1]] for r in o.get("data", []) if r[1] is not None]
    if len(d) < 12:
        raise RuntimeError("pocos datos")
    return d


def buscar(q):
    o = get(API + "search/?" + urllib.parse.urlencode({"q": q, "limit": 10}))
    out = []
    for x in o.get("data", []):
        f = x.get("field", {})
        out.append((f.get("id"), f.get("description") or f.get("title"), f.get("frequency"), f.get("time_index_end")))
    return out


def main():
    try:
        old = json.load(open(OUT, encoding="utf-8")).get("s", {})
    except Exception:
        old = {}
    S, ok = dict(old), 0
    for k, (n, u, ids, q) in SER.items():
        got = None
        for i in ids:
            try:
                got = serie(i); print(k, i, len(got), got[-1]); break
            except Exception as e:
                print(k, i, "falló:", e)
        if got is None:
            try:
                L = buscar(q)
                for r in L:
                    print("  buscador:", r)
                for r in L:
                    if r[0] and (r[2] or "").upper().startswith("R/P1M"):
                        try:
                            got = serie(r[0]); print(k, "por búsqueda", r[0], len(got), got[-1]); break
                        except Exception as e:
                            print(k, r[0], "falló:", e)
            except Exception as e:
                print(k, "buscador falló:", e)
        if got:
            S[k] = {"n": n, "u": u, "d": got}; ok += 1
    if not ok and not old:
        print("sin datos"); sys.exit(1)
    json.dump({"generado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "s": S}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("ok", ok, "de", len(SER))


if __name__ == "__main__":
    main()
