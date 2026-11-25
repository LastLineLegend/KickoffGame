import { readFileSync } from 'node:fs';
const idx = JSON.parse(readFileSync(new URL('./mirror-index.json', import.meta.url)));
const re = new RegExp(process.argv[2], 'i'); const not = process.argv[3] ? new RegExp(process.argv[3], 'i') : null;
for (const f of idx) if (re.test(f.rel) && !(not && not.test(f.rel)) && /\.(wav|flac|aif|aiff|mp3|ogg)$/i.test(f.rel)) console.log(f.year, (f.size/1048576).toFixed(1)+'MB', f.rel);
