'use strict';
const data = JSON.parse(document.getElementById('data').textContent);
const main = document.getElementById('main'), menu = document.getElementById('menu');
const ads = new Map(data.ads.map(ad => [ad.ad, ad]));
const pages = new Map(data.pages.map(page => [page.key, page]));

// Building the page. Words from an ad only ever go in as text.
function h(tag, props, ...inside) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (key === 'on') for (const [name, run] of Object.entries(value)) el.addEventListener(name, run);
    else if (value !== null && value !== undefined && value !== false) el.setAttribute(key, value === true ? '' : value);
  }
  el.append(...inside.flat(3).filter(x => x !== null && x !== undefined && x !== false && x !== ''));
  return el;
}
const link = (to, ...inside) => h('a', {href: '#' + to}, ...inside);
// A landing page has slashes in its name.
const toGroup = (key, value) => 'g/' + key + '/' + encodeURIComponent(value);
const many = (n, one, more) => n.toLocaleString('en') + ' ' + (n === 1 ? one : more || one + 's');
const adOf = name => ads.get(name.replace(/-v\d+$/, ''));

// Numbers
const whole = n => Number(n).toLocaleString('en');
const money = (n, short) => n === null ? '–' : (data.currency + ' ' + Number(n).toLocaleString('en', {
  minimumFractionDigits: short ? 0 : 2, maximumFractionDigits: short ? 0 : 2})).trim();
const share = n => n > 0 && n < 0.01 ? 'under 1%' : Math.round(n * 100) + '%';
const rate = n => n === null ? '–' : (n * 100).toFixed(2) + '%';
const count = row => row.results === null ? '–' : whole(row.results);
const cost = row => row.each === null ? '–' : money(row.each);
const day = text => new Date(text + 'T12:00:00Z').toLocaleDateString('en', {day: 'numeric', month: 'short', timeZone: 'UTC'});
const span = (a, b) => a === b ? day(a) : day(a) + ' to ' + day(b);

const SORTS = [
  ['spend', 'Spend', row => Number(row.spend), 'down'],
  ['results', data.counted || 'Results', row => row.results, 'down'],
  ['each', 'Cost per result', row => row.each === null ? null : Number(row.each), 'up'],
  ['ctr', 'Click rate', row => row.ctr, 'down'],
].filter(([key]) => data.counted || !['results', 'each'].includes(key));
function sorted(rows, key, of = row => row) {
  const [, , value, way] = SORTS.find(([name]) => name === key) || SORTS[0];
  const last = way === 'up' ? Infinity : -Infinity;
  const read = row => value(of(row)) ?? last;
  return [...rows].sort((a, b) => read(a) === read(b) ? 0 : (read(a) < read(b) ? -1 : 1) * (way === 'up' ? 1 : -1));
}
let chosen = 'spend', filter = 'all', words = '';

// Pieces
function art(names, title) {
  const all = names.map(adOf), seen = new Set(), pics = [];
  for (const ad of all) {
    const pic = (ad.pics || [])[0];
    if (pic && data.pics[pic] && !seen.has(pic)) { seen.add(pic); pics.push(pic); }
  }
  if (!pics.length) return h('div', {class: 'art'}, h('span', {}, all[0].art || 'No picture yet'));
  const shown = pics.slice(0, 4);
  return h('div', {class: 'art ' + (shown.length === 1 ? 'one' : 'n' + shown.length)},
    shown.map((pic, n) => h('img', {src: data.pics[pic], alt: n ? '' : title || '', loading: 'lazy'})),
    pics.length > 4 && h('span', {class: 'more'}, '+' + (pics.length - 4)));
}
const chip = (text, kind) => h('span', {class: 'chip ' + (kind || '')}, text);
const facts = (rows, left) => h('dl', {class: 'facts' + (left ? ' left' : '')}, rows.map(([k, v]) => [h('dt', {}, k), h('dd', {}, v)]));
const numbers = row => [
  ['Spend', money(row.spend)],
  data.counted && [data.counted, count(row)],
  data.counted && ['Cost per result', cost(row)],
  ['Click rate', rate(row.ctr)],
].filter(Boolean);
function meter(part) {
  const fill = h('i');
  fill.style.width = Math.max(part * 100, part ? 1 : 0) + '%';
  return h('div', {class: 'share', 'aria-hidden': 'true'}, fill);
}
function sorter(redraw, extra = []) {
  const select = h('select', {id: 'sort', on: {change: () => { chosen = select.value; redraw(); }}},
    SORTS.map(([key, name]) => h('option', {value: key}, name)));
  select.value = SORTS.some(([key]) => key === chosen) ? chosen : 'spend';
  return h('div', {class: 'tools'}, h('label', {}, 'Sort by ', select), extra);
}
function table(caption, heads, rows) {
  return h('div', {class: 'wrap', tabindex: 0, role: 'region', 'aria-label': caption}, h('table', {},
    h('thead', {}, h('tr', {}, heads.map((head, n) => h('th', {scope: 'col', class: n && 'n'}, head)))),
    h('tbody', {}, rows.map(row => h('tr', {}, row.map((cell, n) => h('td', {class: n ? 'n' : 'name'}, cell)))))));
}
const careful = () => h('p', {class: 'note'}, data.quick
  ? data.notes.at(-1)
  : 'These ads ran in different places and at different times. A lower cost here is a hint for your next test. It isn’t proof.');
const CHANGE = {new: 'New', up: 'Spend up', down: 'Spend down', off: 'Not running'};
function moves(ad) {
  const change = data.changes[ad.ad], rows = [];
  if (change && change.kind !== 'steady') {
    const by = change.spend === undefined ? '' : ' ' + Math.abs(Math.round(change.spend * 100)) + '%';
    rows.push(chip(CHANGE[change.kind] + by, change.kind === 'new' ? 'good' : change.kind === 'off' ? 'off' : ''));
  } else if (!ad.running) rows.push(chip('Not running', 'off'));
  return rows;
}
const strip = names => h('div', {class: 'strip'}, names.slice(0, 12).map(name =>
  h('a', {href: '#ad/' + adOf(name).ad, title: adOf(name).title, 'aria-label': adOf(name).title}, art([name]))),
  names.length > 12 && h('span', {class: 'muted'}, 'and ' + (names.length - 12) + ' more'));

// The first week can have fewer days. Its bar is hollow, so nobody reads it as a jump.
const short = row => data.time.by === 'week' && row.days < 7;
function chart(title, value, show) {
  const rows = data.time.rows, top = Math.max(...rows.map(row => value(row) ?? 0));
  const tip = h('p', {class: 'tip', role: 'status'});
  const when = row => span(row.first, row.last) + (short(row) ? ' (' + many(row.days, 'day') + ')' : '');
  const say = row => tip.textContent = when(row) + ': ' + show(row);
  say(rows.at(-1));
  return h('div', {class: 'chart'}, h('h3', {}, title),
    h('div', {class: 'plot', role: 'group', 'aria-label': title}, rows.map(row => {
      const bar = h('i', short(row) ? {class: 'short'} : {}), n = value(row) ?? 0;
      bar.style.height = (top ? Math.max(n / top * 100, n ? 2 : 0) : 0) + '%';
      return h('button', {type: 'button', 'aria-label': when(row) + ': ' + show(row),
        on: {mouseenter: () => say(row), focus: () => say(row), click: () => say(row)}}, bar);
    })),
    h('div', {class: 'ends'}, h('span', {}, day(rows[0].first)), rows.length > 1 && h('span', {}, day(rows.at(-1).last))), tip,
    short(rows[0]) && h('p', {class: 'muted'}, 'The first bar has only ' + many(rows[0].days, 'day') + '.'));
}
const charts = () => !data.time.rows.length ? null : h('div', {class: 'grid2'},
  h('div', {class: 'box'}, chart('Spend per ' + data.time.by, row => Number(row.spend), row => money(row.spend))),
  h('div', {class: 'box'}, data.counted
    ? chart(data.counted + ' per ' + data.time.by, row => row.results, count)
    : chart('Clicks per ' + data.time.by, row => row.clicks, row => whole(row.clicks))));

// How a group is doing, always with the rule in reach
const STANDS = {good: 'good', usual: '', costly: 'gap', early: 'off'};
const standing = group => group.status && h('span', {class: 'chip ' + STANDS[group.status.key], title: group.status.why}, group.status.name);
function ruleBox() {
  const rule = data.rule;
  if (!rule) return h('p', {class: 'muted'}, data.counted ? 'No group has a status yet, because no result came.'
    : 'To see which groups work, tell your assistant which result counts, such as leads or purchases.');
  const enough = money(rule.minimum), usual = money(rule.average);
  return h('details', {class: 'rule'}, h('summary', {}, 'How the kit decides what works well'),
    h('ul', {}, h('li', {}, h('b', {}, 'Works well. '), 'A result cost at least 20% less than your average of ' + usual + '.'),
      h('li', {}, h('b', {}, 'About average. '), 'A result cost within 20% of it.'),
      h('li', {}, h('b', {}, 'Costs more. '), 'A result cost at least 20% more, or none came.'),
      h('li', {}, h('b', {}, 'Too early to say. '), 'It spent less than ' + enough + ', or a number is missing.')),
    rule.quick > 0 && h('p', {}, 'You have ' + many(rule.quick, 'day') + ' so far. That’s too short, so every group is too early to say.'),
    h('p', {}, rule.own ? 'You chose ' + enough + '.' : enough + ' is what ' + rule.results + ' results cost you on average.',
      ' To change it, tell your assistant: “A group needs to spend 250 before you judge it”. It then runs:'), h('code', {}, data.commands.minimum + ' 250'));
}
// What nobody tried. A long list stays closed, so it doesn't look like homework.
function untried(page) {
  if (!page.left.length) return null;
  const rows = h('dl', {class: 'facts left'}, page.left.map(row => [h('dt', {}, row.name), h('dd', {}, row.about || '')]));
  const plain = page.left.every(row => !row.about);
  return [h('h2', {}, 'Not tried yet'), h('p', {class: 'sub'}, 'No ad with labels does this. You don’t have to try them all. Pick one if it fits a question your customers have.'),
    h('details', {class: 'box', open: page.left.length <= 8}, h('summary', {}, many(page.left.length, 'idea')), plain ? h('p', {}, page.left.map(row => row.name).join(' · ')) : rows)];
}

// A card for a group, and for an ad
function groupCard(page, group) {
  return h('a', {class: 'card', href: '#' + toGroup(page.key, group.value)}, art(group.ads),
    h('div', {class: 'in'}, h('h3', {}, group.name), group.about && h('p', {class: 'muted'}, group.about),
      h('p', {}, standing(group), chip(many(group.count, 'ad')), group.count === 1 && !group.value.startsWith('@') && chip('Only 1 ad, so no pattern yet', 'gap')),
      meter(group.share), h('p', {class: 'muted'}, share(group.share) + ' of spend'), facts(numbers(group))));
}
const labelChips = (ad, keys) => ad.labels.filter(l => keys.includes(l.key) && l.state === 'sure')
  .map(l => h('span', {class: 'chip', title: l.title}, l.name));
function adCard(ad) {
  const kind = ad.state === 'Ready' ? 'good' : ad.state === 'Not compared' ? 'off' : 'gap';
  return h('a', {class: 'card ad', href: '#ad/' + ad.ad}, art([ad.ad], 'Picture of this ad'),
    h('div', {class: 'in'}, h('p', {}, chip(ad.state, kind), moves(ad)), h('h3', {dir: 'auto'}, ad.title),
      h('p', {class: 'muted', dir: 'auto'}, [ad.kind, ad.headline !== ad.title && ad.headline].filter(Boolean).join(' · ')),
      h('p', {}, labelChips(ad, ['messaging_theme', 'hook_tactic', 'visual_format'])),
      facts(numbers(ad.sum)), ad.todo.length > 0 && h('ul', {class: 'todo'}, ad.todo.map(t => h('li', {}, t)))));
}
function ranked(list) {
  return h('ol', {class: 'rank'}, list.map((ad, n) => h('li', {},
    h('span', {class: 'place'}, n + 1), h('div', {class: 'thumb'}, art([ad.ad])),
    h('div', {}, h('a', {href: '#ad/' + ad.ad, dir: 'auto'}, ad.title), h('p', {class: 'muted', dir: 'auto'}, ad.campaign), h('div', {}, moves(ad), labelChips(ad, ['messaging_theme']))),
    h('dl', {}, numbers(ad.sum).map(([k, v]) => h('div', {}, h('dt', {}, k), h('dd', {}, v)))))));
}

// The pages
const stuck = ad => ad.todo.length > 0 && ad.state !== 'Ready';
const labelled = () => data.ads.some(ad => ad.labels.some(l => l.state === 'sure'));
const nextStep = () => h('section', {class: 'next', 'aria-label': 'What to do next'}, h('h2', {}, 'Next step'),
  data.next.said.map((text, n) => [h('p', {}, text), n === 0 && data.next.command && h('code', {}, data.next.command)]),
  data.next.to && h('p', {}, link(data.next.to, {labels: 'How labels work', briefs: 'Open briefs', todo: 'See what is missing'}[data.next.to] + ' →')));
const needLabels = what => h('div', {class: 'box'}, h('h2', {}, 'No labels yet'),
  h('p', {}, what), h('p', {}, 'Say “Label my ads” to your assistant. ', link('labels', 'See how it works')), h('code', {}, data.commands.labels));

function home() {
  const all = data.total, look = data.variety, theme = pages.get('messaging_theme');
  const themes = theme.groups.filter(g => !g.value.startsWith('@')), first = data.ads[0];
  return [h('h1', {}, 'My ads'),
    data.example && h('p', {}, chip('Made-up example', 'gap')), h('p', {class: 'sub'}, (data.period ? span(...data.period) + ' · ' : '') + data.summary),
    h('dl', {class: 'stats'}, [
      ['Spend', money(all.spend, true), many(all.days ? data.time.rows.reduce((n, r) => n + r.days, 0) : 0, 'day')],
      data.counted && [data.counted, count(all), all.unknown ? many(all.unknown, 'ad day') + ' without a number' : ''],
      data.counted && ['Cost per result', cost(all), all.each === null && all.results ? 'Open, because days are missing' : ''],
      ['Click rate', rate(all.ctr), whole(all.clicks) + ' clicks'],
      ['Running now', whole(data.count.on), 'of ' + many(data.ads.length, 'ad')],
    ].filter(Boolean).map(([k, v, more]) => h('div', {}, h('dt', {}, k), h('dd', {}, v, more && h('small', {}, more))))),
    data.notes.map(text => h('p', {class: 'note'}, text)), nextStep(), charts(),
    data.moved.lists.length > 0 && h('p', {}, h('b', {}, 'What moved: '), data.moved.lists.map(row => row.title.toLowerCase() + ' (' + row.ads.length + ')').join(', ') + '. ', link('moved', 'See which ads →')),
    h('h2', {}, 'What you spend it on'),
    themes.length ? [h('div', {class: 'cards'}, themes.slice(0, 3).map(g => groupCard(theme, g))), h('p', {}, link('g/messaging_theme', 'See all themes →'))]
      : needLabels('With labels, this shows the themes your ads talk about.'),
    h('div', {class: 'grid2'},
      first && h('div', {}, h('h2', {}, 'Most spend'), adCard(first), h('p', {}, link('top', 'See the top ads →'))),
      h('div', {}, h('h2', {}, 'How different are your ads?'), h('div', {class: 'box'}, differ(look), h('p', {}, link('variety', 'Open the variety check →')))))];
}
function differ(look) {
  const says = look.messages ? ' They say ' + many(look.messages, 'different thing') + ' to people.' : '';
  return h('p', {}, h('b', {}, many(look.ads, 'ad') + ', ' + many(look.pictures, 'different picture') + '.'), says,
    look.alike[0] && look.alike[0].ads.length > 2 ? ' ' + look.alike[0].ads.length + ' ads use nearly the same picture.' : '');
}
function topAds() {
  const list = h('div');
  const draw = () => list.replaceChildren(ranked(sorted(data.ads.filter(ad => ad.sum.days), chosen, ad => ad.sum).slice(0, 20)));
  draw();
  return [h('h1', {}, 'Top ads'), h('p', {class: 'sub'}, 'Your ads in order. Choose what to order them by.'), careful(), sorter(draw), list,
    Object.keys(data.changes).length ? h('p', {class: 'muted'}, 'Spend up or down compares the last 7 days with the 7 days before.')
      : h('p', {class: 'muted'}, 'Load 14 days or more to see which ads are new and where spend goes up or down.')];
}
function moved() {
  const found = data.moved, numbersOf = row => [money(row.spend), ...(data.counted ? [count(row), cost(row)] : []), rate(row.ctr)];
  const heads = ['Spend', ...(data.counted ? [data.counted, 'Cost per result'] : []), 'Click rate'];
  const name = ad => h('a', {href: '#ad/' + ad.ad, dir: 'auto', class: 'with'}, h('span', {class: 'thumb'}, art([ad.ad])), ad.title);
  const pair = (a, b) => [h('span', {class: 'was'}, a), ' → ', h('b', {}, b)];
  return [h('h1', {}, 'What moved'), h('p', {class: 'sub'}, found.now ? 'The last 7 days (' + span(...found.now) + ') next to the 7 days before (' + span(...found.before) + ').'
      : 'With 14 days or more, this page also shows which ads are new, and where spend goes up or down.'),
    found.lists.length > 0 && careful(),
    !found.lists.length && h('p', {}, found.now ? 'No ad moved much, and no cost stands out.' : 'No ad stands out yet.'),
    found.lists.map(row => [h('h2', {}, row.title), h('p', {class: 'sub'}, row.about),
      table(row.title, ['Ad', ...heads], row.ads.map(one => { const ad = ads.get(one.ad);
        return [name(ad), ...(one.now ? numbersOf(one.before).map((was, n) => pair(was, numbersOf(one.now)[n])) : numbersOf(ad.sum))]; }))]),
    data.rule && found.lists.some(row => row.key === 'dear') && h('p', {class: 'muted'}, 'An ad needs at least ' + money(data.rule.minimum) + ' in spend to show up under “High spend at a high cost”.')];
}
const FILTERS = [['all', 'All'], ['ready', 'Ready'], ['on', 'Running'], ['off', 'Not running'], ['needs', 'Needs something'], ['unlabelled', 'No labels'], ['no-results', 'No results']];
const plain = text => text.normalize('NFKC').toLowerCase();
const everything = ad => plain([ad.ad, ad.title, ad.campaign, ad.headline, ad.text, ad.button, ad.kind, ...ad.cards, ...ad.versions, ...ad.labels.map(l => l.name)].join(' '));
function all() {
  const list = h('div'), said = h('p', {class: 'muted', role: 'status', id: 'count'});
  const buttons = FILTERS.filter(([key]) => key === 'all' || data.count[key]).map(([key, name]) =>
    h('button', {type: 'button', 'data-show': key, on: {click: () => { filter = key; draw(); }}}, name + ' · ' + data.count[key]));
  const search = h('input', {type: 'search', id: 'search', autocomplete: 'off', on: {input: () => { words = search.value; draw(); }}});
  search.value = words;
  function draw() {
    const wanted = plain(words).split(/\s+/).filter(Boolean);
    const found = sorted(data.ads.filter(ad => ad.shown.includes(filter) && wanted.every(word => everything(ad).includes(word))), chosen, ad => ad.sum);
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.show === filter));
    said.textContent = many(found.length, 'ad') + ' shown';
    list.replaceChildren(found.length ? h('div', {class: 'cards'}, found.map(adCard))
      : h('p', {}, 'No ad fits that. ', h('button', {type: 'button', on: {click: () => { filter = 'all'; words = search.value = ''; draw(); search.focus(); }}}, 'Show all ads')));
  }
  draw();
  return [h('h1', {}, 'All ads'), h('p', {class: 'sub'}, data.summary), data.notes.map(text => h('p', {class: 'note'}, text)),
    h('div', {class: 'tools', role: 'group', 'aria-label': 'Show'}, buttons), sorter(draw, h('label', {}, 'Find an ad ', search)), said, list];
}
function time() {
  if (!data.time.rows.length) return [h('h1', {}, 'Over time'), h('p', {}, 'There are no results yet.')];
  const by = data.time.by;
  return [h('h1', {}, by === 'day' ? 'Day by day' : 'Week by week'),
    h('p', {class: 'sub'}, by === 'day' ? 'What you spent and what came of it, per day.' : 'Weeks, counted back from the last day.'),
    data.notes.slice(0, 1).map(text => h('p', {class: 'note'}, text)), charts(),
    table('Numbers per ' + by, [by === 'day' ? 'Day' : 'Week', 'Spend', ...(data.counted ? [data.counted, 'Cost per result'] : []), 'Clicks', 'Click rate'],
      data.time.rows.map(row => [span(row.first, row.last) + (short(row) ? ' (' + many(row.days, 'day') + ')' : ''),
        money(row.spend), ...(data.counted ? [count(row), cost(row)] : []), whole(row.clicks), rate(row.ctr)]))];
}
function groupPage(key) {
  const page = pages.get(key), real = page.groups.filter(g => !g.value.startsWith('@')), loose = page.groups.filter(g => g.value.startsWith('@'));
  const list = h('div'), read = ['format', 'page'].includes(key);  // These need no label.
  const draw = () => {
    const rows = sorted(real, chosen);
    list.replaceChildren(h('div', {class: 'cards'}, rows.map(g => groupCard(page, g))),
      h('h2', {}, 'The same in a table'),
      table(page.title, [page.title, ...(data.rule ? ['Status'] : []), 'Ads', 'Share of spend', ...numbers(data.total).map(([k]) => k)],
        rows.map(g => [link(toGroup(key, g.value), g.name), ...(data.rule ? [standing(g)] : []), g.count, share(g.share), ...numbers(g).map(([, v]) => v)])));
  };
  if (real.length) draw();
  const left = data.ads.filter(ad => ad.state === 'Not compared').length;
  return [h('h1', {}, page.title), h('p', {class: 'sub'}, page.question),
    real.length ? [careful(), ruleBox(), sorter(draw), list] : read ? h('p', {}, 'No ad has a link yet.') : needLabels('With labels, this page puts your ads in groups.'),
    loose.length > 0 && real.length > 0 && [h('h2', {}, 'In no group yet'), h('div', {class: 'cards'}, loose.map(g => groupCard(page, g)))],
    untried(page),
    !read && left > 0 && h('p', {class: 'muted'}, many(left, 'ad') + (left === 1 ? ' isn’t' : ' aren’t') + ' in a group, because nobody can tell which words or pictures people saw. ', link('ads', 'See all ads'))];
}
function groupOne(key, value) {
  const page = pages.get(key), group = page && page.groups.find(g => g.value === value);
  if (!group) return missing();
  const list = h('div');
  const rows = [...new Map(group.ads.map(name => [adOf(name).ad, adOf(name)])).values()];
  const draw = () => list.replaceChildren(h('div', {class: 'cards'}, sorted(rows, chosen, ad => ad.sum).map(adCard)));
  draw();
  const pairs = Object.entries(group.with);
  return [h('p', {class: 'crumb'}, link('g/' + key, '← ' + page.title)), h('h1', {}, group.name), group.about && h('p', {class: 'sub'}, group.about),
    h('dl', {class: 'stats'}, [['Ads', whole(group.count), group.running + ' running'], ['Share of spend', share(group.share), money(group.spend)], ...numbers(group).slice(1)]
      .map(([k, v, more]) => h('div', {}, h('dt', {}, k), h('dd', {}, v, more && h('small', {}, more))))),
    group.status && h('p', {class: 'stands'}, standing(group), group.status.why),
    group.count === 1 ? h('p', {class: 'note'}, 'There is only 1 ad here. One ad can’t show a pattern.') : careful(), ruleBox(),
    pairs.length > 0 && !value.startsWith('@') && h('div', {class: 'box'}, h('h2', {}, 'Often together with'),
      facts(pairs.map(([axis, found]) => [pages.get(axis).title, found.map(([name, n]) => name + ' (' + n + ')').join(', ')]), true)),
    h('h2', {}, 'The ads'), rows.some(ad => ad.versions.length) && h('p', {class: 'muted'}, 'A card shows all days of an ad. The numbers above count only the days of the version that fits here.'),
    rows.length > 1 && sorter(draw), list];
}
function onePage(name) {
  const ad = ads.get(name);
  if (!ad) return missing();
  const pics = (ad.pics || []).filter(pic => data.pics[pic]);
  const why = l => l.state === 'check' ? h('p', {class: 'muted'}, 'Not used yet. ' + l.why) : null;
  const label = l => h('div', {}, h('dt', {}, l.state === 'sure' ? link('g/' + l.key, l.title) : l.title), h('dd', {}, h('b', {}, l.name), ' ',
    l.state === 'check' && chip('Needs your check', 'gap'), l.chosen ? chip('Chosen by you', 'good') : l.agreed && chip('Confirmed by you', 'good'), why(l), l.seen.length > 0 && ['sure', 'check'].includes(l.state) && h('p', {class: 'muted'}, l.seen.map(([where, note]) => note + ' (' + where + ')').join(' · '))));
  return [h('p', {class: 'crumb'}, link('ads', '← All ads')), h('h1', {dir: 'auto'}, ad.title),
    h('p', {class: 'sub', dir: 'auto'}, [ad.ad, ad.kind, ad.campaign].filter(Boolean).join(' · ')),
    h('p', {}, chip(ad.state, ad.state === 'Ready' ? 'good' : ad.state === 'Not compared' ? 'off' : 'gap'), moves(ad)),
    ad.todo.length > 0 && h('ul', {class: 'todo'}, ad.todo.map(t => h('li', {}, t))), ad.notes.map(t => h('p', {class: 'note'}, t)),
    h('div', {class: 'two'},
      h('div', {}, pics.length ? h('div', {class: 'pics' + (pics.length > 1 ? ' many' : '')}, pics.map((pic, n) => h('img', {src: data.pics[pic], alt: n ? 'Card ' + (n + 1) : 'Picture of this ad'})))
        : h('div', {class: 'art'}, h('span', {}, ad.art || 'No picture yet')),
        ad.others && h('details', {class: 'other'}, h('summary', {}, ad.others.title), h('p', {}, ad.others.said), ad.others.rows.map(row =>
          [row.pic && data.pics[row.pic] && h('div', {class: 'pics'}, h('img', {src: data.pics[row.pic], alt: 'Picture of this ad in other placements'})), row.said.map(t => h('p', {}, t))]))),
      h('div', {},
        h('div', {class: 'box'}, h('h2', {}, 'Results'), facts([...numbers(ad.sum), ['Impressions', whole(ad.sum.impressions)]]), h('p', {class: 'muted'}, ad.facts.find(([k]) => k === 'Results')[1])),
        h('div', {class: 'box'}, h('h2', {}, 'Words'), h('p', {dir: 'auto'}, h('b', {}, ad.headline || 'No headline yet')), ad.text && h('p', {class: 'post', dir: 'auto'}, ad.text),
          ad.button && h('p', {}, chip(ad.button)), ad.page && h('p', {class: 'muted'}, 'Leads to ', link(toGroup('page', ad.page), ad.page)), ad.cards.length > 0 && h('details', {}, h('summary', {}, 'Headline of each card'), h('ol', {}, ad.cards.map(c => h('li', {dir: 'auto'}, c)))),
          ad.versions.length > 0 && h('details', {}, h('summary', {}, many(ad.versions.length, 'version')), h('ol', {}, ad.versions.map(v => h('li', {dir: 'auto'}, v))))),
        h('div', {class: 'box'}, h('h2', {}, 'Labels'), ad.labels.length ? h('dl', {class: 'facts left labels'}, ad.labels.map(label).map(row => [...row.children]))
          : h('p', {}, ad.state === 'Not compared' ? 'This ad can’t have labels, because nobody can tell what people saw.' : 'No labels yet. ', ad.state !== 'Not compared' && link('labels', 'See how to add them')))))];
}
function grid(found) {
  const cell = c => !c ? h('span', {class: 'none'}, 'No ad') : [h('b', {}, share(c.share)), h('small', {}, many(c.count, 'ad')), c.knows.map(([name, part]) => h('small', {}, name + (c.knows.length > 1 ? ' ' + share(part) : '')))];
  return [h('h2', {}, 'Who gets which answer'), h('p', {class: 'sub'}, 'Your customer questions next to your audiences, with the share of spend. ' + (found.rows.some(r => r.cells.some(c => c && c.knows.length)) ? 'The small words say how much the ads expect people to know already.' : '')),
    h('div', {class: 'wrap grid', tabindex: 0, role: 'region', 'aria-label': 'Who gets which answer'}, h('table', {},
      h('thead', {}, h('tr', {}, h('th', {scope: 'col'}, 'Question'), found.columns.map(name => h('th', {scope: 'col'}, name)))),
      h('tbody', {}, found.rows.map(row => h('tr', {}, h('th', {scope: 'row'}, row.name), row.cells.map(c => h('td', {class: c ? '' : 'empty'}, cell(c)))))))),
    found.missing > 0 && h('p', {class: 'muted'}, many(found.missing, 'ad') + ' with ' + share(found.apart) + ' of spend ' + (found.missing === 1 ? 'isn’t' : 'aren’t') + ' in this table, because the question or the audience isn’t clear.'),
    h('p', {class: 'muted'}, 'An empty box isn’t a mistake. Not every question matters to everyone.')];
}
function variety() {
  const look = data.variety, titles = axis => pages.get(axis).title;
  const same = look.alike.filter(f => f.ads.length > 1);
  const number = (k, v, more) => h('dl', {class: 'stats one'}, h('div', {}, h('dt', {}, k), h('dd', {}, v, more && h('small', {}, more))));
  return [h('h1', {}, 'Variety check'), h('p', {class: 'sub'}, 'Many ads can still be one idea. This page checks two things apart: if your ads look different, and if they say something different.'),
    h('h2', {}, 'Do they look different?'),
    number('Different pictures', whole(look.pictures) + ' in ' + many(look.ads, 'ad'), look.no_picture ? look.no_picture + ' not checked' : ''),
    same.length ? same.map(f => h('div', {class: 'box'}, h('h3', {}, many(f.ads.length, 'ad') + ' share nearly the same picture'), h('p', {class: 'muted'}, share(f.share) + ' of spend'), strip(f.ads)))
      : h('p', {}, 'No two ads share nearly the same picture.'),
    h('p', {class: 'muted'}, 'The kit compares the first picture of each ad. Ads Manager can show a Creative diversity label of its own, for the pictures in one ad set.'),
    h('h2', {}, 'Do they say something different?'),
    number('Different messages', look.messages ? whole(look.messages) + ' in ' + many(look.ads - look.message_unknown, 'ad') : '–', look.message_unknown ? look.message_unknown + ' not clear or not labelled' : ''),
    h('p', {class: 'muted'}, 'A message is the question an ad answers and who it speaks to.'),
    look.same_message.length ? look.same_message.map(f => h('div', {class: 'box'}, h('h3', {}, f.says[0]), h('p', {class: 'muted'}, 'For ' + f.says[1] + ' · ' + many(f.ads.length, 'ad') + ' · ' + share(f.share) + ' of spend'), strip(f.ads)))
      : h('p', {}, labelled() ? 'Every ad with clear labels has its own message.' : ['Label your ads to see this. ', link('labels', 'See how')]),
    look.grid && grid(look.grid),
    Object.keys(look.open).length > 0 && [h('h2', {}, 'No ad for this yet'), h('div', {class: 'box'}, facts(Object.entries(look.open).map(([axis, names]) => [titles(axis), names.join(' · ')]), true)),
      labelled() && h('p', {class: 'muted'}, 'Every page under “What they say” and “How they look” has a list of what you haven’t tried.')],
    h('div', {class: 'box'}, h('h2', {}, 'Why this matters'),
      h('p', {}, 'Meta first picks which ads could fit a person, and then ranks them. Ads that are really different give it more to pick from. Small edits of one ad give people the same thing to see.'),
      h('p', {class: 'muted'}, 'This isn’t a score from Meta. Your labels never go to Meta. ', h('a', {href: data.docs + 'andromeda.md'}, 'Read what Meta says'))),
    h('p', {}, link('new', 'Check a new ad before you publish it →')),
    h('p', {}, link('briefs', 'Turn this into briefs →'))];
}
// One new ad with its answer, next to the ads that come closest.
const SAME = {same: ['Same', 'gap'], new: ['Different', 'good']};
function freshAd(ad) {
  const near = ad.closest.map(row => h('a', {class: 'card', href: '#ad/' + adOf(row.ad).ad}, art([row.ad]), h('div', {class: 'in'},
    h('h4', {dir: 'auto'}, row.title), h('p', {}, chip(row.looks, row.looks === 'Another picture' ? '' : 'gap'), chip(row.says, row.says === 'The same message' ? 'gap' : '')),
    facts([['Spend', money(row.spend)], data.counted && [data.counted, count(row)], data.counted && ['Cost per result', cost(row)]].filter(Boolean)),
    row.status && h('p', {}, standing(row)))));
  const open = Object.entries(ad.open);
  return h('article', {class: 'box'}, h('div', {class: 'fresh'},
    h('div', {class: 'art one'}, ad.pic ? h('img', {src: data.pics[ad.pic], alt: 'Your new ad'}) : h('span', {}, ad.art)),
    h('div', {}, h('p', {class: 'muted'}, ad.id + (ad.name ? ' · ' + ad.name : '')), h('h2', {}, chip(ad.title, ad.kind)), ad.headline && h('p', {dir: 'auto'}, h('b', {}, ad.headline)),
      h('p', {}, ad.because), h('p', {}, ad.means || ad.waits),
      ad.facts.length > 0 && facts(ad.facts.map(([name, value, state]) => [name, [value + ' ', SAME[state] && chip(...SAME[state])]]), true),
      ad.notes.map(text => h('p', {class: 'note'}, text)))),
    near.length > 0 && [h('h3', {}, near.length === 1 ? 'The closest ad' : 'The closest ads'), h('div', {class: 'cards'}, near), ad.more > 0 && h('p', {class: 'muted'}, 'And ' + many(ad.more, 'more ad') + ' like these.')],
    open.length > 0 && [h('h3', {}, 'For a new idea, no ad of yours has this yet'), facts(open.map(([axis, names]) => [pages.get(axis).title, names.join(' · ')]), true)],
    h('p', {class: 'muted'}, 'Checked on ' + day(ad.on) + ' against ' + many(ad.ads, 'ad') + '. New ads since then? Tell your assistant: “Check ' + ad.id + ' again”.'));
}
function fresh() {
  const rows = data.fresh;
  return [h('h1', {}, 'Check a new ad'), h('p', {class: 'sub'}, 'Before you publish: is it really different from the ads you already have? The kit compares the picture, the words and what the ad says.'),
    !rows.length && h('div', {class: 'box'}, h('h2', {}, 'No new ad yet'), h('p', {}, 'Say “Check my new ad” to your assistant, and give it the picture, the headline and the post text. It starts with this command:'), h('code', {}, data.commands.check)),
    rows.map(freshAd),
    h('div', {class: 'box'}, h('h2', {}, 'What the answers mean'),
      facts([['Almost the same ad', 'The picture and the message are in one ad you have.'], ['The same idea again', 'The message is the same, and it looks alike or is made the same way.'], ['New look, same message', 'You say it in another way.'], ['New message, same look', 'You use a look you have for something else.'], ['New mix', 'You have the look and the message, but in two ads.'], ['New idea', 'No ad of yours looks like it or says this.'], ['Not clear yet', 'The new ad doesn’t show which question it answers, or fewer than half of your ads do.']], true),
      h('p', {}, 'A message is the question an ad answers, who it speaks to and the reason to care. If an ad doesn’t show one of the last two, the kit compares the rest.'),
      h('p', {class: 'muted'}, 'This compares your own ads. It isn’t a score from Meta. Meta says that ads should really differ, but not how it decides that two ads are alike. So nobody can promise how Meta will see yours. ', h('a', {href: data.docs + 'andromeda.md'}, 'Read what Meta says'))),
    rows.length > 0 && h('p', {}, 'To check another one, say “Check my new ad” to your assistant.')];
}
function briefs() {
  const rows = data.briefs, STATE = {chosen: ['Chosen', 'good'], suggested: ['Suggested', ''], dropped: ['Dropped', 'off']};
  const one = b => h('article', {class: 'box' + (b.status === 'dropped' ? ' off' : '')},
    h('p', {}, chip(...STATE[b.status]), chip(b.kind === 'new_reason' ? 'New reason to care' : 'New look for a reason you know'), h('span', {class: 'muted'}, b.id)),
    h('h2', {}, b.title), h('p', {}, h('b', {}, b.message)),
    h('div', {class: 'grid2'}, h('div', {}, h('h3', {}, 'What people see'), h('p', {}, b.show), h('h3', {}, 'Why this one'), h('p', {}, b.why), strip(b.based_on)),
      h('div', {}, facts([['Question', b.names.question], ['For', b.names.audience], b.names.knows && ['They are', b.names.knows], ['Theme', b.names.theme], ['Reason', b.names.angle], ['Hook', b.names.hook], ['Picture', b.names.picture_type + ', ' + b.names.visual_format.toLowerCase()], ['Format', b.names.format]].filter(Boolean), true),
        b.check.length > 0 && [h('h3', {}, 'Check before you make it'), h('ul', {}, b.check.map(t => h('li', {}, t)))])),
    b.status === 'suggested' && h('p', {class: 'muted'}, 'Do you want this one? Tell your assistant: “Choose ' + b.id + '”, or “Drop ' + b.id + '”.'));
  const wait = rows.length === 0;
  return [h('h1', {}, 'Briefs'), h('p', {class: 'sub'}, 'Ideas for new ads, from what your ads already say and what no ad says yet. You choose. Nothing gets made before that.'),
    wait && (labelled() ? h('div', {class: 'box'}, h('h2', {}, 'No briefs yet'), h('p', {}, 'Say “Suggest my next briefs” to your assistant.'), h('code', {}, data.commands.briefs))
      : needLabels('Briefs come from the groups, so your ads need labels first.')),
    rows.map(one),
    h('div', {class: 'box'}, h('h2', {}, 'After you choose'), h('p', {}, 'Give the brief to whoever makes your ads. Your assistant can write the headline and post text from it.'),
      h('p', {}, chip('In development', 'gap'), 'Making the picture with AI. It isn’t part of the normal steps yet.'))];
}
function labels() {
  const check = data.check, unlike = data.unlike, way = data.labeller;
  const now = name => name.includes(way) && way && chip('You use this', 'good');
  const have = data.ads.filter(ad => ad.labels.length).length;
  return [h('h1', {}, 'Labels'), h('p', {class: 'sub'}, 'Labels say what an ad talks about and how it looks. They put your ads in the groups in the menu. Your results are never shown to the labeller.'),
    h('dl', {class: 'stats'}, [['With labels', whole(have)], ['Ready for labels', whole(data.count.unlabelled)], ['Labels to check', whole(check.length + unlike.length)]].map(([k, v]) => h('div', {}, h('dt', {}, k), h('dd', {}, v)))),
    h('h2', {}, 'Two ways to label'),
    h('div', {class: 'grid2'},
      h('div', {class: 'box'}, h('h3', {}, 'Easy: your AI assistant ', now(['assistant'])), h('p', {}, 'Claude Code, Codex or another assistant that can open your pictures. No extra key.'), h('p', {}, 'Say “Label my ads”. It starts with this command:'), h('code', {}, data.commands.easy)),
      h('div', {class: 'box'}, h('h3', {}, 'Advanced: your own vision agent ', now(['gemini', 'hosted'])), h('p', {}, 'The same model and instructions for every ad. Good for many ads. With your Gemini API key, the kit first shows what it would send. Google may charge you.'), h('code', {}, data.commands.agent),
        h('p', {}, 'Do you host your own agent, such as in Google Cloud? It gets the same list and writes the same JSON file:'), h('code', {}, data.commands.hosted))),
    h('p', {class: 'muted'}, 'You can change it at any time. Both use the same lists and the same checks. To use one for all ads, label them again with --replace.'),
    check.length > 0 && [h('h2', {}, 'Labels to check'), h('p', {class: 'sub'}, 'Your assistant wasn’t sure, so no group uses these yet. Look at the pictures. One answer counts for all ads in a box.'),
      check.map(row => h('div', {class: 'box'}, h('h3', {}, row.title + ': ' + row.name), h('p', {class: 'muted'}, many(row.ads.length, 'ad') + ' · ' + row.why), strip(row.ads),
        h('p', {}, 'Is it right? Tell your assistant: “' + row.name + ' is right for ' + row.title.toLowerCase() + '”. It then runs:'), h('code', {}, data.commands.agree + ' ' + row.key + '=' + row.value)))],
    unlike.length > 0 && [h('h2', {}, 'Look-alike ads with different labels'), h('p', {class: 'sub'}, 'These ads look nearly the same, so this label should be the same too. For labels about words, the words are nearly the same as well. One answer settles it.'),
      unlike.map(row => h('div', {class: 'box'}, h('h3', {}, row.title), h('div', {class: 'grid2'}, row.options.map(option => h('div', {}, h('p', {}, h('b', {}, option.name), ' · ' + many(option.ads.length, 'ad')), strip(option.ads)))),
        h('p', {}, 'Which one is right? Tell your assistant, such as “' + row.options[0].name + ' is right for these”. It then runs:'), h('code', {}, data.commands.same + ' ' + row.id + ':' + row.key + '=' + row.options[0].value),
        h('p', {class: 'muted'}, 'Do they differ for a reason? Say “Keep both”.')))],
    h('h2', {}, 'What the labels answer'), h('div', {class: 'box'}, facts(data.pages.filter(p => !['format', 'page'].includes(p.key)).map(p => [p.title, p.question]), true)),
    h('p', {}, h('a', {href: data.docs + 'vision.md'}, 'Read the guide to labels'))];
}
function waiting() {
  const rows = data.ads.filter(stuck), fine = data.ads.filter(ad => ad.todo.length && !stuck(ad));
  return [h('h1', {}, 'Needs something'), h('p', {class: 'sub'}, rows.length ? 'What to add or answer, ad by ad.' : 'Nothing is missing.'),
    rows.length > 0 && [data.next.to === 'briefs' ? h('section', {class: 'next', 'aria-label': 'What to do'}, h('h2', {}, 'What to do'), data.next.said.slice(1).map(text => h('p', {}, text))) : nextStep(), h('div', {class: 'cards'}, rows.map(adCard))],
    fine.length > 0 && [h('h2', {}, 'Good to know'), h('p', {class: 'sub'}, 'These ads are ready. There is one thing to know about each.'), h('div', {class: 'cards'}, fine.map(adCard))]];
}
function campaigns() {
  const found = new Map();
  for (const ad of data.ads) found.set(ad.campaign || 'No campaign name', [...found.get(ad.campaign || 'No campaign name') || [], ad]);
  return [h('h1', {}, 'Campaigns'), h('p', {class: 'sub'}, 'Your ads under the campaign they ran in.'), [...found].map(([name, rows]) =>
    [h('h2', {dir: 'auto'}, name), h('p', {class: 'muted'}, many(rows.length, 'ad') + ' · ' + money(rows.reduce((n, ad) => n + Number(ad.sum.spend), 0))), strip(rows.map(ad => ad.ad))])];
}
const missing = () => [h('h1', {}, 'That page isn’t here'), h('p', {}, link('home', 'Go to the first page'))];

// The menu
const side = key => data.pages.filter(page => page.side === key).map(page => ['g/' + page.key, page.title, page.groups.filter(g => !g.value.startsWith('@')).length]);
const toDo = data.ads.filter(stuck).length, notes = data.ads.some(ad => ad.todo.length);
const MENU = [
  ['', [['home', 'Overview']]],
  ['Your ads', [['top', 'Top ads'], ['moved', 'What moved'], ['ads', 'All ads', data.ads.length], ['campaigns', 'Campaigns'], ['time', data.time.by === 'week' ? 'Week by week' : 'Day by day']]],
  ['What they say', side('say')], ['How they look', side('look')], ['More', side('more'), true],
  ['What’s next', [['variety', 'Variety check'], ['new', 'Check a new ad', data.fresh.length || undefined], ['briefs', 'Briefs', data.briefs.filter(b => b.status !== 'dropped').length]]],
  ['Set up', [['labels', 'Labels'], ...(notes ? [['todo', 'Needs something', toDo]] : []), ...(data.board ? [['board', 'Compare two ads']] : [])]],
];
const VIEWS = {home, top: topAds, moved, ads: all, campaigns, time, variety, new: fresh, briefs, labels, todo: waiting};
const button = document.getElementById('menu-button');
function drawMenu() {
  const entry = ([to, name, n]) => h('a', {href: to === 'board' ? 'board.html' : '#' + to, 'data-to': to}, name, n !== undefined && h('span', {}, n));
  menu.append(...MENU.flatMap(([title, rows, closed], n) => closed ? [h('details', {}, h('summary', {}, title), rows.map(entry))]
    : [title && h('h2', {id: 'menu-' + n}, title), ...rows.map(entry)].filter(Boolean)),
    h('p', {}, data.example ? 'A made-up studio. Every ad, name and number is invented. ' : 'Private. Nothing on this page is sent anywhere. ', h('br'), h('a', {href: data.guide}, 'Read the guide')));
  const back = document.getElementById('home-link');
  back.href = data.home; back.textContent = '← ' + data.brand;
}
function closeMenu() { menu.classList.remove('open'); button.setAttribute('aria-expanded', 'false'); }
// Also when the page they choose is already open.
menu.addEventListener('click', event => { if (event.target.closest('a')) closeMenu(); });
button.addEventListener('click', () => { const on = menu.classList.toggle('open'); button.setAttribute('aria-expanded', String(on)); });
let started = false;
function show() {
  const [to, key, value] = (location.hash.slice(1) || 'home').split('/').map(part => { try { return decodeURIComponent(part); } catch { return part; } });
  if (to === 'main') return;
  const made = to === 'g' ? (!pages.has(key) ? missing() : value ? groupOne(key, value) : groupPage(key)) : to === 'ad' ? onePage(key) : (VIEWS[to] || missing)();
  main.replaceChildren(...made.flat(3).filter(Boolean));
  const now = to === 'g' ? 'g/' + key : to === 'ad' ? 'ads' : to;
  for (const a of menu.querySelectorAll('a[data-to]')) a.toggleAttribute('aria-current', false), a.dataset.to === now && a.setAttribute('aria-current', 'page');
  const here = menu.querySelector('details [aria-current]');
  if (here) here.closest('details').open = true;
  const title = main.querySelector('h1');
  document.title = title.textContent + ' · ' + data.brand;
  closeMenu();
  if (started) { scrollTo(0, 0); main.focus({preventScroll: true}); }
  started = true;
}
drawMenu(); show();
addEventListener('hashchange', show);
