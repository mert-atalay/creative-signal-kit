// Offline SVG charts. All coordinates are in measured CSS pixels, including markers.
// A gap splits the curve. No extrapolation, no moving averages or simulated observations.
const charts = (() => {
  const ns = 'http://www.w3.org/2000/svg';
  const live = new Map();
  let seq = 0;
  const svg = (name, attrs = {}, text) => {
    const node = document.createElementNS(ns, name);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const observer = new ResizeObserver((entries) => {
    for (const { target, contentRect: r } of entries) {
      if (!target.isConnected) {
        remove(target);
        continue;
      }
      if (r.width > 0 && r.height > 0) live.get(target)?.(Math.floor(r.width), Math.floor(r.height));
    }
  });
  function remove(node) {
    observer.unobserve(node);
    live.delete(node);
  }
  function release(root) {
    for (const node of live.keys()) if (root.contains(node) || !node.isConnected) remove(node);
  }
  function bind(node, draw) {
    live.set(node, draw);
    observer.observe(node);
  }
  const flatMax = (arrays) =>
    arrays.reduce((m, values) => values.reduce((n, v) => (v == null ? n : Math.max(n, v)), m), 0);
  function scale(high, n = 4) {
    if (!high) return 1;
    const rough = high / n;
    const base = Math.pow(10, Math.floor(Math.log10(rough)));
    const step = [1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 8, 10].find((x) => x >= rough / base - 1e-9);
    return (step || 10) * base * n;
  }
  function axisNumber(n, m, step) {
    const suffix = m === 'ctr' || m === 'quality' ? '%' : '';
    const [factor, unit] =
      n >= 1e12
        ? [1e12, 'T']
        : n >= 1e9
          ? [1e9, 'B']
          : n >= 1e6
            ? [1e6, 'M']
            : n >= 1e4
              ? [1e3, 'K']
              : [1, ''];
    const digits = Math.min(8, Math.max(0, Math.ceil(-Math.log10(step / factor)) + 2));
    return (n / factor).toLocaleString('en-US', { maximumFractionDigits: digits }) + unit + suffix;
  }
  const round = (n) => Math.round(n * 100) / 100;
  function segments(values, coord) {
    const parts = [];
    let line = null;
    values.forEach((v, i) => {
      if (v == null) {
        line = null;
        return;
      }
      if (!line) {
        line = [];
        parts.push(line);
      }
      line.push(coord(v, i));
    });
    return parts;
  }
  // Hermite interpolation with harmonic-mean slopes. Each curve stays between
  // adjacent observations and passes through every reported daily point.
  function trace(run) {
    let path = 'M' + run[0].join(' ');
    const differences = run.slice(1).map((p, i) => p[1] - run[i][1]);
    function slope(i) {
      if (!i) return differences[0];
      if (i === differences.length) return differences[i - 1];
      const a = differences[i - 1],
        b = differences[i];
      return a * b <= 0 ? 0 : (2 * a * b) / (a + b);
    }
    for (let i = 1; i < run.length; i++) {
      const [x, y] = run[i - 1],
        [end, v] = run[i],
        dx = (end - x) / 3;
      if (dx < 1) {
        path += ' L' + end + ' ' + v;
        continue;
      }
      path +=
        ' C' +
        [
          round(x + dx),
          round(y + slope(i - 1) / 3),
          round(end - dx),
          round(v - slope(i) / 3),
          end,
          v,
        ].join(' ');
    }
    return path;
  }
  function mark(x, y, r, kind) {
    return kind === 'second'
      ? svg('rect', { x: x - r, y: y - r, width: r * 2, height: r * 2, rx: 1, class: 'dot ' + kind })
      : svg('circle', { cx: x, cy: y, r, class: 'dot ' + kind });
  }
  function plot(root, values, coord, bottom, kind, small, shade) {
    const runs = segments(values, coord);
    const group = svg('g', { class: 'series ' + kind });
    if (shade) {
      const key = 'wash-' + ++seq;
      const grad = svg('linearGradient', { id: key, x1: '0%', y1: '0%', x2: '0%', y2: '100%' });
      grad.append(
        svg('stop', {
          offset: '0%',
          'stop-color': 'currentColor',
          'stop-opacity': small ? '.21' : '.15',
        }),
        svg('stop', { offset: '100%', 'stop-color': 'currentColor', 'stop-opacity': '.008' }),
      );
      group.append(grad);
      for (const run of runs)
        if (run.length > 1) {
          const d =
            trace(run) + ' L' + run.at(-1)[0] + ' ' + bottom + ' L' + run[0][0] + ' ' + bottom + ' Z';
          group.append(svg('path', { d, fill: 'url(#' + key + ')', class: 'area' }));
        }
    }
    for (const run of runs) {
      if (run.length > 1) group.append(svg('path', { class: 'stroke', d: trace(run), fill: 'none' }));
      if (!small && values.length <= 28) {
        for (const [x, y] of run) group.append(mark(x, y, 2.75, kind));
      } else if (run.length === 1 || run === runs.at(-1)) {
        const [x, y] = run.at(-1);
        group.append(mark(x, y, small ? 2.7 : 3, kind));
      }
    }
    root.append(group);
  }
  function mini(s, m, ceiling) {
    const values = s.days.map((v) => v[m]),
      observed = values.filter((v) => v != null);
    if (!observed.length) return el('span', 'faint', 'No daily values');
    const root = svg('svg', {
      class: 'mini-plot',
      role: 'img',
      'aria-label':
        labels[m] +
        ' · ' +
        observed.length +
        ' reported days, ' +
        fmt(m, Math.min(...observed)) +
        ' to ' +
        fmt(m, Math.max(...observed)),
    });
    const top = ceiling || scale(Math.max(...observed));
    root.dataset.max = String(top);
    bind(root, (width, height) => {
      const bottom = height - 5;
      const coord = (v, i) => [
        values.length > 1 ? round(4 + ((width - 8) * i) / (values.length - 1)) : width / 2,
        round(bottom - ((bottom - 5) * v) / top),
      ];
      root.replaceChildren(
        svg('line', { class: 'baseline', x1: 3, x2: width - 3, y1: bottom, y2: bottom }),
      );
      plot(root, values, coord, bottom, 'first', true, true);
    });
    return root;
  }
  // A narrow range on a labelled rate chart gets a padded common scale.
  // Raw counts and the miniature comparison plots always start at zero.
  function domain(values, m) {
    const max = flatMax(values),
      observed = values.flat().filter((x) => x != null);
    const min = Math.min(...observed);
    const full = scale(max);
    if (!percent(m) || min === max || min <= max * 0.55 || max < 0.00001) {
      if (!percent(m) && !monetary(m) && max <= 8)
        return [0, Math.max(1, max <= 4 ? max : Math.ceil(max / 4) * 4)];
      return [0, full];
    }
    const span = Math.max(max - min, max * 0.14);
    const rough = (span * 1.12) / 4;
    const base = 10 ** Math.floor(Math.log10(rough));
    const step = base * ([1, 2, 2.5, 5, 10].find((n) => n >= rough / base) || 10);
    let low = Math.max(0, Math.floor((max + min) / 2 / step - 1.5) * step);
    while (low + step * 4 < max) low += step;
    if (low >= min) return [0, full];
    return [low, low + step * 4];
  }
  function daily(host, m, entries) {
    release(host);
    const sets = entries.map((d) => d.values);
    const axisDates = entries[0].dates;
    const length = axisDates.length;
    const hasCurrency = monetary(m);
    const [lower, upper] = domain(sets, m);
    const canFit = lower > 0;
    let low = lower,
      top = upper;
    const switcher = el('button', 'scale-toggle', 'Start at zero');
    switcher.type = 'button';
    switcher.setAttribute('aria-label', 'Start vertical axis at zero');
    switcher.setAttribute('aria-pressed', 'false');
    const root = svg('svg', { class: 'trend-svg', 'aria-hidden': 'true', 'data-max': top });
    const surface = el('div', 'plot-touch', root);
    const output = el('div', 'plot-values');
    if (!sets.some((v) => v.some((n) => n != null))) {
      host.replaceChildren(
        el('p', 'chart-empty', 'No daily values for this metric in the selected period.'),
      );
      return;
    }
    let cursor = length - 1,
      left,
      right,
      coord,
      baseline;
    const tip = svg('g', { class: 'hover-value' });
    const widthOf = (text) => Math.ceil(text.length * 7.6) + 26;
    function popup(lines, x) {
      tip.replaceChildren();
      const space = x - left > right - x ? x - left : right - x;
      const width = Math.max(...lines.map(widthOf));
      if (width + 14 > space) return;
      const height = lines.length * 20 + 16;
      const side = x - left > right - x ? x - width - 12 : x + 12;
      tip.setAttribute('transform', 'translate(' + side + ' 12)');
      tip.append(svg('rect', { width, height, rx: 7 }));
      lines.forEach((line, i) => tip.append(svg('text', { x: 12, y: 22 + i * 20 }, line)));
    }
    const unit = hasCurrency ? ' · ' + currency : '';
    const label = 'Daily ' + labels[m] + unit + '. Use Left and Right arrows to inspect dates.';
    surface.tabIndex = 0;
    surface.setAttribute('role', 'slider');
    surface.setAttribute('aria-label', label);
    surface.setAttribute('aria-valuemin', '1');
    surface.setAttribute('aria-valuemax', String(length));
    surface.setAttribute('aria-valuenow', String(length));
    const guide = svg('g', { class: 'tracker' });
    const read = (i) => {
      cursor = Math.max(0, Math.min(length - 1, i));
      const x = coord(0, cursor)[0];
      guide.replaceChildren(svg('line', { x1: x, x2: x, y1: 8, y2: baseline, class: 'hair' }));
      output.replaceChildren();
      const spoken = [],
        hover = [];
      for (const entry of entries) {
        const v = entry.values[cursor],
          dt = entry.dates[cursor];
        const day = shortDay(dt);
        const value = v == null ? 'No data' : fmt(m, v);
        const cell = el('span', 'plot-key ' + entry.kind);
        const title = entry.key + (entry.key ? ' · ' : '') + day;
        cell.append(el('span', 'legend-dot'), el('span', 'legend-day', title), el('b', '', value));
        output.append(cell);
        hover.push(title + '   ' + value);
        spoken.push((entry.name || entry.key) + ' ' + pretty(dt) + ' ' + value);
        if (v != null) {
          const [, y] = coord(v, cursor);
          guide.append(mark(x, y, entry.kind === 'first' ? 4.6 : 4.2, entry.kind));
        }
      }
      popup(hover, x);
      surface.setAttribute('aria-valuenow', String(cursor + 1));
      surface.setAttribute('aria-valuetext', spoken.join('. '));
    };
    const repaint = (width, height) => {
      root.dataset.max = String(top);
      root.dataset.min = String(low);
      const count =
        !percent(m) && !hasCurrency && top < 4 && Number.isInteger(top) ? Math.max(1, top) : 4;
      const ticks = Array.from({ length: count + 1 }, (_, i) =>
        axisNumber(low + (i * (top - low)) / count, m, (top - low) / count),
      );
      const maxChars = Math.max(...ticks.map((v) => v.length));
      left = Math.max(32, 12 + maxChars * 7);
      right = width - 12;
      baseline = height - 25;
      coord = (v, i) => [
        round(left + (right - left) * (length === 1 ? 0.5 : i / (length - 1))),
        round(baseline - ((baseline - 10) * (v - low)) / (top - low)),
      ];
      root.replaceChildren();
      for (let i = 0; i <= count; i++) {
        const [, y] = coord(low + (i * (top - low)) / count, 0);
        root.append(
          svg('line', { x1: left, y1: y, x2: right, y2: y, class: i ? 'rule' : 'baseline' }),
          svg('text', { x: left - 10, y: y + 4, 'text-anchor': 'end' }, ticks[i]),
        );
      }
      const tickCount = Math.min(
        length,
        Math.max(2, Math.min(9, Math.floor((right - left) / (length > 365 ? 112 : 78)) + 1)),
      );
      const stride = Math.ceil((length - 1) / Math.max(1, tickCount - 1));
      const ticksX = [0];
      for (let j = stride; j < length - 1 && stride > 0; j += stride) {
        const remaining = ((length - 1 - j) * (right - left)) / (length - 1);
        if (remaining >= (length > 365 ? 106 : 79)) ticksX.push(j);
      }
      if (length > 1) ticksX.push(length - 1);
      for (const j of ticksX) {
        const [x] = coord(0, j);
        const anchor = length === 1 ? 'middle' : j === 0 ? 'start' : j === length - 1 ? 'end' : 'middle';
        root.append(
          svg('text', { x, y: height - 4, 'text-anchor': anchor }, shortDay(axisDates[j], length > 365)),
        );
      }
      for (const e of [...entries].reverse())
        plot(
          root,
          e.values,
          coord,
          baseline,
          e.kind,
          false,
          low === 0 && (entries.length === 1 || (e.kind === 'first' && entries[1]?.kind === 'prior')),
        );
      root.append(guide, tip);
      read(cursor);
    };
    bind(surface, repaint);
    switcher.onclick = () => {
      const zero = low > 0;
      switcher.setAttribute('aria-pressed', String(zero));
      switcher.textContent = zero ? 'Fit range' : 'Start at zero';
      low = zero ? 0 : lower;
      top = zero ? scale(flatMax(sets)) : upper;
      repaint(surface.clientWidth, surface.clientHeight);
    };
    function point(e) {
      if (!coord) return;
      const x = e.clientX - surface.getBoundingClientRect().left;
      read(Math.round(((length - 1) * (x - left)) / Math.max(1, right - left)));
    }
    surface.addEventListener('pointerdown', (e) => {
      surface.focus({ preventScroll: true });
      point(e);
    });
    surface.addEventListener('pointermove', point);
    surface.addEventListener('pointerleave', (e) => {
      if (e.pointerType === 'mouse' && coord && document.activeElement !== surface) read(length - 1);
    });
    surface.onkeydown = (e) => {
      const next = {
        ArrowLeft: cursor - 1,
        ArrowDown: cursor - 1,
        ArrowRight: cursor + 1,
        ArrowUp: cursor + 1,
        Home: 0,
        End: length - 1,
        PageDown: cursor - 7,
        PageUp: cursor + 7,
      };
      if (coord && Object.hasOwn(next, e.key)) {
        e.preventDefault();
        read(next[e.key]);
      }
    };
    const readout = el('div', 'plot-caption', output);
    if (canFit) readout.append(switcher);
    host.replaceChildren(surface, readout);
  }
  return {
    mini,
    daily,
    release,
    common: (list, m) => scale(flatMax(list.map((s) => s.days.map((d) => d[m])))),
  };
})();
