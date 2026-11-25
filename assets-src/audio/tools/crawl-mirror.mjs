// Lists every file on the official Sonniss mirror (names + sizes from the listing), to search by name.
import { writeFileSync } from 'node:fs';
const BASE = 'https://ftpmirror.your.org/pub/misc/';
const DIR = { 2015: 'sonniss', 2016: 'sonniss2016', 2017: 'sonniss2017', 2018: 'sonniss2018', 2019: 'sonniss2019', 2020: 'sonniss2020' };
const dec = s => { try { return decodeURIComponent(s); } catch { return unescape(s); } };
async function get(url) { for (let i = 0; i < 4; i++) { try { const r = await fetch(url); if (r.ok) return await r.text(); } catch {} } return ''; }
const out = [];
async function crawl(url, year, rel) {
  const html = await get(url);
  const subs = [];
  for (const m of html.matchAll(/<a href="([^"?][^"]*)"[^>]*>[^<]*<\/a>\s*([^\n<]*)/g)) {
    const href = m[1];
    if (href === '../' || href.startsWith('/')) continue;
    const name = dec(href);
    if (href.endsWith('/')) subs.push([url + href, rel + name]);
    else { const sz = (m[2].trim().split(/\s+/).pop() || ''); out.push({ year, rel: rel + name, url: url + href, size: +sz || 0 }); }
  }
  for (const [u, r] of subs) await crawl(u, year, r);
}
const jobs = [];
for (const [year, d] of Object.entries(DIR)) {
  const root = `${BASE}${d}/individual/`;
  const html = await get(root);
  for (const m of html.matchAll(/href="([^"?][^"]*\/)"/g)) { if (m[1] !== '../' && !m[1].startsWith('/')) jobs.push([root + m[1], +year, dec(m[1])]); }
}
console.log('folders', jobs.length);
let n = 0;
async function worker() { while (jobs.length) { const [u, y, r] = jobs.shift(); await crawl(u, y, r); if (++n % 200 === 0) console.log(n); } }
await Promise.all(Array.from({ length: 12 }, worker));
writeFileSync(process.argv[2], JSON.stringify(out));
console.log('files', out.length, (out.reduce((a, f) => a + f.size, 0) / 1e9).toFixed(1), 'GB');
