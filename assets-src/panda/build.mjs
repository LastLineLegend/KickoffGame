// Builds a body the game ships from its raw rigged model (Meshy 7.1, Mixamo skeleton) and a set of shared clips.
//   cd assets-src/panda && npm install && node build.mjs            (the panda, the body the game shows; needs src/rigged.glb, not in this repo)
//   BODY=fighter node build.mjs                                      (the stand-in panda of our own, ?body=fighter)
// in:  src/rigged.glb, src/fighter.glb   the rigged T-pose models as they came
//      CLIPRIG (env)               the rig the clips were made on (its rest orientations are the ones clips assume)
//      CLIPS (env)                 a GLB of clips made on that rig (rotation tracks per bone, one position track on the hips)
// out: ../../game/public/panda/<body>.glb   the body, re-bound to the clip rig's rest orientations, 1024 px webp texture
//      ../../game/public/panda/<body>.json  what the game needs to know about it
//      ../../game/public/panda/anims.glb    the clips the game plays (KEEP below), nothing else; the sprint is in sprint.glb
//
// Why re-bind: an auto-rigger fits the skeleton to each character, so every rig has its own rest rotations and a clip made
// on another body would bend this one wrong. Here each bone's REST ORIENTATION becomes the clip rig's; joint positions stay
// the panda's own. A rotation track then means the same world-space turn on both. The body is also scaled so its hips sit
// at the clip rig's hip height, so the one position track (hips) fits too. The game scales the whole thing to its size.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, quantize, prune, dedup, textureCompress, meshopt } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, '..', '..', 'game', 'public', 'panda');
const HTW = path.join(os.homedir(), 'Desktop/patch/hold-the-wall/game');
const CLIPRIG = process.env.CLIPRIG || path.join(HTW, 'assets-src/chars/_anims/knight/rigged.glb');
const CLIPS = process.env.CLIPS || path.join(os.homedir(), 'htw-merge/merged/assets/chars/anims.glb');
// game clip name -> clip in CLIPS
const KEEP = { idle: 'idle', run: 'run', sprint: 'sprint', cheer: 'cheer' };
const TEX = Number(process.env.TEX || 1024);
// each body: its source, what it wears in the team's colour (and between which heights, as shares of his own), and how far
// its dark end is lifted (1: not at all)
const BODIES = {
  panda: { src: 'rigged.glb', cloth: 'shorts', lo: 0.13, hi: 0.335, lift: 1, floor: 0 },
  fighter: { src: 'fighter.glb', cloth: 'sash', lo: 0.28, hi: 0.6, lift: 0.5, floor: 24 },
};
const BODY = process.env.BODY || 'panda', SPEC = BODIES[BODY];
if (!SPEC) throw new Error('no such body: ' + BODY);

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

const qmul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
const qconj = (a) => [-a[0], -a[1], -a[2], a[3]];
const qnorm = (a) => { const l = Math.hypot(a[0], a[1], a[2], a[3]) || 1; return [a[0] / l, a[1] / l, a[2] / l, a[3] / l]; };
const qrot = (q, v) => { const r = qmul(qmul(q, [v[0], v[1], v[2], 0]), qconj(q)); return [r[0], r[1], r[2]]; };
const vsub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const ID = [0, 0, 0, 1];
// column-major inverse of the rigid transform [q, p]
const invRigid = (q, p) => {
  const c = qconj(q), x = qrot(c, [1, 0, 0]), y = qrot(c, [0, 1, 0]), z = qrot(c, [0, 0, 1]), t = qrot(c, p).map((v) => -v);
  return [x[0], x[1], x[2], 0, y[0], y[1], y[2], 0, z[0], z[1], z[2], 0, t[0], t[1], t[2], 1];
};
const m4mul = (a, b) => { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };

// ---------- the clip rig: canonical bone orientations ----------
const rigDoc = await io.read(CLIPRIG);
const rigSkin = rigDoc.getRoot().listSkins()[0];
const rigJoints = rigSkin.listJoints();
const rigBones = rigJoints.map((j) => {
  const par = j.getParentNode();
  return { name: j.getName(), parent: rigJoints.includes(par) ? par.getName() : null, wq: qnorm(j.getWorldRotation()), wp: j.getWorldTranslation() };
});
const rig = { bones: rigBones, byName: Object.fromEntries(rigBones.map((b) => [b.name, b])), hipsY: rigBones[0].wp[1] };

// ---------- the body ----------
const doc = await io.read(path.join(HERE, 'src', SPEC.src));
const root = doc.getRoot(), skin = root.listSkins()[0], joints = skin.listJoints(), ibm = skin.getInverseBindMatrices();
if (root.listMeshes().length !== 1 || root.listMeshes()[0].listPrimitives().length !== 1) throw new Error('expected one mesh with one primitive');
const names = joints.map((j) => j.getName());
if (names.join() !== rig.bones.map((b) => b.name).join()) throw new Error('bone names differ from the clip rig:\n' + names.join() + '\n' + rig.bones.map((b) => b.name).join());
// the file's rest pose must be its bind pose, or re-binding below would move the mesh
let bindErr = 0;
joints.forEach((j, i) => { const m = m4mul(Array.from(j.getWorldMatrix()), ibm.getElement(i, [])); for (let k = 0; k < 16; k++) bindErr = Math.max(bindErr, Math.abs(m[k] - (k % 5 === 0 ? 1 : 0))); });
if (bindErr > 2e-3) throw new Error('rest pose is not the bind pose (' + bindErr + ')');
const wp = Object.fromEntries(joints.map((j) => [j.getName(), j.getWorldTranslation()]));
const s = rig.hipsY / wp[names[0]][1];
for (const k in wp) wp[k] = wp[k].map((v) => v * s);
const prim = root.listMeshes()[0].listPrimitives()[0], pos = prim.getAttribute('POSITION');
const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
for (let i = 0, p = []; i < pos.getCount(); i++) {
  pos.getElement(i, p);
  for (let k = 0; k < 3; k++) { p[k] *= s; min[k] = Math.min(min[k], p[k]); max[k] = Math.max(max[k], p[k]); }
  pos.setElement(i, p);
}
// The clips assume arms straight out to the sides. A model that came with them hanging lower is straightened here, mesh and
// joints together, or every clip would push his hands into his body.
{
  const ALIGN = /(Left|Right)(Arm|ForeArm)$/, next = { Arm: 'ForeArm', ForeArm: 'Hand' };
  const unit = (v) => { const l = Math.hypot(...v) || 1; return v.map((x) => x / l); };
  const between = (a, b) => qnorm([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0], 1 + a[0] * b[0] + a[1] * b[1] + a[2] * b[2]]);
  const D = {}, np = {};
  for (const b of rig.bones) {
    const k = b.name, par = b.parent;
    np[k] = par ? qrot(D[par], vsub(wp[k], wp[par])).map((v, i) => v + np[par][i]) : wp[k];
    const m = k.match(ALIGN);
    if (!m) { D[k] = par ? D[par] : ID; continue; }
    const c = k.slice(0, k.length - m[2].length) + next[m[2]];
    D[k] = between(unit(vsub(wp[c], wp[k])), unit(vsub(rig.byName[c].wp, rig.byName[k].wp)));
    if (!process.env.STRAIGHTEN && SPEC.cloth === 'shorts') { D[k] = par ? D[par] : ID; continue; } // (the panda came with his arms out)
    console.log('straightened', k, (2 * Math.acos(Math.min(1, Math.abs(D[k][3]))) * 180 / Math.PI).toFixed(0) + ' degrees');
  }
  const J = prim.getAttribute('JOINTS_0'), W8 = prim.getAttribute('WEIGHTS_0'), N = prim.getAttribute('NORMAL');
  for (let i = 0, p = [], n = [], j = [], w = []; i < pos.getCount(); i++) {
    pos.getElement(i, p); J.getElement(i, j); W8.getElement(i, w); if (N) N.getElement(i, n);
    const q = [0, 0, 0], m = [0, 0, 0], sum = w[0] + w[1] + w[2] + w[3] || 1;
    for (let k = 0; k < 4; k++) {
      if (!w[k]) continue;
      const b = names[j[k]], v = qrot(D[b], vsub(p, wp[b])), u = N ? qrot(D[b], n) : m;
      for (let c = 0; c < 3; c++) { q[c] += (w[k] / sum) * (v[c] + np[b][c]); if (N) m[c] += (w[k] / sum) * u[c]; }
    }
    pos.setElement(i, q); if (N) N.setElement(i, unit(m));
    for (let k = 0; k < 3; k++) { if (!i) { min[k] = Infinity; max[k] = -Infinity; } min[k] = Math.min(min[k], q[k]); max[k] = Math.max(max[k], q[k]); }
  }
  for (const k in np) wp[k] = np[k];
}
joints.forEach((j, i) => {
  const b = rig.byName[j.getName()], pq = b.parent ? rig.byName[b.parent].wq : ID, pp = b.parent ? wp[b.parent] : [0, 0, 0];
  j.setRotation(qnorm(qmul(qconj(pq), b.wq))); j.setTranslation(qrot(qconj(pq), vsub(wp[b.name], pp))); j.setScale([1, 1, 1]);
  ibm.setElement(i, invRigid(b.wq, wp[b.name]));
});
for (const a of root.listAnimations()) a.dispose();
prim.setAttribute('TANGENT', null);
const mat = prim.getMaterial();
mat.setName('panda').setMetallicFactor(0).setRoughnessFactor(1);
root.listMeshes()[0].setName('panda');
for (const n of root.listNodes()) if (n.getMesh()) { n.setName('body'); n.setTranslation([0, 0, 0]).setRotation(ID).setScale([1, 1, 1]); root.listScenes()[0].addChild(n); }
root.listScenes()[0].setName('panda');
const tex = mat.getBaseColorTexture();
const texSize = tex ? tex.getSize() : null;
// The colour picture's alpha says where his cloth is, so the game can dye it in the team's colour (render/panda.ts). A texel
// is cloth when the surface it paints is between the body's two heights (rest pose) and has the cloth's colour (below). Alpha runs from 1 (his own colour) down to MIN_A (cloth);
// never 0, so the encoder keeps the colour under it (the dye keeps the cloth's own light and dark).
const MIN_A = 55;
if (tex && process.env.MASK !== '0') {
  const [W, H] = tex.getSize();
  const { data } = await sharp(tex.getImage()).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const uv = prim.getAttribute('TEXCOORD_0'), idx = prim.getIndices();
  const hgt = new Float32Array(W * H).fill(-1); // rest height of the surface under each texel, as a share of his height; -1: no surface
  const A = [], B = [], C = [], pa = [], pb = [], pc = [];
  const top = max[1] - min[1];
  for (let t = 0; t < idx.getCount(); t += 3) {
    const i0 = idx.getScalar(t), i1 = idx.getScalar(t + 1), i2 = idx.getScalar(t + 2);
    uv.getElement(i0, A); uv.getElement(i1, B); uv.getElement(i2, C);
    pos.getElement(i0, pa); pos.getElement(i1, pb); pos.getElement(i2, pc);
    const x0 = A[0] * W, y0 = A[1] * H, x1 = B[0] * W, y1 = B[1] * H, x2 = C[0] * W, y2 = C[1] * H;
    const den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2);
    if (Math.abs(den) < 1e-9) continue;
    const xa = Math.max(0, Math.floor(Math.min(x0, x1, x2) - 1)), xb = Math.min(W - 1, Math.ceil(Math.max(x0, x1, x2) + 1));
    const ya = Math.max(0, Math.floor(Math.min(y0, y1, y2) - 1)), yb = Math.min(H - 1, Math.ceil(Math.max(y0, y1, y2) + 1));
    for (let y = ya; y <= yb; y++) for (let x = xa; x <= xb; x++) {
      const px = x + 0.5, py = y + 0.5;
      const w0 = ((y1 - y2) * (px - x2) + (x2 - x1) * (py - y2)) / den, w1 = ((y2 - y0) * (px - x2) + (x0 - x2) * (py - y2)) / den, w2 = 1 - w0 - w1;
      const e = -0.02; // a hair outside the triangle, so shared edges leave no gap
      if (w0 < e || w1 < e || w2 < e) continue;
      hgt[y * W + x] = ((w0 * pa[1] + w1 * pb[1] + w2 * pc[1]) - min[1]) / top;
    }
  }
  const ss = (a, b2, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b2 - a))); return t * t * (3 - 2 * t); };
  const LO = Number(process.env.CLOTH_LO ?? SPEC.lo), HI = Number(process.env.CLOTH_HI ?? SPEC.hi);
  let mask = new Float32Array(W * H).fill(-1);
  let n = 0;
  for (let i = 0; i < W * H; i++) {
    const h = hgt[i];
    if (h < 0) continue;
    const r = data[i * 4] / 255, g = data[i * 4 + 1] / 255, b = data[i * 4 + 2] / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), sat = mx > 0 ? (mx - mn) / mx : 0;
    // the shorts: whatever is neither the white of his belly nor the black of his legs; the sash: whatever is red
    const white = ss(0.62, 0.8, mx) * (1 - ss(0.1, 0.22, sat)), black = 1 - ss(0.13, 0.24, mx);
    const is = SPEC.cloth === 'shorts' ? (1 - white) * (1 - black) : ss(0.42, 0.6, sat) * ss(0.12, 0.25, r - Math.max(g, b));
    const m = ss(LO - 0.012, LO + 0.012, h) * (1 - ss(HI - 0.012, HI + 0.012, h)) * is;
    mask[i] = m;
    if (m > 0.5) n++;
  }
  // spread the answer into the gutters between islands, so filtering at a seam never mixes cloth with not-cloth
  for (let pass = 0; pass < 10; pass++) {
    const next = mask.slice();
    for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) {
      const i = y * W + x;
      if (mask[i] >= 0) continue;
      let sum = 0, k = 0;
      for (const o of [-1, 1, -W, W, -W - 1, -W + 1, W - 1, W + 1]) if (mask[i + o] >= 0) { sum += mask[i + o]; k++; }
      if (k) next[i] = sum / k;
    }
    mask = next;
  }
  // black fur and a charcoal jacket go to one black shape under the stadium's lights: the dark end is lifted
  const LIFT = Number(process.env.LIFT ?? SPEC.lift), FLOOR = SPEC.floor;
  if (LIFT !== 1) for (let i = 0; i < W * H; i++) if (mask[i] < 0.5) for (let c = 0; c < 3; c++) data[i * 4 + c] = Math.round(FLOOR + (255 - FLOOR) * Math.pow(data[i * 4 + c] / 255, LIFT));
  for (let i = 0; i < W * H; i++) data[i * 4 + 3] = Math.round(255 - (255 - MIN_A) * Math.max(0, mask[i]));
  console.log('cloth mask covers', (100 * n / (W * H)).toFixed(1) + '% of the texture');
  tex.setImage(await sharp(data, { raw: { width: W, height: H, channels: 4 } }).png().toBuffer()).setMimeType('image/png');
  if (process.env.MASKOUT) await sharp(data, { raw: { width: W, height: H, channels: 4 } }).extractChannel(3).png().toFile(process.env.MASKOUT);
}
await doc.transform(
  textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [TEX, TEX], quality: 90 }),
  weld(),
  quantize({ pattern: /^WEIGHTS_\d+$/, quantizeWeight: 8 }),
  prune(), dedup(),
  meshopt({ encoder: MeshoptEncoder, level: 'medium' }),
);
fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(path.join(OUT, BODY + '.glb'), await io.writeBinary(doc));
const p2 = doc.getRoot().listMeshes()[0].listPrimitives()[0];

// ---------- the clips ----------
const meta = {};
const want = new Map(Object.entries(KEEP).map(([k, v]) => [v, k]));
// the sprint is Mixamo's, so it goes in a file of its own that stays out of the repo (MISSING_ASSETS.md)
for (const [file, mine] of [['anims.glb', (k) => k !== 'sprint'], ['sprint.glb', (k) => k === 'sprint']]) {
  const adoc = await io.read(CLIPS);
  for (const a of adoc.getRoot().listAnimations()) {
    const key = want.get(a.getName());
    if (!key || !mine(key)) { for (const c of a.listChannels()) c.dispose(); for (const x of a.listSamplers()) x.dispose(); a.dispose(); continue; }
    a.setName(key);
    let dur = 0;
    for (const smp of a.listSamplers()) dur = Math.max(dur, smp.getInput().getMax([])[0]);
    meta[key] = +dur.toFixed(3);
  }
  await adoc.transform(prune(), dedup(), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
  fs.writeFileSync(path.join(OUT, file), await io.writeBinary(adoc));
}
for (const k of Object.keys(KEEP)) if (!(k in meta)) throw new Error('clip missing: ' + KEEP[k]);

const info = {
  made: new Date().toISOString().slice(0, 10),
  axes: 'three.js / glTF: forward +Z, up +Y; feet at about y = minY',
  height: +(max[1] - min[1]).toFixed(4), minY: +min[1].toFixed(4), min: min.map((v) => +v.toFixed(4)), max: max.map((v) => +v.toFixed(4)),
  hipsY: +rig.hipsY.toFixed(4), triangles: p2.getIndices().getCount() / 3, vertices: p2.getAttribute('POSITION').getCount(),
  texture: texSize ? `${texSize[0]} -> ${TEX}` : null, clips: meta,
  alpha: 'the colour picture\'s alpha is ' + MIN_A + '/255 on the ' + SPEC.cloth + ' (the team colour goes there) and 1 elsewhere', clothAlpha: MIN_A / 255,
};
fs.writeFileSync(path.join(OUT, BODY + '.json'), JSON.stringify(info, null, 1) + '\n');
console.log(info, BODY + '.glb', (fs.statSync(path.join(OUT, BODY + '.glb')).size / 1024).toFixed(0) + ' kB', 'anims.glb', (fs.statSync(path.join(OUT, 'anims.glb')).size / 1024).toFixed(0) + ' kB', 'scale', s.toFixed(3));
