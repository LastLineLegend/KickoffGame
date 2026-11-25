import { readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { defineConfig, type Plugin } from 'vite';

// The sounds that are really in public/audio/sfx, for the game to ask for only those (src/audio/audio.ts). A copy of
// the game from its open repository has only some of them (MISSING_ASSETS.md says why and how to put the rest
// back), and asking for the others would only fill the console with failed requests.
function soundList(): Plugin {
  const id = 'virtual:sfx-list';
  const dir = fileURLToPath(new URL('./public/audio/sfx', import.meta.url));
  return {
    name: 'sfx-list',
    resolveId: (s) => (s === id ? `\0${id}` : null),
    load(s) {
      if (s !== `\0${id}`) return null;
      let names: string[] = [];
      try {
        names = readdirSync(dir).filter((f) => f.endsWith('.opus')).map((f) => f.slice(0, -5)).sort();
      } catch {
        // no folder: no sounds
      }
      return `export default ${JSON.stringify(names)};`;
    },
  };
}

export default defineConfig({
  base: './',
  plugins: [soundList()],
  // the npm libraries' licence notices travel with every build (three.js, postprocessing)
  build: { target: 'es2022', chunkSizeWarningLimit: 4000, license: { fileName: 'THIRD-PARTY-NOTICES.md' } },
  server: { host: '127.0.0.1', hmr: { overlay: false } },
});
