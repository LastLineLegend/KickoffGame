// Screenshots of the check page in headless Chromium (muted, GPU): node shot.mjs --tag t1 [--views a,b] [--width 1280]
// Needs `node serve.mjs` running. Views match preview.py.
import { chromium } from 'file:///game/node_modules/playwright/index.mjs';
import { mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : (process.argv[i + 1] ?? true); };
const CHROME = process.env.CHROME ?? process.env.PATCH_CHROME ?? undefined;
const VIEWS = {
  a_blue_end_to_orange: [[0, 1.2, -45], [0, 1.2, 50], 110],
  b_centre_to_orange_goal: [[0, 1.2, 0], [0, 1.2, 50], 110],
  c_centre_to_blue_goal: [[0, 1.2, 0], [0, 1.2, -50], 110],
  d_centre_to_east: [[0, 1.2, 0], [40, 1.2, 0], 110],
  e_centre_to_west: [[0, 1.2, 0], [-40, 1.2, 0], 110],
  f_corner: [[30, 1.2, 30], [40, 3.0, 50], 110],
  g_jump_east_up: [[0, 12, 0], [40, 26, 20], 110],
  h_jump_west_up: [[0, 12, 0], [-40, 30, -25], 110],
  i_jump_orange: [[0, 12, 0], [0, 14, 50], 110],
  j_wall_run_east: [[36.5, 1.3, -22], [39, 4.0, 10], 110],
  k_goal_close_blue: [[4, 1.2, -30], [0, 3.0, -50], 110],
  l_aerial: [[150, 135, -185], [0, 8, 0], 55],
  m_wall_run_west: [[-36.5, 1.3, 14], [-39, 3.5, -12], 110],
  n_zoom_east: [[0, 1.2, 0], [60, 9, 8], 28],
};
const tag = arg('tag', 't');
const only = arg('views', '');
const width = +arg('width', 1280);
const extra = arg('query', '');
const base = 'http://127.0.0.1:' + arg('port', 5591) + '/';
const out = fileURLToPath(new URL('../previews/', import.meta.url));
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ['--mute-audio', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-gpu'] });
const page = await browser.newPage({ viewport: { width, height: Math.round(width * 9 / 16) }, deviceScaleFactor: 1 });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
let views = Object.entries(VIEWS).filter(([k]) => !only || only.split(',').some((o) => k.startsWith(o)));
if (arg('pos', '')) views = [[arg('name', 'custom'), [arg('pos').split(',').map(Number), arg('look').split(',').map(Number), +arg('hfov', 110)]]];
await page.goto(base + '?' + extra, { waitUntil: 'load' });
await page.waitForFunction(() => window.__ready === true, null, { timeout: 60000 });
console.log(JSON.stringify(await page.evaluate(() => ({ names: window.__view.names, loadMs: window.__view.loadMs }))));
for (const [name, [p, l]] of views) {
  const f = views.find(([k]) => k === name)[1][2];
  await page.evaluate(([p, l, f]) => {
    const v = window.__view;
    v.pos.set(...p); v.look.set(...l);
    const cam = v.camera;
    cam.fov = (2 * Math.atan(Math.tan((f * Math.PI) / 360) / cam.aspect) * 180) / Math.PI;
    cam.updateProjectionMatrix(); cam.position.copy(v.pos); cam.lookAt(v.look);
    v.renderer.render(v.scene, cam);
    return new Promise((r) => requestAnimationFrame(() => { v.renderer.render(v.scene, cam); requestAnimationFrame(r); }));
  }, [p, l, f]);
  await page.screenshot({ path: out + tag + '_' + name + '.png' });
  console.log('wrote', tag + '_' + name + '.png', JSON.stringify(await page.evaluate(() => window.__view.info())));
}
if (errors.length) console.log('ERRORS', errors.slice(0, 8));
await browser.close();
