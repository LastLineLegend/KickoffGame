// Downloads the Sonniss GDC Game Audio Bundle recordings that KICKOFF's sounds are cut from, and nothing else: the
// 74 files in tools/sonniss-files.json (about 930 MB), from the official your.org mirror, into sonniss/ (or
// SONNISS_DIR), laid out <year>/<library>/<file> as the cutting tools expect. Files already there whole are skipped.
// It also writes sonniss/files-carball.json, which assets-src/audio/tools/build.py reads.
//   node tools/fetch-sonniss.mjs         download (4 at a time)
//   node tools/fetch-sonniss.mjs --dry   only list them, with sizes
// Licence (https://sonniss.com/gdc-bundle-license/): use them inside your game; never pass the files on, put them in
// a repository or an asset library, or give them to an AI service. sonniss/ is in .gitignore.
import { createWriteStream, existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = process.env.SONNISS_DIR ?? join(HERE, '..', 'sonniss');
const LIST = JSON.parse(readFileSync(join(HERE, 'sonniss-files.json'), 'utf8'));
const dry = process.argv.includes('--dry');

mkdirSync(ROOT, { recursive: true });
const rootRel = (process.env.SONNISS_DIR ?? 'sonniss').replace(/\\/g, '/').replace(/\/$/, '');
writeFileSync(join(ROOT, 'files-carball.json'), JSON.stringify(LIST.map((f) => ({ url: f.url, rel: f.rel, local: `${rootRel}/${f.rel}` })), null, 1));

let total = 0;
if (dry) {
  for (let i = 0; i < LIST.length; i += 8) {
    await Promise.all(LIST.slice(i, i + 8).map(async (f) => {
      const r = await fetch(f.url, { method: 'HEAD' });
      f.size = Number(r.headers.get('content-length')) || 0;
      total += f.size;
    }));
  }
  for (const f of LIST) console.log(`${(f.size / 1048576).toFixed(1).padStart(7)} MB  ${f.rel}  (${f.sounds.join(', ')})`);
  console.log(`${LIST.length} files, ${(total / 1048576).toFixed(0)} MB`);
  process.exit(0);
}

let done = 0, bytes = 0, failed = 0;
const queue = [...LIST];
async function worker() {
  while (queue.length) {
    const f = queue.shift();
    const dest = join(ROOT, f.rel);
    mkdirSync(dirname(dest), { recursive: true });
    for (let attempt = 1; attempt <= 4; attempt++) {
      try {
        const head = await fetch(f.url, { method: 'HEAD' });
        const size = Number(head.headers.get('content-length'));
        if (existsSync(dest) && statSync(dest).size === size) break;
        const r = await fetch(f.url);
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        await pipeline(Readable.fromWeb(r.body), createWriteStream(dest));
        bytes += size;
        break;
      } catch (e) {
        if (attempt === 4) { failed++; console.log('FAILED', f.rel, String(e.message ?? e)); }
      }
    }
    if (++done % 10 === 0) console.log(`${done}/${LIST.length}, ${(bytes / 1048576).toFixed(0)} MB`);
  }
}
await Promise.all([worker(), worker(), worker(), worker()]);
console.log(`done: ${done - failed} of ${LIST.length} files, ${(bytes / 1048576).toFixed(0)} MB downloaded${failed ? `, ${failed} failed (run it again)` : ''}`);
