// Lee las señales de las tarjetas «Oportunidades que detecta la página» y «Volumen inusual» del Inicio, con la misma cuenta que ve el usuario.
// Abre la página servida desde la copia del repo (los data/ de la última foto y los precios en vivo de data912) en Chrome sin pantalla.
// Uso: node scripts/senales.js http://localhost:8765/index.html > /tmp/senales.json   (lo llama scripts/alertas.py)
// Necesita playwright-core (npm i --prefix /tmp/pw playwright-core) y Chrome (el de los runners de GitHub, o CHROME=ruta).
const fs = require('fs');
let pw; for (const p of [process.env.PW_DIR, '/tmp/pw/node_modules/playwright-core', 'playwright-core', 'playwright']) { if (!p) continue; try { pw = require(p); break; } catch (e) { } }
if (!pw) { console.error('sin playwright-core'); process.exit(2); }
const exe = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser'].filter(p => p && fs.existsSync(p) && fs.statSync(p).isFile())[0];
(async () => {
  const b = await pw.chromium.launch(Object.assign({ args: ['--no-sandbox'] }, exe ? { executablePath: exe } : {}));
  try {
    const p = await b.newPage({ viewport: { width: 1400, height: 1000 } });
    await p.route(/bonerio-vivo|googletagmanager|google-analytics|supabase\.co/, r => r.abort());
    await p.goto(process.argv[2] || 'http://localhost:8765/index.html', { waitUntil: 'domcontentloaded', timeout: 60000 });
    const leer = () => p.evaluate(() => {
      const it = id => Array.from(document.querySelectorAll('#' + id + ' .it')).map(x => ({ tag: (x.querySelector('.tg') || {}).textContent || '', t: (x.querySelector('b') || {}).textContent || '', d: x.getAttribute('title') || '' }));
      const v = document.getElementById('hmVOLb'), o = document.getElementById('hmOPPb');
      const listo = !!(window.VOLX && window.VOLX.spk) && o && !/Calculando/.test(o.textContent) && v && !/Calculando|Cargando/.test(v.textContent);
      let raw = null; try { raw = window.HMSIGF ? window.HMSIGF() : null; } catch (e) { raw = null; } // los datos crudos, para las alertas con umbral propio (volx, fwdz, rotx)
      return { listo, opp: it('hmOPPb'), vol: it('hmVOLb'), raw };
    });
    let r = null; const t0 = Date.now();
    while (Date.now() - t0 < 90000) { await p.waitForTimeout(5000); r = await leer(); if (r.listo && Date.now() - t0 > 25000) break; } // los forwards y las rotaciones llegan unos segundos después del volumen
    // la lista completa de Oportunidades (plegada muestra solo algunas)
    await p.evaluate(() => { const x = document.querySelector('#hmOPP [data-opx]'); if (x && /Ver las/.test(x.textContent)) x.click(); });
    await p.waitForTimeout(800); r = await leer();
    process.stdout.write(JSON.stringify({ ts: new Date().toISOString(), listo: r.listo, opp: r.opp, vol: r.vol, raw: r.raw }));
  } finally { await b.close(); }
})().catch(e => { console.error(e.message || e); process.exit(1); });
