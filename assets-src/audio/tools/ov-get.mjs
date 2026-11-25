// Downloads chosen Freesound sounds through Openverse (HQ MP3 preview; the original needs a Freesound sign-in),
// each into its own folder under audio/raw/freesound/<id>/, and checks the licence on the Freesound page itself.
import { mkdirSync, writeFileSync, existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
const OUT = 'assets-src/audio/raw/freesound';
const UA = { 'user-agent': 'generic-research-client/1.0' };
const wants = process.argv.slice(2).map(a => { const [q, id] = a.split('@'); return { q, id }; });
const metaPath = join(OUT, 'freesound.json');
mkdirSync(OUT, { recursive: true });
const meta = existsSync(metaPath) ? JSON.parse(readFileSync(metaPath, 'utf8')) : {};
for (const w of wants) {
  const r = await fetch(`https://api.openverse.org/v1/audio/?q=${encodeURIComponent(w.q)}&license=cc0,by&source=freesound&page_size=20`, { headers: UA });
  if (!r.ok) { console.log('HTTP', r.status, w.q); continue; }
  const j = await r.json();
  const x = j.results.find(x => x.foreign_landing_url.endsWith('/' + w.id));
  if (!x) { console.log('not found', w.q, w.id); continue; }
  const page = await (await fetch(x.foreign_landing_url + '/', { headers: UA })).text();
  const lic = (page.match(/creativecommons\.org\/(publicdomain\/zero\/1\.0|licenses\/[a-z-]+\/[0-9.]+)/) || [])[1] || 'NOT FOUND ON PAGE';
  const dir = join(OUT, w.id); mkdirSync(dir, { recursive: true });
  const a = await fetch(x.url, { headers: UA });
  const buf = Buffer.from(await a.arrayBuffer());
  const name = x.url.split('/').pop().split('?')[0];
  writeFileSync(join(dir, name), buf);
  meta[w.id] = { id: w.id, title: x.title, creator: x.creator, page: x.foreign_landing_url, licence_openverse: x.license + ' ' + x.license_version, licence_on_page: lic, file: `${w.id}/${name}`, bytes: buf.length, audio_url: x.url, fetched: new Date().toISOString().slice(0, 10) };
  console.log(w.id, x.title, '|', x.creator, '|', x.license, '| page says:', lic, '|', buf.length);
  await new Promise(r => setTimeout(r, 1200));
}
writeFileSync(metaPath, JSON.stringify(meta, null, 1));
