"""Fechas de eventos para el estudio de evento del Graficador: data/eventos.json.
ipc: el día que el INDEC publicó (o publicará) el IPC, de sus calendarios de difusión semestrales (PDF).
fomc: el día de la decisión de la Fed (último día de cada reunión programada)."""
import io, json, re, sys, datetime as dt, urllib.request
from pypdf import PdfReader

MES = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
FOMC = ["2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
        "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
        "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
        "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28", "2026-12-09"]
try:
    old = json.load(open("data/eventos.json"))
except Exception:
    old = {}
ipc = {d: 1 for d in old.get("ipc", [])}
hoy = dt.date.today()
for y in range(2023, hoy.year + 2):
    for s in (1, 2):
        u = f"https://www.indec.gob.ar/ftp/cuadros/publicaciones/calendario_{s}sem{y}.pdf"
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
            tx = " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages)
        except Exception as e:
            print(u, "no", str(e)[:80]); continue
        tx = re.sub(r"\s+", " ", tx)
        n = 0
        # «12 JU Índice de precios al consumidor (IPC) ... octubre de 2026»: el día de publicación y el mes al que se refiere (se publica el mes siguiente)
        for m in re.finditer(r"(\d{1,2}) (?:LU|MA|MI|JU|VI|SÁ|SA|DO) [ÍI]ndice de precios al consumidor \(IPC\)(.{0,140}?)(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre) (?:de )?(\d{4})", tx, re.I):
            d, mm, yy = int(m.group(1)), MES[m.group(3).lower()], int(m.group(4))
            py, pm = (yy + 1, 1) if mm == 12 else (yy, mm + 1)
            try:
                ipc[dt.date(py, pm, d).isoformat()] = 1; n += 1
            except ValueError:
                pass
        print(u, "ipc", n)
        if not n:
            i = tx.find("precios al consumidor"); print("  muestra:", tx[max(0, i - 80):i + 160])
out = {"nota": "Generado por scripts/save_eventos.py", "ipc": sorted(ipc), "fomc": FOMC}
json.dump(out, open("data/eventos.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("ipc", len(out["ipc"]), out["ipc"][-5:])
sys.exit(0)
