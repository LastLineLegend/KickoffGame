// node check.mjs <cars,comma> <out.png> [dir]
import http from 'node:http';
import { readFileSync, existsSync, writeFileSync } from 'node:fs';
import { join, extname } from 'node:path';
import { createRequire } from 'node:module';
const require = createRequire('game/node_modules/');
const { chromium } = require('playwright-core');
const S = 'work';
const roots = { '/three/': 'game/node_modules/three/', '/final/': S + '/final/', '/out/': S + '/out/', '/delivered/': 'assets-src/cars/' };
const types = { '.html': 'text/html', '.js': 'text/javascript', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm', '.json': 'application/json' };
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  let f = u === '/' ? join(S, 'three/index.html') : null;
  for (const [p, d] of Object.entries(roots)) if (u.startsWith(p)) f = join(d, u.slice(p.length));
  if (!f || f.includes('..') || !existsSync(f)) { r.writeHead(404); r.end('no'); return; }
  r.writeHead(200, { 'content-type': types[extname(f)] || 'application/octet-stream' }); r.end(readFileSync(f));
}).listen(0, '127.0.0.1');
await new Promise(r => srv.on('listening', r));
const port = srv.address().port;
const [cars, out, dir = 'final'] = process.argv.slice(2);
const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1920, height: 900 } });
const errs = [];
page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.type() + ': ' + m.text().slice(0, 300)); });
page.on('pageerror', e => errs.push('pageerror: ' + String(e).slice(0, 300)));
await page.goto(`http://127.0.0.1:${port}/?cars=${cars}&dir=${dir}`);
try { await page.waitForFunction(() => document.title === 'done', null, { timeout: 240000 }); } catch (e) { errs.push('timeout'); }
const rep = await page.evaluate(() => window.__report || null);
await page.screenshot({ path: out, fullPage: true });
const shots = await page.evaluate(() => window.__shots || []);
for (const [i, s] of shots.entries()) writeFileSync(out.replace(/\.png$/, `_${String(i).padStart(2, '0')}.png`), Buffer.from(s.data.split(',')[1], 'base64'));
await browser.close(); srv.close();
writeFileSync(out.replace(/\.png$/, '.json'), JSON.stringify({ rep, errs }, null, 1));
console.log(JSON.stringify(rep, null, 1)); console.log('ERRS', errs.length, errs.slice(0, 12).join('\n'));
