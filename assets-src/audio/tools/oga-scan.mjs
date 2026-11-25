// Reads OpenGameArt search result pages saved in a folder, fetches every track page and writes its
// title, author, licences, favourites, tags and files to oga-candidates.json. Read-only on the site.
import { readdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
const dir = process.argv[2];
const UA = 'Mozilla/5.0 (generic research client)';
const slugs = new Set();
for (const f of readdirSync(dir)) if (f.startsWith('s-')) for (const m of readFileSync(join(dir, f), 'utf8').matchAll(/art_preview_title'?"?><a href="\/content\/([a-z0-9-]+)"|href="\/content\/([a-z0-9-]+)"/g)) slugs.add(m[1] || m[2]);
for (const s of ['faq', 'irc-web-chat-rules']) slugs.delete(s);
const strip = s => s.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&#039;/g, "'").replace(/&quot;/g, '"').replace(/\s+/g, ' ').trim();
const out = [];
const queue = [...slugs];
async function worker() {
  while (queue.length) {
    const slug = queue.shift();
    const cache = join(dir, `p-${slug}.html`);
    let html;
    if (existsSync(cache)) html = readFileSync(cache, 'utf8');
    else { try { html = await (await fetch(`https://opengameart.org/content/${slug}`, { headers: { 'user-agent': UA } })).text(); writeFileSync(cache, html); } catch { continue; } }
    const title = strip((html.match(/<h2[^>]*>([\s\S]*?)<\/h2>/) || html.match(/<title>([^<|]+)/) || [])[1] || '');
    const author = strip((html.match(/field-name-author-submitter[\s\S]{0,400}?class="username"[^>]*>([^<]+)/) || html.match(/class="username"[^>]*>([^<]+)/) || [])[1] || '');
    const licBlock = (html.match(/field-name-field-art-licenses[\s\S]*?<\/div><\/div><\/div><\/div>/) || [''])[0];
    const licences = [...licBlock.matchAll(/license-name'>([^<]+)/g)].map(m => m[1]);
    const type = strip((html.match(/field-name-field-art-type[\s\S]{0,300}?<a[^>]*>([^<]+)/) || [])[1] || '');
    const fav = +((html.match(/Favorites:&nbsp;<\/div><div class="field-items"><div class="field-item even">(\d+)/) || [])[1] || 0);
    const tagBlock = (html.match(/field-name-field-art-tags[\s\S]*?<\/div><\/div><\/div>/) || [''])[0];
    const tags = [...tagBlock.matchAll(/>([^<>]+)<\/a>/g)].map(m => m[1]);
    const files = [...new Set([...html.matchAll(/https:\/\/opengameart\.org\/sites\/default\/files\/[^"'<> ]+\.(?:mp3|ogg|wav|flac|zip|xm|mod|it)/g)].map(m => m[0]))].filter(u => !/audio_preview|styles\//.test(u));
    const desc = strip((html.match(/field-name-body[\s\S]*?<div class="field-item even"[^>]*>([\s\S]*?)<\/div><\/div><\/div>/) || [])[1] || '').slice(0, 500);
    const attribution = strip((html.match(/field-name-field-art-attribution[\s\S]*?<div class="field-item even"[^>]*>([\s\S]*?)<\/div>/) || [])[1] || '').slice(0, 300);
    out.push({ slug, title, author, type, licences, fav, tags, files, desc, attribution });
  }
}
await Promise.all(Array.from({ length: 6 }, worker));
out.sort((a, b) => b.fav - a.fav);
writeFileSync(join(dir, 'oga-candidates.json'), JSON.stringify(out, null, 1));
console.log(out.length);
