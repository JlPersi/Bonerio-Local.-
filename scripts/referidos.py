"""Referidos: cuenta quién tocó un código de descuento (ej. tradinglab10 / tradinglab15) en la página y si ya es PRO.
   La página guarda el código en user_metadata.ref (con ref_plan y ref_at) al tocarlo. Las altas pagas con descuento
   también se ven en Mercado Pago, en los suscriptores de cada link con descuento.
   Se corre a mano desde Actions («Referidos»). Opcional: código para filtrar. Secret: SUPABASE_SERVICE_KEY.
   Para cargar un código nuevo en la página (BLREF, sin que quede legible):
     python3 scripts/referidos.py --cifrar CODIGO PLAN LINK   (PLAN: 0 mensual, 1 6 meses, 2 12 meses; LINK: https://mpago.la/...)
   e imprime el par [control, cifrado] para agregar en BLREF[PLAN]."""
import datetime as dt, json, os, sys, urllib.request
from collections import Counter

SB = "https://sbvebxqeltvkerrarzqn.supabase.co"
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
H = {"apikey": KEY, "User-Agent": "bonerio-referidos/1.0"}
if KEY.startswith("eyJ"):
    H["Authorization"] = "Bearer " + KEY


def usuarios():
    page = 1
    while True:
        req = urllib.request.Request(f"{SB}/auth/v1/admin/users?page={page}&per_page=1000", headers=H)
        with urllib.request.urlopen(req, timeout=60) as r:
            j = json.loads(r.read() or b"{}")
        us = j.get("users", []) if isinstance(j, dict) else j
        yield from us
        if len(us) < 1000:
            return
        page += 1


def cifrar(codigo, plan, link):
    import hashlib
    c, i, suf = codigo.strip().lower(), int(plan), link.strip().rsplit("/", 1)[-1]
    k = hashlib.sha256(f"blref|{c}|{i}".encode()).digest()
    assert len(suf) <= 32
    chk = hashlib.sha256(f"blchk|{c}|{i}".encode()).hexdigest()[:16]
    print(f"['{chk}', '{bytes(a ^ b for a, b in zip(suf.encode(), k)).hex()}']")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--cifrar":
        return cifrar(*sys.argv[2:5])
    filtro = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()
    hoy = (dt.datetime.utcnow() - dt.timedelta(hours=3)).date().isoformat()
    filas = []
    for u in usuarios():
        m = u.get("user_metadata") or {}
        ref = str(m.get("ref") or "").lower()
        if not ref or (filtro and ref != filtro):
            continue
        ph = str((u.get("app_metadata") or {}).get("pro_hasta") or "")[:10]
        filas.append((ref, m.get("ref_plan") or "", str(m.get("ref_at") or "")[:10], u.get("email") or "", ph if ph >= hoy else ""))
    filas.sort(key=lambda f: (f[0], f[2]))
    print(f"{'código':<14} {'plan':<9} {'tocó':<10} {'PRO hasta':<10} mail")
    for f in filas:
        print(f"{f[0]:<14} {f[1]:<9} {f[2]:<10} {f[4] or '-':<10} {f[3]}")
    tot, pro = Counter(f[0] for f in filas), Counter(f[0] for f in filas if f[4])
    print("\nResumen:")
    for c in sorted(tot):
        print(f"  {c}: {tot[c]} tocaron el código, {pro[c]} con PRO vigente")
    if not filas:
        print("  Nadie tocó un código todavía.")


if __name__ == "__main__":
    main()
