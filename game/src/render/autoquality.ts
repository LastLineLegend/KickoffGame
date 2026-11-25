// Auto quality: when the player leaves Quality on Auto, keep the frame rate up on slower PCs.
//
// After the loading cover lifts it watches how long frames really take, in windows of 2.5 s (a window with the page
// hidden or a frame over a quarter of a second, a stall rather than slowness, is left out). Two slow windows in a
// row (the middle frame slower than 1/50 s) and it draws fewer pixels: a step of resolution, down to half. That
// costs nothing to switch, so it happens while playing. A tier (shadows, detail, the finishing pass) would need
// shaders built again, which freezes the picture, so a lower tier is only noted for this PC, and the next visit
// starts on it, warmed behind the cover like any other (scene.ts startTier, render/warm.ts).
// When the page hosting the game asks for a lower quality (window.patch.quality), that caps it too.

import type { Game } from '../game/game.ts';
import type { Subsystem } from '../game/systems.ts';
import { type Tier, readAutoTier, writeAutoTier } from '../game/settings.ts';

const WINDOW_MS = 2500;
const SLOW_MS = 1000 / 50;
const STEPS = [1, 0.85, 0.72, 0.6, 0.5];
const ORDER: Tier[] = ['low', 'medium', 'high'];
const Q = new URLSearchParams(typeof location !== 'undefined' ? location.search : '');
const SLOW_TEST = Number(Q.get('autoslow') ?? '') || 0; // ?autoslow=<ms>: every frame made that much slower, for testing

export class AutoQuality implements Subsystem {
  private last = 0;
  private start = 0;
  private times: number[] = [];
  private slowRun = 0;
  private step = 0;
  private settleUntil = 0;
  private noted = false;

  frame(game: Game): void {
    const now = performance.now();
    if (SLOW_TEST > 0) { const until = now + SLOW_TEST; while (performance.now() < until) { /* busy */ } }
    const B = game.bundle;
    const lifted = (window as unknown as { __loadTimes?: Record<string, number> }).__loadTimes?.lift;
    if (!B.auto || game.drawHeld || !lifted || (typeof document !== 'undefined' && document.hidden)) {
      this.last = 0;
      this.times.length = 0;
      return;
    }
    // the host page's own quality setting caps the tier, next visit
    const host = (window as unknown as { patch?: { quality?: string } }).patch?.quality;
    if ((host === 'low' || host === 'medium') && ORDER.indexOf(host) < ORDER.indexOf(B.quality)) this.note(B.quality, host);
    if (this.last === 0) {
      this.last = now;
      this.start = now;
      return;
    }
    const dt = now - this.last;
    this.last = now;
    if (now < this.settleUntil) { this.start = now; this.times.length = 0; return; }
    if (dt > 250) { this.start = now; this.times.length = 0; return; } // a stall, not slowness
    this.times.push(dt);
    if (now - this.start < WINDOW_MS) return;
    const sorted = [...this.times].sort((a, b) => a - b);
    const median = sorted[Math.floor(sorted.length / 2)];
    this.start = now;
    this.times.length = 0;
    if (median <= SLOW_MS) { this.slowRun = 0; return; }
    if (++this.slowRun < 2) return;
    this.slowRun = 0;
    if (this.step < STEPS.length - 1) {
      this.step++;
      B.setAutoScale(STEPS[this.step]);
      this.settleUntil = now + 1000;
    }
    // once it has had to draw well under the tier's pixels, the next visit starts a tier lower
    if (this.step >= 2 && B.quality !== 'low') this.note(B.quality, ORDER[ORDER.indexOf(B.quality) - 1]);
  }

  private note(current: Tier, lower: Tier): void {
    if (this.noted) return;
    const learned = readAutoTier();
    if (learned && ORDER.indexOf(learned) <= ORDER.indexOf(lower)) { this.noted = true; return; }
    writeAutoTier(lower);
    this.noted = true;
    console.info(`auto quality: this PC starts on '${lower}' next time (was '${current}')`);
  }
}
