// Openverse audio search (CC0 / CC BY, Freesound source). Prints id, licence, duration, title, creator, page.
const q = process.argv[2]; const lic = process.argv[3] || 'cc0,by';
const u = `https://api.openverse.org/v1/audio/?q=${encodeURIComponent(q)}&license=${lic}&source=freesound&page_size=20`;
const r = await fetch(u, { headers: { 'user-agent': 'generic-research-client/1.0' } });
if (!r.ok) { console.log('HTTP', r.status, await r.text()); process.exit(1); }
const j = await r.json();
console.log('##', q, j.result_count);
for (const x of j.results) console.log([x.license + (x.license_version ? ' ' + x.license_version : ''), ((x.duration || 0) / 1000).toFixed(1) + 's', x.title.slice(0, 70), x.creator, x.foreign_landing_url, (x.tags || []).slice(0, 8).map(t => t.name).join(',')].join(' | '));
