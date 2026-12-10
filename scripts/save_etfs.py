"""ETFs, DXY y ADRs argentinos (cierre diario, sin ajustar por dividendos) para el Graficador: data/etf/<TICKER>.json con {"d": [[fecha, cierre], ...]}."""
import json, os, sys
import yfinance as yf

T = {"EMHY": "iShares J.P. Morgan EM High Yield Bond", "EMB": "iShares J.P. Morgan USD Emerging Markets Bond", "HYG": "iShares iBoxx High Yield Corporate Bond",
     "LQD": "iShares iBoxx Investment Grade Corporate Bond", "TLT": "iShares 20+ Year Treasury Bond", "ARGT": "Global X MSCI Argentina",
     "DX-Y.NYB": "Índice dólar (DXY)", "EWZ": "iShares MSCI Brazil"}
# ADRs argentinos en Nueva York (el ticker local va en la página: el CCL implícito sale de los dos precios)
ADR = {"YPF": "YPFD", "GGAL": "GGAL", "BMA": "BMA", "BBAR": "BBAR", "SUPV": "SUPV", "PAM": "PAMP", "CEPU": "CEPU", "TGS": "TGSU2", "TEO": "TECO2",
       "LOMA": "LOMA", "CRESY": "CRES", "IRS": "IRSA", "EDN": "EDN", "VIST": "VIST", "TX": "TXAR"}
T.update({k: "ADR " + k for k in ADR})
os.makedirs("data/etf", exist_ok=True)
ok = 0
for t, nm in T.items():
    try:
        h = yf.Ticker(t).history(start="2020-01-01", auto_adjust=False)
        r = [[i.strftime("%Y-%m-%d"), round(float(c), 4)] for i, c in h["Close"].dropna().items()]
        if len(r) < 100:
            print(t, "pocos datos", len(r)); continue
        json.dump({"t": t, "n": nm, "d": r}, open(f"data/etf/{t.replace('-Y.NYB', 'Y')}.json", "w"), separators=(",", ":"))
        ok += 1; print(t, len(r), r[-1])
    except Exception as e:
        print(t, "error", e)
sys.exit(0 if ok else 1)
