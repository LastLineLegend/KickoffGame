// Flicker check: renders each view twice with the camera moved 3 cm sideways, and writes the difference (x6) as an image.
// Bright speckle = pixels that change a lot for a tiny move: aliasing on thin things, or z-fighting on a surface.
//   node shimmer.mjs --tag s1 [--views a,d]      (needs `node serve.mjs` running)
import { chromium } from 'file:///game/node_modules/playwright/index.mjs';
import { fileURLToPath } from 'node:url';
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : (process.argv[i + 1] ?? true); };
const CHROME = process.env.CHROME ?? process.env.PATCH_CHROME ?? undefined;
const VIEWS = {
  a_blue_end_to_orange: [[0, 1.2, -45], [0, 1.2, 50]],
  d_centre_to_east: [[0, 1.2, 0], [40, 1.2, 0]],
  e_centre_to_west: [[0, 1.2, 0], [-40, 1.2, 0]],
  g_jump_east_up: [[0, 12, 0], [40, 26, 20]],
  j_wall_run_east: [[36.5, 1.3, -22], [39, 4.0, 10]],
  l_aerial: [[150, 135, -185], [0, 8, 0]],
};
const tag = arg('tag', 's');
const only = arg('views', '');
const out = fileURLToPath(new URL('../previews/', import.meta.url));
const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ['--mute-audio', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--enable-gpu'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
await page.goto('http://127.0.0.1:' + arg('port', 5591) + '/?' + arg('query', ''), { waitUntil: 'load' });
await page.waitForFunction(() => window.__ready === true, null, { timeout: 60000 });
for (const [name, [p, l]] of Object.entries(VIEWS)) {
  if (only && !only.split(',').some((o) => name.startsWith(o))) continue;
  const stats = await page.evaluate(([p, l]) => {
    const v = window.__view;
    const gl = v.renderer.getContext();
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const grab = (dx) => {
      v.camera.position.set(p[0], p[1], p[2]);
      v.camera.lookAt(l[0], l[1], l[2]);
      v.camera.translateX(dx);
      v.renderer.render(v.scene, v.camera);
      const buf = new Uint8Array(w * h * 4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, buf);
      return buf;
    };
    const a = grab(0), b = grab(0.03);
    let cv = document.getElementById('diff');
    if (!cv) { cv = document.createElement('canvas'); cv.id = 'diff'; cv.style.cssText = 'position:fixed;left:0;top:0;width:100%;height:100%'; document.body.appendChild(cv); }
    cv.width = w; cv.height = h;
    const ctx = cv.getContext('2d');
    const img = ctx.createImageData(w, h);
    let hot = 0, sum = 0;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const i = (y * w + x) * 4, o = ((h - 1 - y) * w + x) * 4;
        const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
        if (d > 48) hot++;
        sum += d;
        const q = Math.min(255, d * 6);
        img.data[o] = q; img.data[o + 1] = q; img.data[o + 2] = q; img.data[o + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
    return { hotPct: +(100 * hot / (w * h)).toFixed(3), mean: +(sum / (w * h)).toFixed(3) };
  }, [p, l]);
  await page.screenshot({ path: out + tag + '_shimmer_' + name + '.png' });
  console.log(name, JSON.stringify(stats));
}
await browser.close();
