"""ETFs, DXY y ADRs argentinos (cierre diario, sin ajustar por dividendos) para el Graficador: data/etf/<TICKER>.json con {"d": [[fecha, cierre], ...]}."""
import json, os, sys
import yfinance as yf

T = {"EMHY": "iShares J.P. Morgan EM High Yield Bond", "EMB": "iShares J.P. Morgan USD Emerging Markets Bond", "HYG": "iShares iBoxx High Yield Corporate Bond",
     "LQD": "iShares iBoxx Investment Grade Corporate Bond", "TLT": "iShares 20+ Year Treasury Bond", "ARGT": "Global X MSCI Argentina",
     "DX-Y.NYB": "Índice dólar (DXY)", "EWZ": "iShares MSCI Brazil",
     "AGG": "iShares Core US Aggregate Bond", "IEF": "iShares 7-10 Year Treasury Bond", "SHY": "iShares 1-3 Year Treasury Bond", "TIP": "iShares TIPS Bond", "BIL": "SPDR Bloomberg 1-3 Month T-Bill"}
# ADRs argentinos en Nueva York (el ticker local va en la página: el CCL implícito sale de los dos precios)
ADR = {"YPF": "YPFD", "GGAL": "GGAL", "BMA": "BMA", "BBAR": "BBAR", "SUPV": "SUPV", "PAM": "PAMP", "CEPU": "CEPU", "TGS": "TGSU2", "TEO": "TECO2",
       "LOMA": "LOMA", "CRESY": "CRES", "IRS": "IRSA", "EDN": "EDN", "VIST": "VIST", "TX": "TXAR"}
T.update({k: "ADR " + k for k in ADR})
# futuros de commodities (contrato más cercano, continuo de Yahoo): energía, metales y agro
FUT = {"BZ=F": "Petróleo Brent (futuro)", "CL=F": "Petróleo WTI (futuro)", "NG=F": "Gas natural Henry Hub (futuro)", "RB=F": "Nafta RBOB (futuro)",
       "HO=F": "Gasoil / heating oil (futuro)", "GC=F": "Oro (futuro)", "SI=F": "Plata (futuro)", "HG=F": "Cobre (futuro)",
       "ZS=F": "Soja (futuro)", "ZM=F": "Harina de soja (futuro)", "ZL=F": "Aceite de soja (futuro)", "ZC=F": "Maíz (futuro)", "ZW=F": "Trigo (futuro)"}
T.update(FUT)
os.makedirs("data/etf", exist_ok=True)
ok = 0
for t, nm in T.items():
    try:
        h = yf.Ticker(t).history(start="2020-01-01", auto_adjust=False)
        r = [[i.strftime("%Y-%m-%d"), round(float(c), 4)] for i, c in h["Close"].dropna().items()]
        ad = [[i.strftime("%Y-%m-%d"), round(float(c), 4)] for i, c in h["Adj Close"].dropna().items()] if "Adj Close" in h and not t.endswith("=F") else []  # ajustado por dividendos: el total return
        if len(r) < 100:
            print(t, "pocos datos", len(r)); continue
        json.dump({"t": t, "n": nm, "d": r, **({"a": ad} if ad else {})}, open(f"data/etf/{t.replace('-Y.NYB', 'Y').replace('=F', '_F')}.json", "w"), separators=(",", ":"))
        ok += 1; print(t, len(r), r[-1])
    except Exception as e:
        print(t, "error", e)
sys.exit(0 if ok else 1)
