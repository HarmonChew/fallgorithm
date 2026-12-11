// The whitepaper's game demo: real record-agent games replayed frame by frame on the
// Block Stack engine they were played on (engine/arena.mjs), from their controller input.
import createModule from './engine/arena.mjs';

const FPS = 60.0988;
const SPEEDS = [1, 2, 4, 8];
const JUMPS = [18, 19, 29, 39];
// Two colours per level, cycling every ten levels (the engine's piece styles 0-2).
const PALETTE = [
  ['#3b6cf6', '#f5a524'], ['#14a76c', '#c3e956'], ['#d8366f', '#ffcf5c'], ['#7646e8', '#3fd8c8'],
  ['#e8572a', '#f7e26b'], ['#0e93a8', '#ff8fb1'], ['#b8324b', '#8fc7ff'], ['#3f8f3a', '#ffb072'],
  ['#4f55e0', '#ff7ac1'], ['#a9762a', '#67e0a3'],
];
const STYLE = [0, 1, 1, 0, 2, 0, 2]; // engine piece order I J L O S T Z -> colour style (as the arena)

const fmt = (v) => Math.round(v).toLocaleString('en-US');

async function gunzip(base64) {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

class Board {
  constructor(mod, game, inputs, root) {
    this.mod = mod;
    this.meta = game;
    this.inputs = inputs;
    this.view = mod._malloc(mod._arena_view_size());
    this.root = root;
    root.innerHTML = `<div class="replay-head"><b>${game.agent}</b> · ${game.tap_hz} Hz · seed ${game.seed}</div>
      <canvas class="replay-canvas" width="200" height="400"></canvas>
      <dl class="replay-hud">
        <div><dt>Score</dt><dd data-k="score"></dd></div><div><dt>Lines</dt><dd data-k="lines"></dd></div>
        <div><dt>Level</dt><dd data-k="level"></dd></div><div><dt>Tetris rate</dt><dd data-k="trt"></dd></div>
        <div class="wide"><dt>Clears (1 / 2 / 3 / 4)</dt><dd data-k="mix"></dd></div>
      </dl>`;
    this.canvas = root.querySelector('canvas');
    this.levelFrames = this.scan();
    this.reset();
  }

  /** The first frame of each level, from one fast pass over the game. */
  scan() {
    const g = this.mod._arena_create(this.meta.level, this.meta.seed);
    const first = { [this.meta.level]: 0 };
    for (let f = 0; f < this.inputs.length; f++) {
      const events = this.mod._arena_tick(g, this.inputs[f]);
      if (events & 16) {
        this.mod._arena_view(g, this.view);
        const level = new DataView(this.mod.HEAPU8.buffer, this.view, 260).getInt32(228, true);
        first[level] ??= f + 1;
      }
    }
    this.mod._arena_destroy(g);
    return first;
  }

  reset() {
    if (this.game) this.mod._arena_destroy(this.game);
    this.game = this.mod._arena_create(this.meta.level, this.meta.seed);
    this.frame = 0;
  }

  seek(frame) {
    if (frame < this.frame) this.reset();
    while (this.frame < Math.min(frame, this.inputs.length)) this.mod._arena_tick(this.game, this.inputs[this.frame++]);
  }

  get done() { return this.frame >= this.inputs.length; }

  read() {
    this.mod._arena_view(this.game, this.view);
    const heap = this.mod.HEAPU8;
    const d = new DataView(heap.buffer, this.view, 260);
    return {
      board: heap.slice(this.view, this.view + 200), score: d.getFloat64(216, true), lines: d.getInt32(224, true),
      level: d.getInt32(228, true), clears: [0, 1, 2, 3].map((i) => d.getUint32(236 + 4 * i, true)),
    };
  }

  draw() {
    const v = this.read();
    const ctx = this.canvas.getContext('2d');
    const c = 20;
    ctx.fillStyle = '#05060a';
    ctx.fillRect(0, 0, 200, 400);
    const [a, b] = PALETTE[v.level % 10];
    for (let i = 0; i < 200; i++) {
      const p = v.board[i];
      if (!p) continue;
      const x = (i % 10) * c;
      const y = Math.floor(i / 10) * c;
      const style = STYLE[p - 1];
      ctx.fillStyle = style === 2 ? b : a;
      ctx.fillRect(x + 1, y + 1, c - 2, c - 2);
      ctx.fillStyle = '#f7f4ea';
      if (style === 0) ctx.fillRect(x + 4, y + 4, c - 8, c - 8);
      ctx.fillRect(x + 1, y + 1, 3, 3);
    }
    const set = (k, text) => { const n = this.root.querySelector(`[data-k="${k}"]`); if (n.textContent !== text) n.textContent = text; };
    set('score', fmt(v.score));
    set('lines', String(v.lines));
    set('level', String(v.level));
    set('trt', v.lines ? `${Math.round((400 * v.clears[3]) / v.lines)}%` : '—');
    set('mix', v.clears.join(' / '));
  }
}

async function mount() {
  const root = document.getElementById('replay-root');
  if (!root || root.dataset.mounted) return;
  root.dataset.mounted = '1';
  root.innerHTML = '<p class="replay-loading">Loading the engine and games…</p>';
  const [mod, data] = await Promise.all([createModule(), fetch('static/data/games.json').then((r) => r.json())]);
  const byId = Object.fromEntries(data.games.map((g) => [g.id, g]));
  const shows = [
    { label: 'd3v18 · best 30 Hz game', ids: [data.games[0].id] },
    { label: 'v36 · best 20 Hz game', ids: [data.games[1].id] },
    { label: 'v36 · a top-out at 230–319', ids: [data.games[2].id] },
    { label: 'Same start: v39r vs d3v18', ids: [data.games[3].id, data.games[4].id] },
  ];
  root.innerHTML = `<div class="replay-picker" role="group" aria-label="Game"></div>
    <p class="replay-about"></p>
    <div class="replay-boards"></div>
    <div class="replay-controls">
      <button type="button" data-act="play" class="button is-small is-dark">Play</button>
      <span class="replay-group" data-group="speed"></span>
      <span class="replay-group" data-group="jump"></span>
      <input type="range" min="0" value="0" aria-label="Frame" class="replay-scrub">
      <span class="replay-time"></span>
    </div>
    <p class="replay-note">Each game is the agent's own controller input, replayed on the engine it was played on; the final score and state hash match the stored game.</p>`;
  const picker = root.querySelector('.replay-picker');
  const boardsRoot = root.querySelector('.replay-boards');
  const scrub = root.querySelector('.replay-scrub');
  const playButton = root.querySelector('[data-act="play"]');
  let boards = [];
  let playing = false;
  let speed = 1;
  let frame = 0;
  let acc = 0;
  let last = 0;
  const length = () => Math.max(...boards.map((b) => b.inputs.length));

  const render = () => {
    boards.forEach((b) => b.draw());
    scrub.value = String(frame);
    const s = frame / FPS;
    root.querySelector('.replay-time').textContent = `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  };
  const seek = (f) => {
    frame = Math.max(0, Math.min(f, length()));
    boards.forEach((b) => b.seek(frame));
    render();
  };
  const setPlaying = (on) => {
    playing = on;
    playButton.textContent = on ? 'Pause' : 'Play';
  };

  const speedGroup = root.querySelector('[data-group="speed"]');
  SPEEDS.forEach((x) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'button is-small';
    b.textContent = `${x}×`;
    b.setAttribute('aria-pressed', String(x === speed));
    b.addEventListener('click', () => {
      speed = x;
      speedGroup.querySelectorAll('button').forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
    });
    speedGroup.appendChild(b);
  });
  const jumpGroup = root.querySelector('[data-group="jump"]');
  JUMPS.forEach((level) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'button is-small';
    b.textContent = `Lv ${level}`;
    b.addEventListener('click', () => {
      const at = boards.map((x) => x.levelFrames[level]).filter((f) => f !== undefined);
      if (at.length) seek(Math.min(...at));
    });
    jumpGroup.appendChild(b);
  });

  const choose = async (show, button) => {
    setPlaying(false);
    picker.querySelectorAll('button').forEach((o) => o.setAttribute('aria-pressed', String(o === button)));
    const games = show.ids.map((id) => byId[id]);
    root.querySelector('.replay-about').textContent = games.map((g) => `${g.title}: ${fmt(g.score)} points, ${g.lines} lines. ${g.about}`).join(' ');
    const inputs = await Promise.all(games.map((g) => gunzip(g.inputs)));
    boards.forEach((b) => b.mod._arena_destroy(b.game));
    boardsRoot.replaceChildren();
    boards = games.map((g, i) => {
      const div = document.createElement('div');
      div.className = 'replay-board';
      boardsRoot.appendChild(div);
      return new Board(mod, g, inputs[i], div);
    });
    boardsRoot.classList.toggle('pair', boards.length > 1);
    jumpGroup.querySelectorAll('button').forEach((b, i) => {
      b.disabled = !boards.some((x) => x.levelFrames[JUMPS[i]] !== undefined);
    });
    scrub.max = String(length());
    seek(Math.min(...boards.map((b) => b.levelFrames[18] ?? 0)) + 3000);
  };
  shows.forEach((show, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'button is-small is-rounded';
    b.textContent = show.label;
    b.addEventListener('click', () => choose(show, b));
    picker.appendChild(b);
    if (i === 0) choose(show, b);
  });

  playButton.addEventListener('click', () => setPlaying(!playing));
  scrub.addEventListener('input', () => seek(Number(scrub.value)));
  const loop = (now) => {
    requestAnimationFrame(loop);
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (!playing || !boards.length) return;
    acc += dt * FPS * speed;
    const steps = Math.floor(acc);
    acc -= steps;
    if (frame >= length()) { setPlaying(false); return; }
    seek(frame + steps);
  };
  requestAnimationFrame((now) => { last = now; loop(now); });
}

if (document.documentElement.dataset.contentRendered !== undefined) mount();
document.addEventListener('content:rendered', mount);
