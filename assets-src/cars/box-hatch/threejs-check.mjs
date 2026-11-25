// Renders GLB files in headless three.js, the way the game shows them.
//   node threejs-check.mjs <out.png> <file.glb,file.glb,...>
// Paths may be absolute or relative to this folder. Writes <out>.png (all views), <out>_NN.png and <out>.json.
import http from 'node:http';
import { readFileSync, existsSync, writeFileSync } from 'node:fs';
import { join, extname, dirname, resolve, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
const HERE = dirname(fileURLToPath(import.meta.url));
const GAME = 'game/node_modules/';
const require = createRequire(GAME);
const { chromium } = require('playwright-core');
const [out, list] = process.argv.slice(2);
const files = list.split(',').map((f) => resolve(HERE, f));
const types = { '.html': 'text/html', '.js': 'text/javascript', '.glb': 'model/gltf-binary', '.wasm': 'application/wasm', '.json': 'application/json' };
const srv = http.createServer((q, r) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  let f = null;
  if (u === '/') f = join(HERE, 'threejs-check.html');
  else if (u.startsWith('/three/')) f = join(GAME, 'three', u.slice(7));
  else if (u.startsWith('/files/')) f = files[Number(u.slice(7).split('-')[0])];
  if (!f || f.includes('..') || !existsSync(f)) { r.writeHead(404); r.end('no'); return; }
  r.writeHead(200, { 'content-type': types[extname(f)] || 'application/octet-stream' }); r.end(readFileSync(f));
}).listen(0, '127.0.0.1');
await new Promise((r) => srv.on('listening', r));
const port = srv.address().port;
const shell = process.env.CHROME;
const browser = await chromium.launch({ headless: true, executablePath: existsSync(shell) ? shell : undefined, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--mute-audio'] });
const page = await browser.newPage({ viewport: { width: 2400, height: 1060 } });
const errs = [];
page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.type() + ': ' + m.text().slice(0, 300)); });
page.on('pageerror', (e) => errs.push('pageerror: ' + String(e).slice(0, 300)));
const names = files.map((f, i) => `${i}-${basename(f)}`);
await page.goto(`http://127.0.0.1:${port}/?files=${names.join(',')}`);
try { await page.waitForFunction(() => document.title === 'done', null, { timeout: 240000 }); } catch (e) { errs.push('timeout'); }
const rep = await page.evaluate(() => window.__report || null);
await page.screenshot({ path: out, fullPage: true });
const shots = await page.evaluate(() => window.__shots || []);
for (const [i, s] of shots.entries()) writeFileSync(out.replace(/\.png$/, `_${String(i).padStart(2, '0')}.png`), Buffer.from(s.data.split(',')[1], 'base64'));
await browser.close(); srv.close();
writeFileSync(out.replace(/\.png$/, '.json'), JSON.stringify({ rep, errs }, null, 1));
console.log(JSON.stringify(rep, null, 1)); console.log('ERRS', errs.length, errs.slice(0, 12).join('\n'));
