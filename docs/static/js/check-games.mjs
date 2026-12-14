// Replays every demo game in static/data/games.json through the engine and checks the
// final score, lines, frame count and state hash: node docs/static/js/check-games.mjs
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import createModule from './engine/arena.mjs';

const games = JSON.parse(readFileSync(new URL('../data/games.json', import.meta.url), 'utf8')).games;
const mod = await createModule();
const view = mod._malloc(mod._arena_view_size());
let failures = 0;
for (const g of games) {
  const inputs = gunzipSync(Buffer.from(g.inputs, 'base64'));
  const game = mod._arena_create(g.level, g.seed);
  for (const input of inputs) mod._arena_tick(game, input);
  mod._arena_view(game, view);
  const d = new DataView(mod.HEAPU8.buffer, view, 260);
  const hash = d.getUint32(256, true).toString(16).padStart(8, '0') + d.getUint32(252, true).toString(16).padStart(8, '0');
  const got = [d.getFloat64(216, true), d.getInt32(224, true), hash];
  const ok = got[0] === g.score && got[1] === g.lines && hash === g.hash && inputs.length === g.frames;
  if (!ok) failures++;
  console.log(`${ok ? 'match' : 'DIFFER'} ${g.id}: ${got.join(' ')} (expected ${g.score} ${g.lines} ${g.hash}), ${inputs.length} frames`);
  mod._arena_destroy(game);
}
process.exit(failures ? 1 : 0);
