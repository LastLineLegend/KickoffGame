// Goal replays: keeps the last seconds of play, then plays them back through the same world objects,
// so models, effects and sound follow along without knowing a replay is running.

import type { Car } from '../sim/car.ts';
import * as K from '../sim/consts.ts';
import type { World, WorldEvent } from '../sim/world.ts';
import { type Quat, type V3, add, clamp, len, lerp, norm, scale, sub, v3 } from '../sim/vec.ts';
import type { View } from './camera.ts';
import type { MatchEvent } from './match.ts';
import type { CarEvent } from './systems.ts';

type CarSnap = {
  pos: V3; quat: Quat; vel: V3; angVel: V3;
  boosting: boolean; supersonic: boolean; onGround: boolean; demoed: boolean; handbrake: number; boost: number;
  throttle: number; steer: number;
  wheels: { susp: number; steer: number; spin: number; contact: boolean }[];
};
type Frame = {
  tick: number;
  cars: CarSnap[];
  ball: { pos: V3; quat: Quat; vel: V3; angVel: V3; gone: boolean };
  world: WorldEvent[];
  car: { id: number; e: CarEvent }[];
  match: MatchEvent[];
};

const KEEP_SECONDS = 12;
const REPLAY_BEFORE = 7.1; // seconds of play shown before the goal (reference g_full3: at least 7.1)
const MAX = KEEP_SECONDS * K.TICK_RATE;

export class ReplayRecorder {
  frames: Frame[] = [];
  private pendingWorld: WorldEvent[] = [];
  private pendingCar: { id: number; e: CarEvent }[] = [];
  private pendingMatch: MatchEvent[] = [];

  clear(): void {
    this.frames.length = 0;
    this.pendingWorld = [];
    this.pendingCar = [];
    this.pendingMatch = [];
  }
  noteWorld(e: WorldEvent): void { this.pendingWorld.push(e); }
  noteCar(id: number, e: CarEvent): void { this.pendingCar.push({ id, e: { ...e } }); }
  noteMatch(e: MatchEvent): void { if (e.type === 'goal') this.pendingMatch.push(e); }

  capture(world: World): void {
    const f: Frame = {
      tick: world.tick,
      cars: world.cars.map((c) => ({
        pos: { ...c.body.pos }, quat: { ...c.body.quat }, vel: { ...c.body.vel }, angVel: { ...c.body.angVel },
        boosting: c.isBoosting, supersonic: c.isSupersonic, onGround: c.isOnGround, demoed: c.isDemoed, handbrake: c.handbrakeVal, boost: c.boost,
        throttle: c.controls.throttle, steer: c.controls.steer,
        wheels: c.wheels.map((w) => ({ susp: w.suspensionLength, steer: w.steerAngle, spin: w.spin, contact: w.inContact })),
      })),
      ball: { pos: { ...world.ball.pos }, quat: { ...world.ball.quat }, vel: { ...world.ball.vel }, angVel: { ...world.ball.angVel }, gone: world.ballGone },
      world: this.pendingWorld, car: this.pendingCar, match: this.pendingMatch,
    };
    this.pendingWorld = [];
    this.pendingCar = [];
    this.pendingMatch = [];
    this.frames.push(f);
    if (this.frames.length > MAX) this.frames.shift();
  }
}

export function applyFrame(world: World, f: Frame): void {
  for (let i = 0; i < world.cars.length && i < f.cars.length; i++) {
    const c: Car = world.cars[i];
    const s = f.cars[i];
    c.body.pos = { ...s.pos };
    c.body.setRotation({ ...s.quat });
    c.body.vel = { ...s.vel };
    c.body.angVel = { ...s.angVel };
    c.isBoosting = s.boosting;
    c.isSupersonic = s.supersonic;
    c.isOnGround = s.onGround;
    c.isDemoed = s.demoed;
    c.body.active = !s.demoed;
    c.handbrakeVal = s.handbrake;
    c.boost = s.boost;
    c.controls.throttle = s.throttle;
    c.controls.steer = s.steer;
    c.controls.boost = s.boosting;
    for (let w = 0; w < 4; w++) {
      c.wheels[w].suspensionLength = s.wheels[w].susp;
      c.wheels[w].steerAngle = s.wheels[w].steer;
      c.wheels[w].spin = s.wheels[w].spin;
      c.wheels[w].inContact = s.wheels[w].contact;
    }
  }
  world.ball.pos = { ...f.ball.pos };
  world.ball.setRotation({ ...f.ball.quat });
  world.ball.vel = { ...f.ball.vel };
  world.ball.angVel = { ...f.ball.angVel };
  world.ballGone = f.ball.gone;
}

// Plays a stretch of recorded frames. `advance` returns the frames crossed this step so their events can be re-sent.
export class ReplayPlayer {
  frames: Frame[] = [];
  index = 0; // fractional position in frames
  goalIndex = 0;
  done = false;
  speed = 1;
  private camPos: V3 | null = null;
  private camLook: V3 = v3();

  start(rec: ReplayRecorder, goalTick: number): boolean {
    const all = rec.frames;
    if (all.length < K.TICK_RATE) return false;
    let gi = all.findIndex((f) => f.tick >= goalTick);
    if (gi < 0) gi = all.length - 1;
    // the play before the goal: the reference's replay (g_full3) showed 7.1 s before the goal, which was all the play
    // since its kickoff, so at least that much; the recording itself starts at the kickoff
    const start = Math.max(0, gi - Math.round(REPLAY_BEFORE * K.TICK_RATE));
    this.frames = all.slice(start);
    this.goalIndex = gi - start;
    this.index = 0;
    this.done = false;
    this.camPos = null;
    return true;
  }

  // Advance by real seconds. Returns the recorded frames passed, in order.
  advance(dtReal: number): Frame[] {
    const before = Math.floor(this.index);
    // at the speed it was played, the goal included: the reference's replay has no slow motion (its goal board springs
    // up 0.6 s after the replayed blast and the replay ends 3.0 s after it, both game seconds at full speed)
    this.speed = 1;
    this.index = Math.min(this.frames.length - 1, this.index + dtReal * K.TICK_RATE * this.speed);
    if (this.index >= this.frames.length - 1) this.done = true;
    const out: Frame[] = [];
    for (let i = before + 1; i <= Math.floor(this.index); i++) out.push(this.frames[i]);
    return out;
  }

  current(): { a: Frame; b: Frame; t: number } {
    const i = Math.min(this.frames.length - 2, Math.floor(this.index));
    return { a: this.frames[i], b: this.frames[i + 1], t: clamp(this.index - i, 0, 1) };
  }

  // A high camera trailing the play toward the goal it ends in, as the reference's replay camera does: well above and
  // behind the ball and the scorer, looking up the pitch at the goal; it stops some 26 m out and watches the ball go in.
  view(dt: number, scorer: number): View {
    const { a, b, t } = this.current();
    const lp = (p: V3, q: V3): V3 => v3(lerp(p.x, q.x, t), lerp(p.y, q.y, t), lerp(p.z, q.z, t));
    const ball = scale(lp(a.ball.pos, b.ball.pos), K.TO_CM);
    const ci = scorer >= 0 && scorer < a.cars.length ? scorer : 0;
    const car = scale(lp(a.cars[ci].pos, b.cars[ci].pos), K.TO_CM);
    const goalBall = scale(this.frames[this.goalIndex].ball.pos, K.TO_CM);
    const afterGoal = this.index >= this.goalIndex;
    const subject = afterGoal ? goalBall : ball;
    const mid = add(scale(subject, 0.65), scale(car, 0.35));
    const HX = K.ARENA.halfX * K.TO_CM, HY = K.ARENA.halfY * K.TO_CM;
    const gs = goalBall.y >= 0 ? 1 : -1;
    let dx = -mid.x, dy = gs * HY - mid.y;
    const dl = Math.hypot(dx, dy);
    if (dl < 1) { dx = 0; dy = gs; } else { dx /= dl; dy /= dl; }
    const want = v3(
      clamp(mid.x - dx * 1600, -(HX - 300), HX - 300),
      clamp(mid.y - dy * 1600, -(HY - 300), HY - 300),
      Math.min(1800, 760 + mid.z * 0.4),
    );
    // (it holds back from the goal: the last of the run and the blast are watched from there)
    if (want.y * gs > HY - 2600) want.y = gs * (HY - 2600);
    if (!this.camPos) {
      this.camPos = want;
      this.camLook = mid;
    }
    const k = 1 - Math.exp(-2.2 * dt);
    this.camPos = add(this.camPos, scale(sub(want, this.camPos), k));
    const kl = 1 - Math.exp(-7 * dt);
    this.camLook = add(this.camLook, scale(sub(mid, this.camLook), kl));
    const fwd = norm(sub(this.camLook, this.camPos));
    let side = v3(-fwd.y, fwd.x, 0);
    side = len(side) > 1e-4 ? norm(side) : v3(1, 0, 0);
    const up = norm(v3(side.y * fwd.z - 0 * fwd.y, 0 * fwd.x - side.x * fwd.z, side.x * fwd.y - side.y * fwd.x));
    const dist = len(sub(this.camLook, this.camPos));
    // zoom so the action fills the frame; expressed as the 16:9 horizontal angle the renderer expects
    const fov = clamp(2 * Math.atan(1500 / Math.max(600, dist)) * (180 / Math.PI) * 1.25, 38, 95);
    return { pos: this.camPos, forward: fwd, up: up.z < 0 ? scale(up, -1) : up, fov };
  }
}
