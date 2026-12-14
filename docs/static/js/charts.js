// Interactive SVG charts for the Fallgorithm whitepaper. Every number comes from
// static/data/summary.json; nothing is typed here.
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const OURS = { '20': '#2563eb', '30': '#7c3aed' };
  const THEIRS = '#dc2626';
  const fmt = (v) => Math.round(v).toLocaleString('en-US');
  const signed = (v) => `${v >= 0 ? '+' : '−'}${fmt(Math.abs(v))}`;
  const pct = (v) => `${(100 * v).toFixed(1)}%`;
  const millions = (v) => `${(v / 1e6).toFixed(2)}M`;

  const el = (tag, attrs = {}, text) => {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) node.setAttribute(k, v);
    if (text != null) node.textContent = text;
    return node;
  };

  function table(headers, rows) {
    const details = document.createElement('details');
    details.className = 'chart-table';
    const summary = document.createElement('summary');
    summary.textContent = 'Show data';
    const t = document.createElement('table');
    const tr = t.createTHead().insertRow();
    headers.forEach((h) => { const th = document.createElement('th'); th.textContent = h; tr.appendChild(th); });
    const body = t.createTBody();
    rows.forEach((r) => { const row = body.insertRow(); r.forEach((c) => { row.insertCell().textContent = String(c); }); });
    const wrap = document.createElement('div');
    wrap.className = 'table-scroll';
    wrap.tabIndex = 0;
    wrap.appendChild(t);
    details.append(summary, wrap);
    return details;
  }

  function legend(items) {
    const div = document.createElement('div');
    div.className = 'chart-legend';
    items.forEach(([color, text, dashed]) => {
      const span = document.createElement('span');
      const swatch = document.createElement('span');
      swatch.className = 'swatch';
      swatch.style.background = dashed ? 'none' : color;
      if (dashed) swatch.style.borderTop = `2px dashed ${color}`;
      span.append(swatch, document.createTextNode(text));
      div.appendChild(span);
    });
    return div;
  }

  function toggle(options, current, onPick) {
    const div = document.createElement('div');
    div.className = 'chart-toggle';
    div.setAttribute('role', 'group');
    const buttons = options.map(([value, label]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = label;
      b.setAttribute('aria-pressed', String(value === current));
      b.addEventListener('click', () => {
        buttons.forEach((other) => other.setAttribute('aria-pressed', String(other === b)));
        onPick(value);
      });
      div.appendChild(b);
      return b;
    });
    return div;
  }

  /** The figure's plot area with a tooltip; `draw(svg, W, tip)` redraws on resize. */
  function plotArea(fig, height, draw) {
    const caption = fig.querySelector('figcaption');
    const plot = document.createElement('div');
    plot.className = 'chart-plot';
    const tip = document.createElement('div');
    tip.className = 'chart-tooltip';
    tip.hidden = true;
    plot.appendChild(tip);
    fig.insertBefore(plot, caption);
    const show = (event, html) => {
      tip.innerHTML = html;
      tip.hidden = false;
      const box = plot.getBoundingClientRect();
      const x = event.clientX - box.left;
      tip.style.left = `${Math.min(Math.max(8, x + 12), box.width - tip.offsetWidth - 8)}px`;
      tip.style.top = `${event.clientY - box.top + 14}px`;
    };
    const hide = () => { tip.hidden = true; };
    const redraw = () => {
      const W = Math.max(320, plot.clientWidth || 680);
      const H = typeof height === 'function' ? height(W) : height;
      plot.querySelector('svg')?.remove();
      const svg = el('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': caption.textContent.trim() });
      draw(svg, W, H, { show, hide });
      plot.appendChild(svg);
    };
    redraw();
    window.addEventListener('resize', redraw);
    return redraw;
  }

  const hover = (node, tipper, html) => {
    node.addEventListener('pointerenter', (e) => tipper.show(e, html));
    node.addEventListener('pointermove', (e) => tipper.show(e, html));
    node.addEventListener('pointerleave', tipper.hide);
    node.style.cursor = 'default';
  };

  function yAxis(svg, M, W, sy, ticks, label, format) {
    ticks.forEach((t) => {
      svg.appendChild(el('line', { x1: M.left, x2: W - M.right, y1: sy(t), y2: sy(t), stroke: '#e2e8f0' }));
      svg.appendChild(el('text', { x: M.left - 8, y: sy(t) + 4, 'text-anchor': 'end', class: 'chart-tick' }, format(t)));
    });
    svg.appendChild(el('text', {
      x: 14, y: M.top + (sy(ticks[0]) - M.top) / 2, transform: `rotate(-90 14 ${M.top + (sy(ticks[0]) - M.top) / 2})`,
      'text-anchor': 'middle', class: 'chart-axis-title',
    }, label));
  }

  function buildBands(fig, data) {
    let metric = 'points';
    const bands = ['18', '19-28', '29-38', '39+'];
    const caption = fig.querySelector('figcaption');
    fig.insertBefore(toggle([['points', 'Points per game'], ['tetris', 'Tetris rate']], metric, (m) => { metric = m; redraw(); }), caption);
    fig.insertBefore(legend([[OURS['20'], 'Fallgorithm 20Hz'], [OURS['30'], 'Fallgorithm 30Hz'], [THEIRS, 'BetaTetris Normal/high (same speed)']]), caption);
    const value = (f, who, b) => {
      const c = data.comparison[f];
      const them = c.versus[`${f}hz/normal/high`];
      if (metric === 'points') return who === 'ours' ? c.summary.bands[b] : them.bands[b];
      return who === 'ours' ? c.tetris_share[b] : them.tetris_share[b];
    };
    const redraw = plotArea(fig, 360, (svg, W, H, tipper) => {
      const narrow = W < 560;
      const M = { top: 26, right: 12, bottom: 44, left: narrow ? 52 : 64 };
      const groups = [];
      for (const f of ['20', '30']) for (const b of bands) groups.push([f, b]);
      const gw = (W - M.left - M.right) / (groups.length + 1);
      const max = metric === 'points' ? 900000 : 1;
      const sy = (v) => M.top + (1 - v / max) * (H - M.top - M.bottom);
      const ticks = metric === 'points' ? [0, 200000, 400000, 600000, 800000] : [0, 0.25, 0.5, 0.75, 1];
      yAxis(svg, M, W, sy, ticks, metric === 'points' ? 'Mean points per game' : 'Tetris rate',
        (v) => (metric === 'points' ? (v ? `${v / 1000}k` : '0') : `${v * 100}%`));
      groups.forEach(([f, b], i) => {
        const x0 = M.left + (i + (f === '30' ? 1 : 0)) * gw + gw * 0.12;
        const bw = gw * 0.36;
        [['ours', OURS[f]], ['theirs', THEIRS]].forEach(([who, color], k) => {
          const v = value(f, who, b);
          const rect = el('rect', { x: x0 + k * (bw + 2), y: sy(v), width: bw, height: sy(0) - sy(v), fill: color, opacity: who === 'ours' ? 0.9 : 0.75 });
          const name = who === 'ours' ? data.comparison[f].agent : 'BetaTetris Normal/high';
          hover(rect, tipper, `<div class="chart-tooltip-title">${name} · levels ${b}</div>` +
            (metric === 'points' ? `${fmt(v)} points per game` : `${pct(v)} of lines cleared as Tetrises`));
          svg.appendChild(rect);
        });
        svg.appendChild(el('text', { x: x0 + bw, y: H - M.bottom + 16, 'text-anchor': 'middle', class: 'chart-tick', style: narrow ? 'font-size:9.5px' : '' }, b));
      });
      for (const f of ['20', '30']) {
        const start = M.left + (f === '30' ? 5 : 0) * gw;
        svg.appendChild(el('text', { x: start + 2 * gw, y: H - 8, 'text-anchor': 'middle', class: 'chart-axis-title' },
          `Levels at ${f} Hz`));
      }
    });
    const rows = [];
    for (const f of ['20', '30']) {
      const c = data.comparison[f];
      const t = c.versus[`${f}hz/normal/high`];
      bands.forEach((b) => rows.push([`${f} Hz`, b, fmt(c.summary.bands[b]), fmt(t.bands[b]), signed(c.summary.bands[b] - t.bands[b]),
        pct(c.tetris_share[b]), pct(t.tetris_share[b])]));
    }
    fig.insertBefore(table(['Format', 'Levels', 'Fallgorithm points', 'BetaTetris (points)', 'Difference', 'Fallgorithm rate', 'BetaTetris rate'], rows), caption);
  }

  function buildPercentiles(fig, data) {
    let f = '30';
    const keys = ['p1', 'p5', 'p10', 'p50', 'p90', 'p99'];
    const caption = fig.querySelector('figcaption');
    fig.insertBefore(toggle([['30', 'Fallgorithm 30Hz'], ['20', 'Fallgorithm 20Hz']], f, (v) => { f = v; redraw(); }), caption);
    const leg = document.createElement('div');
    fig.insertBefore(leg, caption);
    const series = () => {
      const c = data.comparison[f];
      return [
        { name: c.agent, color: OURS[f], v: c.summary, width: 3 },
        { name: 'BetaTetris Normal/high', color: THEIRS, v: c.versus[`${f}hz/normal/high`], width: 2 },
      ];
    };
    const redraw = plotArea(fig, 340, (svg, W, H, tipper) => {
      leg.replaceChildren(legend(series().map((s) => [s.color, s.name])));
      const M = { top: 18, right: 16, bottom: 44, left: 64 };
      const lo = f === '30' ? 1.0e6 : 0.6e6;
      const hi = f === '30' ? 3.1e6 : 2.3e6;
      const sx = (i) => M.left + (i + 0.5) * ((W - M.left - M.right) / keys.length);
      const sy = (v) => M.top + (1 - (v - lo) / (hi - lo)) * (H - M.top - M.bottom);
      const ticks = [];
      for (let t = Math.ceil(lo / 2.5e5) * 2.5e5; t <= hi; t += 2.5e5) ticks.push(t);
      yAxis(svg, M, W, sy, ticks, 'Score at the percentile', millions);
      series().forEach((s) => {
        svg.appendChild(el('polyline', { points: keys.map((k, i) => `${sx(i)},${sy(s.v[k])}`).join(' '), fill: 'none', stroke: s.color, 'stroke-width': s.width }));
        keys.forEach((k, i) => {
          const dot = el('circle', { cx: sx(i), cy: sy(s.v[k]), r: s.width > 2 ? 5 : 3.5, fill: s.color });
          hover(dot, tipper, `<div class="chart-tooltip-title">${s.name} · ${k}</div>${fmt(s.v[k])}`);
          svg.appendChild(dot);
        });
      });
      keys.forEach((k, i) => svg.appendChild(el('text', { x: sx(i), y: H - M.bottom + 18, 'text-anchor': 'middle', class: 'chart-tick' }, k)));
      svg.appendChild(el('text', { x: M.left + (W - M.left - M.right) / 2, y: H - 6, 'text-anchor': 'middle', class: 'chart-axis-title' }, 'Percentile of final score'));
    });
    const rows = [];
    for (const g of ['20', '30']) {
      const c = data.comparison[g];
      rows.push([c.agent, fmt(c.summary.mean), ...keys.map((k) => fmt(c.summary[k]))]);
      const t = c.versus[`${g}hz/normal/high`];
      rows.push([`BetaTetris ${g} Hz`, fmt(t.mean), ...keys.map((k) => fmt(t[k]))]);
    }
    fig.insertBefore(table(['Player', 'Mean', ...keys], rows), caption);
  }

  async function mount() {
    if (mount.done) return;
    mount.done = true;
    const data = await fetch('static/data/summary.json').then((r) => r.json());
    const build = { 'chart-bands': buildBands, 'chart-percentiles': buildPercentiles };
    for (const [id, fn] of Object.entries(build)) {
      const fig = document.getElementById(id);
      if (fig) fn(fig, data);
    }
    document.querySelectorAll('[data-stat]').forEach((node) => {
      const [path, kind] = node.dataset.stat.split('|');
      let v = data;
      for (const k of path.split('.')) v = v?.[k];
      if (typeof v === 'number') node.textContent = kind === 'pct' ? pct(v) : kind === 'signed' ? signed(v) : fmt(v);
    });
  }

  if (document.documentElement.dataset.contentRendered !== undefined) mount();
  document.addEventListener('content:rendered', mount);
})();
