// Auto quality: when the player leaves Quality on Auto, the game fits itself to the computer it is on, and to what else
// that computer is doing, so frames come on time.
//
// It wraps the game's frame (main.ts calls game.frame once per display frame) and measures, every frame: the time
// since the last one, the game's own JavaScript time and, where the browser has GPU timers, the GPU's time. From the
// times between display frames it learns the display's rate (60, 100, 144 Hz ...). Once a second it hands that second
// to render/autoctl.ts, which says what to change: the share of pixels drawn (a step of resolution costs nothing to
// switch, so it happens while playing) or drawing every other display frame on a fast display (72 on 144 Hz). It
// steps back up as soon as there is room again, as when another program stops using the GPU.
//
// A tier (shadows, detail, the finishing pass) would need shaders built again, which freezes the picture, so tiers only
// change between visits: what a visit settled on is kept for this computer's graphics chip (game/settings.ts
// AutoState) and the next visit starts from it, a tier down after settling on few pixels, a tier up after plenty of
// time to spare, never back to a tier it failed on. When the page hosting the game asks for a lower quality
// (window.patch.quality), that caps it too.
//
//   ?autoqlog: a line a second in the console. window.__autoq: what it sees and did (for tools: scripts/perf/autoq.mjs).
//   ?autoslow=<ms>: every frame made that much slower (JavaScript), for testing.
//   ?autostart=<rung>: start on this rung of resolution (0 full .. 5 half), for testing.

import * as THREE from 'three';
import type { Game } from '../game/game.ts';
import type { Subsystem } from '../game/systems.ts';
import { type Tier, gpuName, guessTier, readAutoState, writeAutoState } from '../game/settings.ts';
import { AutoController, type Failed, type Second, TIER_ORDER, nextVisit } from './autoctl.ts';

const Q = new URLSearchParams(typeof location !== 'undefined' ? location.search : '');
const SLOW_TEST = Number(Q.get('autoslow') ?? '') || 0;
const GPU_SLOW_TEST = Number(Q.get('gpuslow') ?? '') || 0;
const LOG = Q.has('autoqlog');

// ?gpuslow=<n> (or window.__autoqGpuSlow = n while it runs): a slower graphics chip, for testing. After each frame a
// full-screen pass adds n loops of work per pixel drawn, so it costs more the more pixels are drawn, as the game's own
// drawing does; it adds nothing to the picture.
let slow: { scene: THREE.Scene; cam: THREE.Camera; mat: THREE.ShaderMaterial } | null = null;
function slowGpu(renderer: THREE.WebGLRenderer, n: number): void {
  if (!slow) {
    const mat = new THREE.ShaderMaterial({
      uniforms: { uN: { value: 0 } },
      vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: 'uniform float uN; void main() { float a = 0.0; for (int i = 0; i < 16384; i++) { if (float(i) >= uN) break; a += sin(a + gl_FragCoord.x * 0.001 + float(i)); } gl_FragColor = vec4(a * 1e-30); }',
      transparent: true, blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, toneMapped: false,
    });
    const scene = new THREE.Scene();
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat);
    quad.frustumCulled = false;
    scene.add(quad);
    slow = { scene, cam: new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), mat };
  }
  slow.mat.uniforms.uN.value = n;
  const clear = renderer.autoClear;
  renderer.autoClear = false;
  renderer.setRenderTarget(null);
  renderer.render(slow.scene, slow.cam);
  renderer.autoClear = clear;
}
// display rates a measured interval snaps to
const RATES = [30, 48, 50, 60, 70, 72, 75, 85, 90, 100, 110, 120, 144, 160, 165, 170, 180, 200, 240, 360];
const snap = (ms: number): number => {
  const hz = 1000 / ms;
  let best = hz, err = Infinity;
  for (const r of RATES) {
    const e = Math.abs(r - hz) / r;
    if (e < 0.05 && e < err) { best = r; err = e; }
  }
  return 1000 / best;
};
const pct = (a: number[], p: number): number => {
  if (!a.length) return 0;
  const s = [...a].sort((x, y) => x - y);
  return s[Math.min(s.length - 1, Math.floor(p * s.length))];
};

type TimerExt = { TIME_ELAPSED_EXT: number; GPU_DISJOINT_EXT: number };
type Timer = { ext: TimerExt; gl: WebGL2RenderingContext; free: WebGLQuery[]; busy: WebGLQuery[] };

export type AutoView = {
  displayHz: number; scale: number; divider: number; tier: Tier; auto: boolean; gpuTimer: boolean;
  cpuMs: number; gpuMs: number | null; intervalMs: number; missed: number; frames: number; verdict: string;
  changes: { t: number; scale: number; divider: number; why: string }[]; seconds: number;
};

export class AutoQuality implements Subsystem {
  private ctl = new AutoController(0);
  private displayMs = 1000 / 60;
  private lastCallT = 0;
  private lastDrawnT = 0;
  private secStart = 0;
  private raw: number[] = []; // every display frame's interval
  private drawnIv: number[] = []; // the intervals between frames drawn
  private cpu: number[] = [];
  private gpu: number[] = [];
  private quiet: { gpu: number; cpu: number }[] = []; // the last two minutes' own cost, a second each
  private pending: number | null = null; // a resolution to switch to before the next frame is drawn
  private tick = 0;
  private hidden = false;
  private timer: Timer | null = null;
  private gpu_ = '';
  private failed: Failed[] = [];
  private up = false; // this visit's tier was a step up, still to prove
  private secondsAt = new Map<string, number>(); // seconds played at each rung and divider (where the visit settled)
  private played = 0;
  private lastSave = 0;
  private view: AutoView = { displayHz: 60, scale: 1, divider: 1, tier: 'medium', auto: false, gpuTimer: false, cpuMs: 0, gpuMs: null, intervalMs: 0, missed: 0, frames: 0, verdict: '', changes: [], seconds: 0 };

  init(game: Game): void {
    const B = game.bundle;
    const gl = B.renderer.getContext() as WebGL2RenderingContext;
    this.gpu_ = gpuName(gl);
    const learned = readAutoState(this.gpu_);
    this.failed = learned?.failed ?? [];
    this.up = learned?.up === true && learned.tier === B.quality;
    if (learned && learned.tier === B.quality) {
      this.ctl = new AutoController(learned.idx);
      this.ctl.divider = Math.max(1, learned.divider);
    }
    const start = Q.get('autostart');
    if (start !== null) this.ctl = new AutoController(Number(start) || 0);
    if (B.auto) B.setAutoScale(this.ctl.scale);
    try {
      const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2') as TimerExt | null;
      if (ext) this.timer = { ext, gl, free: [], busy: [] };
    } catch {
      // no GPU timers: decisions go by frame times alone
    }
    this.view.gpuTimer = !!this.timer;
    (window as unknown as { __autoq: AutoView }).__autoq = this.view;
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) return;
      this.hidden = true;
      this.save(game);
    });
    window.addEventListener('pagehide', () => this.save(game));

    const frame = game.frame.bind(game);
    game.frame = (now: number): void => {
      if (this.lastCallT) this.raw.push(now - this.lastCallT);
      this.lastCallT = now;
      // drawing every other display frame (or every third ...): this one is skipped
      if (B.auto && this.ctl.divider > 1 && this.lastDrawnT && now - this.lastDrawnT < (this.ctl.divider - 0.5) * this.displayMs) return;
      if (this.lastDrawnT) this.drawnIv.push(now - this.lastDrawnT);
      this.lastDrawnT = now;
      // (resizing clears the canvas, so it is done before a frame is drawn: after one, that frame would be shown blank)
      if (this.pending !== null) { B.setAutoScale(this.pending); this.pending = null; }
      // one frame in four is timed on the GPU: plenty to judge a second by (tools that listen get every frame)
      const q = this.tick++ % 4 === 0 || (window as unknown as { __autoqGpuSamples?: number[] }).__autoqGpuSamples ? this.begin() : null;
      const t0 = performance.now();
      try {
        if (SLOW_TEST > 0) { const until = t0 + SLOW_TEST; while (performance.now() < until) { /* busy */ } }
        frame(now);
        const gs = (window as unknown as { __autoqGpuSlow?: number }).__autoqGpuSlow ?? GPU_SLOW_TEST;
        if (gs > 0 && !game.drawHeld) slowGpu(B.renderer, gs);
      } finally {
        this.cpu.push(performance.now() - t0);
        this.end(q);
      }
      if (q) this.poll();
      if (!this.secStart) this.secStart = now;
      if (now - this.secStart >= 1000) this.second(game, now);
    };
  }

  // the host page's own quality setting caps the tier
  private ceiling(): Tier {
    const host = (window as unknown as { patch?: { quality?: string } }).patch?.quality;
    const guess = guessTier(this.gpu_); // and Auto never climbs above what this chip is guessed to manage
    return (host === 'low' || host === 'medium') && TIER_ORDER.indexOf(host) < TIER_ORDER.indexOf(guess) ? host : guess;
  }

  private begin(): WebGLQuery | null {
    const T = this.timer;
    if (!T || T.busy.length > 8) return null;
    const q = T.free.pop() ?? T.gl.createQuery();
    if (!q) return null;
    T.gl.beginQuery(T.ext.TIME_ELAPSED_EXT, q);
    return q;
  }

  private end(q: WebGLQuery | null): void {
    const T = this.timer;
    if (!T || !q) return;
    T.gl.endQuery(T.ext.TIME_ELAPSED_EXT);
    T.busy.push(q);
  }

  private poll(): void {
    const T = this.timer;
    if (!T || !T.busy.length) return;
    const gl = T.gl;
    const disjoint = gl.getParameter(T.ext.GPU_DISJOINT_EXT) as boolean;
    while (T.busy.length) {
      const q = T.busy[0];
      if (!gl.getQueryParameter(q, gl.QUERY_RESULT_AVAILABLE)) break;
      const ns = gl.getQueryParameter(q, gl.QUERY_RESULT) as number;
      if (!disjoint) {
        this.gpu.push(ns / 1e6);
        // tools read every frame's GPU time from here (WebGL allows one timer at a time, so they cannot run their own)
        (window as unknown as { __autoqGpuSamples?: number[] }).__autoqGpuSamples?.push(ns / 1e6);
      }
      T.busy.shift();
      T.free.push(q);
    }
  }

  // The game's own work per frame at full resolution, as if it had the computer to itself: the quietest second of the
  // last two minutes. (Other programs' work shows up in the GPU's and the processor's times too, but not in all of them.)
  private own(hidden: boolean): number | null {
    if (!hidden && this.gpu.length >= 8 && this.cpu.length >= 8) {
      // a quick tenth of the frames, and what a usual frame is over that; as if half the GPU's time grew with the pixels
      const k = 1 / this.ctl.scale;
      const gpu = Math.min(pct(this.gpu, 0.5), pct(this.gpu, 0.1) * 1.8) * (0.5 + 0.5 * k * k);
      const cpu = Math.min(pct(this.cpu, 0.5), pct(this.cpu, 0.1) * 1.8);
      this.quiet.push({ gpu, cpu });
      if (this.quiet.length > 120) this.quiet.shift();
    }
    if (!this.timer || this.quiet.length < 2) return null;
    let gpu = Infinity, cpu = Infinity;
    for (const q of this.quiet) { gpu = Math.min(gpu, q.gpu); cpu = Math.min(cpu, q.cpu); }
    return Math.max(gpu, cpu);
  }

  private second(game: Game, now: number): void {
    const B = game.bundle;
    const lifted = (window as unknown as { __loadTimes?: Record<string, number> }).__loadTimes?.lift;
    const cpuP90 = pct(this.cpu, 0.9);
    const gpuP90 = this.timer && this.gpu.length ? pct(this.gpu, 0.9) : null;
    // the display's rate: the middle of the frames that came on time (those within half again of the quickest tenth;
    // the quickest alone reads a jittery 100 Hz as 110). Trusted at once when quicker than thought; when slower (the
    // window moved to a slower screen) only while the game's own work is too small to be the cause.
    if (this.raw.length >= 8) {
      const quick = pct(this.raw, 0.1);
      const cand = snap(pct(this.raw.filter((x) => x < quick * 1.5), 0.5));
      const light = Math.max(cpuP90, gpuP90 ?? 0) < cand * 0.5;
      if (cand < this.displayMs * 0.95 || (light && cand > this.displayMs * 1.05)) this.displayMs = cand;
    }
    const budget = this.displayMs * this.ctl.divider;
    const hidden = this.hidden || document.hidden || game.drawHeld || !lifted;
    const s: Second = {
      frames: this.drawnIv.length,
      missed: this.drawnIv.filter((x) => x > budget * 1.5).length,
      displayMs: this.displayMs,
      intervalP50: pct(this.drawnIv, 0.5),
      cpuP90,
      gpuP90,
      hidden,
      own: this.own(hidden),
    };
    const verdict = AutoController.judge(s, this.ctl.divider);
    if (B.auto) {
      const change = this.ctl.step(s, now);
      if (change) {
        this.pending = change.scale;
        this.view.changes.push({ t: Math.round(now), scale: change.scale, divider: change.divider, why: change.why });
        if (this.view.changes.length > 40) this.view.changes.shift();
        if (LOG) console.info(`auto quality: ${change.why} (scale ${change.scale}, a frame every ${change.divider} display frame(s))`);
      }
      if (verdict !== 'idle' && verdict !== 'held') {
        this.played++;
        const k = `${this.ctl.idx}/${this.ctl.divider}`;
        this.secondsAt.set(k, (this.secondsAt.get(k) ?? 0) + 1);
      }
      if (this.played >= 10 && now - this.lastSave > 5000) this.save(game);
    }
    Object.assign(this.view, {
      displayHz: Math.round(1000 / this.displayMs), scale: this.ctl.scale, divider: this.ctl.divider, tier: B.quality, auto: B.auto,
      cpuMs: +pct(this.cpu, 0.5).toFixed(2), gpuMs: this.gpu.length ? +pct(this.gpu, 0.5).toFixed(2) : null, intervalMs: +s.intervalP50.toFixed(2),
      missed: s.missed, frames: s.frames, verdict, seconds: this.view.seconds + 1,
    });
    if (LOG) console.log(`[autoq] ${verdict} ${this.view.displayHz}Hz /${this.ctl.divider} scale ${this.ctl.scale} frames ${s.frames} late ${s.missed} cpu ${cpuP90.toFixed(1)} gpu ${gpuP90?.toFixed(1) ?? '-'}`);
    this.raw.length = 0;
    this.drawnIv.length = 0;
    this.cpu.length = 0;
    this.gpu.length = 0;
    this.hidden = false;
    this.secStart = now;
  }

  // what the next visit starts on (once this visit has played long enough to say)
  private save(game: Game): void {
    const B = game.bundle;
    if (!B.auto || this.played < 10) return;
    this.lastSave = performance.now();
    // where this visit spent most of its time, not where a passing load left it
    let settled = `${this.ctl.idx}/${this.ctl.divider}`, most = -1;
    for (const [k, n] of this.secondsAt) if (n > most) { most = n; settled = k; }
    const [idx, divider] = settled.split('/').map(Number);
    const cap = this.ceiling();
    const next = nextVisit({ tier: B.quality, idx, divider, failed: this.failed, up: this.up }, this.ctl, cap, Date.now());
    if (TIER_ORDER.indexOf(next.tier) > TIER_ORDER.indexOf(cap)) next.tier = cap;
    writeAutoState({ gpu: this.gpu_, ...next, at: Date.now() });
  }
}
