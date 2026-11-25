// Checks that the brake calipers do not spin with the wheels: drives forward and prints, for the front-left wheel, the
// wheel's spin and where the caliper sits (angle round the axle, in the car's frame) at a few moments.
import { open } from 'file:///game/scripts/lib.mjs';
const { browser, page, errors } = await open({ query: '?manual=1&car=box-hatch&noui&nobot&noaudio', width: 640, height: 360 });
const out = await page.evaluate(() => {
  const g = window.__game; const rows = [];
  g.world.ballGone = true; g.player.place(0, -2000, 17, 1.5708);
  for (let i = 0; i < 60; i += 2) g.stepFrames(2);
  g.input.script = () => ({ throttle: 1 });
  const vis = g.visuals[g.world.cars.indexOf(g.player)];
  for (let k = 0; k < 5; k++) {
    for (let i = 0; i < 14; i += 2) g.stepFrames(2);
    const node = vis.steer[1];
    let cal = null; node.traverse((o) => { if (o.name.endsWith('_caliper')) cal = o; });
    if (!cal) { rows.push('no caliper under ' + node.name); continue; }
    const e = cal.matrixWorld.elements, n = node.matrixWorld.elements, r = vis.root.matrixWorld.elements;
    // where a point on the caliper's own +Z axis ends up, measured in the car root's frame
    const dir = [e[8], e[9], e[10]];
    const up = [r[4], r[5], r[6]], fw = [r[8], r[9], r[10]];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    rows.push({ wheel: node.name, spin: +node.rotation.x.toFixed(2), caliper_axis_vs_car: [+dot(dir, fw).toFixed(3), +dot(dir, up).toFixed(3)], hasHook: typeof cal.onBeforeRender === 'function', parent: cal.parent.type });
  }
  return rows;
});
console.log(JSON.stringify(out, null, 1));
if (errors.length) console.log('ERRORS', errors.slice(0, 5));
await browser.close();
