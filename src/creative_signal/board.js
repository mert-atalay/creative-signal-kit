'use strict';
const $ = (id) => document.getElementById(id);
const data = JSON.parse($('snapshot').textContent);
const names = data.names;
const labels = {
  spend: 'Spend',
  ctr: 'Outbound CTR',
  q: 'Qualified inquiries',
  cpq: 'Cost / qualified',
  imp: 'Impressions',
  clicks: 'Outbound clicks',
  cpc: 'Cost / click',
  leads: 'Inquiries',
  cpl: 'Cost / inquiry',
  quality: 'Share qualified',
};
// Ads from Meta count one named result, such as purchases, in the inquiries column.
if (data.result) Object.assign(labels, { leads: data.result.name, cpl: 'Cost / result' });
const longName = (m) =>
  (data.result && m === 'cpl' && 'Cost per result · ' + data.result.name) ||
  ({ cpq: 'Cost per qualified inquiry', cpl: 'Cost per inquiry', cpc: 'Cost per outbound click' })[m] ||
  labels[m];
const by = (value = '') => value.replaceAll('_', ' ').replace(/^./, (s) => s.toUpperCase());
const tagLabel = (axis, value) =>
  Object.hasOwn(data.labels[axis] || {}, value) ? data.labels[axis][value] : by(value);
// For ads from Meta: the number of days on screen, if they are too few to pick a winner.
// For a cost per result, only days that have a number of results count.
const few = (m = metric) => {
  if (data.quick == null) return 0;
  const shown = dates.filter((d) => rows.some((r) => r.days.get(d)?.[4] != null)).length;
  if (data.result && ['leads', 'cpl'].includes(m) && shown && shown <= 7) return shown;
  return dates.length > 7 ? data.quick : dates.length;
};
const tooShort = (m = metric) =>
  'This is a quick look at ' + few(m) + (few(m) === 1 ? ' day' : ' days') +
  (few(m) !== few('ctr') ? ' with a number of results' : '') + '. That’s too short to pick a winner.';
const uniq = (xs) => [...new Set(xs)];
// With one location there is nothing to tell apart, so its name only takes space.
const places = uniq(Object.values(names).map((u) => u.location)).length > 1;
// Ads in one account often share a headline. Their names in the account tell them apart.
const title = (u) => u.title || u.headline;
const place = (u) => (places ? by(u.location) + ' · ' : '');
const rates = new Set(['cpq', 'cpc', 'cpl']);
const percent = (m) => m === 'ctr' || m === 'quality';
const monetary = (m) => m === 'spend' || rates.has(m);
const el = (tag, cls, ...children) => {
  const a = document.createElement(tag);
  a.className = cls;
  a.append(...children);
  return a;
};
const btn = (title, action, cls = '') => {
  const b = el('button', cls, title);
  b.onclick = action;
  return b;
};
const note = (s) => el('p', 'muted', s);
const control = (item, press) => item.setAttribute('aria-pressed', String(press));
const date = (x) => new Date(x + 'T00:00:00Z');
const pretty = (x) =>
  date(x).toLocaleDateString('en-US', {
    timeZone: 'UTC',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
const shortDay = (x, year = false) =>
  date(x).toLocaleDateString('en-US', {
    timeZone: 'UTC',
    month: 'short',
    day: 'numeric',
    year: year ? '2-digit' : undefined,
  });
const move = (s, d) => new Date(date(s).getTime() + d * 86400000).toISOString().slice(0, 10);
const spanDates = (days) =>
  days.length === 1
    ? pretty(days[0])
    : shortDay(days[0], days[0].slice(0, 4) !== days.at(-1).slice(0, 4)) + ' – ' + pretty(days.at(-1));
let mode = 'creatives',
  metric = data.preferences?.sort || 'ctr',
  selected = [],
  currency,
  scope,
  dates,
  previous,
  rows;
let pattern = null,
  visibleKeys = [],
  toolbarInView = true;
const countFmt = new Map(
  [0, 1, 2, 3, 4].map((d) => [
    d,
    new Intl.NumberFormat('en-US', { maximumFractionDigits: d, minimumFractionDigits: d }),
  ]),
);
const number = (n, k) => countFmt.get(k).format(n);
const fmt = (m, n) =>
  n == null
    ? '—'
    : percent(m)
      ? number(n, m === 'ctr' ? 2 : 1) + '%'
      : monetary(m)
        ? currency + ' ' + number(n, 2)
        : number(n, 0);
const ratio = (a, b) => (b && a != null ? a / b : null);
function amount(m, n, name) {
  const value = fmt(m, n);
  return el('span', name + (value.length > 12 ? ' tight' : ''), value);
}
function totals(v) {
  const sum = (j) =>
    !v.length || v.some((r) => r[j] == null) ? null : v.reduce((s, x) => s + Number(x[j]), 0);
  const spend = sum(1),
    imp = sum(2),
    clicks = sum(3),
    leads = sum(4),
    q = sum(5);
  return {
    spend,
    imp,
    clicks,
    leads,
    q,
    ctr: imp ? (100 * clicks) / imp : null,
    cpq: ratio(spend, q),
    cpc: ratio(spend, clicks),
    cpl: ratio(spend, leads),
    quality: leads && q != null ? (100 * q) / leads : null,
  };
}
function indices(end, n) {
  return Array.from({ length: n }, (_, i) => move(end, i + 1 - n));
}
function series(list) {
  const now = [],
    old = [],
    daily = new Map();
  let paired = !!previous.length && list.length > 0;
  for (const item of list) {
    let base = null;
    for (const d of dates.concat(previous)) {
      const row = item.days.get(d);
      if (!row) {
        paired = false;
        continue;
      }
      const panel = row[6].join('.');
      if (base != null && panel !== base) paired = false;
      base = panel;
      if (d < dates[0]) old.push(row);
      else now.push(row);
      if (!daily.has(d)) daily.set(d, []);
      daily.get(d).push(row);
    }
  }
  const day = (d) => totals(daily.get(d) || []);
  return {
    now: totals(now),
    old: paired ? totals(old) : null,
    days: dates.map(day),
    priorDays: paired ? previous.map(day) : null,
    count: now.length,
  };
}
function delta(s, m) {
  const a = s.now[m],
    b = s.old?.[m];
  if (!previous.length) return el('span', 'faint', 'Full period');
  if (a == null || b == null || (!b && !percent(m))) return el('span', 'faint', 'No comparison');
  const change = percent(m) ? a - b : (100 * (a - b)) / b;
  const places = m === 'ctr' ? 2 : 1;
  const flat = Math.abs(change) < 0.5 * 10 ** -places;
  const cls = flat || m === 'spend' ? '' : (rates.has(m) ? change < 0 : change > 0) ? ' good' : ' bad';
  const out = el(
    'span',
    'delta' + cls,
    flat
      ? 'No change'
      : (change > 0 ? '↑ ' : '↓ ') + number(Math.abs(change), places) + (percent(m) ? ' pp' : '%'),
  );
  out.title = 'Previous ' + fmt(m, b) + ' · ' + spanDates(previous);
  out.setAttribute(
    'aria-label',
    (flat
      ? 'No change'
      : (change > 0 ? 'Up ' : 'Down ') +
        number(Math.abs(change), places) +
        (percent(m) ? ' percentage points' : ' percent')) +
      ' from ' +
      fmt(m, b) +
      ' over ' +
      spanDates(previous),
  );
  return out;
}
function values(s, keys) {
  const line = el('div', 'mini');
  for (const k of keys)
    line.append(el('div', '', el('span', '', labels[k]), el('strong', '', fmt(k, s.now[k]))));
  return line;
}
function headline(s, m) {
  return el(
    'div',
    '',
    el('small', '', labels[m]),
    el('div', 'reading', amount(m, s.now[m], 'value')),
    delta(s, m),
  );
}
function tags(u) {
  return el(
    'div',
    'tags',
    ...['angle', 'hook_tactic', 'headline_tactic']
      .filter(
        (k) =>
          u.tags[k] &&
          !['unclear', 'inapplicable'].includes(u.tags[k]) &&
          !(k === 'headline_tactic' && u.tags.hook_tactic === u.tags.headline_tactic),
      )
      .map((k, i) => {
        const a = el(
          'span',
          'tag' + (i === 0 ? ' primary' : ''),
          (k === 'angle' ? '' : k === 'hook_tactic' ? 'Hook · ' : 'Title · ') + by(u.tags[k]),
        );
        a.title = by(k);
        return a;
      }),
  );
}
function photo(src, alt) {
  const im = el('img', '');
  im.alt = alt;
  im.src = 'data:image/jpeg;base64,' + src;
  return im;
}
function compareState() {
  $('compare').disabled = selected.length !== 2;
  $('compare').textContent =
    selected.length > 2 ? 'Pick 2 to compare' : 'Compare (' + selected.length + '/2)';
  /* editor */
  $('edit-selection').disabled = !selected.length;
  $('edit-selection').textContent = selected.length
    ? 'Edit drafts (' + selected.length + ')'
    : 'Edit drafts';
  /* end editor */
  $('tray-count').textContent = selected.length + ' selected';
  $('tray-compare').disabled = selected.length !== 2;
  updateTray();
  $('select-visible').disabled = !visibleKeys.length;
  $('select-visible').textContent =
    selected.length && selected.length === visibleKeys.length ? 'Clear selection' : 'Select all';
}
function setVisible(items) {
  visibleKeys = items.map((i) => i.key);
  selected = selected.filter((k) => visibleKeys.includes(k));
  compareState();
}
function watch(item) {
  const { now: n, old: o } = item.series;
  return (
    item.unit.status === 'active' &&
    o &&
    [n, o].every((s) => s.imp >= 1000 && s.q >= 10 && s.cpq > 0 && s.ctr != null) &&
    o.ctr > 0 &&
    n.ctr <= o.ctr * 0.8 &&
    n.cpq >= o.cpq * 1.2
  );
}
function card(item, i, ceiling) {
  const u = item.unit,
    s = item.series,
    article = el('article', 'card');
  const pic = el(
    'div',
    'picture',
    u.covers[0] ? photo(u.covers[0], u.headline) : el('span', 'muted', u.format === 'video' ? 'Video without a still' : 'No picture to show'),
  );
  const rank = s.now[metric] == null ? '—' : '#' + String(i + 1).padStart(2, '0');
  pic.append(
    ...(few() ? [] : [el('span', 'stamp', rank)]),
    el('span', 'type', by(u.format) + (u.parts > 1 ? ' · ' + u.parts + ' cards' : '')),
  );
  if (watch(item)) pic.append(el('span', 'watch', 'Review trend'));
  const pick = btn(
    '',
    () => {
      selected = selected.includes(item.key)
        ? selected.filter((k) => k !== item.key)
        : [...selected, item.key];
      markSelection();
      compareState();
    },
    'pick',
  );
  function markSelection() {
    const checked = selected.includes(item.key);
    pick.textContent = checked ? '✓' : '+';
    control(pick, checked);
    article.classList.toggle('selected', checked);
  }
  pick.setAttribute('aria-label', 'Select ' + title(u));
  markSelection();
  const info = el(
    'div',
    'cardbody',
    el('div', 'spread', el('span', 'cap muted', places ? by(u.location) : ''), el('span', 'muted', by(u.status))),
    btn(title(u), () => inspect([item]), 'cardtitle'),
    tags(u),
  );
  const secondary = uniq(['spend', ...(data.result ? ['leads', 'cpl'] : []), 'ctr', 'q', 'cpq', 'clicks', 'imp']).filter(
    (k) => k !== metric && s.now[k] != null,
  );
  info.append(
    el('div', 'compareline', headline(s, metric), charts.mini(s, metric, ceiling)),
    values(s, secondary.slice(0, 3)),
  );
  article.append(pic, pick, info);
  return article;
}
function table(entries, field) {
  const t = el('table', '');
  let keys = uniq([metric, 'spend', 'imp', 'ctr', 'clicks', 'leads', ...(data.result ? ['cpl'] : []), 'q', 'cpq']);
  // Loaded ads have no qualified inquiries until someone adds them.
  if (data.axes) keys = keys.filter((k) => k === metric || entries.some((entry) => entry.s.now[k] != null));
  const headings = [axisName(field), 'Daily trend', 'Change', ...keys.map((k) => labels[k])];
  t.append(el('thead', '', el('tr', '', ...headings.map((label) => el('th', '', label)))));
  const body = el('tbody', '');
  const ceiling = charts.common(
    entries.map((entry) => entry.s),
    metric,
  );
  for (const { label, s, click, pressed, key } of entries) {
    const cell = el('td', '', click ? btn(label, click) : label);
    if (pressed !== undefined) control(cell.firstChild, pressed);
    if (key) {
      const box = el('input', 'row-check');
      box.type = 'checkbox';
      box.checked = selected.includes(key);
      box.setAttribute('aria-label', 'Select ' + label);
      box.onchange = () => {
        selected = box.checked ? [...selected, key] : selected.filter((k) => k !== key);
        compareState();
      };
      cell.prepend(box);
    }
    const cells = [
      cell,
      el('td', '', charts.mini(s, metric, ceiling)),
      el('td', '', delta(s, metric)),
      ...keys.map((k) => el('td', '', fmt(k, s.now[k]))),
    ];
    cells.forEach((c, i) => {
      c.dataset.label = headings[i];
    });
    body.append(el('tr', '', ...cells));
  }
  const scroll = el('div', 'scroll', t);
  scroll.tabIndex = 0;
  scroll.setAttribute('role', 'region');
  scroll.setAttribute('aria-label', 'Results by ' + axisName(field));
  t.append(body);
  return scroll;
}

function showCover(unit, index) {
  $('art-heading').textContent = unit.headline + (unit.parts > 1 ? ' · Card ' + (index + 1) : '');
  $('larger-photo').replaceChildren(photo(unit.covers[index], unit.headline));
  $('art').showModal();
}
function thumb(u) {
  const first = u.covers.findIndex(Boolean);
  const root = el('div', 'thumb');
  if (first < 0) {
    root.append(el('div', 'placeholder', 'No picture'));
    return root;
  }
  let index = first;
  const img = photo(u.covers[index], u.headline);
  img.className = 'photo';
  const zoom = btn(img, () => showCover(u, index), 'photo-view');
  zoom.setAttribute('aria-label', 'Enlarge ' + u.headline);
  root.append(zoom);
  if (u.covers.length > 1) {
    const strip = el('div', 'img-controls');
    for (const [i, src] of u.covers.entries()) {
      const go = btn(String(i + 1), () => {
        index = i;
        img.src = 'data:image/jpeg;base64,' + src;
        Array.from(strip.children).forEach((b, j) => control(b, i === j));
      });
      go.disabled = !src;
      go.setAttribute('aria-label', 'Show card ' + (i + 1) + ' of ' + u.covers.length);
      control(go, i === index);
      strip.append(go);
    }
    root.append(strip);
  }
  return root;
}
const letter = (i) => (i === 0 ? 'A' : 'B');
const marker = (i) => el('span', i ? 'marker b' : 'marker', letter(i));
function identityCard(item, i, pair) {
  const u = item.unit;
  const box = el('section', 'summary-card');
  box.dataset.revision = item.key;
  const id = el('div', 'identity', place(u) + by(u.format));
  if (pair) id.prepend(marker(i));
  const text = el('div', 'text', id, el('h2', '', title(u)), el('div', 'result-total'));
  if (!pair) text.append(el('p', 'muted', u.copy));
  box.append(thumb(u), text);
  return box;
}
function creativeNotes(item, i, pair) {
  const u = item.unit;
  const body = el('section', 'evidence-col', el('h3', '', (pair ? letter(i) + ' · ' : '') + title(u)));
  if (pair) body.append(el('p', '', u.copy));
  body.append(note(u.cta + ' · ' + place(u) + by(u.placement) + ' · ' + item.key));
  if (watch(item))
    body.append(
      el(
        'p',
        'tag',
        'Review trend · Outbound CTR fell at least 20% and cost per qualified inquiry rose at least 20% across comparable periods. Check audience and destination changes before replacing the creative.',
      ),
    );
  const block = el('details', '', el('summary', '', 'Creative signals'));
  let count = 0;
  for (const [k, v] of Object.entries(u.tags)) {
    if (['unclear', 'inapplicable'].includes(v)) continue;
    const d = el('details', '', el('summary', '', by(k) + ' · ' + tagLabel(k, v)));
    for (const n of u.notes[k] || []) d.append(note(n));
    count++;
    block.append(d);
  }
  if (!count) block.append(note('No supported tags for this version.'));
  if (u.labelled_by) block.append(note(u.labelled_by));
  body.append(block);
  return body;
}
function insight(items, m) {
  const a = items[0].series.now[m],
    b = items[1].series.now[m];
  if (a == null || b == null) return 'Both ads need a reported value to compare this metric.';
  if (fmt(m, a) === fmt(m, b)) return 'Both ads have the same value at the precision shown.';
  const larger = b > a,
    diff = Math.abs(b - a);
  const ref = percent(m) ? number(diff, m === 'ctr' ? 2 : 1) + ' percentage points' : fmt(m, diff);
  if (fmt(m, diff) === fmt(m, 0)) return 'The difference is below the displayed precision.';
  const relative =
    !percent(m) && a > 0 && (100 * diff) / a >= 0.05 ? ' (' + number((100 * diff) / a, 1) + '%)' : '';
  return longName(m) + ' was ' + ref + relative + (larger ? ' higher' : ' lower') + ' for B than A.';
}
// Could luck alone explain the gap? Uses the totals behind the two values on screen.
function luckNote(items, m) {
  const counts = { cpc: 'clicks', cpl: 'leads', cpq: 'q' },
    shares = { ctr: ['clicks', 'imp'], quality: ['q', 'leads'] };
  if (!counts[m] && !shares[m]) return '';
  const [a, b] = items.map((item) => item.series.now);
  // The line above already covers a missing value and two values that look the same.
  if (a[m] == null || b[m] == null || fmt(m, a[m]) === fmt(m, b[m])) return '';
  if (few(m)) return tooShort(m);
  if (scope.overall) return 'These totals mix campaigns. Choose one campaign to check for luck.';
  if (scope.unassigned)
    return 'These results aren’t assigned to one campaign, so they can’t be checked for luck.';
  if (items[0].unit.location !== items[1].unit.location)
    return 'These ads ran in different locations, so this is not a like-for-like test.';
  const known = (...keys) => [a, b].every((s) => keys.every((k) => s[k] != null));
  let p = null;
  if (counts[m]) {
    const k = counts[m];
    if (known('spend', k) && a.spend > 0 && b.spend > 0 && a[k] + b[k] > 0)
      p = chance.cost(a[k], b[k], a.spend, b.spend);
  } else {
    const [part, all] = shares[m];
    if (known(part, all) && [a, b].every((s) => s[all] > 0 && s[part] <= s[all]))
      p = chance.share(a[part], a[all], b[part], b[all]);
  }
  if (p == null) return '';
  const lines = [
    p < chance.CLEAR ? 'Clear gap.' : 'Too close to call.',
    'With two identical ads, a result this unusual happens ' + chance.often(p) + '.',
  ];
  // Luck is not the only other explanation when the setting may differ.
  if (!scope.group_label)
    lines.push('This export names no campaign, so check that both ads ran in the same one.');
  const ran = (item) => dates.filter((d) => item.days.has(d)).join();
  if (ran(items[0]) !== ran(items[1])) lines.push('They didn’t run on the same days.');
  return lines.join(' ');
}
function detailTable(items, m, daily) {
  const table = el('table', '');
  const heading = el('tr', '', el('th', '', daily ? 'Day' : 'Metric'));
  if (daily && items.length > 1) table.setAttribute('aria-label', 'Daily ' + longName(m) + ' by ad');
  for (const [i, item] of items.entries()) {
    const cell = el('th', '');
    if (items.length > 1) cell.append(marker(i));
    const headingText = daily
      ? items.length === 1
        ? labels[m]
        : ''
      : items.length === 1
        ? 'Period total'
        : item.unit.headline;
    cell.append(el('span', daily || items.length === 1 ? '' : 'colname', headingText));
    cell.setAttribute('aria-label', letter(i) + ' · ' + item.unit.headline);
    heading.append(cell);
  }
  table.append(el('thead', '', heading));
  const body = el('tbody', '');
  const fields = daily
    ? dates
    : ['spend', 'imp', 'clicks', 'ctr', 'cpc', 'leads', 'cpl', 'q', 'quality', 'cpq'];
  for (const [index, name] of fields.entries()) {
    const field = daily ? m : name;
    const heading = el('th', '', daily ? shortDay(name, dates.length > 365) : longName(field));
    heading.scope = 'row';
    const row = el('tr', !daily && m === field ? 'active' : '', heading);
    for (const { series: s } of items) {
      const n = daily ? s.days[index][m] : s.now[field];
      const c = el('td', '', fmt(field, n));
      if (n == null) c.setAttribute('aria-label', 'No reported value');
      row.append(c);
    }
    body.append(row);
  }
  table.append(body);
  return table;
}
function periodEntries(s, m) {
  const sets = [
    { key: 'Current', name: 'Current period', kind: 'first', dates, values: s.days.map((d) => d[m]) },
  ];
  if (s.priorDays && s.priorDays.some((d) => d[m] != null)) {
    sets.push({
      key: 'Prior',
      name: 'Previous period',
      kind: 'prior',
      dates: previous,
      values: s.priorDays.map((d) => d[m]),
    });
  }
  return sets;
}
function inspect(items) {
  const pair = items.length === 2;
  const root = $('detail');
  charts.release(root);
  root.classList.toggle('single', !pair);
  $('name').textContent = pair ? 'Compare ads' : 'Creative details';
  /* editor */
  $('quick-edit').textContent = pair ? 'Edit both drafts' : 'Edit as draft';
  /* end editor */
  const cards = el('div', 'ad-pair', ...items.map((item, i) => identityCard(item, i, pair)));
  const chart = el('div', 'daily-plot');
  const filter = el('select', '');
  filter.id = 'detail-metric';
  filter.setAttribute('aria-label', 'Daily chart metric');
  for (const key of Object.keys(labels)) filter.add(new Option(longName(key), key));
  filter.value = metric;
  const chartHeading = el('h2', '', 'Daily performance');
  const chartScope = el('span', 'scale-note');
  const title = el('div', '', chartHeading, chartScope);
  const panel = el('section', 'plot-panel', el('div', 'plot-head', title, filter), chart);
  const finding = el('div', 'finding');
  panel.append(finding);
  const matrix = el('section', 'matrix');
  const dayData = el('details', 'daily-data');
  const evidence = el('div', 'evidence-grid', ...items.map((item, i) => creativeNotes(item, i, pair)));
  root.replaceChildren(cards, panel, matrix, dayData, evidence);
  function update() {
    const m = filter.value,
      currencyLabel = monetary(m) ? ' · ' + currency : '';
    const plots = pair
      ? items.map((item, i) => ({
          key: letter(i),
          name: letter(i) + ' ' + item.unit.headline,
          dates,
          kind: i ? 'second' : 'first',
          values: item.series.days.map((d) => d[m]),
        }))
      : periodEntries(items[0].series, m);
    chartScope.textContent = spanDates(dates) + currencyLabel + (pair ? ' · Shared scale' : '');
    charts.daily(chart, m, plots);
    for (const [i, card] of Array.from(cards.children).entries()) {
      const s = items[i].series;
      const label = el('div', 'reading-note', longName(m));
      const reading = el('div', 'reading', amount(m, s.now[m], 'value'));
      card.querySelector('.result-total').replaceChildren(label, reading);
    }
    finding.replaceChildren();
    if (pair) {
      const luck = luckNote(items, m);
      finding.append(el('strong', '', insight(items, m)));
      if (luck) finding.append(el('span', '', luck));
    } else if (items[0].series.old && items[0].series.old[m] != null) {
      const s = items[0].series;
      finding.append(
        el('span', 'muted', 'Prior ' + dates.length + ' days'),
        el('strong', '', fmt(m, s.old[m])),
        delta(s, m),
      );
    }
    const missing = plots.some((s) => s.values.some((v) => v == null));
    if (missing)
      finding.append(
        el('span', 'muted', 'Gaps are days without a usable value. Totals use the supplied records.'),
      );
    finding.hidden = !finding.childElementCount;
    matrix.replaceChildren(detailTable(items, m, false));
    dayData.replaceChildren(
      el('summary', '', 'Daily results · ' + longName(m)),
      detailTable(items, m, true),
    );
  }
  filter.onchange = update;
  update();
  $('dialog').showModal();
  $('dialog').scrollTop = 0;
}
function order(a, b) {
  const x = a.now[metric],
    y = b.now[metric];
  return x == null ? (y == null ? 0 : 1) : y == null ? -1 : rates.has(metric) ? x - y : y - x;
}
function summary(total) {
  const anchor = $('kpis');
  const keepFocus = anchor.contains(document.activeElement);
  anchor.replaceChildren();
  const base = data.result ? ['spend', 'ctr', 'leads', 'cpl'] : total.now.q == null ? ['spend', 'ctr', 'clicks', 'cpc'] : ['spend', 'ctr', 'q', 'cpq'];
  const chosen = data.preferences?.sort;
  if (chosen && !base.includes(chosen)) base[3] = chosen;
  if (!base.includes(metric)) base[base[3] === chosen ? 2 : 3] = metric;
  for (const m of base) {
    const b = btn(
      el('small', '', labels[m]),
      () => {
        $('sort').value = m;
        metric = m;
        draw();
      },
      'kpi',
    );
    b.dataset.metric = m;
    b.setAttribute(
      'aria-label',
      longName(m) + ' · ' + fmt(m, total.now[m]) + '. Show trend and sort by this metric',
    );
    const change = delta(total, m);
    const context = el('span', 'stat-row', change);
    if (change.classList.contains('delta'))
      context.append(el('span', 'muted', 'vs prior ' + dates.length + ' days'));
    b.append(amount(m, total.now[m], 'big'), context);
    control(b, metric === m);
    anchor.append(b);
    if (keepFocus && metric === m) b.focus({ preventScroll: true });
  }
  const entries = periodEntries(total, metric);
  $('overview-title').textContent = longName(metric) + (monetary(metric) ? ' · ' + currency : '');
  $('overview-note').textContent =
    entries.length > 1
      ? 'Daily vs prior ' + dates.length + ' days'
      : 'Daily values · ' + spanDates(dates);
  charts.daily($('overview-chart'), metric, entries);
}
function grid(items) {
  const ceiling = charts.common(
    items.map((item) => item.series),
    metric,
  );
  return el('div', 'grid', ...items.map((item, i) => card(item, i, ceiling)));
}
// Recompute from the visible daily rows after every filter or metric change.
// Warn only on strict rank reversals with the same groups and delivery dates.
function showMix(items) {
  const area=$('mix');
  area.hidden=!scope.overall && !scope.unassigned;
  area.replaceChildren();
  area.classList.remove('reversed');
  if(area.hidden)return;
  if(few()){area.hidden=true;return;}
  if(scope.unassigned){
    area.append('Unassigned delivery. Separate campaigns and ad sets before interpreting differences.');
    return;
  }
  const reportOnly='These totals combine different groups. Choose an individual group before planning a test.';
  area.append(el('strong','','Combined delivery · reporting only'),reportOnly);
  if(!['ctr','cpl','cpq','cpc','quality'].includes(metric))return;
  const visible=new Set(dates);
  const bands=new Map();
  const index=new Map(items.map(i=>[i.key,[]]));
  for(const id of scope.members) {
    const part=data.scopes[id];
    if(part.unassigned)return;
    for(const [rid,list] of Object.entries(part.series)){
      if(!index.has(rid))continue;
      const selected=list.filter(row=>visible.has(row[0]));
      if(selected.length)index.get(rid).push([id,selected.map(row=>row[0]),totals(selected)[metric]]);
    }
  }
  for(const item of items){
    const series=index.get(item.key);
    if(series.length<2||series.some(r=>r[2]==null)||item.series.now[metric]==null)continue;
    const band=JSON.stringify([item.unit.location,item.unit.placement,item.unit.format,
      series.map(([id,days])=>[id,days])]);
    if(!bands.has(band))bands.set(band,[]);
    const current=series.map(r=>r[2]),combined=item.series.now[metric];
    for(const other of bands.get(band)){
      const sign=Math.sign(combined-other.combined);
      if(sign && Math.abs(combined-other.combined)>1e-9 &&
         current.every((x,i)=>sign*(x-other.values[i]) < -1e-9)){
        const stronger=(sign===1)===rates.has(metric) ? item.key : other.key;
        const weaker=stronger===item.key?other.key:item.key;
        area.classList.add('reversed');
        area.replaceChildren(el('strong','','The combined ranking reverses'),
          '“'+names[stronger].headline+'” ranks ahead of “'+names[weaker].headline+'” on '+longName(metric)+' in each of the '+series.length+
          ' matching groups. Different delivery volumes reverse their order here. Compare them within each group.');
        return;
      }
    }
    bands.get(band).push({key:item.key,values:current,combined});
  }
}
function draw() {
  $('quick').hidden = !few();
  $('quick').textContent = few() ? tooShort() : '';
  const scopeRows = rows.filter(
    (i) =>
      (!$('location').value || i.unit.location === $('location').value) &&
      (!$('format').value || i.unit.format === $('format').value),
  );
  const items = scopeRows.filter((u) => u.series.count).sort((a, b) => order(a.series, b.series));
  const total = series(scopeRows.filter((u) => u.series.count || previous.some((d) => u.days.has(d))));
  if (mode !== 'patterns' || !items.length) setVisible(items);
  const context =
    items.length +
    (items.length === 1 ? ' creative · ' : ' creatives · ') +
    spanDates(dates) +
    ' · ' +
    currency + (scope.group_label ? ' · ' + scope.group_label : '');
  $('caption').textContent =
    context +
    (data.preferences
      ? ' · Primary metric · ' +
        labels[data.preferences.sort] +
        (total.now[data.preferences.sort] == null ? ' (unavailable)' : '')
      : '');
  showMix(items);
  summary(total);
  $('group').hidden = mode !== 'patterns';
  const dest = $('results');
  charts.release(dest);
  dest.replaceChildren();
  if (!items.length) {
    dest.append(el('p', 'empty', 'No mapped creative delivery for these filters.'));
    return;
  }
  if (mode === 'creatives') dest.append(grid(items));
  if (mode === 'table')
    dest.append(
      el(
        'div',
        'box',
        table(
          items.map((i) => ({
            key: i.key,
            label: title(i.unit),
            s: i.series,
            click: () => inspect([i]),
          })),
          'creative',
        ),
      ),
    );
  if (mode === 'patterns') {
    const key = $('group').value,
      groups = new Map();
    for (const i of scopeRows) {
      const dim = {
        revision_id: i.key,
        location_id: i.unit.location,
        concept_id: i.unit.concept,
        execution_id: i.unit.execution,
        placement: i.unit.placement,
        format: i.unit.format,
      };
      const value = Object.hasOwn(dim, key) ? dim[key] : i.unit.tags[key] || 'unclear';
      if (!groups.has(value)) groups.set(value, []);
      groups.get(value).push(i);
    }
    const entries = Array.from(groups, ([k, list]) => ({
      label: tagLabel(key, k) + ' (' + list.filter((u) => u.series.count).length + ')',
      s: series(list.filter((i) => i.series.count || previous.some((d) => i.days.has(d)))),
      pressed: pattern === k,
      click: () => {
        pattern = k;
        draw();
        dest.querySelector('td button[aria-pressed=true]')?.focus({ preventScroll: true });
      },
    }))
      .filter((e) => e.s.count)
      .sort((x, y) => order(x.s, y.s));
    const subset = items.filter((i) => groups.get(pattern)?.includes(i));
    if (!subset.length) pattern = null;
    setVisible(subset);
    const instruction =
      pattern === null
        ? 'Choose a row to view its creatives.'
        : 'Select all applies only to the ' +
          subset.length +
          ' displayed creative' +
          (subset.length === 1 ? '' : 's') +
          '.';
    const area = el(
      'div',
      'box',
      el('h2', '', axisName(key)),
      note('Each ad version counts in one row. ' + instruction),
    );
    area.append(table(entries, key));
    dest.append(area, grid(subset));
  }
}
// Ads from Meta that aren't on the board, in plain words.
function leftOut(missed) {
  const ads = uniq(missed.flatMap((r) => r[6])),
    partly = ads.filter((n) => scope.partly.includes(n)).length,
    gone = ads.length - partly,
    spent = fmt('spend', totals(missed).spend),
    some = partly + (gone ? ' more' : '') + (partly === 1 ? ' ad has' : ' ads have') + ' days that aren’t compared here. ';
  if (!gone) return some + (partly === 1 ? 'It' : 'They') + ' spent ' + spent + ' on those days.';
  return (
    gone + (gone === 1 ? ' ad isn’t' : ' ads aren’t') + ' compared here. ' +
    (partly ? some + 'Together that’s ' + spent + '.' : (gone === 1 ? 'It' : 'They') + ' spent ' + spent + '.')
  );
}
function refresh() {
  scope = data.scopes[Number($('account').value)];
  currency = scope.currency;
  const days = Object.values(scope.series)
    .flat()
    .map((r) => r[0])
    .sort();
  const end = days.at(-1),
    range = Number($('range').value);
  dates = indices(end, range || Math.round((date(end) - date(days[0])) / 86400000) + 1);
  previous = range ? indices(move(dates[0], -1), range) : [];
  rows = Object.entries(scope.series)
    .filter(([k]) => k)
    .map(([key, v]) => ({ unit: names[key], key, days: new Map(v.map((row) => [row[0], row])) }));
  for (const id of ['location', 'format']) {
    const selector = $(id),
      keep = selector.value;
    selector.replaceChildren(new Option(id === 'location' ? 'All locations' : 'All formats', ''));
    const choices = uniq(rows.map((r) => r.unit[id]));
    for (const v of choices) selector.add(new Option(by(v), v));
    selector.value = choices.includes(keep) ? keep : '';
  }
  for (const r of rows) r.series = series([r]);
  const missed = (scope.series[''] || []).filter((r) => dates.includes(r[0]));
  $('notice').hidden = !missed.length;
  $('notice').textContent = data.quick != null ? leftOut(missed) :
    missed.length +
    ' days include unassigned, draft or incomplete delivery excluded here. Excluded spend ' +
    fmt('spend', totals(missed).spend) +
    '. See the full analysis for reconciliation.';
  $('foot').textContent =
    (scope.group_label ? scope.group_label + ' · ' : '') +
    'Source through ' +
    scope.data_through +
    ' · ' +
    data.tz +
    ' · ' +
    (data.result ? data.result.name + ', ' + data.result.rule + '. The newest days can still rise' : scope.attribution) +
    ' · Status as of ' +
    data.through.slice(0, 10) +
    '. Trends use supplied days only. Change requires identical coverage in both windows. Daily rates may use a fitted scale. Mini charts share a zero baseline within each group. Gaps indicate unavailable values. A dash means no usable value. ' +
    data.duplicates +
    ' duplicate rows removed.';
  draw();
}
$('brand').textContent = data.brand;
$('mode').textContent = data.synthetic ? 'Synthetic demo' : 'Private export';
data.scopes.forEach((s, i) =>
  $('account').add(
    new Option(
      [s.group_label, s.platform, s.account_ref, s.currency, s.objective, s.attribution, s.data_through].filter(Boolean).join(' · '),
      i,
    ),
  ),
);
$('account').hidden = data.scopes.length === 1;
if (data.axes) {
  // Ads from My ads: open the ad set with the most ads, on the days that are there.
  $('home').href = 'index.html';
  $('home').hidden = false;
  $('account').value = String(data.first);
  const all = data.scopes.flatMap((s) => Object.values(s.series).flat().map((r) => r[0])).sort();
  if (all.length && date(all.at(-1)) - date(all[0]) < 14 * 86400000) $('range').value = '0';
}
$('location').hidden = !places;

const axisName = (k) => (data.axes || {})[k] || by(k);
const tagged = uniq(Object.values(names).flatMap((u) => Object.keys(u.tags)));
for (const k of data.axes ? Object.keys(data.axes).filter((a) => a === 'format' || tagged.includes(a)) : uniq([
  ...(data.preferences?.report_by || []),
  'angle',
  ...tagged,
  'concept_id',
  'execution_id',
  'placement',
  'location_id',
  'format',
]))
  $('group').add(new Option(axisName(k), k));
for (const [k, label] of Object.entries(labels)) $('sort').add(new Option(label, k));
$('sort').value = metric;
for (const button of document.querySelectorAll('nav button'))
  button.onclick = () => {
    mode = button.dataset.mode;
    for (const b of document.querySelectorAll('nav button')) control(b, b === button);
    draw();
  };
for (const id of ['account', 'range'])
  $(id).onchange = () => {
    selected = [];
    if (id === 'account') {
      pattern = null;
      $('location').value = '';
      $('format').value = '';
    }
    refresh();
  };
for (const id of ['location', 'format', 'group', 'sort'])
  $(id).onchange = () => {
    if (id === 'group') pattern = null;
    metric = $('sort').value;
    draw();
  };
$('select-visible').onclick = () => {
  selected = selected.length === visibleKeys.length ? [] : [...visibleKeys];
  draw();
};
$('compare').onclick = () => inspect(selected.map((k) => rows.find((x) => x.key === k)));
$('tray-compare').onclick = () => $('compare').click();
/* editor */
$('tray-edit').onclick = () => $('edit-selection').click();
/* end editor */
$('tray-reset').onclick = () => {
  selected = [];
  draw();
  $('select-visible').focus();
};
// A resize or a page jump can move the toolbar from below the viewport to
// above it without crossing an intersection threshold. Check actual position.
const toolbar = document.querySelector('.toolbar');
let trayFrame = 0;
function updateTray() {
  trayFrame = 0;
  toolbarInView = toolbar.getBoundingClientRect().bottom > 0;
  $('tray').hidden = toolbarInView || selected.length === 0;
}
function scheduleTray() {
  if (!trayFrame) trayFrame = requestAnimationFrame(updateTray);
}
window.addEventListener('scroll', scheduleTray, { passive: true });
window.addEventListener('resize', scheduleTray);
new ResizeObserver(scheduleTray).observe(toolbar);
$('close').onclick = () => $('dialog').close();
$('dialog').addEventListener('close', () => charts.release($('detail')));
$('close-art').onclick = () => $('art').close();
refresh();

// The offline tour can open the two fictional controls. Use fixed example IDs only.
const routes = ['#compare-example'];
/* editor */
// Or a copy of one. Links cannot inject edits or trigger exports.
routes.push('#edit-example');
/* end editor */
window.addEventListener(
  'load',
  () => {
    const route = window.location.hash;
    if (!data.synthetic || !routes.includes(route)) return;
    const pair = ['field', 'detail'].map((key) => rows.find((r) => r.key === key));
    if (!pair.every((r) => r?.unit.location === 'northport' && r.series.count)) return;
    $('location').value = 'northport';
    $('sort').value = metric = 'cpq';
    draw();
    if (route === '#compare-example') inspect(pair);
    /* editor */
    else openStudio(['detail']);
    /* end editor */
  },
  { once: true },
);
