"""Soberanos comparables: TIR y duración de bonos en dólares de Nigeria, Egipto y El Salvador
(precios de las bolsas alemanas en ariva.de, por ISIN) contra los Globales argentinos (cierre en cable
de data/closes.json y flujos de data/flujos_dolares.csv). Guarda data/soberanos.json con el día y la historia.
Convención: TIR efectiva anual (como la página), precio sucio = limpio + corrido (30/360) en los de afuera."""
import csv, datetime as dt, html, json, os, re, statistics, time, urllib.request

OUT = 'data/soberanos.json'
# país, ISIN, cupón anual %, vencimiento (bullet, cupón semestral)
BONOS = [
    ('Nigeria', 'XS1717011982', 6.5, '2027-11-28'), ('Nigeria', 'XS2384698994', 6.125, '2028-09-28'),
    ('Nigeria', 'XS2445169985', 8.375, '2029-03-24'), ('Nigeria', 'XS1777972511', 7.143, '2030-02-23'),
    ('Nigeria', 'XS1910827887', 8.747, '2031-01-21'), ('Nigeria', 'XS2948511949', 9.625, '2031-06-09'),
    ('Nigeria', 'XS1566179039', 7.875, '2032-02-16'), ('Nigeria', 'XS2384701020', 7.375, '2033-09-28'),
    ('Nigeria', 'XS2948512913', 10.375, '2034-12-09'), ('Nigeria', 'XS1777972941', 7.696, '2038-02-23'),
    ('Nigeria', 'XS1717013095', 7.625, '2047-11-28'), ('Nigeria', 'XS2384704800', 8.25, '2051-09-28'),
    ('Egipto', 'XS1558078736', 7.5, '2027-01-31'), ('Egipto', 'XS1775618439', 6.588, '2028-02-21'),
    ('Egipto', 'XS1953057061', 7.6003, '2029-03-01'), ('Egipto', 'XS2079842642', 7.0529, '2032-01-15'),
    ('Egipto', 'XS0505478684', 6.875, '2040-04-30'), ('Egipto', 'XS1558078496', 8.5, '2047-01-31'),
    ('Egipto', 'XS1953057491', 8.7002, '2049-03-01'),
    ('El Salvador', 'USP01012BX31', 8.625, '2029-02-28'), ('El Salvador', 'USP01012AN67', 7.65, '2035-06-15'),
    ('El Salvador', 'USP01012AR71', 7.625, '2041-02-01'), ('El Salvador', 'USP01012CA29', 7.125, '2050-01-20'),
    ('El Salvador', 'USP01012CC84', 9.5, '2052-07-15'),
]
GD = ['GD29', 'GD30', 'GD35', 'GD38', 'GD41', 'GD46']
UA = {'User-Agent': 'Mozilla/5.0 (compatible; bonerio-local/1.0)'}
D = lambda s: dt.date.fromisoformat(s)
num = lambda s: float(s.replace('.', '').replace(',', '.'))


def precio(isin):
    """Precio limpio (% del nominal): la mitad entre compra y venta de Stuttgart o Tradegate; si no hay puntas, la mediana de los últimos."""
    req = urllib.request.Request('https://www.ariva.de/%s/kurse/handelsplaetze' % isin, headers=UA)
    s = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'ignore')
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', s, flags=re.S)
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))
    i = t.find('Geld- und Briefkurse')
    if i < 0: return None
    last, quotes = t[:i], t[i:i + 3000]
    for bolsa in ('Stuttgart', 'Tradegate BSX', 'Hamburg', 'Frankfurt'):
        m = re.search(re.escape(bolsa) + r' [\d.]+ ([\d.,]+) %\$ ([\d.,]+) %\$', quotes)
        if m:
            b, a = num(m.group(1)), num(m.group(2))
            if 0 < b <= a < b * 1.04: return round((a + b) / 2, 3)
    v = [num(x) for x in re.findall(r'(?:Stuttgart|Frankfurt|München|Hamburg|Düsseldorf|Gettex) ([\d.,]+) %\$', last)]
    return round(statistics.median(v), 3) if v else None


def flujos(cup, vto, s):
    v, out, d = D(vto), [], D(vto)
    while d > s:
        out.append((d, cup / 2)); m = d.month - 6; y = d.year
        if m <= 0: m += 12; y -= 1
        d = d.replace(year=y, month=m, day=min(d.day, 28 if m == 2 else 30 if m in (4, 6, 9, 11) else 31))
    out.reverse(); out[-1] = (out[-1][0], out[-1][1] + 100)
    ant = d  # fecha del último cupón pagado
    p30 = lambda a, b: (b.year - a.year) * 360 + (b.month - a.month) * 30 + (min(b.day, 30) - min(a.day, 30))
    return out, cup / 2 * p30(ant, s) / 180


def tir(fl, s, P):
    pv = lambda r: sum(c / (1 + r) ** ((d - s).days / 365) for d, c in fl)
    lo, hi = -0.5, 5.0
    if (pv(lo) - P) * (pv(hi) - P) > 0: return None
    for _ in range(100):
        m = (lo + hi) / 2
        if (pv(lo) - P) * (pv(m) - P) <= 0: hi = m
        else: lo = m
    y, h = (lo + hi) / 2, 1e-4
    return y, (pv(y - h) - pv(y + h)) / (2 * h * pv(y))


def habil(d, n):
    while n:
        d += dt.timedelta(1)
        if d.weekday() < 5: n -= 1
    return d


def main():
    hoy = dt.date.today(); s = habil(hoy, 1)
    J = json.load(open(OUT)) if os.path.exists(OUT) else {'h': {}}
    rows = []
    for pais, isin, cup, vto in BONOS:
        try: P = precio(isin)
        except Exception as e: print(isin, e); P = None
        time.sleep(1.5)
        if not P: continue
        fl, ac = flujos(cup, vto, s); r = tir(fl, s, P + ac)
        if not r or not (0 < r[0] < 1): continue
        rows.append([pais, isin, cup, vto, P, round(r[0] * 100, 3), round(r[1], 3)])
    C = json.load(open('data/closes.json')).get('C', {})
    dC = max(C) if C else None; F = {}
    for r in csv.DictReader(open('data/flujos_dolares.csv')):
        F.setdefault(r['Ticker'], []).append((D(r['Fecha de pago']), float(r['Cupón']) + float(r['Amortización'])))
    sA = habil(D(dC), 1) if dC else s
    for k in GD:
        P = C.get(dC, {}).get(k) if dC else None
        if not P or k not in F: continue
        r = tir([x for x in F[k] if x[0] > sA], sA, P)
        if r: rows.append(['Argentina', k, None, max(x[0] for x in F[k]).isoformat(), P, round(r[0] * 100, 3), round(r[1], 3)])
    if not any(r[0] != 'Argentina' for r in rows): print('sin precios de afuera'); return
    f = hoy.isoformat(); H = J.get('h', {})
    for r in rows:
        a = [x for x in H.get(r[1], []) if x[0] != f] + [[f, r[5]]]; H[r[1]] = a[-800:]
    json.dump({'fuente': 'ariva.de (bolsas alemanas, punta media) y cierre en cable de BYMA', 'fecha': f, 'b': rows, 'h': H}, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(rows), 'bonos')


if __name__ == '__main__':
    main()
