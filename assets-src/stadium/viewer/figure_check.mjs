// Checks that the crowd's custom attribute _FIGURE arrives intact in three.js on the compressed GLB, by comparing it
// corner by corner (sums over every triangle corner, which welding and reordering do not change) with the raw export.
//   node figure_check.mjs [--a /out/stadium_final.glb] [--b /out/stadium_raw.glb]     (needs `node serve.mjs` running)
import { chromium } from 'file:///game/node_modules/playwright/index.mjs';
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : (process.argv[i + 1] ?? true); };
const CHROME = process.env.CHROME ?? process.env.PATCH_CHROME ?? undefined;
const base = 'http://127.0.0.1:' + arg('port', 5591) + '/';
const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ['--mute-audio', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-gpu'] });
const page = await browser.newPage({ viewport: { width: 640, height: 360 } });
const read = async (url) => {
  await page.goto(base + '?url=' + encodeURIComponent(url), { waitUntil: 'load' });
  await page.waitForFunction(() => window.__ready === true, null, { timeout: 120000 });
  return page.evaluate(() => window.__view.figureReport());
};
const A = await read(arg('a', '/out/stadium_final.glb'));
const B = await read(arg('b', '/out/stadium_raw.glb'));
let ok = true;
for (const name of Object.keys(A)) {
  const a = A[name], b = B[name];
  console.log(name, JSON.stringify(a));
  if (a.missing || !b || b.missing) { ok = false; console.log('  MISSING'); continue; }
  const same = a.corners === b.corners && a.standingCorners === b.standingCorners && a.wNot0or1 === 0 &&
    a.cornerSum.every((v, i) => Math.abs(v - b.cornerSum[i]) <= 1e-4 * Math.max(1, Math.abs(b.cornerSum[i]))) &&
    a.min.every((v, i) => v === b.min[i]) && a.max.every((v, i) => v === b.max[i]) && a.verts === a.positions && a.itemSize === 4;
  console.log('  raw export:', JSON.stringify({ corners: b.corners, cornerSum: b.cornerSum, standingCorners: b.standingCorners, min: b.min, max: b.max }));
  console.log(same ? '  SAME as raw export' : '  DIFFERENT');
  ok = ok && same;
}
console.log(ok && Object.keys(A).length === 4 ? 'FIGURE ATTRIBUTE OK on 4 crowd meshes' : 'FIGURE ATTRIBUTE PROBLEM');
await browser.close();
