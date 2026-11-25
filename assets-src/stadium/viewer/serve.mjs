// Tiny static server for the stadium check page: node serve.mjs [port]
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
const here = fileURLToPath(new URL('.', import.meta.url));
const roots = {
  '/three/': join(here, '..', '..', '..', 'game', 'node_modules', 'three'),
  '/stadium/': join(here, '..', '..', '..', 'game', 'public', 'stadium'),
  '/out/': join(here, '..', 'out'),
  '/': here,
};
const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.glb': 'model/gltf-binary', '.jpg': 'image/jpeg', '.hdr': 'application/octet-stream', '.wasm': 'application/wasm', '.png': 'image/png' };
const port = +(process.argv[2] ?? 5591);
createServer(async (req, res) => {
  const url = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  for (const [prefix, dir] of Object.entries(roots)) {
    if (!url.startsWith(prefix)) continue;
    const rel = normalize(url.slice(prefix.length) || 'index.html');
    if (rel.startsWith('..')) break;
    try {
      const body = await readFile(join(dir, rel));
      res.writeHead(200, { 'content-type': types[extname(rel)] ?? 'application/octet-stream', 'cache-control': 'no-store' });
      res.end(body);
    } catch { res.writeHead(404); res.end('not found'); }
    return;
  }
  res.writeHead(404); res.end();
}).listen(port, '127.0.0.1', () => console.log('stadium viewer on http://127.0.0.1:' + port));
