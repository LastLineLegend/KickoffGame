// How much time each drawn frame moves the match on.
//
// A frame that comes late (another program using the GPU, a busy browser) used to move everything on by the whole gap at
// once: a car at full speed held still for a moment, then jumped. Here the gap is paid back over the next few frames
// instead. No time is lost and the match keeps to the clock, a few milliseconds behind it at worst. Only a real stall
// (a frame far slower than its neighbours) loses time: the match waits for it rather than leaping ahead.
//
// Offline only: online play keeps to the room's clock by itself. The simulation's fixed steps are untouched; this only
// decides how many of them a frame runs.

const KEEP = 9; // frames looked back over for the usual time between frames
const PAYBACK = 0.15; // the share of what is owed paid back each frame
const MOST = 0.04; // seconds: never further behind the clock than this, so the controls stay quick
const LONGEST = 0.05; // seconds: the most one frame plays, so under 20 frames a second the match slows rather than skips
const HELD = 0.12; // seconds: past this the browser is holding frames back (a covered page or pane): the match waits
const STALL = 0.05; // seconds: past this, and several times the usual gap, a frame is a stall

export class Pacer {
  private recent: number[] = [];
  private owed = 0; // time passed and not yet played (below zero: played ahead of the clock)

  reset(): void {
    this.recent.length = 0;
    this.owed = 0;
  }

  // dt: seconds since the last frame. Returns the seconds to play.
  step(dt: number): number {
    if (!(dt > 0)) return 0;
    const r = this.recent;
    if (dt > HELD) {
      // one ordinary frame's worth, and nothing owed for the rest
      this.owed = 0;
      return Math.min(1 / 60, r.length ? [...r].sort((a, b) => a - b)[r.length >> 1] : 1 / 60);
    }
    dt = Math.min(dt, LONGEST);
    const usual = r.length >= 3 ? [...r].sort((a, b) => a - b)[r.length >> 1] : dt;
    const stalled = dt > STALL && dt > usual * 3;
    r.push(dt);
    if (r.length > KEEP) r.shift();
    this.owed += stalled ? usual : dt;
    const out = Math.max(0, usual + (this.owed - usual) * PAYBACK, this.owed - MOST);
    this.owed -= out;
    return out;
  }
}
