import type * as THREE from 'three';
import { Game } from './game/game.ts';

const canvas = document.getElementById('view') as HTMLCanvasElement;
const hud = document.getElementById('hud') as HTMLElement;
const game = new Game(canvas, hud);
const params = new URLSearchParams(location.search);

declare global {
  interface Window { __game: Game }
}
window.__game = game;

// Each add-on loads on its own, so one failing never stops the game. ?nofx, ?noaudio, ?noui, ?nobot leave one out.
// The loading cover (index.html) stays until every part that changes the picture is in and drawn once.
const ready: Promise<unknown>[] = [];
const shown: Promise<unknown>[] = [];
const PICTURE = new Set(['nopost', 'noui', 'nocrowd', 'noscreens', 'nocars', 'noball']);
const loadTimes: Record<string, number> = {};
(window as unknown as { __loadTimes: Record<string, number> }).__loadTimes = loadTimes; // ms after the page started, per add-on
const bar = document.querySelector('#boot .bar b') as HTMLElement | null;
let shownDone = 0;
const track = (p: Promise<unknown>): Promise<unknown> => {
  const q = p.finally(() => { shownDone++; if (bar) bar.style.width = `${Math.round((shownDone / (shown.length + 1)) * 100)}%`; });
  shown.push(q);
  return q;
};
const load = (flag: string, f: () => Promise<void>): void => {
  if (params.has(flag)) return;
  const p = f().catch((e) => console.warn(`${flag}: add-on failed to load`, e)).finally(() => { loadTimes[flag] = Math.round(performance.now()); });
  ready.push(PICTURE.has(flag) ? track(p) : p);
};
load('nofx', async () => { const m = await import('./render/effects.ts'); await m.prepareEffects(); game.addSystem(new m.Effects()); });
load('nopost', async () => { const m = await import('./render/post.ts'); game.addSystem(new m.Post()); });
load('noaudio', async () => { const m = await import('./audio/audio.ts'); game.addSystem(new m.AudioSystem()); });
load('noui', async () => { const m = await import('./ui/ui.ts'); game.addSystem(new m.Ui()); });
load('nobot', async () => { const m = await import('./game/bot.ts'); game.botFn = m.botControls; });
load('nocrowd', async () => { const m = await import('./render/crowd.ts'); game.addSystem(new m.CrowdLife()); });
load('noscreens', async () => { const m = await import('./render/screens.ts'); game.addSystem(new m.StadiumScreens()); });
load('norumble', async () => { const m = await import('./game/rumble.ts'); game.addSystem(new m.Rumble()); });
load('noautoq', async () => { const m = await import('./render/autoquality.ts'); game.addSystem(new m.AutoQuality()); });
const ENV_GAIN = Number(params.get('envk')) || 0.8;
let carLib: { loaded: string[]; has(s: string): boolean } | null = null;
load('nocars', async () => {
  const m = await import('./render/cars.ts');
  const lib = new m.CarLibrary();
  await lib.load(params.has('allcars') ? m.CAR_SLUGS : m.PLAYABLE_CARS);
  carLib = lib;
  const stored = (() => { try { return localStorage.getItem('carball.car.2'); } catch { return null; } })();
  game.playerCar = params.get('car') ?? stored ?? '';
  game.carChoices = lib.loaded;
  game.carFactory = (car) => {
    const all = lib.loaded;
    if (!all.length) throw new Error('no car models');
    const pick = game.playerCar;
    // everyone else drives the default body, so all cars on the pitch are the same size and shape
    const slug = car === game.player && pick && lib.has(pick) ? pick : all[0];
    const v = lib.make(car, slug, m.TEAM_PAINT[car.team], (mat) => {
      game.bundle.sunMask.apply(mat);
      // cars reflect the stadium around them rather than an open sky
      const env = params.has('noarenaenv') ? null : game.bundle.arenaEnv;
      const sm = mat as THREE.MeshStandardMaterial;
      if (env && sm.isMeshStandardMaterial) {
        sm.envMap = env;
        // the stands are strongly coloured: at full strength their reflection tints the paint, so it is held back
        sm.envMapIntensity *= ENV_GAIN;
      }
    }, car !== game.player); // other cars use the lighter copy of the body
    if (!v) throw new Error('car model incomplete: ' + slug);
    return v;
  };
  game.rebuildVisuals();
  // once the stadium and sky are in, take the picture the cars reflect and build them again with it (with the cover
  // up, the warm-up does this a face a frame: render/warm.ts)
  await game.bundle.ready.catch(() => undefined);
  if (params.has('manual') && game.bundle.quality !== 'low' && game.bundle.captureArenaEnv(game.visuals.map((v) => v.root))) game.rebuildVisuals();
});
ready.push(track(game.bundle.ready.catch(() => undefined).finally(() => { loadTimes.stadium = Math.round(performance.now()); })));
ready.push(game.netReady);
load('noball', async () => { const m = await import('./render/ball.ts'); await m.dressBall(game.bundle.ball, game.bundle.renderer); });
(window as unknown as { __ready: Promise<unknown> }).__ready = Promise.all(ready);

// Lift the cover once the picture is complete. Nothing is drawn until then: every shader is compiled in the
// background for what it is drawn into, the reflections taken, the pictures sent to the GPU (render/warm.ts), and a
// few frames drawn behind the cover and waited on, so the first frame the player sees is like every other.
const lift = async (): Promise<void> => {
  // every add-on in (not only those that change the picture: anything that adds to the scene must be there to be
  // compiled with it)
  await Promise.all([...shown, ...ready]);
  const B = game.bundle;
  const warm = await import('./render/warm.ts');
  try {
    await warm.warmUp(game, { capture: !params.has('noarenaenv') && B.quality !== 'low' });
  } catch (e) {
    console.warn('warm-up', e);
  }
  if (bar) bar.style.width = '100%';
  const before = new Set(warm.programNames(B.renderer));
  game.drawHeld = false;
  for (let i = 0; i < 4; i++) {
    await new Promise((r) => requestAnimationFrame(r));
    await warm.gpuIdle(B.renderer);
  }
  if (params.has('warmlog')) console.log('[warm] env after', (B.scene.environment?.image as { height?: number } | undefined)?.height);
  if (params.has('warmlog')) for (const n of warm.programNames(B.renderer)) if (!before.has(n)) console.log('[warm] new at first frames:', n);
  loadTimes.lift = Math.round(performance.now());
  const boot = document.getElementById('boot');
  if (!boot) return;
  boot.classList.add('off');
  setTimeout(() => boot.remove(), 600);
};
if (params.has('manual')) document.getElementById('boot')?.remove(); // test harness: no cover
else {
  game.drawHeld = true;
  lift();
}
if (params.get('mode') === 'match') game.start({ mode: 'match', teamSize: (Number(params.get('team')) || 1) as 1 | 2 | 3 });

// F toggles fullscreen (the interface's Video settings can call the same function)
const toggleFullscreen = (): void => {
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  else document.documentElement.requestFullscreen().catch(() => {});
};
(window as unknown as { __toggleFullscreen: () => void }).__toggleFullscreen = toggleFullscreen;
window.addEventListener('keydown', (e) => {
  if (e.code === 'KeyF' && !e.repeat && !e.ctrlKey && !e.altKey && !e.metaKey) toggleFullscreen();
});

// ?manual=1 leaves the clock to the test harness (it calls __game.stepFrames)
if (!params.has('manual')) {
  const loop = (t: number): void => {
    game.frame(t);
    requestAnimationFrame(loop);
  };
  requestAnimationFrame((t) => {
    game.lastTime = t;
    requestAnimationFrame(loop);
  });
} else {
  game.stepFrames(1);
}
