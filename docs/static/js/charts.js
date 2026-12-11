// Interactive SVG charts for the Fallgorithm whitepaper. Every number comes from
// static/data/summary.json (scripts/build_whitepaper_data.py); nothing is typed here.
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const OURS = { '20': '#2563eb', '30': '#7c3aed' };
  const THEIRS = '#dc2626';
  const MUTED = '#94a3b8';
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
    details.append(summary, t);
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
      const svg = el('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img' });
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

  // ------------------------------------------------------------ Figure 2: progression
  function buildProgression(fig, data) {
    const rows = data.progression;
    const bt = {
      '20': data.comparison['20'].versus['20hz/normal/high'].mean,
      '30': data.comparison['30'].versus['30hz/normal/high'].mean,
    };
    fig.insertBefore(legend([
      [OURS['30'], '30 Hz / 300 ms record agent'], [OURS['20'], '20 Hz / 300 ms record agent'],
      [THEIRS, 'BetaTetris v1.0.0 Normal/high (30 Hz upper, 20 Hz lower)', true],
    ]), fig.querySelector('figcaption'));
    const order = rows.map((r, i) => ({ ...r, i }));
    plotArea(fig, 380, (svg, W, H, tipper) => {
      const M = { top: 18, right: 16, bottom: 64, left: 64 };
      const n = order.length;
      const sx = (i) => M.left + (i + 0.5) * ((W - M.left - M.right) / n);
      const sy = (v) => M.top + (1 - v / 2.8e6) * (H - M.top - M.bottom);
      yAxis(svg, M, W, sy, [0, 0.5e6, 1e6, 1.5e6, 2e6, 2.5e6], 'Mean score per game', (v) => (v ? `${v / 1e6}M` : '0'));
      for (const f of ['30', '20']) {
        svg.appendChild(el('line', {
          x1: M.left, x2: W - M.right, y1: sy(bt[f]), y2: sy(bt[f]), stroke: THEIRS, 'stroke-dasharray': '6 4', 'stroke-width': 1.4,
        }));
        const pts = order.filter((r) => r.format === f);
        svg.appendChild(el('polyline', {
          points: pts.map((r) => `${sx(r.i)},${sy(r.mean)}`).join(' '),
          fill: 'none', stroke: OURS[f], 'stroke-width': 2,
        }));
        pts.forEach((r) => {
          const dot = el('circle', {
            cx: sx(r.i), cy: sy(r.mean), r: 5.5, fill: r.games === 1000 ? OURS[f] : '#fff', stroke: OURS[f], 'stroke-width': 2,
          });
          hover(dot, tipper, `<div class="chart-tooltip-title">${r.experiment} · <code>${r.agent}</code> · ${r.format} Hz</div>` +
            `${fmt(r.mean)} mean over ${fmt(r.games)} games (${r.seeds})<br>${r.change}`);
          svg.appendChild(dot);
        });
      }
      order.forEach((r) => {
        const x = sx(r.i);
        svg.appendChild(el('text', {
          x, y: H - M.bottom + 16, 'text-anchor': 'end', class: 'chart-tick',
          transform: `rotate(-50 ${x} ${H - M.bottom + 16})`,
        }, r.experiment));
      });
      svg.appendChild(el('text', { x: M.left + (W - M.left - M.right) / 2, y: H - 6, 'text-anchor': 'middle', class: 'chart-axis-title' },
        'Experiment (record agents only; hollow = 300 seeds, filled = 012\'s 1,000 held-out)'));
    });
    fig.insertBefore(table(['Experiment', 'Format', 'Agent', 'Change', 'Mean score', 'Games', 'Source'],
      rows.map((r) => [r.experiment, `${r.format} Hz`, r.agent, r.change, fmt(r.mean), r.games, r.source])), fig.querySelector('figcaption'));
  }

  // ------------------------------------------------------------ Figure 3: bands
  function buildBands(fig, data) {
    let metric = 'points';
    const bands = ['18', '19-28', '29-38', '39+'];
    const caption = fig.querySelector('figcaption');
    fig.insertBefore(toggle([['points', 'Points per band'], ['tetris', 'Tetris share of lines']], metric, (m) => { metric = m; redraw(); }), caption);
    fig.insertBefore(legend([[OURS['20'], 'v36 (20 Hz)'], [OURS['30'], 'd3v18 (30 Hz)'], [THEIRS, 'BetaTetris Normal/high (same speed)']]), caption);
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
      yAxis(svg, M, W, sy, ticks, metric === 'points' ? 'Mean points scored in the band' : 'Tetris share of lines',
        (v) => (metric === 'points' ? (v ? `${v / 1000}k` : '0') : `${v * 100}%`));
      groups.forEach(([f, b], i) => {
        const x0 = M.left + (i + (f === '30' ? 1 : 0)) * gw + gw * 0.12;
        const bw = gw * 0.36;
        [['ours', OURS[f]], ['theirs', THEIRS]].forEach(([who, color], k) => {
          const v = value(f, who, b);
          const rect = el('rect', { x: x0 + k * (bw + 2), y: sy(v), width: bw, height: sy(0) - sy(v), fill: color, opacity: who === 'ours' ? 0.9 : 0.75 });
          const name = who === 'ours' ? data.comparison[f].agent : 'BetaTetris Normal/high';
          hover(rect, tipper, `<div class="chart-tooltip-title">${name} · ${f} Hz · levels ${b}</div>` +
            (metric === 'points' ? `${fmt(v)} points per game` : `${pct(v)} of lines cleared as Tetrises`));
          svg.appendChild(rect);
        });
        svg.appendChild(el('text', { x: x0 + bw, y: H - M.bottom + 16, 'text-anchor': 'middle', class: 'chart-tick', style: narrow ? 'font-size:9.5px' : '' }, b));
      });
      for (const f of ['20', '30']) {
        const start = M.left + (f === '30' ? 5 : 0) * gw;
        svg.appendChild(el('text', { x: start + 2 * gw, y: H - 8, 'text-anchor': 'middle', class: 'chart-axis-title' },
          narrow ? `${f} Hz levels` : `${f} Hz: ${data.comparison[f].agent} vs BetaTetris (levels)`));
      }
    });
    const rows = [];
    for (const f of ['20', '30']) {
      const c = data.comparison[f];
      const t = c.versus[`${f}hz/normal/high`];
      bands.forEach((b) => rows.push([`${f} Hz`, b, fmt(c.summary.bands[b]), fmt(t.bands[b]), signed(c.summary.bands[b] - t.bands[b]),
        pct(c.tetris_share[b]), pct(t.tetris_share[b])]));
    }
    fig.insertBefore(table(['Format', 'Levels', 'Ours (points)', 'BetaTetris (points)', 'Difference', 'Ours Tetris share', 'BetaTetris Tetris share'], rows), caption);
  }

  // ------------------------------------------------------------ Figure 4: percentiles
  function buildPercentiles(fig, data) {
    let f = '30';
    const keys = ['p1', 'p5', 'p10', 'p50', 'p90', 'p99'];
    const caption = fig.querySelector('figcaption');
    fig.insertBefore(toggle([['30', '30 Hz (d3v18)'], ['20', '20 Hz (v36)']], f, (v) => { f = v; redraw(); }), caption);
    const leg = document.createElement('div');
    fig.insertBefore(leg, caption);
    const series = () => {
      const c = data.comparison[f];
      const s = [{ name: `${c.agent} (ours)`, color: OURS[f], v: c.summary, width: 3 }];
      [['high', THEIRS], ['mid', '#f97316'], ['low', '#fbbf24']].forEach(([a, color]) =>
        s.push({ name: `BetaTetris Normal/${a}`, color, v: c.versus[`${f}hz/normal/${a}`], width: 1.8 }));
      return s;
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
      rows.push([`${c.agent} (${g} Hz)`, fmt(c.summary.mean), ...keys.map((k) => fmt(c.summary[k]))]);
      ['low', 'mid', 'high'].forEach((a) => {
        const t = c.versus[`${g}hz/normal/${a}`];
        rows.push([`BetaTetris ${g} Hz Normal/${a}`, fmt(t.mean), ...keys.map((k) => fmt(t[k]))]);
      });
    }
    fig.insertBefore(table(['Player', 'Mean', ...keys], rows), caption);
  }

  // ------------------------------------------------------------ Figure 5: closed experiments
  function buildClosed(fig, data) {
    const rows = data.closed;
    const caption = fig.querySelector('figcaption');
    fig.insertBefore(legend([[OURS['20'], '20 Hz'], [OURS['30'], '30 Hz'], ['#16a34a', 'record bar: +15,000 a game', true]]), caption);
    // narrow screens put each label above its row instead of beside it
    const rowH = (W) => (W < 560 ? 50 : 38);
    plotArea(fig, (W) => 70 + rows.length * rowH(W), (svg, W, H, tipper) => {
      const narrow = W < 560;
      const M = { top: narrow ? 30 : 22, right: 16, bottom: 40, left: narrow ? 12 : Math.min(250, W * 0.42) };
      const lo = -100000;
      const hi = 60000;
      const sx = (v) => M.left + ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (W - M.left - M.right);
      // what a 500-game development screen can resolve: about ±22k (20 Hz) to ±29k (30 Hz)
      svg.appendChild(el('rect', { x: sx(-25000), y: M.top - 6, width: sx(25000) - sx(-25000), height: H - M.top - M.bottom + 6, fill: '#f1f5f9' }));
      [-100000, -50000, 0, 50000].forEach((t) => {
        svg.appendChild(el('line', { x1: sx(t), x2: sx(t), y1: M.top - 6, y2: H - M.bottom, stroke: t === 0 ? MUTED : '#e2e8f0' }));
        svg.appendChild(el('text', { x: sx(t), y: H - M.bottom + 16, 'text-anchor': 'middle', class: 'chart-tick' }, t ? `${t / 1000}k` : '0'));
      });
      svg.appendChild(el('line', { x1: sx(15000), x2: sx(15000), y1: M.top - 6, y2: H - M.bottom, stroke: '#16a34a', 'stroke-dasharray': '5 4', 'stroke-width': 1.6 }));
      rows.forEach((r, i) => {
        const y = M.top + 14 + i * rowH(W);
        const label = narrow
          ? el('text', { x: M.left, y: y - 12, class: 'chart-tick closed-label' }, `${r.id}: ${r.what}`)
          : el('text', { x: M.left - 10, y: y + 4, 'text-anchor': 'end', class: 'chart-tick closed-label' }, `${r.id}: ${r.what}`);
        svg.appendChild(label);
        if (r.low !== null) {
          svg.appendChild(el('line', { x1: sx(r.low), x2: sx(r.high), y1: y, y2: y, stroke: OURS[r.format], 'stroke-width': 2 }));
        }
        const off = r.points < lo;
        const mark = off
          ? el('path', { d: `M${sx(lo) + 10},${y - 7} L${sx(lo)},${y} L${sx(lo) + 10},${y + 7}Z`, fill: OURS[r.format] })
          : el('circle', { cx: sx(r.points), cy: y, r: 6, fill: OURS[r.format] });
        hover(mark, tipper, `<div class="chart-tooltip-title">${r.id} · ${r.format} Hz</div>${r.what}<br>` +
          `${signed(r.points)} points a game` + (r.low !== null ? ` (95% ${signed(r.low)} to ${signed(r.high)})` : '') +
          (r.games ? `, ${r.games} games` : '') + `<br><small>${r.source}</small>`);
        svg.appendChild(mark);
        if (off) svg.appendChild(el('text', { x: sx(lo) + 14, y: y + 4, class: 'chart-tick' }, `${signed(r.points)} (off scale)`));
      });
      svg.appendChild(el('text', { x: M.left + (W - M.left - M.right) / 2, y: H - 6, 'text-anchor': 'middle', class: 'chart-axis-title' },
        narrow ? 'Points a game vs the standing record' : 'Points a game against the standing record (shaded: about what 500 paired games can resolve)'));
    });
    fig.insertBefore(table(['Experiment', 'Format', 'What it tried', 'Points a game', '95% interval', 'Games', 'Source'],
      rows.map((r) => [r.id, `${r.format} Hz`, r.what, signed(r.points), r.low !== null ? `${signed(r.low)} to ${signed(r.high)}` : '—', r.games ?? '—', r.source])), caption);
  }

  async function mount() {
    if (mount.done) return;
    mount.done = true;
    const data = await fetch('static/data/summary.json').then((r) => r.json());
    const build = { 'chart-progression': buildProgression, 'chart-bands': buildBands, 'chart-percentiles': buildPercentiles, 'chart-closed': buildClosed };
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
