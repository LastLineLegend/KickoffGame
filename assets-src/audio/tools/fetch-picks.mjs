// Download Sonniss files by a pattern on their path in mirror-index.json, into sonniss/<year>/<library>/.
// node fetch-picks.mjs "<regex>" [...]   (Sonniss: games only, never passed on as files, never to AI tools)
import { createWriteStream, existsSync, mkdirSync, statSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
const idx = JSON.parse(readFileSync(new URL('./mirror-index.json', import.meta.url)));
const ROOT = 'sonniss';
const want = idx.filter((f) => process.argv.slice(2).some((p) => new RegExp(p, 'i').test(f.rel)));
for (const f of want) {
  const out = join(ROOT, String(f.year), f.rel.replace(/\?/g, '-'));
  if (existsSync(out) && statSync(out).size > 1000) { console.log('have', out); continue; }
  mkdirSync(dirname(out), { recursive: true });
  const r = await fetch(f.url);
  if (!r.ok) { console.log('FAIL', r.status, f.rel); continue; }
  await pipeline(Readable.fromWeb(r.body), createWriteStream(out));
  console.log('got', (statSync(out).size / 1048576).toFixed(1) + 'MB', out);
}
