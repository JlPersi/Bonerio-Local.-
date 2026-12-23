/* Historial de las señales (Trade ideas): abre la página en Chromium, lee las ideas sugeridas de la rueda (rotaciones, bonos baratos
   contra su curva y pares de acciones, con sus precios) y las agrega a data/senales.json. La tarjeta «Historial de las señales» las valúa después.
   Uso: node scripts/senales_hist.js   (lo corre el cierre diario; necesita playwright con Chromium) */
const fs = require('fs'), path = require('path');
const { STUB, serve } = require('./reporte_web.js');
const ROOT = path.join(__dirname, '..'), OUT = path.join(ROOT, 'data', 'senales.json');
const wait = ms => new Promise(r => setTimeout(r, ms));

async function main() {
  const { chromium } = require('playwright');
  const srv = await serve(), base = 'http://127.0.0.1:' + srv.address().port;
  const b = await chromium.launch();
  const page = await b.newPage({ viewport: { width: 1400, height: 1000 }, serviceWorkers: 'block' });
  await page.route('**/supabase-js@*/**', r => r.fulfill({ body: STUB, contentType: 'application/javascript' }));
  await page.route('**/index.html', r => r.fulfill({ body: fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8').replace(/var FREE_HASTA = '[^']*'/, "var FREE_HASTA = '2099-01-01'"), contentType: 'text/html' }));
  await page.goto(base + '/index.html');
  const t0 = Date.now(); while (Date.now() - t0 < 60000 && !(await page.evaluate(() => window.PXQ && Object.keys(window.PXQ).length > 50 && window.ROTX).catch(() => false))) await wait(1000);
  await wait(5000);
  await page.evaluate(() => window.switchTab('pesos')); await wait(6000); // Curva Pesos arma las curvas que usan las rotaciones
  await page.evaluate(() => window.switchTab('trd'));
  let r = null; const t1 = Date.now();
  while (Date.now() - t1 < 90000) { r = await page.evaluate(() => window.TRDSG).catch(() => null); if (r && r.live > 0 && r.s.length) break; await wait(2000); }
  await b.close(); srv.close();
  if (!r || !r.s.length) { console.log('señales: no se pudieron leer'); return; }
  const day = (process.env.RUEDA || process.env.FORCE_DATE || new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10));
  let J = { d: {} }; try { J = JSON.parse(fs.readFileSync(OUT, 'utf8')); } catch (e) { }
  J.d = J.d || {}; J.d[day] = r.s.filter(s => (s.t === 'bar' ? s.p > 0 : s.pa > 0 && s.pb > 0)).map(s => { const o = {}; Object.keys(s).forEach(k => { const v = s[k]; o[k] = typeof v === 'number' ? +v.toPrecision(7) : v; }); return o; });
  const ks = Object.keys(J.d).sort(); ks.slice(0, Math.max(0, ks.length - 400)).forEach(k => delete J.d[k]); // un año y medio de ruedas
  fs.writeFileSync(OUT, JSON.stringify(J));
  console.log('señales', day, J.d[day].length);
}
main().catch(e => { console.error(e); process.exit(1); });
