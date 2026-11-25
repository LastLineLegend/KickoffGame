# Working on KICKOFF

A three.js (WebGL) browser game on [Patch](https://patch.gg), in TypeScript, bundled by Vite: rocket-car football
with its own deterministic simulation, alone or online in Patch's rooms. The game is in `game/`; start with
`cd game && npm ci`. What the person asks for comes first: nothing here says what to make.

## Missing files

Most of the game's sounds aren't in the repo, because their licence doesn't allow passing them on as files. The game
runs without them: the build lists the sounds that are there and the game asks only for those.
[MISSING_ASSETS.md](MISSING_ASSETS.md) has each one's recording and how to rebuild them. Never commit them (nor
`sonniss/`), and never give them to an AI service.

## Run

- `npm run dev` (port 5580), `npm run build` (makes `dist/`, the whole release), `npm run typecheck`.
- Address flags, read in `src/main.ts`, `src/render/scene.ts` and the add-ons: `?q=low|medium|high` (pins a tier),
  `?manual=1` (no clock: `window.__game.stepFrames(n)` moves it on, for tools and stills), `?mode=match&team=1..3`,
  `?online` / `?localrooms` (online play on Patch's rooms, or between windows on one PC), `?nofx`, `?noaudio`,
  `?noui`, `?nobot`, `?nopost` (leave an add-on out), `?warmlog` (what the loading warm-up missed),
  `?autoslow=<ms>` (fakes a slow PC for Auto quality).
- `window.__game` holds the game: its world, match, bundle (renderer, scene, camera) and systems.

## Check

The browser tools are in `game/scripts/`; they use the Chromium named by `CHROME`, or Playwright's own
(`npx playwright install chromium`), run muted, and `scripts/no-pointer-lock.mjs` keeps a test browser from taking
the real mouse: keep both in any new tool. Most need the dev server (`npm run dev`) or a built copy (`GAME_URL=...`).

| Command | What it checks |
| --- | --- |
| `node tests/sim.test.ts`, `bot.test.ts`, `net.test.ts`, `net-sim.test.ts`, `net-wire.test.ts`, `stats.test.ts` | The simulation, bots, online wire and prediction, stats: in Node, no picture |
| `node scripts/net/e2e.mjs` | Online play on real pages with a stand-in for Patch's rooms: 1v1, 3v3 with a late joiner and host changes, quick match |
| `node scripts/net/handover.mjs` | How a host leaving looks on screen |
| `node scripts/perf/load.mjs [--cpu 4] [--net]` | A first visit: every long task, when the cover lifts, hitches after it |
| `node scripts/perf/warmlog.mjs` | Shaders or pictures the warm-up missed (they would freeze the first frames) |
| `node scripts/perf/counts.mjs`, `autoq.mjs` | What a frame draws on each tier; Auto quality stepping down on a slowed PC |
| `node scripts/smoke.mjs` | A built copy loads and plays a 3v3 at speed |

## Rules that keep it right

- The simulation (`src/sim/`) must stay deterministic: no `Math.random`, no clocks, the same inputs give the same
  match. Online play depends on it.
- Nothing is drawn while the loading cover is up (`Game.drawHeld`); anything new in the scene is compiled by
  `src/render/warm.ts` before the cover lifts. A new material that shows only later (a goal, a replay) must still be
  in the scene, hidden, at load, or it freezes the frame it first appears in. `node scripts/perf/warmlog.mjs` tells.
- The stadium's materials are unlit, their light baked in; keep new stadium parts the same, and their colours sitting with
  the trees and grass around them.
- Credit everything from others in `CREDITS.md`, `game/public/credits.json` (the in-game screen) and, for sounds,
  `game/public/audio/CREDITS-audio.md`.
