// The frame pacer (src/game/pacer.ts): late frames must not throw the cars forward, and no time may go missing.
//   node tests/pacer.test.ts
import { Pacer } from '../src/game/pacer.ts';

let fails = 0, passes = 0;
const ok = (c: boolean, m: string): void => { if (c) passes++; else { fails++; console.log('FAIL ' + m); } };
const play = (gaps: number[]): { out: number[]; lag: number; worst: number } => {
  const p = new Pacer();
  const out: number[] = [];
  let lag = 0, worst = 0;
  for (const g of gaps) { const o = p.step(g / 1000) * 1000; out.push(o); lag += g - o; worst = Math.max(worst, Math.abs(lag)); }
  return { out, lag, worst };
};
const steady = (ms: number, n: number): number[] => Array.from({ length: n }, () => ms);
const D = 1000 / 144;

{
  const r = play(steady(D, 300));
  ok(r.out.every((x) => Math.abs(x - D) < 1e-6), 'steady frames pass through unchanged');
}
{
  const r = play([...steady(D, 50), D * 3, ...steady(D, 60)]);
  const top = Math.max(...r.out);
  ok(top < D * 1.6, `a frame two refreshes late moves things ${(top / D).toFixed(2)} steps at once, not 3`);
  ok(Math.abs(r.lag) < 0.2, `and the time is paid back (${r.lag.toFixed(3)} ms left)`);
}
{
  const r = play([...steady(D, 50), 150, ...steady(D, 60)]);
  ok(Math.max(...r.out) < D * 1.6, 'a 150 ms stall does not leap ahead');
}
{
  // other programs on the GPU: one frame in eight late by one to three refreshes
  let seed = 7;
  const rnd = (): number => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
  const gaps = Array.from({ length: 3000 }, () => D * (rnd() < 0.125 ? 2 + Math.floor(rnd() * 3) : 1));
  const r = play(gaps);
  const big = (a: number[]): number => a.filter((x) => x > D * 1.9).length;
  ok(big(r.out) < big(gaps) * 0.1, `busy computer: ${big(gaps)} jumps of two steps or more become ${big(r.out)}`);
  ok(r.worst < 50, `busy computer: never more than ${r.worst.toFixed(1)} ms off the clock`);
}
for (const ms of [16.7, 33.3, 48]) {
  const r = play(steady(ms, 200));
  ok(Math.abs(r.lag) < 1, `a computer that always takes ${ms} ms a frame plays at full speed`);
}
{
  // the frame rate halves for good, then comes back
  const r = play([...steady(D, 100), ...steady(D * 2, 100), ...steady(D, 100)]);
  ok(Math.abs(r.lag) < 0.2, 'a change of frame rate loses no time');
}
{
  // the page is held back: frames 100 to 500 ms apart for 20 s, as measured in a covered browser pane
  let seed = 3;
  const rnd = (): number => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296);
  const held = Array.from({ length: 100 }, () => 100 + rnd() * 400);
  const r = play([...steady(D, 50), ...held, ...steady(D, 50)]);
  ok(Math.max(...r.out) <= 50.1, `held back: never more than 50 ms of play between two pictures (${Math.max(...r.out).toFixed(0)})`);
  ok(r.out.slice(160).every((x) => x < D * 1.6), 'held back: straight back to normal afterwards');
}
console.log(`${passes} passed, ${fails} failed`);
if (fails) process.exit(1);
