// Auto quality, checked: with every frame made slow (?autoslow=<ms>) it should draw fewer pixels within seconds and
// note a lower tier for the next visit; at full speed it should change nothing.
//   node scripts/perf/autoq.mjs [slow ms, default 25]
import { chromium } from 'playwright';
import { CHROME, ARGS } from '../lib.mjs';
const url = process.env.GAME_URL ?? 'http://127.0.0.1:5580/';
const slow = Number(process.argv[2] ?? 25);
const b = await chromium.launch({ executablePath: CHROME, headless: true, args: ARGS });
const ctx = await b.newContext({ viewport: { width: 1600, height: 900 } });
const p = await ctx.newPage();
const logs = [];
p.on('console', (m) => { if (/auto quality/.test(m.text())) logs.push(m.text()); });
await p.goto(url + (slow ? `?noaudio&autoslow=${slow}` : '?noaudio'));
await p.waitForFunction(() => window.__loadTimes?.lift, null, { timeout: 60000 });
const read = () => p.evaluate(() => ({ ratio: window.__game.bundle.renderer.getPixelRatio(), tier: window.__game.bundle.quality, auto: window.__game.bundle.auto, learned: localStorage.getItem('carball.autoTier') }));
console.log('at lift', JSON.stringify(await read()));
for (let s = 5; s <= 20; s += 5) { await p.waitForTimeout(5000); console.log(`after ${s} s`, JSON.stringify(await read())); }
console.log(logs.join('\n'));
await b.close();
