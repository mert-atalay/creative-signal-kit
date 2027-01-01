// The page of My ads. It comes after ads_numbers.js in one script.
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
function money(n, short) {
  if (n === null) return '–';
  const amount = Number(n), small = amount > 0 && amount < 0.01;  // Less than a cent isn't nothing.
  const most = small ? 6 : short ? 0 : 2;
  return (data.currency + ' ' + amount.toLocaleString('en', {minimumFractionDigits: Math.min(most, 2), maximumFractionDigits: most})).trim();
}
// What a result usually costs, and in which ads.
const usually = rule => numbers.whose(rule) + (rule.some ? ', ' : ' of ') + money(rule.average);
// Without a share, either a day has no number for spend or nobody spent anything.
const noShare = (gone, zero) => view.total.blank ? gone : zero;
const share = n => n === null ? noShare('Not known', '–') : n > 0 && n < 0.01 ? 'under 1%' : numbers.percent(n);
// If some days have no number for spend, a share can only be one of what is known.
const theSpend = () => view.total.blank ? 'the known spend' : 'spend';
const ofSpend = n => n === null ? noShare('share of spend not known', 'nothing spent') : share(n) + ' of ' + theSpend();
const start = text => text[0].toUpperCase() + text.slice(1);
const rate = n => n === null ? '–' : numbers.percent(n, 2);
const missingClicksOrViews = row => row.unseen || row.unclicked;
const clickRate = row => rate(row.ctr) + (missingClicksOrViews(row) && row.ctr !== null ? ' (partial)' : '');
// A day without its number can hide some, so the rest is the least it can be.
const least = (n, gone, say) => !gone ? say(n) : Number(n) ? 'At least ' + say(n) : 'Not known';
const spent = (row, short) => least(row.spend, row.blank, n => money(n, short));
const count = row => row.results === null && !row.unknown ? '–' : least(row.results, row.unknown, whole);
const views = row => least(row.impressions, row.unseen, whole);
const clicked = row => least(row.clicks, row.unclicked, whole);
const cost = row => row.each === null ? '–' : money(row.each);
const day = text => new Date(text + 'T12:00:00Z').toLocaleDateString('en', {day: 'numeric', month: 'short', timeZone: 'UTC'});
const span = (a, b) => a === b ? day(a) : day(a) + ' to ' + day(b);
const later = (from, n) => new Date(Date.parse(from) + n * 864e5).toISOString().slice(0, 10);
const daysIn = ([first, last]) => Math.round((Date.parse(last) - Date.parse(first)) / 864e5) + 1;

// What someone looks at: which days and which ads. Every number follows it.
const pick = {days: 'all', first: '', last: '', campaign: null, kind: null, running: null};
const everyDay = numbers.look(data);
let view = everyDay;
function choice() {
  const {campaign, kind, running} = pick;
  if (pick.days === 'all') return {campaign, kind, running};
  const [first, last] = pick.days === 'own' ? [pick.first, pick.last].sort() : [later(data.span[1], 1 - pick.days), data.span[1]];
  return {campaign, kind, running, first, last};
}
const picked = () => pick.days !== 'all' || ['campaign', 'kind', 'running'].some(key => pick[key] !== null);
const inView = () => view.ads.map(ad => ads.get(ad.ad));
const each = ad => view.each[ad.ad];

const SORTS = [
  ['spend', 'Spend', row => row.blank && !Number(row.spend) ? null : Number(row.spend), 'down'],
  ['results', data.counted || 'Results', row => row.results, 'down'],
  ['each', 'Cost per result', row => row.each === null ? null : Number(row.each), 'up'],
  ['ctr', 'Click rate', row => missingClicksOrViews(row) ? null : row.ctr, 'down'],
].filter(([key]) => data.counted || !['results', 'each'].includes(key));
function sorted(rows, key, of = row => row) {
  const [, , value, way] = SORTS.find(([name]) => name === key) || SORTS[0];
  const last = way === 'up' ? Infinity : -Infinity;
  const read = row => value(of(row)) ?? last;
  return [...rows].sort((a, b) => read(a) === read(b) ? 0 : (read(a) < read(b) ? -1 : 1) * (way === 'up' ? 1 : -1));
}
let chosen = 'spend', filter = 'all', answer = '', words = '';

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
const columns = row => [
  ['Spend', spent(row)],
  data.counted && [data.counted, count(row)],
  data.counted && ['Cost per result', cost(row)],
  ['Click rate', clickRate(row)],
].filter(Boolean);
function meter(part) {
  if (part === null) return null;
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
const tiles = rows => h('dl', {class: 'stats'}, rows.filter(Boolean).map(([k, v, more]) => h('div', {}, h('dt', {}, k), h('dd', {}, v, more && h('small', {}, more)))));
const tooShort = () => (view.rule?.loaded ? 'Only ' + view.quick + ' of ' + view.rule.loaded + ' days ' + (view.quick === 1 ? 'has' : 'have') + ' a number of results'
  : 'This is a quick look at ' + many(view.quick, 'day')) + '. That’s too short to pick a winner.';
const careful = () => h('p', {class: 'note'}, view.quick ? tooShort()
  : 'These ads ran in different places and at different times. A lower cost here is a hint for your next test. It isn’t proof.');
// Days in between that nobody loaded. Nobody can tell if ads ran then.
const gapIn = (first, last) => view.missing.find(([from, to]) => from <= last && to >= first);
const noNumbers = gap => 'There are no numbers for ' + span(...gap) + '. If ads ran then, load those days';
function notes() {
  const gap = view.span && gapIn(...view.span);
  return [...data.notes, ...(gap ? [noNumbers(gap) + ' too.'] : []), ...openSpend(), ...openKind(), ...(view.quick ? [tooShort()] : [])].map(text => h('p', {class: 'note'}, text));
}

// The days of a change. Nobody can tell which version ran, so nothing is guessed.
const around = row => (row.blank && !Number(row.spend) ? 'An unknown amount' : spent(row)) + ' from ' + many(row.days, 'ad day') + ' around a change ' + (row.days === 1 ? 'is' : 'are') + ' left out here';
const openKind = () => view.unsorted ? [around(view.unsorted) + ', because an ad was one kind before it and another kind after it.'] : [];
const openSpend = () => view.total.blank ? [many(view.total.blank, 'ad day has', 'ad days have') + ' no number for spend. So the spend is at least what you see. A share is one of the known spend, and what misses a day has no share.'] : [];

// A number next to the one of the days before, in words. It never says if up is good.
function was(now, before, say, plain) {
  if (before === null) return now === null ? '' : 'No number before';
  if (now === null) return 'It was ' + say(before);
  if (say(now) === say(before)) return 'The same as before';
  const way = now > before ? 'Up' : 'Down', [to, from] = [now, before].map(n => Math.round(n * 1e6)), by = before ? numbers.percent(Math.abs(to - from) / from) : '0%';
  return way + (by !== '0%' && !plain ? ' ' + by.replace(/\B(?=(\d{3})+%)/g, ',') : '') + ' from ' + say(before);
}
const amount = text => text === null ? null : Number(text);
const unsure = (key, now, before) => (now[key] || before[key]) && 'Not compared, because some days have no number';
const versus = (now, before) => [
  ['Spend', spent(now, true), unsure('blank', now, before) || was(amount(now.spend), amount(before.spend), n => money(n, true))],
  data.counted && [data.counted, count(now), unsure('unknown', now, before) || was(now.results, before.results, whole)],
  data.counted && ['Cost per result', cost(now), was(amount(now.each), amount(before.each), n => money(n))],
  ['Click rate', clickRate(now), unsure('unseen', now, before) || unsure('unclicked', now, before) || was(now.ctr, before.ctr, rate, true)],
].filter(Boolean);
const CHANGE = {new: 'New', up: 'Spend up', down: 'Spend down', off: 'Not running'};
function moves(ad) {
  const change = view.changes[ad.ad], rows = [];
  if (change && change.kind !== 'steady') {
    const by = change.spend === undefined ? '' : ' ' + numbers.percent(Math.abs(change.spend));
    rows.push(chip(CHANGE[change.kind] + by, change.kind === 'new' ? 'good' : change.kind === 'off' ? 'off' : ''));
  } else if (ad.running === false) rows.push(chip('Not running', 'off'));
  return rows;
}
function strip(names) {
  const each = [...new Set(names.map(adOf))];  // Two versions are still one ad.
  return h('div', {class: 'strip'}, each.slice(0, 12).map(ad =>
    h('a', {href: '#ad/' + ad.ad, title: ad.title, 'aria-label': ad.title}, art([ad.ad]))),
    each.length > 12 && h('span', {class: 'muted'}, 'and ' + (each.length - 12) + ' more'));
}

// The first week can have fewer days. Its bar is hollow, so nobody reads it as a jump.
const short = row => view.time.by === 'week' && row.days < 7;
function chart(title, value, show) {
  const rows = view.time.rows, top = Math.max(...rows.map(row => value(row) ?? 0));
  const tip = h('p', {class: 'tip', role: 'status'});
  const when = row => span(row.first, row.last) + (short(row) ? ' (' + many(row.days, 'day') + ')' : '');
  const said = row => when(row) + ': ' + (row.there ? show(row) : 'no numbers');
  const say = row => tip.textContent = said(row);
  say(rows.at(-1));
  return h('div', {class: 'chart'}, h('h3', {}, title),
    h('div', {class: 'plot', role: 'group', 'aria-label': title}, rows.map(row => {
      const bar = h('i', short(row) ? {class: 'short'} : {}), n = value(row) ?? 0;
      bar.style.height = (top ? Math.max(n / top * 100, n ? 2 : 0) : 0) + '%';
      return h('button', {type: 'button', 'aria-label': said(row),
        on: {mouseenter: () => say(row), focus: () => say(row), click: () => say(row)}}, bar);
    })),
    h('div', {class: 'ends'}, h('span', {}, day(rows[0].first)), rows.length > 1 && h('span', {}, day(rows.at(-1).last))), tip,
    short(rows[0]) && h('p', {class: 'muted'}, 'The first bar has only ' + many(rows[0].days, 'day') + '.'));
}
const charts = () => !view.time.rows.length ? null : h('div', {class: 'grid2'},
  h('div', {class: 'box'}, chart('Spend per ' + view.time.by, row => Number(row.spend), row => spent(row))),
  h('div', {class: 'box'}, data.counted
    ? chart(data.counted + ' per ' + view.time.by, row => row.results, count)
    : chart('Clicks per ' + view.time.by, row => row.clicks, clicked)));

// The days that take every ad out of the average, and which days would work.
function openDays() {
  const {days, span: good} = view.blocked, more = days.length - 3;
  return 'Results came, but no ad has a cost per result. Each of them has a day with no number of results or no spend: '
    + days.slice(0, 3).map(day).join(', ') + (more > 0 ? ' and ' + many(more, 'more day') : '') + '. Load these days again'
    + (good ? ', or choose ' + span(...good) + '. Those days have all their numbers.' : '.');
}
// Why nothing has a status yet. An empty cell isn't a day without a result.
function noStatus() {
  const {key, days} = view.none;
  return key === 'free' ? 'the results cost nothing'
    : key === 'unknown' ? many(days, 'ad day') + (days === 1 ? ' has' : ' have') + ' no number of results' : 'no result came';
}
// How one ad is doing, always with the rule in reach
const STANDS = {good: 'good', usual: '', costly: 'gap', early: 'off', open: 'off'};
function standing({status}) {
  if (!status) return null;
  const lean = status.key === 'open' && status.leans;
  return h('span', {class: 'chip ' + STANDS[status.key], title: status.why}, status.name,
    lean && [h('br', {}), `Looks ${lean}`, h('br', {}), `${status.in_100} in 100`]);
}
// What several ads show together. It is never a verdict, so it doesn't look like one.
const pattern = ({status}) => status && h('span', {class: 'chip ' + (['good', 'costly'].includes(status.key) ? 'lead' : 'off'), title: status.why}, status.name);
const ownAnswers = ({status}) => status && h('p', {class: 'each'}, status.says);
function ruleBox(groups) {
  const {rule} = view;
  if (!rule && view.blocked) return h('p', {class: 'note'}, openDays());
  if (!rule) return h('p', {class: 'muted'}, data.counted ? 'No ad has a status yet, because ' + noStatus() + '.'
    : 'To see which ads work, tell your assistant which result counts, such as leads or purchases.');
  const enough = money(rule.minimum), aim = rule.goal && money(rule.goal), others = rule.some ? 'the other ads you see' : 'your other ads';
  return h('details', {class: 'rule'}, h('summary', {}, groups ? 'How the kit compares ads and groups' : 'How the kit decides what works well'),
    groups && [h('h3', {}, 'A group'), h('p', {}, 'A group shows how each of its ads does by itself. Its total can hide a lot, because one big ad can carry it.'),
      h('ul', {}, h('li', {}, h('b', {}, data.said.patterns.good + '. '), 'At least 5 of its ads can be compared, most are in the cheaper half of all ads, and together they cost at least 20% less than the others. Random labels would do that 5 times in 100 or less.'),
        h('li', {}, h('b', {}, data.said.patterns.costly + '. '), 'The same in the dearer half, with a cost at least 20% higher.'),
        h('li', {}, h('b', {}, data.said.patterns.usual + '. '), 'Luck gives this often, or the gap is small.')),
      h('p', {}, 'With many groups, one can still look good by luck. So “' + data.said.patterns.good + '” is an idea for a test, no lesson and no reason to move money. Ads with the same picture and words count as one here.'),
      h('h3', {}, 'One ad')],
    h('ul', {}, h('li', {}, h('b', {}, 'Works well. '), aim ? 'A result cost your goal of ' + aim + ' or less, and it’s at least 90% sure to stay below 120% of it.' : 'A result cost at least 20% less than in ' + others + ', and it’s at least 90% sure that the ad really is cheaper.'),
      h('li', {}, h('b', {}, (aim ? data.said.near : data.said.status.usual) + '. '), aim ? 'A result cost up to 20% more than that, with enough results to say so.' : 'A result cost within 20% of theirs, with enough results to say so.'),
      h('li', {}, h('b', {}, 'Costs more. '), 'A result cost at least 20% more, or none came, and that’s at least 90% sure.'),
      h('li', {}, h('b', {}, data.said.status.open + '. '), 'There are too few results to tell luck from a real gap. A lean says which way it looks so far. Watch these ads.'),
      h('li', {}, h('b', {}, 'Too early to say. '), 'It spent less than ' + enough + ', a number is missing, or there is nothing to compare it with.')),
    rule.quick > 0 && h('p', {}, 'You see ' + many(rule.quick, 'day') + (rule.loaded ? ' with results' : '') + ' here. That’s too short, so every ad is too early to say.'),
    h('p', {}, rule.own ? 'You chose ' + enough + '.' : enough + ' is what ' + rule.results + ' results cost ' + (rule.some ? 'on average in the ads you see.' : 'you on average.'),
      ' To change it, tell your assistant: “An ad needs to spend 250 before you judge it”. It then runs:'), h('code', {}, data.commands.minimum + ' 250'),
    h('p', {}, aim ? 'You chose what a good cost is. To go back to a comparison of your ads, run:' : 'Do you know what a result may cost? Then say so, and that counts instead of your other ads:'), h('code', {}, data.commands.goal + (aim ? ' auto' : ' 40')));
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
      h('p', {}, pattern(group), chip(many(group.count, 'ad'))), ownAnswers(group),
      meter(group.share), h('p', {class: 'muted'}, start(ofSpend(group.share))), facts(columns(group))));
}
const labelChips = (ad, keys) => ad.labels.filter(l => keys.includes(l.key) && l.state === 'sure')
  .map(l => h('span', {class: 'chip', title: l.title}, l.name));
function adCard(ad, from = view) {
  const kind = ad.state === 'Ready' ? 'good' : ad.state === 'Not compared' ? 'off' : 'gap';
  return h('a', {class: 'card ad', href: '#ad/' + ad.ad}, art([ad.ad], 'Picture of this ad'),
    h('div', {class: 'in'}, h('p', {}, (ad.state !== 'Ready' || !from.own[ad.ad]) && chip(ad.state, kind), standing({status: from.own[ad.ad]}), moves(ad)), h('h3', {dir: 'auto'}, ad.title),
      h('p', {class: 'muted', dir: 'auto'}, [ad.kind, ad.headline !== ad.title && ad.headline].filter(Boolean).join(' · ')),
      h('p', {}, labelChips(ad, ['messaging_theme', 'hook_tactic', 'visual_format'])),
      facts(columns(from.each[ad.ad])), ad.todo.length > 0 && h('ul', {class: 'todo'}, ad.todo.map(t => h('li', {}, t)))));
}
function ranked(list, place) {
  return h('ol', {class: 'rank'}, list.map((ad, n) => h('li', {},
    h('span', {class: 'place'}, n + 1), h('div', {class: 'thumb'}, art([ad.ad])),
    h('div', {}, h('a', {href: '#ad/' + ad.ad, dir: 'auto'}, ad.title), h('p', {class: 'muted', dir: 'auto'}, ad.campaign), h('div', {}, place(ad), moves(ad), labelChips(ad, ['messaging_theme']))),
    h('dl', {}, columns(each(ad)).map(([k, v]) => h('div', {}, h('dt', {}, k), h('dd', {}, v)))))));
}
// How many places an ad moved since the days before, in the order someone chose
function places(list) {
  const before = view.before && view.before.each;
  if (!before) return () => null;
  const [, , value] = SORTS.find(([name]) => name === chosen) || SORTS[0];
  // A place needs the whole number. With days missing, it could be another one.
  const gone = {spend: 'blank', results: 'unknown'}[chosen];
  const placed = (rows, from) => sorted(rows.filter(ad => from[ad.ad] && from[ad.ad].days && value(from[ad.ad]) !== null && !from[ad.ad][gone]), chosen, ad => from[ad.ad]);
  const now = placed(list, view.each), then = placed(data.ads, before);
  return ad => {
    if (!now.includes(ad)) return null;
    if (!then.includes(ad)) return chip(before[ad.ad] ? 'No place before' : 'Didn’t run before', 'off');
    const by = then.indexOf(ad) - now.indexOf(ad);
    return by !== 0 && chip((by > 0 ? 'Up ' : 'Down ') + many(Math.abs(by), 'place'), by > 0 ? 'rise' : 'fall');
  };
}

// The pages
const stuck = ad => ad.todo.length > 0 && ad.state !== 'Ready';
const labelled = () => data.ads.some(ad => ad.labels.some(l => l.state === 'sure'));
const nextStep = () => h('section', {class: 'next', 'aria-label': 'What to do next'}, h('h2', {}, 'Next step'),
  data.next.said.map((text, n) => [h('p', {}, text), n === 0 && data.next.command && h('code', {}, data.next.command)]),
  data.next.to && h('p', {}, link(data.next.to, (data.next.see || {labels: 'How labels work', briefs: 'Open briefs', todo: 'See what is missing'}[data.next.to]) + ' →')));
// Questions a person can say as they are. The command follows the days chosen above.
const typed = text => /^[\w./:-]+$/.test(text) ? text : data.windows ? '"' + text + '"' : "'" + text.replaceAll("'", "'\\''") + "'";
// A name that starts with a dash would look like another option, so there it takes a "=".
const named = text => (text.startsWith('-') ? '=' : ' ') + typed(text);
const KIND = {Image: 'image', Carousel: 'carousel', Video: 'video', Mixed: 'mixed', 'Differs by placement': 'by-placement'};
const askWith = () => data.commands.ask + (pick.days === 'all' ? '' : ' --from ' + view.span[0] + ' --to ' + view.span[1])
  + (pick.campaign === null ? '' : ' --campaign' + named(pick.campaign)) + (pick.kind === null ? '' : ' --kind ' + KIND[pick.kind])
  + (pick.running === null ? '' : ' --running ' + (pick.running ? 'yes' : 'no'));
const askBox = () => h('section', {class: 'box asks', 'aria-label': 'Ask your ads'}, h('h2', {}, 'Ask your ads'),
  h('p', {}, 'Say one of these to your assistant. The kit works out the numbers, so your assistant doesn’t have to guess.'),
  h('ul', {}, data.questions.map(text => h('li', {}, '“' + text + '”'))),
  h('p', {class: 'muted'}, 'It answers with this command:'), h('code', {}, askWith()));
const needLabels = what => h('div', {class: 'box'}, h('h2', {}, 'No labels yet'),
  h('p', {}, what), h('p', {}, 'Say “Label my ads” to your assistant. ', link('labels', 'See how it works')), h('code', {}, data.commands.labels));

// A saved picture that is missing, or isn't the one that was loaded.
const gonePictures = () => (data.media_gaps || []).length > 0 && h('div', {class: 'note'}, data.media_gaps.slice(0, 5).map(text => h('p', {}, text)),
  data.media_gaps.length > 5 && h('p', {}, 'And ' + (data.media_gaps.length - 5) + ' more' + '.'));
// The weekly note. Every sentence comes from week.py, as in ask-ads week. Only its age
// depends on the day somebody opens the page.
const today = () => { const now = new Date(); return new Date(now - now.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
const weekPart = part => h('p', {dir: 'auto'}, part.name && [h('b', {}, part.brief ? link('briefs', part.name) : link('ad/' + adOf(part.ad).ad, part.name)), '. '], part.say,
  part.brief && part.ad && [' ', link('ad/' + adOf(part.ad).ad, 'Open the ad')]);
const weekBox = () => data.week && h('section', {class: 'box week', 'aria-labelledby': 'week'}, h('h2', {id: 'week'}, 'This week'), h('p', {class: 'muted'}, data.week.say),
  data.week.newest && !data.example && numbers.old(data.week.newest, today(), data.week.after) && h('p', {class: 'note'}, data.week.old),
  facts(data.week.lines.map(line => [line.about, line.parts.map(weekPart)]), true));
function home() {
  const all = view.total, look = view.variety, theme = pages.get('messaging_theme'), {now} = view.moved;
  const themes = view.pages.messaging_theme.filter(g => !g.value.startsWith('@')), first = sorted(inView(), 'spend', each)[0];
  // All loaded days have no days before them. So the last week stands next to the one before.
  const week = pick.days === 'all' && now && numbers.look(data, {...choice(), first: now[0], last: now[1]});
  return [h('h1', {}, 'My ads'),
    data.example && h('p', {}, chip('Made-up example', 'gap')), h('p', {class: 'sub'}, (data.span ? span(...data.span) + ' · ' : '') + data.summary), weekBox(), bar,
    !data.span ? h('p', {class: 'muted'}, 'No reported days. Delivery and spend are unknown.') :
    tiles([...(view.before ? versus(all, view.before.total) : [
      ['Spend', spent(all, true), view.span ? many(daysIn(view.span), 'day') : ''],
      data.counted && [data.counted, count(all), all.unknown ? many(all.unknown, 'ad day') + ' without a number' : ''],
      data.counted && ['Cost per result', cost(all), all.each === null && all.results ? 'Open, because days are missing' : ''],
      ['Click rate', rate(all.ctr), (all.unclicked && !all.clicks ? 'Clicks not known' : clicked(all) + ' clicks') +
        (missingClicksOrViews(all) ? ' · Incomplete rate. Only days with impressions and clicks count.' : '')]]),
      ['Running now', ...runsNow(inView())]]),
    view.before && h('p', {class: 'muted'}, 'Next to ' + span(view.before.first, view.before.last) + ', the ' + many(daysIn(view.span), 'day') + ' before.'),
    pick.days !== 'all' && !view.before && h('p', {class: 'muted'}, notBefore()),
    week && [h('h2', {}, 'The last 7 days'), tiles(versus(week.total, week.before.total)), h('p', {class: 'muted'}, span(...now) + ' next to ' + span(week.before.first, week.before.last) + '.')],
    tagLinks(), messageGroups(inView()), gonePictures(), notes(), nextStep(), askBox(), charts(),
    view.moved.lists.length > 0 && h('p', {}, h('b', {}, 'What moved: '), view.moved.lists.map(row => row.title.toLowerCase() + ' (' + row.ads.length + ')').join(', ') + '. ', link('moved', 'See which ads →')),
    h('h2', {}, 'What you spend it on'),
    themes.length ? [h('div', {class: 'cards'}, themes.slice(0, 3).map(g => groupCard(theme, g))), h('p', {}, link('g/messaging_theme', 'See all themes →'))]
      : needLabels('With labels, this shows the themes your ads talk about.'),
    h('div', {class: 'grid2'},
      first && h('div', {}, h('h2', {}, 'Most spend'), adCard(first), h('p', {}, link('top', 'See the top ads →'))),
      h('div', {}, h('h2', {}, 'How different are your ads?'), h('div', {class: 'box'}, differ(look), h('p', {}, link('variety', 'Open the variety check →')))))];
}
// How many run, and of how many. Some files don't say it.
const runsNow = rows => rows.some(ad => ad.running === null) ? ['–', 'Your files don’t say'] : [whole(rows.filter(ad => ad.running).length), 'of ' + many(rows.length, 'ad')];
// Why no other days stand next to these.
function notBefore() {
  const all = pick.days === 'all', [first, last] = view.span || [];
  const gap = view.span && gapIn(all ? later(last, -13) : later(first, -daysIn(view.span)), last);
  if (gap) return noNumbers(gap) + '. Until then, there is nothing to compare with.';
  if (all) return 'With 14 days or more, you also see which ads are new, and where spend and costs change.';
  return 'The ' + many(daysIn(view.span), 'day') + ' before aren’t all loaded, so there is nothing to compare with.';
}
function differ(look) {
  if (look.ads === 1) return h('p', {}, 'There is only 1 ad here, so there is nothing to compare.');
  // Only clear labels can tell messages apart. The other ads may say the same.
  const open = look.message_unknown, clear = look.ads - open, things = many(look.messages, 'different thing');
  const says = !look.messages ? '' : !open ? ' They say ' + things + ' to people.'
    : ' ' + (clear === 1 ? 'Only 1 of them has clear labels, so nobody can tell yet how different the messages are.'
      : clear + ' of them have clear labels and say ' + things + ' to people. For ' + open + ' it isn’t clear yet.');
  return h('p', {}, h('b', {}, many(look.ads, 'ad') + ', ' + many(look.pictures, 'different picture') + '.'), says,
    look.alike[0] && look.alike[0].ads.length > 2 ? ' ' + look.alike[0].ads.length + ' ads use nearly the same picture.' : '');
}
function topAds() {
  const list = h('div'), {now, before} = view.moved;
  const draw = () => {
    const rows = sorted(inView().filter(ad => each(ad).days), chosen, each);
    list.replaceChildren(ranked(rows.slice(0, 20), places(rows)));
  };
  draw();
  return [h('h1', {}, 'Top ads'), h('p', {class: 'sub'}, 'Your ads in order. Choose what to order them by.'), bar, careful(), sorter(draw), list,
    h('p', {class: 'muted'}, now ? 'Up and down compare ' + span(...now) + ' with ' + span(...before) + '.' : notBefore(),
      now && pick.days === 'all' && ' Choose the last 7 days above to see which ads moved to another place.')];
}
function moved() {
  const found = view.moved, numbersOf = row => [spent(row), ...(data.counted ? [count(row), cost(row)] : []), clickRate(row)];
  const heads = ['Spend', ...(data.counted ? [data.counted, 'Cost per result'] : []), 'Click rate'];
  const name = ad => h('a', {href: '#ad/' + ad.ad, dir: 'auto', class: 'with'}, h('span', {class: 'thumb'}, art([ad.ad])), ad.title);
  const pair = (a, b) => [h('span', {class: 'was'}, a), ' → ', h('b', {}, b)];
  return [h('h1', {}, 'What moved'), h('p', {class: 'sub'}, found.now ? span(...found.now) + ' next to ' + span(...found.before) + ', ' + many(daysIn(found.now), 'day') + ' each.' : notBefore()), bar,
    found.lists.length > 0 && careful(),
    !found.lists.length && h('p', {}, found.now ? 'No ad moved much, and no cost stands out.' : 'No ad stands out yet.'),
    found.lists.map(row => [h('h2', {}, row.title), h('p', {class: 'sub'}, row.about, !row.ads[0].now && ' From ' + span(...view.span) + '.'),
      table(row.title, ['Ad', ...heads], row.ads.map(one => { const ad = ads.get(one.ad);
        return [name(ad), ...(one.now ? numbersOf(one.before).map((was, n) => pair(was, numbersOf(one.now)[n])) : numbersOf(each(ad)))]; }))]),
    view.rule && found.lists.some(row => row.key === 'dear') && h('p', {class: 'muted'}, 'An ad needs at least ' + money(view.rule.minimum) + ' in spend to show up under “High spend at a high cost”.')];
}
const fair = rule => rule.goal ? 'Your goal or less' : 'Average or less';
// The ads that started in these days, week by week, and how far each one got
function newAds() {
  const {weeks, ads: found, unsure} = view.started, {rule} = view;
  const top = [h('h1', {}, 'New ads'), h('p', {class: 'sub'}, 'How many ads you started, how many got a fair chance, and how many did well.'), bar];
  const older = unsure.length > 0 && h('p', {class: 'muted'}, many(unsure.length, 'ad') + (unsure.length === 1 ? ' isn’t' : ' aren’t') + ' counted, because ' + (unsure.length === 1 ? 'it' : 'they') + ' may have run before the first day that is loaded, or a missing number hides the day of the start.');
  if (!found.length) return [...top, h('p', {}, 'The kit can’t be sure that any ad started in these days.'), older];
  const judged = rule && (rule.own || !rule.quick), number = key => weeks.reduce((sum, week) => sum + week[key].length, 0);
  const enough = number('enough'), good = number('good');
  const name = row => { const ad = ads.get(row.ad); return h('a', {href: '#ad/' + ad.ad, dir: 'auto', class: 'with'}, h('span', {class: 'thumb'}, art([ad.ad])), ad.title); };
  return [...top,
    tiles([['New ads', whole(found.length), 'in ' + many(daysIn(view.span), 'day')],
      judged && ['Enough spend to judge', whole(enough), 'of ' + many(found.length, 'new ad')],
      judged && [fair(rule), whole(good), 'of the ' + whole(enough) + ' with enough spend']]),
    judged ? h('p', {class: 'muted'}, 'Enough spend is ' + money(rule.minimum) + '. The last number counts ads whose results cost ' + (rule.goal ? 'your goal of ' + money(rule.goal) : usually(rule)) + ' or less.')
      : h('p', {class: 'note'}, rule ? tooShort() : view.blocked ? openDays() : data.counted ? 'There is no cost to judge in these days, because ' + noStatus() + '.' : 'Tell your assistant which result counts, such as leads or purchases. Then this page also shows how many new ads did well.'),
    h('h2', {}, 'Week by week'), h('p', {class: 'sub'}, 'The weeks count back from the last day. The newest ads had the least time to spend, so low numbers at the end are normal.'),
    table('New ads per week', ['Week', 'Started', ...(judged ? ['Enough spend to judge', fair(rule)] : [])], weeks.map(week =>
      [span(week.first, week.last) + (week.days < 7 ? ' (' + many(week.days, 'day') + ')' : ''), week.ads.length, ...(judged ? [week.enough.length, week.good.length] : [])])),
    h('h2', {}, 'The new ads'), table('The new ads', ['Ad', ...(judged ? ['Status'] : []), 'Started', ...columns(view.total).map(([k]) => k)],
      found.map(row => [name(row), ...(judged ? [standing(row)] : []), day(row.began), ...columns(row).map(([, v]) => v)])),
    older, judged && ruleBox()];
}
const FILTERS = [['all', 'All'], ['ready', 'Ready'], ['needs', 'Needs something'], ['unlabelled', 'No labels'], ['no-results', 'No results']];
// An ad's own answer. What only leans one way is a list to watch, and no verdict.
const ANSWERS = [['good', 'Works well'], ['cheaper', 'Watch: looks cheaper'], ['usual', ''], ['dearer', 'Watch: looks dearer'], ['costly', 'Costs more'], ['open', 'Not clear yet'], ['early', 'Too early to say']];
const answerOf = ad => { const own = view.own[ad.ad]; return own && (own.key === 'open' && own.leans || own.key); };
const howMany = (rows, key) => rows.filter(ad => ad.shown.includes(key)).length;
const plain = text => text.normalize('NFKC').toLowerCase();
const everything = ad => plain([ad.ad, ad.title, ad.campaign, ad.headline, ad.text, ad.button, ad.kind, ...ad.cards, ...ad.versions, ...ad.labels.map(l => l.name)].join(' '));
function all() {
  const list = h('div'), said = h('p', {class: 'muted', role: 'status', id: 'count'});
  const rows = inView(), some = FILTERS.filter(([key]) => key === 'all' || howMany(rows, key));
  if (!some.some(([key]) => key === filter)) filter = 'all';
  const buttons = some.map(([key, name]) => h('button', {type: 'button', 'data-show': key, on: {click: () => { filter = key; draw(); }}}, name + ' · ' + howMany(rows, key)));
  const answers = view.rule ? ANSWERS.map(([key, name]) => [key, name || (view.rule.goal ? data.said.near : data.said.status.usual), rows.filter(ad => answerOf(ad) === key).length]).filter(row => row[2]) : [];
  if (!answers.some(([key]) => key === answer)) answer = '';
  const ways = [['', 'Any answer', rows.length], ...answers].map(([key, name, n]) => h('button', {type: 'button', 'data-answer': key, on: {click: () => { answer = key; draw(); }}}, name + ' · ' + n));
  const search = h('input', {type: 'search', id: 'search', autocomplete: 'off', on: {input: () => { words = search.value; draw(); }}});
  search.value = words;
  function draw() {
    const wanted = plain(words).split(/\s+/).filter(Boolean);
    const found = sorted(rows.filter(ad => ad.shown.includes(filter) && (!answer || answerOf(ad) === answer) && wanted.every(word => everything(ad).includes(word))), chosen, each);
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.show === filter));
    for (const button of ways) button.setAttribute('aria-pressed', String(button.dataset.answer === answer));
    said.textContent = many(found.length, 'ad') + ' shown' + (['cheaper', 'dearer'].includes(answer) ? '. These only look ' + answer + ' so far. Wait before you move money.' : '');
    const messages = messageGroups(found, true);
    list.replaceChildren(...(messages ? [messages] : []), found.length ? h('div', {class: 'cards'}, found.map(ad => adCard(ad)))
      : h('p', {}, 'No ad fits that. ', h('button', {type: 'button', on: {click: () => { filter = 'all'; answer = ''; words = search.value = ''; draw(); search.focus(); }}}, 'Show all ads')));
  }
  draw();
  return [h('h1', {}, 'All ads'), h('p', {class: 'sub'}, data.summary), bar, notes(),
    h('div', {class: 'tools', role: 'group', 'aria-label': 'Show'}, buttons),
    answers.length > 1 && h('div', {class: 'tools', role: 'group', 'aria-label': 'How they do'}, ways), answers.length > 1 && ruleBox(), sorter(draw, h('label', {}, 'Find an ad ', search)), said, list];
}
function time() {
  if (!view.time.rows.length) return [h('h1', {}, 'Over time'), h('p', {}, 'There are no results yet.')];
  const {by} = view.time;
  return [h('h1', {}, 'Over time'),
    h('p', {class: 'sub'}, by === 'day' ? 'What you spent and what came of it, per day.' : 'What you spent and what came of it, per week. The weeks count back from the last day.'), bar,
    [...data.notes, ...openSpend()].map(text => h('p', {class: 'note'}, text)), charts(),
    table('Numbers per ' + by, [by === 'day' ? 'Day' : 'Week', 'Spend', ...(data.counted ? [data.counted, 'Cost per result'] : []), 'Clicks', 'Click rate'],
      view.time.rows.map(row => [span(row.first, row.last) + (short(row) ? ' (' + many(row.days, 'day') + ')' : ''),
        ...(!row.there ? ['No numbers', ...(data.counted ? ['–', '–'] : []), '–', '–'] : [spent(row), ...(data.counted ? [count(row), cost(row)] : []), clicked(row), clickRate(row)])]))];
}
// Older labels describe the cue through offer_status and descriptive_value.
function hasOfferCue(label) {
  if (label.key !== 'offer_type') return false;
  if (label.creative_offer !== undefined) return Boolean(label.creative_offer);
  return ['available', 'unverified'].includes(label.offer_status) && (label.descriptive_value ?? label.value) !== 'none';
}
const supportedOffer = label => label.commercially_supported ?? (label.offer_status === 'available');

// Ad pages describe the latest version. Keep it out of a view of earlier versions.
function offerMentions(loose) {
  const revisions = new Set(loose.flatMap(g => g.ads));
  const rows = inView().filter(ad => revisions.has(ad.revision)).flatMap(ad => {
    const tag = ad.labels.find(hasOfferCue);
    return tag && !supportedOffer(tag) ? [h('li', {}, link('ad/' + ad.ad, ad.title), ' · ', tag.name,
      h('p', {class: 'muted'}, tag.why))] : [];
  });
  if (!rows.length) return null;
  return h('details', {class: 'box mentions', open: rows.length <= 3},
    h('summary', {}, 'Offer mentions with unverified terms · ' + many(rows.length, 'ad')),
    h('p', {}, 'The assistant spotted these creative cues in the latest ad versions in this view. Their results stay in overall totals. Specific offer groups exclude them.'),
    h('ul', {}, rows));
}
// Independent from the season named by the artwork. Dates and filters come from this view.
function runCalendar(ad) {
  const rows = numbers.delivery(ad ? view.ads.filter(one => one.ad === ad) : view.ads, data.span?.[0]);
  if (!rows.length) return h('p', {class: 'muted'}, 'No delivery dates reported for this selection.');
  const shown = rows.some(r => r.missing_impressions);
  const range = r => r.month + (r.partial_range ? ' · ' + (r.first === r.last ? 'day ' + r.first.slice(-2) : r.first.slice(-2) + ' to ' + r.last.slice(-2)) : '');
  const confirmed = (n, missing) => missing ? (n ? 'At least ' + n : 'Unknown') : n;
  return h('details', {class: 'box'},
    h('summary', {}, ad ? 'When this ad ran' : 'When these ads ran'),
    h('p', {}, 'Positive impressions confirm delivery. The dates cover all selected versions. A busy month can reflect the campaign schedule or budget. It does not prove seasonal demand.'),
    table('Monthly delivery', ['Month', 'Dates reported', 'Days shown', ...(!ad ? ['Ads shown'] : []), 'Impressions', 'Spend'],
      rows.map(r => [range(r), r.reported_days + ' / ' + r.days_in_month,
        confirmed(r.delivery_days, r.missing_impressions),
        ...(!ad ? [confirmed(r.delivered_ads, r.missing_impressions)] : []),
        r.impressions !== null ? whole(r.impressions) : r.known_impressions > 0 ? 'At least ' + whole(r.known_impressions) : 'Unknown', r.spend === null ? 'Unknown' : money(r.spend)])),
    h('p', {class: 'muted'}, data.timezone && 'Reporting timezone · ' + data.timezone + '. ',
      'Only imported dates count. Partial months show the first and last reported day, with possible gaps. ',
      shown && 'Some rows have no impression count. ',
      'A number is unknown if a row is missing that value.'));
}
function groupPage(key) {
  const page = pages.get(key), real = view.pages[key].filter(g => !g.value.startsWith('@')), loose = view.pages[key].filter(g => g.value.startsWith('@'));
  const mentions = key === 'offer_type' && offerMentions(loose);
  const list = h('div'), read = ['format', 'page'].includes(key);  // These need no label.
  const draw = () => {
    const rows = sorted(real, chosen);
    list.replaceChildren(h('div', {class: 'cards'}, rows.map(g => groupCard(page, g))),
      h('h2', {}, 'The same in a table'),
      table(page.title, [page.title, ...(view.rule ? ['Status'] : []), 'Ads', 'Share of ' + theSpend(), ...columns(view.total).map(([k]) => k)],
        rows.map(g => [[link(toGroup(key, g.value), g.name), ownAnswers(g)], ...(view.rule ? [pattern(g)] : []), g.count, share(g.share), ...columns(g).map(([, v]) => v)])));
  };
  if (real.length) draw();
  const left = inView().filter(ad => ad.state === 'Not compared').length;
  return [h('h1', {}, page.title), h('p', {class: 'sub'}, page.question), bar,
    view.open[key]?.days > 0 && h('p', {class: 'note'}, around(view.open[key]) + ', because nobody can tell which version ran then.'),
    key === 'seasonality' && runCalendar(),
    ['intended_audience','messaging_theme','seasonality','offer_type'].includes(key) && messageGroups(inView(), true, key),
    mentions,
    real.length ? [careful(), ruleBox(true), sorter(draw), list] : read ? h('p', {}, 'No ad has a link yet.')
      : mentions ? h('p', {}, 'No offer group has results in this view.') : needLabels('With labels, this page puts your ads in groups.'),
    loose.length > 0 && real.length > 0 && [h('h2', {}, 'In no group yet'), h('div', {class: 'cards'}, loose.map(g => groupCard(page, g)))],
    key === 'headline_tactic' && sameWords(), untried(page),
    !read && left > 0 && h('p', {class: 'muted'}, many(left, 'ad') + (left === 1 ? ' isn’t' : ' aren’t') + ' in a group, because nobody can tell which words or pictures people saw. ', link('ads', 'See all ads'))];
}
// Two versions of an ad that somebody edited are still one ad.
const howManyAds = names => new Set(names.map(name => adOf(name).ad)).size;
// One group in more detail: what else its ads have, how that did, and what started.
function inside(key, value, group) {
  const {pairs, months} = view.detail(key, value), judged = view.rule && (view.rule.own || !view.rule.quick);
  const heads = ['Label', ...(view.rule ? ['Status'] : []), 'Ads', ...columns(view.total).map(([k]) => k)];
  const row = (axis, r) => [[link(toGroup(axis, r.value), r.name), ownAnswers(r)], ...(view.rule ? [pattern(r)] : []), howManyAds(r.ads), ...columns(r).map(([, v]) => v)];
  const fresh = months.reduce((sum, month) => sum + month.ads.length, 0);
  return [Object.keys(pairs).length > 0 && [h('h2', {}, 'What goes well with it?'), h('p', {class: 'sub'}, 'The ads of this group, split by their other labels. The more ads a row has, the more it tells you.')],
    Object.entries(pairs).map(([axis, found]) => {
      const {title} = pages.get(axis), left = group.count - howManyAds(found.flatMap(r => r.ads));
      return [h('h3', {class: 'over'}, title), table(title + ' in this group', heads, found.map(r => row(axis, r))),
        left > 0 && h('p', {class: 'muted'}, many(left, 'ad') + (left === 1 ? ' has' : ' have') + ' no clear label for this.')];
    }),
    h('h2', {}, 'New ads in this group'),
    fresh ? table('New ads in this group per month', ['Month', 'Started', ...(judged ? ['Enough spend to judge', fair(view.rule)] : [])], months.map(month =>
      [span(month.first, month.last), month.ads.length, ...(judged ? [month.enough.length, month.good.length] : [])]))
      : h('p', {}, 'The kit can’t be sure that any ad of this group started in these days.')];
}
function groupOne(key, value) {
  const page = pages.get(key), known = page.groups.find(g => g.value === value), group = view.pages[key].find(g => g.value === value);
  if (!known) return missing();
  const top = [h('p', {class: 'crumb'}, link('g/' + key, '← ' + page.title)), h('h1', {}, known.name), known.about && h('p', {class: 'sub'}, known.about), bar];
  if (!group) return [...top, nothing('No ad of this group ran in these days, or none fits your choice.')];
  const list = h('div');
  const rows = [...new Map(group.ads.map(name => [adOf(name).ad, adOf(name)])).values()];
  const draw = () => list.replaceChildren(h('div', {class: 'cards'}, sorted(rows, chosen, each).map(ad => adCard(ad))));
  draw();
  return [...top, tiles([['Ads', whole(group.count), rows.every(ad => ad.running !== null) && group.running + ' running'], ['Share of ' + theSpend(), share(group.share), spent(group)], ...columns(group).slice(1)]),
    group.status && [ownAnswers(group), h('p', {class: 'stands'}, pattern(group), group.status.why)],
    group.count > 1 && careful(), ruleBox(true),
    group.count > 1 && !value.startsWith('@') && inside(key, value, group),
    h('h2', {}, 'The ads'), rows.some(ad => ad.versions.length) && h('p', {class: 'muted'}, 'A card shows all days of an ad, and its answer is about all of them. The numbers and answers above count only the days of the version that fits here.'),
    rows.length > 1 && sorter(draw), list];
}
function resultsOf(ad) {
  const now = each(ad), before = view.before && view.before.each[ad.ad];
  if (!now) return nothing('This ad didn’t run in these days, or it doesn’t fit your choice.');
  const open = view.ads.find(one => one.ad === ad.ad).days.filter(one => one.open).length;
  const rows = columns(now), then = before && versus(now, before);
  return [facts([...rows.map(([k, v], n) => [k, [v, then && h('small', {}, then[n][2])]]), ['Impressions', views(now)]]),
    h('p', {class: 'muted'}, ad.began !== null && 'Started on ' + day(later(data.span[0], ad.began)) + '. ', now.days ? many(now.days, 'day') + ' of results.' : 'None yet.', open > 0 && ' ' + many(open, 'day') + ' can still change.',
      data.counted && now.known > 0 && now.known < now.days && ' ' + data.counted + ' are known for ' + now.known + ' of them.', now.unknown > 0 && ' No cost, because a number is missing for ' + many(now.unknown, 'day') + '.')];
}
// Where an ad loses people, next to the other ads with the same goal and of the same kind.
const STEP = {weak: 'gap', strong: 'good', usual: ''};
const bit = n => n === null ? '–' : numbers.percent(n, n < 0.1 ? 2 : 0);
const FAR = ['3 seconds', 'A quarter', 'Half', 'Three quarters', 'To the end'];
function playDates(dates, paired) {
  const groups = new Map();
  const labels = ['Shown', ...FAR, '3-second rate'];
  [...dates, paired].forEach((days, n) => {
    const spans = [];
    for (const date of days) {
      const last = spans.at(-1);
      if (last && later(last[1], 1) === date) last[1] = date;
      else spans.push([date, date]);
    }
    const when = spans.map(([a, b]) => a === b ? a : a + ' to ' + b).join(', ') || 'No covered days';
    if (!groups.has(when)) groups.set(when, []);
    groups.get(when).push(labels[n]);
  });
  return [...groups].map(([when, names]) => h('p', {class: 'muted'},
    h('b', {}, names.length === labels.length ? 'All counts and the rate' : names.join(', ')), ' · ' + when));
}
function firstBox(ad) {
  const {steps, first, page_works, watched, watched_days, stop_days, version, past} = view.advice(ad.ad) || {steps: []}, {said, states, change, click} = data.steps;
  if (!steps.length && !version && !watched) return null;
  const sameDays = watched && watched_days.slice(1).every(days => days.join() === watched_days[1].join());
  const here = view.ads.find(one => one.ad === ad.ad), film = version ? here.whole[version - 1].kind === 'Video' : here.film;
  const compared = steps.some(row => ['weak', 'strong', 'usual'].includes(row.state));
  const fewer = steps.filter(row => row.state === 'few'), most = Math.max(...(watched || []).slice(1));
  const about = row => row.key === 'result' ? data.counted + ', of those who clicked' : said[row.key].about;
  return h('div', {class: 'box first'}, h('h2', {}, 'What to change first'),
    version && h('p', {class: 'muted'}, past ? 'This is about version ' + version + '. The ad has changed since, so it says nothing about how it is now.' : 'This is about version ' + version + ', the newest one. The results above are from all versions in these days.'),
    first ? [h('p', {}, h('b', {}, 'Weakest step: ' + said[first].title + '. '), first === 'click' ? click[film ? 'video' : 'image'] : change[page_works ? 'promise' : first])]
      : h('p', {}, compared ? 'No step is clearly lower than usual for you.' : 'There isn’t enough to compare yet.',
        !compared && fewer.length > 0 && ' It takes 3 other ads of this kind with the same goal, and you have ' + (Math.max(...fewer.map(row => row.others)) || 'none') + '.'),
    h('ol', {class: 'steps'}, steps.map(row => h('li', {class: row.key === first ? 'weak' : ''},
      h('div', {}, h('b', {}, said[row.key].title), h('small', {}, about(row))),
      h('div', {class: 'n'}, h('b', {}, bit(row.rate)), h('small', {}, row.usual === null ? '' : 'usually ' + bit(row.usual))),
      h('div', {}, chip(states[row.state], STEP[row.state] ?? 'off'))))),
    watched && h('div', {class: 'far'}, h('h3', {}, 'Plays at five points of the video'),
      h('dl', {}, FAR.map((name, n) => {
        const plays = watched[n + 1], fill = h('i');
        fill.style.width = (plays ? plays / most * 100 : 0) + '%';
        return h('div', {}, h('dt', {}, name), h('dd', {}, h('span', {class: 'track', 'aria-hidden': 'true'}, sameDays && fill), h('span', {}, plays === null ? '–' : whole(plays))));
      })),
      h('p', {class: 'muted'}, watched[0] === null ? 'Impressions are unknown. ' : 'It was shown ' + whole(watched[0]) + ' times. ',
        'Meta counts the plays at each point on its own. Someone who jumps ahead counts at the later point only, so a later number can be higher. These numbers don’t say who left, so the kit gives no advice from them.'),
      playDates(watched_days, stop_days),
      stop_days.length < watched_days[1].length && h('p', {class: 'muted'}, 'The 3-second rate leaves out days with missing impressions or more plays than impressions.')),
    h('details', {}, h('summary', {}, 'How the kit compares'),
      h('p', {}, '“Usually” is the middle of your other ads with the same goal and of the same kind, in the days you see. It takes at least 3 of them with enough views.'),
      h('p', {}, 'Lower or better means at least 20% away from that, with a gap that chance rarely makes. This shows where to look first. It doesn’t say why.')));
}
// The eight reporting views reuse the same filtered groups as their detail pages.
const primaryTags = ['messaging_theme', 'intended_audience', 'hook_tactic', 'headline_tactic',
  'asset_type', 'visual_format', 'offer_type', 'seasonality'];
function tagLinks() {
  const keys = primaryTags.filter(key => pages.has(key));
  if (!keys.length || !labelled()) return null;
  return h('section', {class: 'tag-links', 'aria-label': 'Explore creative tags'},
    keys.map(key => {
      const rows = view.pages[key].filter(g => !g.value.startsWith('@'));
      return link('g/' + key, pages.get(key).title, h('span', {}, rows.length,
        h('span', {class: 'sr-only'}, rows.length === 1 ? ' group' : ' groups')));
    }));
}

// These readings belong to the creative version. Keep them out of labels and results.
const messageAxes = [
  ['theme', 'Topic'], ['audience', 'Audience'], ['invitation', 'Invitation'],
  ['incentive', 'Incentive'], ['timing', 'Timing in the ad'],
];
let groupedBy = 'theme';
const messageLimits = 'Readers interpret what each ad says. These readings can’t confirm targeting, rights to use the ad or approval of an offer.';
const messageOf = ad => data.message_reviews?.[ad.revision];
function messageField(review, key) {
  const field = review.fields?.[key];
  const evidence = field?.evidence || [];
  if (field?.label && ['agreement', 'single'].includes(field.status))
    return {name: field.label, note: field.status === 'agreement' ? 'Readers agree' : 'One reading', evidence};
  if (field?.status === 'review') return {name: 'Needs review', evidence};
  if (field?.status === 'not_seen' && review.complete === true) return {name: 'Not seen', evidence};
  return {name: 'Unknown', evidence};
}
function productsOf(review) {
  const names = [...new Set(review.products || [])];
  const status = review.products_status;
  const note = review.product_disagreement ? 'Products differ' : status === 'review' ? 'Check product evidence'
    : status === 'single' || review.readers === 1 ? 'One reader' : status === 'agreement' ? 'Readers agree' : 'Unverified';
  return {names, note};
}
function messageGroups(rows, compact = false, focus = null) {
  let axis = ({intended_audience:'audience',messaging_theme:'theme',seasonality:'timing',offer_type:'incentive'})[focus] || groupedBy;
  if (!data.message_reviews) return null;
  const selected = new Set(view.ads.flatMap(ad => ad.runs.map(run => run.name)));
  const reviewed = rows.filter(ad => selected.has(ad.revision) && messageOf(ad));
  if (!reviewed.length) return null;
  const list = h('div');
  const axes = [...messageAxes, ['products', 'Products']];
  const buttons = axes.map(([key, title]) =>
    h('button', {type: 'button', on: {click: () => { axis = key; if (!focus) groupedBy = key; draw(); }}}, title));
  function draw() {
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(axes[i][0] === axis)));
    const groups = new Map();
    for (const ad of reviewed) {
      const review = messageOf(ad);
      const add = (name, note) => {
        if (!groups.has(name)) groups.set(name, []);
        groups.get(name).push({ad, note});
      };
      if (axis === 'products') {
        const {names, note} = productsOf(review);
        if (review.product_disagreement || review.products_status === 'review') add(note, 'Check sources');
        else if (names.length) names.forEach(name => add(name, note));
        else add('No product recorded', '');
      } else {
        const {name, note} = messageField(review, axis);
        add(name, note);
      }
    }
    const ordered = [...groups].sort(([a, x], [b, y]) => y.length - x.length || a.localeCompare(b));
    list.replaceChildren(...(axis === 'products' ? [h('p', {class:'muted'}, 'An ad with more than one product can appear in multiple groups.')] : []), ...ordered.map(([name, members]) => h('details', {},
      h('summary', {}, h('bdi', {}, name), ' · ', many(members.length, 'ad')),
      h('ul', {}, members.map(({ad, note}) => h('li', {},
        link('ad/' + ad.ad, h('bdi', {}, ad.title || ad.ad)), ' ', note && chip(note)))))));
  }
  draw();
  const heading = 'What the ads say · ' + whole(reviewed.length) + ' of ' + many(rows.length, 'ad') + ' reviewed';
  const partial = reviewed.filter(ad => !messageOf(ad).complete).length;
  return h(compact ? 'details' : 'section', {class: 'box message-groups'},
    h(compact ? 'summary' : 'h2', {}, heading),
    h('p', {class: 'muted'}, partial > 0 && chip(many(partial, 'partial review'), 'gap'), messageLimits),
    h('div', {class: 'tools', role: 'group', 'aria-label': 'Group reviewed ads by'}, buttons), list);
}
function messageEvidence(ad) {
  const review = messageOf(ad);
  if (!review) return null;
  const rows = messageAxes.map(([key, title]) => {
    const {name, note, evidence} = messageField(review, key);
    return [title, [h('b', {}, name), ' ', note && chip(note),
      ...evidence.map(({source, quote}) => h('p', {dir: 'auto'}, h('small', {}, source), quote))]];
  });
  const {names, note} = productsOf(review);
  if (names.length || review.product_disagreement || review.products_status === 'review') {
    const evidence = review.product_evidence || [];
    rows.push(['Products or programs', [
      names.length && names.join(' · ') || '', ' ', chip(note),
      ...evidence.map(e => h('p', {dir:'auto'}, h('small', {}, e.product + ' · ' + e.source), e.quote)),
      names.length && !evidence.length ? h('small', {}, 'No product citation supplied.') : null
    ]]);
  }
  return h('details', {class: 'box message-evidence'},
    h('summary', {}, 'What this ad says · ', many(review.readers, 'reader'), review.complete ? '' : ' · Partial review'),
    h('p', {class: 'muted'}, messageLimits),
    review.coverage_gaps?.length > 0 && h('p', {class: 'note'}, review.coverage_gaps.join(' · ')),
    facts(rows, true),
    h('p', {class: 'muted'}, 'Timing refers to the message in the ad. See delivery dates separately.'));
}

function corrections(ad) {
  // A label that waits for a yes can get a no too. Without evidence, only another look helps.
  const open = l => l.state === 'check' && !l.needs_evidence;
  const rows = ad.labels.filter(l => (l.state === 'sure' || open(l)) && data.corrections?.[l.key]?.length);
  if (!rows.length) return null;
  const fields = h('select', {'aria-label': 'Tag to correct'}, rows.map(l => h('option', {value: l.key}, l.title)));
  const values = h('select', {'aria-label': 'Corrected value'});
  const command = h('code', {tabindex: 0});
  const render = () => {
    command.hidden = !values.value;
    command.textContent = values.value ? data.commands.labels + ' --correct ' +
      ad.revision + ':' + fields.value + '=' + values.value : '';
  };
  const fill = () => {
    const row = rows.find(l => l.key === fields.value);
    const options = data.corrections[row.key].filter(([v]) => v !== row.value);
    values.replaceChildren(h('option', {value: ''}, row.name + ' (current)'),
      ...options.map(([v, name]) => h('option', {value: v}, name)));
    if (row.chosen) values.add(new Option('Restore original tag', 'original'));
    render();
  };
  fields.addEventListener('change', fill);
  values.addEventListener('change', render);
  fill();
  return h('details', {class: 'tag-edit'}, h('summary', {}, 'Correct one tag'),
    h('p', {class: 'muted'}, 'Choose a value and give the command to your assistant. It updates this version only. The original observation stays on file.'),
    h('div', {}, fields, values), command);
}

function onePage(name) {
  const ad = ads.get(name);
  if (!ad) return missing();
  const pics = (ad.pics || []).filter(pic => data.pics[pic]);
  const why = l => l.state === 'check' ? h('p', {class: 'muted'},
    hasOfferCue(l) ? 'Excluded from offer results. ' : 'Not counted. ', l.why) : null;
  const label = l => h('div', {}, h('dt', {}, l.state === 'sure' && pages.has(l.key) ? link(toGroup(l.key, l.value), l.title) : l.title), h('dd', {},
    hasOfferCue(l) ? ['Creative cue · ', h('b', {}, l.name), ' ', supportedOffer(l) ? chip('Eligible for offer results', 'good') : chip('Unverified terms', 'gap')]
      : [h('b', {}, l.name), ' ', l.state === 'check' && chip('Uncertain', 'gap')],
    l.chosen ? chip('Chosen by you', 'good') : l.agreed && chip('Confirmed by you', 'good'), why(l),
    l.offer?.full_sentence && h('p', {dir: 'auto'}, l.offer.full_sentence),
    l.offer?.condition && h('small', {dir: 'auto'}, 'Condition, says the label · ' + l.offer.condition),
    l.provisional_roles?.length > 0 && h('small', {dir: 'auto'}, 'Unverified reader interpretation · ',
      l.provisional_roles.map(item => item.role + ' ' + (item.quote ?? 'missing')).join(' · ')),
    l.offer?.amounts?.length > 0 && h('small', {dir: 'auto'}, 'Assistant interpretation of amounts · ',
      l.offer.amounts.map(item => item.role + ' ' + (item.quote ?? 'missing')).join(' · ')),
    (l.offer?.not_terms || []).length > 0 && h('small', {dir: 'auto'}, 'Not a condition, says the label · ' + l.offer.not_terms.join(' · ')),
    hasOfferCue(l) && !supportedOffer(l) && l.sentence && h('p', {dir: 'auto'}, 'Assistant interpretation · ', l.sentence),
    l.checked_sources?.length > 0 && h('p', {class:'muted'}, 'No matching cue found. Checked ', l.checked_sources.join(', '), '.'),
    l.original && h('p', {class: 'muted'}, 'Original tag · ' + (data.corrections[l.key]?.find(([k]) => k === l.original)?.[1] || l.original)),
    l.original_seen?.length > 0 && h('p', {class: 'muted'}, 'Original evidence · ',
      l.original_seen.map(([where, note]) => note + ' (' + where + ')').join(' · ')),
    l.seen.length > 0 && ['sure', 'check'].includes(l.state) && h('p', {class: 'muted'}, l.agreed && 'The labeller’s reason, not yours: ', l.seen.map(([where, note]) => note + ' (' + where + ')').join(' · '))));
  return [h('p', {class: 'crumb'}, link('ads', '← All ads')), h('h1', {dir: 'auto'}, ad.title),
    h('p', {class: 'sub', dir: 'auto'}, [ad.ad, ad.kind, ad.campaign].filter(Boolean).join(' · ')), bar,
    h('p', {}, chip(ad.state, ad.state === 'Ready' ? 'good' : ad.state === 'Not compared' ? 'off' : 'gap'), moves(ad)),
    ad.todo.length > 0 && h('ul', {class: 'todo'}, ad.todo.map(t => h('li', {}, t))), ad.notes.map(t => h('p', {class: 'note'}, t)),
    h('div', {class: 'two'},
      h('div', {}, pics.length ? h('div', {class: 'pics' + (pics.length > 1 ? ' many' : '')}, pics.map((pic, n) => h('img', {src: data.pics[pic], alt: n ? 'Card ' + (n + 1) : 'Picture of this ad'})))
        : h('div', {class: 'art'}, h('span', {}, ad.art || 'No picture yet')), ad.still && h('p', {class: 'muted'}, 'This is one still of the video.'),
        ad.others && h('details', {class: 'other'}, h('summary', {}, ad.others.title), h('p', {}, ad.others.said), ad.others.rows.map(row =>
          [row.pic && data.pics[row.pic] && h('div', {class: 'pics'}, h('img', {src: data.pics[row.pic], alt: 'Picture of this ad in other placements'})), row.said.map(t => h('p', {}, t))]))),
      h('div', {},
        h('div', {class: 'box'}, h('h2', {}, ad.versions.length > 1 ? 'Results of all versions' : 'Results'),
          view.own[ad.ad] && h('p', {class: 'stands'}, standing({status: view.own[ad.ad]}), view.own[ad.ad].why), resultsOf(ad), view.own[ad.ad] && ruleBox()), runCalendar(ad.ad), firstBox(ad), data.in_order?.[ad.ad] && h('div', {class: 'box'}, inOrder(data.in_order[ad.ad])), metaOfAd(ad.ad),
        h('div', {class: 'box'}, h('h2', {}, 'Words'), h('p', {dir: 'auto'}, h('b', {}, ad.headline || 'No headline yet')), ad.text && h('p', {class: 'post', dir: 'auto'}, ad.text),
          ad.button && h('p', {}, chip(ad.button)), ad.page && h('p', {class: 'muted'}, 'Leads to ', link(toGroup('page', ad.page), ad.page)), ad.cards.length > 0 && h('details', {}, h('summary', {}, 'Headline of each card'), h('ol', {}, ad.cards.map(c => h('li', {dir: 'auto'}, c)))),
          ad.versions.length > 0 && h('details', {}, h('summary', {}, many(ad.versions.length, 'version')), h('ol', {}, ad.versions.map(v => h('li', {dir: 'auto'}, v))))),
        messageEvidence(ad),
        h('div', {class: 'box'}, h('h2', {}, 'Labels'), ad.labels.length ? [
          h('p', {class: 'muted'}, 'Select a tag to see other ads in its group.'),
          h('dl', {class: 'facts left labels'}, ad.labels.map(label).map(row => [...row.children])),
          corrections(ad),
          ad.observation && h('details', {}, h('summary', {}, 'Tag source'),
            h('p', {class: 'muted'}, [ad.revision, ...Object.values(ad.observation)].filter(Boolean).join(' · ')))]
          : h('p', {}, ad.state === 'Not compared' ? 'This ad can’t have labels, because nobody can tell what people saw.' : 'No labels yet. ', ad.state !== 'Not compared' && link('labels', 'See how to add them')))))];
}
function grid(found) {
  const cell = (c, open) => !c ? h('span', {class: 'none'}, open ? 'Not clear' : 'No ad') : [h('b', {}, share(c.share)), h('small', {}, many(c.count, 'ad')), c.knows.map(([name, part]) => h('small', {}, name + (c.knows.length > 1 && part !== null ? ' ' + share(part) : '')))];
  return [h('h2', {}, 'Who gets which answer'), h('p', {class: 'sub'}, 'Your customer questions next to your audiences, with the share of ' + theSpend() + '. ' + (found.rows.some(r => r.cells.some(c => c && c.knows.length)) ? 'The small words say how much the ads expect people to know already.' : '')),
    h('div', {class: 'wrap grid', tabindex: 0, role: 'region', 'aria-label': 'Who gets which answer'}, h('table', {},
      h('thead', {}, h('tr', {}, h('th', {scope: 'col'}, 'Question'), found.columns.map(name => h('th', {scope: 'col'}, name)))),
      h('tbody', {}, found.rows.map(row => h('tr', {}, h('th', {scope: 'row'}, row.name, row.open.length > 0 && h('small', {}, many(row.open.length, 'ad') + ' with no clear audience')), row.cells.map(c => h('td', {class: c ? '' : 'empty'}, cell(c, row.open.length)))))))),
    found.missing > 0 && h('p', {class: 'muted'}, many(found.missing, 'ad') + (found.apart === null ? ' ' : ' with ' + ofSpend(found.apart) + ' ') + (found.missing === 1 ? 'isn’t' : 'aren’t') + ' in this table, because the question or the audience isn’t clear.'),
    view.ads.some(ad => ad.whole.length > 1) && h('p', {class: 'muted'}, 'Each ad counts with its newest version. What earlier versions spent isn’t in these shares.'),
    h('p', {class: 'muted'}, 'An empty box isn’t a mistake. Not every question matters to everyone.')];
}
// Each theme next to each visual format. An empty box next to one that works is an idea.
function byLook({columns, rows, missing, starts, ideas}) {
  const box = c => !c ? h('span', {class: 'none'}, 'No ad') : [pattern(c), h('b', {}, data.counted ? cost(c) : spent(c, true)), h('small', {}, (data.counted ? spent(c, true) + ' · ' : '') + many(howManyAds(c.ads), 'ad')), c.status && h('small', {}, c.status.says.replace(/^[^:]+: /, ''))];
  const made = (about, look, one, how) => ['“', link('ad/' + adOf(one.ad).ad, adOf(one.ad).title), '” ' + how + '. It’s about ' + about + ', made as ' + look + ', and ' + (one.each === null ? 'got no result. ' : 'cost ' + money(one.each) + ' per result. ')];
  const why = ({theme, look, message, seen, against}) => [message && made(theme.name, message.name, message, 'works well'), seen && made(seen.name, look.name, seen, 'works well'),
    against && ['But ', ...(message ? made(against.name, look.name, against, 'costs more') : made(theme.name, against.name, against, 'costs more'))]].filter(Boolean).flat();
  const none = starts ? 'You already have an ad for every mix with what works well, so there is no new idea from it.'
    : Object.values(view.own).some(one => one?.key === 'good') ? 'No ad that works well has a clear theme and look, so there is no idea from it.'
    : view.rule ? 'No ad clearly works well yet. When one does, the empty boxes next to it turn into ideas here.'
    : 'When you count a result, this table also shows what works, and gives you ideas.';
  return [h('h2', {}, 'Which message works with which look?'), h('p', {class: 'sub'}, 'Your themes next to your visual formats' + (data.counted ? ', with what a result cost and the spend.' : ', with the spend.')),
    h('div', {class: 'wrap grid', tabindex: 0, role: 'region', 'aria-label': 'Which message works with which look'}, h('table', {},
      h('thead', {}, h('tr', {}, h('th', {scope: 'col'}, 'Theme'), columns.map(c => h('th', {scope: 'col'}, link(toGroup('visual_format', c.value), c.name))))),
      h('tbody', {}, rows.map(row => h('tr', {}, h('th', {scope: 'row'}, link(toGroup('messaging_theme', row.value), row.name)), row.cells.map(c => h('td', {class: c ? '' : 'empty'}, box(c)))))))),
    missing > 0 && h('p', {class: 'muted'}, many(missing, 'ad') + (missing === 1 ? ' isn’t' : ' aren’t') + ' in this table, because the theme or the format isn’t clear.'),
    ideas.length ? [h('h3', {class: 'over'}, 'Ideas from the empty boxes'), h('ol', {class: 'ideas'}, ideas.map(idea => h('li', {}, h('b', {}, idea.theme.name + ' as ' + idea.look.name), h('p', {}, why(idea))))),
      h('p', {class: 'muted'}, 'Each one keeps the message or the look of an ad that works well and changes the other. That’s a reason to try it, not a promise. One ad alone can’t show why it worked.')]
      : h('p', {class: 'muted'}, none)];
}
// Ads with the same headline or post text, whatever picture they have.
function sameWords() {
  const where = names => [...new Set(names.map(name => '“' + adOf(name).title + '”'))].join(', ');
  const differ = r => r.differ.length > 0 && h('p', {class: 'muted', dir: 'auto'}, 'Not the same in each ad: ' + r.differ.slice(0, 3).map(([said, names]) => said + ' in ' + where(names)).join('; ') + (r.differ.length > 3 ? '; and ' + (r.differ.length - 3) + ' more' : '') + '.');
  const row = r => [[h('span', {dir: 'auto'}, r.text.length > 140 ? r.text.slice(0, 139).trimEnd() + '…' : r.text), ownAnswers(r), differ(r), strip(r.ads)], ...(view.rule ? [pattern(r)] : []), howManyAds(r.ads), ...columns(r).map(([, v]) => v)];
  const heads = ['Words', ...(view.rule ? ['Status'] : []), 'Ads', ...columns(view.total).map(([k]) => k)];
  const {headline, text} = view.words;
  return [h('h2', {}, 'The same words in several ads'), h('p', {class: 'sub'}, 'Ads that share a headline or a post text, or say nearly the same, counted as one. One word can change an offer, so a row names the words that differ.'),
    headline.length > 0 && [h('h3', {class: 'over'}, 'Same headline'), table('Same headline', heads, headline.map(row))],
    text.length > 0 && [h('h3', {class: 'over'}, 'Same post text'), table('Same post text', heads, text.map(row))],
    !headline.length && !text.length && h('p', {}, 'No two ads share their words.')];
}
const inPlaces = places => h('p', {}, 'They ran in ' + places.slice(0, -1).join(', ') + ' and ' + places.at(-1) + '. The same ad in two places is no repeat, unless the same people see both.');
// The six questions about a new ad. The answer comes from a reading, not from labels.
const KINDS = {close_variation: 'gap', message_variation: '', visual_refresh: '', distinct_concept: 'good'};
function sixAnswers(one) {
  const like = one.like.map(row => [row.draft ? h('b', {dir: 'auto'}, row.title) : h('a', {href: '#ad/' + adOf(row.ad).ad, dir: 'auto'}, row.title), ' · ' + row.says]);
  const list = rows => rows.length === 1 ? rows[0] : h('ul', {}, rows.map(row => h('li', {dir: 'auto'}, row)));
  return h('div', {class: 'six'},
    h('p', {class: 'muted'}, 'Is it really different?'),
    h('h2', {}, chip(one.title, KINDS[one.kind] ?? 'off')), h('p', {}, h('b', {}, one.says), one.basis && ' ' + one.basis),
    facts([['What it’s like', like.length ? list(like) : one.kind ? 'None of the ads that were read.' : 'Not known yet.'],
      one.why.length > 0 && ['Why', list(one.why)],
      one.unseen.length > 0 && ['Not seen or heard', list(one.unseen)],
      one.change && ['What to change', one.change], one.keep && ['What to keep', one.keep],
      [one.kind ? 'Your next test' : 'What to do next', h('b', {dir: 'auto'}, one.test)],
      one.todo && ['Still to check', one.todo]].filter(Boolean), true),
    h('p', {class: 'muted'}, [one.read, one.looked].filter(Boolean).join(' ')));
}
// The cards or the first seconds, one by one. The kit writes every sentence.
function inOrder(one) {
  return h('div', {class: 'order'}, h('h2', {}, one.title), one.on && h('p', {class: 'muted'}, 'An assistant looked at this on ' + day(one.on) + '. Nobody checked what it saw.'),
    one.steps.length > 0 && h('ol', {class: one.steps.some(step => step.says) ? '' : 'bare'}, one.steps.map(step => h('li', {}, step.pic && h('img', {src: data.pics[step.pic], alt: 'Picture of ' + step.name.toLowerCase()}), h('b', {}, step.name),
      step.says && h('p', {dir: 'auto'}, step.says), step.seen && step.seen !== step.says && h('p', {class: 'muted', dir: 'auto'}, step.seen)))),
    facts(one.rows.map(([name, text]) => [name, h('span', {dir: 'auto'}, text)]), true),
    one.next && h('p', {dir: 'auto'}, h('b', {}, 'Assistant suggestion for your next test: '), one.next),
    one.notes.map(text => h('p', {class: 'muted'}, text)));
}
function amongDrafts(all) {
  return h('div', {class: 'box'}, h('h2', {}, 'Your new ads next to each other'),
    h('p', {}, all.read < all.pairs ? 'Clear so far: ' + all.read + ' of ' + many(all.pairs, 'pair') + '. So nobody can say yet how many ideas these ' + all.ads + ' ads are.'
      : 'All ' + many(all.pairs, 'pair') + (all.pairs === 1 ? ' was' : ' were') + ' read. These ' + all.ads + ' ads are ' + many(all.groups, 'idea') + ', if you count close variations as one.'),
    all.rows.length > 0 && facts(all.rows.map(row => [row.ads.join(' and '), row.says]), true));
}
function openingReview(record) {
  const d=record.diversity, whole=record.reading;
  const names=record.left+' / '+record.right;
  const cue=(side) => {
    const x=d.evidence?.[side];
    if(!x)return null;
    return [record[side], [x.detail || 'Detail missing', x.gain || (d.silent?.includes(side) ? 'Shows no promise by itself' : 'Gain missing'), x.end_ms && '0 to '+x.end_ms+' ms'].filter(Boolean).join(' · ')];
  };
  // Somebody read both whole ads, and nobody the two openings by themselves.
  if (record.opened === false && record.full) {
    const said = {same: 'The same', different: 'Different', unclear: 'Not clear'};
    return h('details', {class:'pair'},
      h('summary', {}, (whole.kind || whole.clash ? whole.title : 'Read, still open')+' · '+names+' · '+record.market),
      h('p',{}, whole.says+' '+whole.basis),
      record.full.why && h('p', {dir: 'auto'}, record.full.why),
      facts([['What the whole ads promise',said[record.full.promise] || 'Not clear'],['How the whole ads look',said[record.full.template] || 'Not clear']],true));
  }
  return h('details', {class:'pair'},
    h('summary', {}, (whole.kind || whole.clash ? whole.title : d.title)+' · '+names+' · '+record.market+' · '+record.sound),
    h('p',{}, d.overall_diversity && !whole.clash ? d.summary+' '+d.next : whole.says+' '+whole.basis),
    record.full?.why && h('p', {dir: 'auto'}, record.full.why),
    facts([['Look',d.visual_diversity], ['Leading promise',d.semantic_diversity.opening_promise],
      ['Full message',d.semantic_diversity.full_message],cue('left'),cue('right')].filter(Boolean),true),
    ...[...(whole.kind ? [] : d.blockers),...d.quality_checks].map(t=>h('p',{class:'muted'},t)),
    h('p',{class:'muted'},'Opening interpretation only. '+d.test_reason));
}
function variety() {
  const look = view.variety, titles = axis => pages.get(axis).title;
  const pairs = data.opening_comparisons || [], whole_ = pair => pair.opened === false && pair.full;
  const openings = pairs.filter(pair => !whole_(pair)), wholes = pairs.filter(whole_);
  const same = look.alike.filter(f => f.ads.length > 1), here = new Set(view.ads.map(ad => ad.runs.at(-1).name));
  const begin = (data.starts || []).filter(pair => pair.ads.every(name => here.has(name)));
  const number = (k, v, more) => h('dl', {class: 'stats one'}, h('div', {}, h('dt', {}, k), h('dd', {}, v, more && h('small', {}, more))));
  return [h('h1', {}, 'Variety check'), h('p', {class: 'sub'}, 'Many ads can still be one idea. This page checks two things apart: if your ads look different, and if they say something different.'), bar,
    openings.length > 0 && [h('h2',{},'Reviewed openings'),
      h('p',{class:'muted'},'Current saved comparisons in this workspace, across all dates. A similar opening can have a different story later.'),
      ...openings.map(openingReview)],
    wholes.length > 0 && [h('h2',{},'Ads that somebody compared as a whole'),
      h('p',{class:'muted'},'Current saved comparisons in this workspace, across all dates. Nobody compared how these start.'),
      ...wholes.map(openingReview)],
    h('h2', {}, 'Do they look different?'),
    number('Different first pictures', whole(look.pictures) + ' in ' + many(look.ads, 'ad'), look.no_picture ? look.no_picture + ' not checked' : ''),
    same.length ? same.map(f => h('div', {class: 'box'}, h('h3', {}, many(f.ads.length, 'ad') + ' share nearly the same first picture'), h('p', {class: 'muted'}, start(ofSpend(f.share))), f.places.length > 0 && inPlaces(f.places), strip(f.ads)))
      : h('p', {}, begin.length ? 'No two ads share nearly the same first picture by their files. But look at these videos.' : 'No two ads share nearly the same first picture.'),
    begin.map(pair => h('div', {class: 'box'}, h('h3', {}, '2 videos start with the same pictures'), h('p', {class: 'muted'}, pair.says), strip(pair.ads))),
    look.reused.map(f => h('div', {class: 'box'}, h('h3', {}, many(f.ads.length, 'ad') + ' share ' + (f.pictures === 1 ? 'a picture' : f.pictures + ' pictures') + ' in their cards'), h('p', {class: 'muted'}, 'They start with different pictures, so the number above counts them apart.'), strip(f.ads))),
    look.edges.length > 0 && h('p', {}, 'Close, but not in one group: ', look.edges.map(pair => pair.map(name => adOf(name).title).join(' and ')).join('; ') + '. One of the two looks more like another ad, or it’s a card. See for yourself if they’re one picture. If more ads have the same picture, only one is named.'),
    h('p', {class: 'muted'}, 'The number counts the first picture of each ad. Two ads are in one group only if each picture in it is near all the others. A plain picture, such as one flat color, is only the same if the file is. ' + (inView().some(ad => ad.kind === 'Video') ? 'The same goes for a video. If two videos have stills and start the same way, they are named here too. ' : '') + 'Ads Manager can show a Creative diversity label of its own, for the pictures in one ad set. ', link('meta', 'See what Meta says')),
    h('h2', {}, 'Do they say something different?'),
    number('Question and audience groups', look.messages ? whole(look.messages) + ' in ' + many(look.ads - look.message_unknown, 'ad') : '–', look.message_unknown ? look.message_unknown + ' not clear or not labelled, so one of them may say the same' : ''),
    h('p', {class: 'muted'}, 'These groups share a customer question and audience. Ads in one group can still make different promises. Open Check a new ad to compare specific offers, proof and execution.'),
    look.same_message.length ? look.same_message.map(f => h('div', {class: 'box'}, h('h3', {}, f.says[0]), h('p', {class: 'muted'}, 'For ' + f.says[1] + ' · ' + many(f.ads.length, 'ad') + ' · ' + ofSpend(f.share)), f.places.length > 0 && inPlaces(f.places), strip(f.ads)))
      : h('p', {}, labelled() ? 'Each labelled ad has a different combination of question and audience.' : ['Label your ads to see this. ', link('labels', 'See how')]),
    look.grid && grid(look.grid), view.looks.rows.length > 0 && byLook(view.looks),
    Object.keys(data.open).length > 0 && [h('h2', {}, 'No ad for this yet'), look.message_unknown > 0 && h('p', {class: 'muted'}, 'Only ads with clear labels count here.'), h('div', {class: 'box'}, facts(Object.entries(data.open).map(([axis, names]) => [titles(axis), names.join(' · ')]), true)),
      labelled() && h('p', {class: 'muted'}, 'Every page under “What they say” and “How they look” has a list of what you haven’t tried.')],
    h('div', {class: 'box'}, h('h2', {}, 'Why this matters'),
      h('p', {}, 'Meta first picks which ads could fit a person, and then ranks them. Ads that are really different give it more to pick from. Small edits of one ad give people the same thing to see.'),
      h('p', {class: 'muted'}, 'This isn’t a score from Meta. Your labels never go to Meta. ', h('a', {href: data.docs + 'andromeda.md'}, 'Read what Meta says'))),
    h('p', {}, link('new', 'Check a new ad before you publish it →')),
    h('p', {}, link('briefs', 'Turn this into briefs →'))];
}
// What Meta itself says. Every sentence comes from signals_view.py, as in ask-ads meta.
const metaValue = s => [s.text && h('b', {dir: 'auto'}, s.text), s.note && h('small', {}, s.note),
  s.lines.length > 0 && h('ul', {class: 'given'}, s.lines.map(line => h('li', {dir: 'auto'}, line.name && h('span', {class: 'muted'}, line.name + ': '),
    line.ad && ads.has(line.ad) ? link('ad/' + line.ad, ads.get(line.ad).title) : line.text))),
  s.more > 0 && h('small', {}, 'and ' + many(s.more, 'more line') + ' in the saved file')];
const metaSignals = part => [part.signals.length > 0 && h('dl', {class: 'meta'}, part.signals.map(s => h('div', {}, h('dt', {}, s.title),
    h('dd', {}, s.before ? [chip(s.name, 'off'), h('small', {}, s.before.said), metaValue(s.before)] : [metaValue(s), s.state === 'zero' && h('small', {}, s.why)],
      h('small', {}, s.when + ' · ' + s.source + ' · ' + s.version))))),
  part.none && h('p', {class: 'muted'}, (part.signals.length ? 'Not given here. ' : '') + part.none + '.')];
const metaOld = () => data.meta.old && h('p', {class: 'note'}, data.meta.old + ' ', 'Ask again before you go by them.');
function metaSet(set, level = 'h2') {
  return h('div', {class: 'box', id: set.key}, h(level, {dir: 'auto'}, set.name), h('p', {class: 'muted', dir: 'auto'}, ['Ad set', set.campaign, many(set.ads.length, 'loaded ad'), set.others && many(set.others, 'other ad')].filter(Boolean).join(' · ')),
    h('div', {class: 'grid2'}, h('div', {}, h('h3', {}, 'Meta says about the ad set'), metaSignals(set)),
      h('div', {}, h('h3', {}, 'The kit sees in your loaded ads'), set.kit.said.map(text => h('p', {}, text)))),
    set.together.length > 0 && h('ul', {}, set.together.map(text => h('li', {}, text))), strip(set.ads));
}
const metaTired = row => facts([['Meta', row.meta], ['The kit', row.kit], ['Together', row.together]], true);
function metaPage(key) {
  const meta = data.meta, top = [h('h1', {}, 'What Meta says'), h('p', {class: 'sub'}, 'Meta’s own signals about variety and fatigue, next to what the kit sees. They are extra. No status, group or brief in the kit uses them.')];
  const ask = [h('p', {}, 'Say “Ask Meta about my ads” to your assistant. It needs your own Meta API access and only reads. It runs this command:'), h('code', {}, data.commands.meta), h('p', {}, h('a', {href: data.docs + 'meta-signals.md'}, 'Read what these signals say, and what they don’t'))];
  if (meta.state !== 'asked') return [...top, h('div', {class: 'box'}, h('p', {}, h('b', {}, meta.say)), ask)];
  if (key) {
    const one = meta.sets.find(set => set.key === key);
    return one ? [h('p', {class: 'crumb'}, link('meta', '← What Meta says')), ...top, metaOld(), metaSet(one)] : missing();
  }
  return [...top, h('p', {}, h('b', {}, meta.say)), h('p', {class: 'muted', dir: 'auto'}, [meta.account, 'For ' + meta.when, 'Read on ' + meta.read, 'Meta API ' + meta.version].filter(Boolean).join(' · ')), data.example && h('p', {class: 'note'}, 'These signals are made up, like the studio. Meta publishes no example of them.'), metaOld(),
    h('h2', {}, 'Variety'), meta.sets.length ? meta.sets.map(set => metaSet(set, 'h3')) : h('p', {}, 'None of your loaded ads ran in these days.'),
    h('h2', {}, 'Fatigue'), h('p', {class: 'sub'}, 'Two separate facts for each ad: if Meta lists it, and if its cost changed. One doesn’t explain the other.'),
    meta.tired.length ? meta.tired.map(row => h('div', {class: 'box'}, h('h3', {dir: 'auto'}, link('ad/' + row.ad, ads.get(row.ad).title)), metaTired(row))) : h('p', {}, 'Meta lists none of your loaded ads here, and the kit sees no clear rise in a cost.'),
    (meta.whole.signals.length > 0) && [h('h2', {}, 'The whole ad account'), h('div', {class: 'box'}, metaSignals(meta.whole))],
    h('h2', {}, 'Why the two can differ'), h('div', {class: 'box'}, h('ul', {}, meta.difference.map(text => h('li', {}, text))), h('p', {class: 'muted'}, 'Only ads that ran have these signals. A draft has none, and the kit makes none up.')),
    h('h2', {}, 'What the kit asked'), h('details', {class: 'box'}, h('summary', {}, meta.asked.filter(row => row.state === 'given').length + ' of ' + many(meta.asked.length, 'question') + ' got an answer'), h('dl', {class: 'meta'}, meta.asked.map(row => h('div', {}, h('dt', {}, row.title + ' · ' + row.level), h('dd', {}, chip(row.name, row.state === 'given' ? 'good' : 'off'), h('small', {}, row.why), h('small', {}, row.source)))))),
    h('div', {class: 'box'}, h('h2', {}, 'Ask again'), ask)];
}
// An ad shows its own signals. What Meta says about its ad set stays a word about the set.
function metaOfAd(name) {
  const meta = data.meta, row = meta.state === 'asked' && meta.ads[name];
  if (!row) return null;
  const set = meta.sets.find(one => one.key === row.set), tired = meta.tired.find(one => one.ad === name);
  return h('div', {class: 'box'}, h('h2', {}, 'What Meta says'), meta.old && h('p', {class: 'note'}, meta.old),
    row.signals.length ? metaSignals(row) : h('p', {}, 'Meta gave no signal about this ad itself.'), tired && metaTired(tired),
    h('p', {}, 'This ad is in the ad set ', link('meta/' + set.key, h('bdi', {}, set.name)), set.rated ? ', and Meta rates the variety of that set. The rating is about the set, not about this ad.' : '. Meta gave no diversity rating for that set.'),
    h('p', {class: 'muted'}, 'For ' + meta.when + ' · Read on ' + meta.read));
}
// desk.js fills this in when My ads is open with a place to drop a new ad.
let desk = null;
// One new ad with its answer, next to the ads that come closest.
const SAME = {same: ['Same', 'gap'], near: ['Nearly the same', 'gap'], new: ['Different', 'good'], unknown: ['Not known', 'off']};
const LOOKS = {'Another picture': '', 'Not compared': 'off'}, RUNS = {'Running': 'good', 'Not running': 'off'};
function pairPanel(pair, index) {
  const details = pair.rows.flatMap(row => [
    row.reference.length && [row.about + ' · reference', row.reference.join(' / ')],
    row.draft.length && [row.about + ' · draft', row.draft.join(' / ')]
  ]).filter(Boolean);
  const topics = {need: 'Question', benefit: 'Benefit', angle: 'Angle', messaging_theme: 'Theme', hook_tactic: 'Opening', headline_tactic: 'Headline'};
  const labels = Object.entries(topics).filter(([key]) => {
    const {reference, draft} = pair.context[key];
    return reference || draft;
  }).map(([key, name]) => {
    const {reference, draft} = pair.context[key];
    return [name, reference === draft ? draft : (reference || 'Unknown') + ' → ' + (draft || 'Unknown')];
  });
  const name = [pair.title, pair.title !== pair.ad && pair.ad, pair.scope].filter(Boolean).join(' · ');
  const body = [
    h('p', {dir: 'auto'}, h('b', {}, pair.summary)),
    facts(pair.rows.map(row => [row.about, row.says]), true),
    h('details', {}, h('summary', {}, 'Compare labels and evidence'),
      h('p', {class: 'muted'}, 'Reference → your draft'),
      labels.length > 0 && facts(labels, true),
      pair.changes.length > 0 && h('p', {}, 'Visible changes · ', pair.changes.join(', ')),
      details.length > 0 && facts(details, true))
  ];
  return index
    ? h('details', {class: 'pair'}, h('summary', {dir: 'auto'}, 'Compare with ' + name), body)
    : h('div', {class: 'pair'}, h('p', {class: 'muted', dir:'auto'}, 'Compared with ' + name), body);
}
// What the words of a draft promise. claims.py finds it, and nothing is decided here.
const claimRow = row => h('li', {dir: 'auto'}, chip(row.says ?? 'Look', {covered: 'good', source: 'lead'}[row.state] ?? 'gap'), h('b', {}, row.about + (row.words ? ': “' + row.words + '”' : '')),
  h('p', {}, row.why), row.sentence && h('p', {class: 'muted'}, 'In the ' + (row.where ?? 'ad') + ': ' + row.sentence));
function claimBox(found) {
  if (!found) return null;
  const rows = [...found.rows, ...found.look];
  return h('section', {class: 'claims'}, h('h3', {}, 'Offers and claims'), found.say && h('p', {}, found.say), found.add && h('p', {}, found.add),
    rows.length > 0 && h('ul', {}, rows.map(claimRow)), found.more > 0 && h('p', {class: 'muted'}, 'And ' + found.more + ' more.'), h('p', {class: 'muted'}, found.read));
}
function freshAd(ad) {
  const near = ad.closest.map(row => h('a', {class: 'card', href: '#ad/' + adOf(row.ad).ad}, art([row.ad]), h('div', {class: 'in'},
    h('h4', {dir: 'auto'}, row.title), h('p', {}, row.read && chip(row.read, ['Distinct concept', 'Read, still open'].includes(row.read) ? '' : 'gap'), !(row.read && row.looks === 'Not compared') && chip(row.looks, LOOKS[row.looks] ?? 'gap'), (!row.read || row.read === 'Comes close' && row.says !== 'Not compared') && chip(row.says, /^(The same (question, audience and reason|words)|Nearly the same words)$/.test(row.says) ? 'gap' : LOOKS[row.says] ?? ''), RUNS[row.running] && chip(row.running, RUNS[row.running])),
    facts([['Spend', spent(row)], data.counted && [data.counted, count(row)], data.counted && ['Cost per result', cost(row)]].filter(Boolean)),
    row.status && h('p', {}, standing(row)))));
  const open = Object.entries(ad.open);
  const draftNotes = [ad.twin, ad.picture_reuse].filter(Boolean);
  return h('article', {class: 'box', id: 'card-' + ad.id}, desk && desk.next(ad), h('div', {class: 'fresh'},
    h('div', {class: 'art one'}, ad.pic ? h('img', {src: data.pics[ad.pic], alt: 'Your new ad'}) : h('span', {}, ad.art)),
    h('div', {}, h('p', {class: 'muted'}, ad.id + (ad.name ? ' · ' + ad.name : '')),
      ad.headline && h('p', {dir: 'auto'}, h('b', {}, ad.headline)),
      ad.catalog && h('p', {class: 'note'}, ad.catalog),
      ad.different && sixAnswers(ad.different),
      ad.in_order && inOrder(ad.in_order),
      draftNotes.map(note => [h('h2', {}, chip(note.says, 'gap')), h('p', {}, note.why)]),
      // Once somebody read the ad, the answer above counts. The first look is only how it got there.
      h(ad.different?.kind ? 'details' : 'div', {class: 'first'},
      ad.different?.kind ? h('summary', {}, 'The first look, by files and labels only')
        : (draftNotes.length > 0 || ad.different) && h('p', {class: 'muted'}, (draftNotes.length ? 'Next to your uploaded ads' : 'A first look') + (ad.different ? ', by files and labels only:' : ':')),
      h(draftNotes.length ? 'h3' : 'h2', {}, chip(ad.loaded_title ?? ad.title, ad.kind)),
      ...(ad.opening_comparisons || []).map(openingReview),
      (ad.comparisons || []).map(pairPanel),
      ad.waits && h('p', {}, ad.waits), ad.message && h('p', {class: 'note'}, ad.message),
      h('details', {class: 'reason', open: !ad.comparisons?.length},
        h('summary', {}, 'How the comparison works'),
      h('p', {}, ad.because), h('p', {}, ad.means),
      ad.decision && [h('p', {class: 'muted', dir: 'auto'}, 'Next to ' + ad.decision.beside + ':'), facts(ad.decision.checks.map(({about, says, state}) => [about, [says + ' ', SAME[state] && chip(...SAME[state])]]), true), ad.decision.next && h('p', {}, h('b', {}, 'Next: '), ad.decision.next)],
       ad.last && h('p', {class: 'note'}, 'Your last check, on ' + day(ad.last.on) + ', said: ' + ad.last.title + '.'),
      ad.facts.length > 0 && [ad.beside && h('p', {class: 'muted', dir: 'auto'}, 'What the labels say, next to “' + ad.beside + '”:'), facts(ad.facts.map(([name, value, state]) => [name, [value + ' ', SAME[state] && chip(...SAME[state])]]), true)],
      ad.notes.map(text => h('p', {class: 'note'}, text))
      )))),
    claimBox(ad.claims),
    near.length > 0 && [h('h3', {}, near.length === 1 ? 'The closest ad' : 'The closest ads'), h('div', {class: 'cards'}, near), ad.more > 0 && h('p', {class: 'muted'}, 'And ' + many(ad.more, 'more ad') + ' like these.')],
    open.length > 0 && [h('h3', {}, 'For a new idea, none of your ads with clear labels has this yet'), facts(open.map(([axis, names]) => [pages.get(axis).title, names.join(' · ')]), true)],
    h('p', {class: 'muted'}, 'From ' + day(ad.on) + ', next to your ' + many(ad.compared.loaded, 'uploaded ad') + (ad.compared.place && ad.compared.elsewhere ? ' in ' + ad.compared.place + ', and ' + ad.compared.elsewhere + ' elsewhere' : '') + '. Nobody checked if the same people see both ads. Ads that don’t run now count too. The answer is new each time you load your ads.'));
}
function fresh() {
  const rows = data.fresh;
  return [h('h1', {}, 'Check a new ad'), h('p', {class: 'sub'}, 'Before you publish: is it really different from the ads you already have? The kit compares the picture, the words and what the ad says.'),
    desk ? desk.form : h('p', {class: 'muted'}, 'To drop the picture on this page, say “Open My ads to drop a new ad” to your assistant. Or drop it into the chat.'),
    !desk && !rows.length && h('div', {class: 'box'}, h('h2', {}, 'No new ad yet'), h('p', {}, 'Say “Check my new ad” to your assistant, and give it the picture, the headline and the post text. It starts with this command:'), h('code', {}, data.commands.check)),
    data.fresh_pairs?.ads > 1 && amongDrafts(data.fresh_pairs),
    rows.map(freshAd),
    h('div', {class: 'box'}, h('h2', {}, 'What the answers mean'),
      facts([['Close variation', 'People see nearly the same, and it promises the same.'], ['Message variation', 'The look is one you have, and it gives another reason to care.'], ['Visual refresh', 'The promise is one you have, in a new look.'], ['Distinct concept', 'The first impression and the promise are both new next to the ads that were read.'], ['Insufficient evidence', 'Nobody read it next to your closest ads yet, or the reading left it open.']], true),
      h('details', {}, h('summary', {}, 'Words of the first look'), h('p', {class: 'muted'}, 'It finds the ads to read and doesn’t decide.'),
      facts([['Check “20%” here and “$20” there', 'The words are nearly the same, and these differ. It can be another offer or a mistake. Read both ads before you combine them or drop one.'], ['The labels disagree', 'The words are nearly the same, but their labels aren’t. The kit shows both and doesn’t choose.'], ['Same picture, other words', 'The question, the audience and the reason match. The kit didn’t check if both ads promise the same.'], ['Almost the same ad', 'The picture and the words are in one ad you have.'], ['The same idea again', 'The message is the same, and it looks alike or is made the same way.'], ['New look, same message', 'You say it in another way.'], ['The same message', 'It says the same. The kit can’t tell if it looks new, and the answer says why.'], ['The same question', 'An ad answers this question too. If it’s the same idea isn’t clear, because labels are missing.'], ['New message, same look', 'You use a look you have for something else.'], ['A test of the headline', 'You said what you test, and only that differs from an ad you have.'], ['New mix', 'You have the look and the message, but in two ads.'], ['New idea', 'Every ad of yours was checked, and none looks like it or says this.'], ['No match in 10 of 12 ads', 'No ad that could be checked says this. The others need clearer labels first.'], ['Not clear yet', 'The new ad doesn’t show which question it answers, or fewer than half of your ads could be checked and none of them says or asks the same.']], true)),
      h('p', {}, 'A shared audience or a different angle alone cannot settle whether two ads make the same promise. Check the comparison for each reference. Close wording can still hide different terms.'),
      h('p', {}, 'Of two videos, the kit only knows the same file. If it made stills of the first seconds, it also names videos that start with the same pictures. Stills don’t show movement, cuts or sound, so watch both.'),
      h('p', {class: 'muted'}, 'This compares your own ads by their files and labels, so it’s a first look and no proof that a promise is new or the same. It isn’t a score from Meta. Meta says that ads should really differ, but not how it decides that two ads are alike. So nobody can promise how Meta will see yours. ', h('a', {href: data.docs + 'andromeda.md'}, 'Read what Meta says'))),
    !desk && rows.length > 0 && h('p', {}, 'To check another one, say “Check my new ad” to your assistant.')];
}
// Only for the person who works here. Sharing a brief is on hold, so nothing on this page
// saves or copies one.
const GIVEN = {headline: 'Headline', text: 'Post text', button: 'Button', offer: 'Offer', proof: 'Proof', change: 'What changes', keep: 'What stays', next: 'Next', title: 'Title', message: 'Message', show: 'What people see', question: 'Question', audience: 'For', check: 'Check'};
function approvedHere({given, pictures, left}) {
  const said = Object.entries(given).map(([key, text]) => [GIVEN[key] ?? key, [text].flat().join(' · ')]);
  return h('div', {class: 'give'}, h('h3', {}, 'What you approved so far'),
    said.length ? facts(said, true) : h('p', {}, 'Nothing yet. Tell your assistant what you approve, such as “The offer is a gift card for $45”. It saves that with this command:'),
    !said.length && h('code', {}, data.commands.approve),
    pictures.length > 0 && h('div', {class: 'strip'}, pictures.map(row => h('img', {src: row.pic, alt: 'Approved picture of ' + row.ad}))),
    left.map(text => h('p', {class: 'note'}, text)),
    h('p', {class: 'muted'}, 'This stays on your computer. Sharing a brief with a designer is on hold, because a brief can hold words about your account. Tell them in your own words what to make, and don’t send this page or a brief you saved earlier.'));
}
// What a test showed. Only “Worked” and “Missed” are lessons, and both only for one ad.
const TESTED = {worked: ['Worked', 'good'], missed: ['Missed', 'gap'], unclear: ['Not clear', 'off'], check: ['Check again', 'gap'], withdrawn: ['Withdrawn', 'off'], waiting: ['No result yet', 'off'], unreadable: ['Can’t be read', 'gap']};
const briefNamed = id => data.briefs.find(b => b.id === id);
const briefTitle = id => '“' + (briefNamed(id)?.title ?? id) + '” (' + id + ')';
function testResult(b) {
  const t = b.tested, seen = t.observed;
  if (t.state === 'waiting') return [chip(...TESTED.waiting), h('p', {}, 'Did an ad run for this brief? Tell your assistant which one, such as “ad-003 came from ' + b.id + '”. The kit picks the days itself: from the first full day until there is enough to judge.')];
  if (t.state === 'unreadable') return [chip(...TESTED.unreadable), h('p', {}, 'The saved results are incomplete. Ask your assistant “What happened to ' + b.id + '?”.')];
  return [h('p', {}, chip(...TESTED[t.state]), t.why),
    facts([['Ad', h('a', {href: '#ad/' + encodeURIComponent(t.ad.replace(/-v\d+$/, ''))}, t.ad)], ['Days', span(...t.period)],
      seen && ['Cost per result', seen.cost_per_result === null ? 'No result came' : t.currency + ' ' + seen.cost_per_result], seen && ['From', t.currency + ' ' + seen.spend + ' and ' + many(seen.results, 'result')],
      (seen?.paused || []).length > 0 && ['Paused', seen.paused.map(day).join(', ') + '. The export has other ads on these days and not this one'],
      ['The goal was', t.currency + ' ' + t.good + ' or less. ' + t.currency + ' ' + t.weak + ' or more was not good'], ['A result is', t.counted], t.checked && ['Last checked', 'With numbers from ' + day(t.checked)]].filter(Boolean), true),
    t.against.length > 0 && h('p', {class: 'note'}, 'Another test for the same question, audience and reason ended the other way: ' + t.against.map(briefTitle).join(', ') + '. Keep both in mind. One ad can’t settle it.')];
}
const usedTest = use => h('li', {}, h('b', {}, briefTitle(use.brief)), ' ' + use.said.toLowerCase() + '. ' + use.why + ' ', !use.still && chip('Now: ' + use.now, 'gap'),
  (use.because || !use.still) && h('span', {class: 'muted'}, (use.because || '') + (use.still ? '' : ' So this reason no longer holds. Read the brief again before you use it.')));
function learned() {
  const rows = data.briefs.filter(b => b.tested && b.tested.state !== 'waiting'), open = data.briefs.filter(b => b.tested?.state === 'waiting');
  const card = b => h('article', {class: 'box'}, h('h3', {}, b.title), h('p', {}, h('b', {}, b.message)), h('p', {class: 'muted'}, [b.names.question, b.names.audience, b.names.angle, b.names.hook].join(' · ')), testResult(b),
    b.tested.used_by?.length > 0 && h('p', {}, 'Used in ' + b.tested.used_by.map(briefTitle).join(', ') + '.'), h('p', {class: 'muted'}, 'From ' + b.id + '.'));
  const group = (title, said, states) => { const some = rows.filter(b => states.includes(b.tested.state)); return some.length > 0 && [h('h2', {}, title), h('p', {class: 'sub'}, said), some.map(card)]; };
  return [h('h1', {}, 'What you learned'), h('p', {class: 'sub'}, 'Each card is one brief, the ad that ran for it and what came of it. Your next briefs can build on these.'),
    !rows.length && h('div', {class: 'box'}, h('h2', {}, 'No test has a result yet'), h('ol', {}, ['Choose a brief that is judged by cost per result.', 'Run an ad for it, and load your results as usual.', 'Tell your assistant which ad it was. It shows you the numbers before it saves them.'].map(text => h('li', {}, text)))),
    group('Worked', 'The cost met the goal, and luck alone would hardly do that.', ['worked']),
    group('Missed', 'It cost clearly too much. That is about this ad, and not yet about the idea.', ['missed']),
    group('Not clear', 'Neither good nor bad for sure. These are no lessons, so don’t repeat or avoid an idea because of them.', ['unclear']),
    group('No longer counts', 'The numbers changed or somebody took the result back. Briefs that used one of these say so.', ['check', 'withdrawn', 'unreadable']),
    open.length > 0 && h('div', {class: 'box'}, h('h2', {}, 'Still open'), h('ul', {}, open.map(b => h('li', {}, b.title + ' (' + b.id + ')')))),
    h('p', {class: 'muted'}, 'A result says how one ad did, in one place and at one time. It doesn’t say why. Your assistant reads these cards from the kit each time. It shouldn’t keep its own copy, because a result can change.')];
}
const RELATED = {variation: 'Same labels as another one', angle_variation: 'Angle variation', new_reason: 'New reason to care', new_look: 'New look for a reason you know'};
function briefs() {
  const rows = data.briefs, STATE = {chosen: ['Chosen', 'good'], suggested: ['Suggested', ''], dropped: ['Dropped', 'off']};
  const one = b => h('article', {class: 'box' + (b.status === 'dropped' ? ' off' : '')},
    h('p', {}, chip(...STATE[b.status]), b.names.evidence && chip(b.names.evidence, b.evidence === 'own_result' ? 'good' : ''), chip(RELATED[b.kind]), h('span', {class: 'muted'}, b.id)),
    h('h2', {}, b.title), h('p', {}, h('b', {}, b.message)),
    (b.changes || b.keeps) && facts([b.changes && ['What changes', b.changes], b.keeps && ['What stays', b.keeps]].filter(Boolean), true),
    (b.beside || []).length > 0 && h('p', {class: 'note', dir: 'auto'}, 'It has the same labels as ' + b.beside.join(', ') + '. Labels only sort ads. Read both to see if the promise or the opening is really another one.'),
    h('div', {class: 'grid2'}, h('div', {}, h('h3', {}, 'What people see'), h('p', {}, b.show), h('h3', {}, 'Why this one'), h('p', {}, b.why), b.finish && b.finish.works && h('p', {}, h('b', {}, b.finish.evidence_v1?.selected.kind === 'group' ? 'It builds on a group: ' : 'Works well: '), b.finish.works), strip(b.based_on),
        b.looked_at && b.looked_at.clear < b.looked_at.ads && h('p', {class: 'muted'}, b.looked_at.clear + ' of ' + many(b.looked_at.ads, 'ad') + ' had clear labels when this was written. The others may do it already.')),
      h('div', {}, facts([['Question', b.names.question], ['For', b.names.audience], b.names.knows && ['They are', b.names.knows], ['Theme', b.names.theme], ['Reason', b.names.angle], ['Hook', b.names.hook], ['Picture', b.names.picture_type + ', ' + b.names.visual_format.toLowerCase()], ['Format', b.names.format]].filter(Boolean), true),
        b.check.length > 0 && [h('h3', {}, 'Check before you make it'), h('ul', {}, b.check.map(t => h('li', {}, t)))])),
    b.finish && h('div', {class: 'finish'}, h('h3', {}, 'How to judge it'),
      facts([['Look at', b.finish.measure], ['When', b.finish.after], ['Good', b.finish.good], b.finish.weak && ['Not good', b.finish.weak], b.finish.clear && ['Clear or luck', b.finish.clear], b.finish.between && ['In between', b.finish.between], b.finish.cost && ['Also check the cost', b.finish.cost], b.finish.result && (b.judge_by === 'result' || b.finish.cost) && ['A result is', b.finish.result], ['If it fails', b.if_it_fails]].filter(Boolean), true),
      b.finish.other && h('p', {class: 'note'}, b.finish.other),
      b.finish.since && h('div', {class: 'note'}, b.finish.since.map(text => h('p', {}, text)), b.finish.renew && h('p', {}, 'Has the ad not run yet? Then you can take the numbers of today, and the first line stays below: ', h('code', {}, data.commands.renew + ' ' + b.id))),
      h('p', {class: 'muted'}, (b.finish.from ? 'From your numbers of ' + span(...b.finish.from) + '. ' : 'You had no results yet when this was written. ') + (b.finish.open ? 'The kit doesn’t set a goal from this number any more.' : 'This line stays as it is, also when your averages change.') + (b.judge_by === 'result' ? '' : ' Your usual rate is the middle one of your ads. The one on Overview adds all ads up, so it can differ a little.')),
      (b.earlier || []).length > 0 && h('details', {}, h('summary', {}, many(b.earlier.length, 'earlier line')), b.earlier.map(row => [h('p', {class: 'muted'}, (row.written ? 'Written on ' + day(row.written) + ', ' : '') + 'used until ' + day(row.until) + '. An ad that ran by then is judged by this one.'), facts([['When', row.after], ['Good', row.good], row.weak && ['Not good', row.weak], row.cost && ['Also check the cost', row.cost]].filter(Boolean), true)]))),
    (b.uses || []).length > 0 && h('div', {}, h('h3', {}, 'What it learned from earlier tests'), h('ul', {}, b.uses.map(usedTest))),
    b.tested && h('div', {class: 'give'}, h('h3', {}, 'What happened'), testResult(b)),
    b.private && approvedHere(b.private),
    b.status === 'suggested' && h('p', {class: 'muted'}, 'Do you want this one? Tell your assistant: “Choose ' + b.id + '”, or “Drop ' + b.id + '”.'));
  const wait = rows.length === 0;
  return [h('h1', {}, 'Briefs'), h('p', {class: 'sub'}, 'Ideas for new ads, from what your ads already say and what none of the ads with clear labels says yet. You choose. Nothing gets made before that. The ones you chose come first, then the ones with the best reason.'),
    wait && (labelled() ? h('div', {class: 'box'}, h('h2', {}, 'No briefs yet'), h('p', {}, 'Say “Suggest my next briefs” to your assistant.'), h('code', {}, data.commands.briefs))
      : needLabels('Briefs come from the groups, so your ads need labels first.')),
    rows.map(one),
    h('div', {class: 'box'}, h('h2', {}, 'After you choose'), h('p', {}, 'Your assistant can write the headline and post text from a chosen brief. They count as approved once you say so. Saving a brief as a file for a designer is on hold.'),
      h('p', {class: 'muted'}, 'Looking for the page “Ad brief” from the setup? That one is about your brand and a first new ad. It doesn’t show the briefs you choose here.'),
      h('p', {}, chip('In development', 'gap'), 'Making the picture with AI. It isn’t part of the normal steps yet.'))];
}
// The command holds a code for this one sentence, so nobody has to type it.
function oneOffer(row) {
  const words = data.commands.agree + ' ' + row.answer, line = h('code', {tabindex: 0}, words), said = h('p', {class: 'muted', role: 'status'});
  const copy = async () => {
    try { await navigator.clipboard.writeText(words); said.textContent = 'Copied. Give it to your assistant.'; }
    catch { getSelection().selectAllChildren(line); said.textContent = 'Your browser didn’t copy it. The command is selected, so copy it from there.'; }
  };
  return [h('blockquote', {dir: 'auto'}, row.sentence), h('p', {}, 'Does the ad offer this now? Check its terms and the cited picture. Use this command only if this exact offer is correct.'),
    line, h('p', {class: 'do'}, h('button', {type: 'button', on: {click: copy}}, 'Copy command')), said];
}
// What an ad is about and who it’s for fills most pages, so only that is asked at first.
const ASK_FIRST = ['need', 'intended_audience', 'messaging_theme', 'offer_type'];
// The assistant asks at most 12 in one go, so the page does too. The next ones move up.
function toCheck(rows) {
  const now = rows.length > 5 ? rows.filter(row => ASK_FIRST.includes(row.key)) : rows, first = now.slice(0, 12);
  const soon = now.slice(12), later = rows.filter(row => !now.includes(row));
  const box = row => h('div', {class: 'box'}, h('h3', {}, row.title + ': ' + row.name), h('p', {class: 'muted'}, many(howManyAds(row.ads), 'ad') + ' · ' + row.why), strip(row.ads),
    row.sentence ? oneOffer(row) : [h('p', {}, 'Is it right? Tell your assistant: “' + row.name + ' is right for ' + row.title.toLowerCase() + '”. It then runs:'), h('code', {}, data.commands.agree + ' ' + row.yes)],
    h('details', {}, h('summary', {}, 'You can’t tell?'), h('p', {class: 'muted'}, 'Say “I don’t know”. It then stays open and nobody asks again:'), h('code', {}, data.commands.unknown + ' ' + row.yes)));
  const plain = first.filter(row => row.key !== 'offer_type');  // A yes to an offer is about its own terms.
  return [h('h2', {}, 'Labels to check'), h('p', {class: 'sub'}, 'Nobody can count on these yet, so no group uses them. Look at the pictures. One answer counts for all ads in a box. Each offer has a box of its own, because the words around it can turn it.'),
    plain.length > 1 && h('div', {class: 'box'}, h('h3', {}, 'One answer for all of them'), h('p', {}, 'Are these ' + plain.length + ' labels right, or nearly all? Say “All of these are right” to your assistant. It then runs:'), h('code', {}, data.commands.agree + ' ' + plain.map(row => row.yes).join(' ')),
      h('p', {class: 'muted'}, 'If one ad doesn’t fit, name it too. Your assistant then changes only that ad.')),
    first.map(box), soon.length > 0 && h('details', {class: 'box'}, h('summary', {}, many(soon.length, 'more label') + ' to check after these: ' + kinds(soon) + '.'), soon.map(box)),
    later.length > 0 && h('details', {class: 'box', open: !first.length}, h('summary', {}, many(later.length, 'more label') + ' to check: ' + kinds(later) + '. They can wait.'), later.map(box))];
}
const kinds = rows => [...new Set(rows.map(row => row.title))].map(title => title + ' (' + rows.filter(row => row.title === title).length + ')').join(', ');
// What a person couldn’t tell either. Nobody asks for it, but a later yes still counts.
function leftOpen(rows) {
  return h('details', {class: 'box'}, h('summary', {}, many(rows.length, 'label') + ' that you couldn’t tell'), h('p', {class: 'muted'}, 'These stay out of their groups. Do you know it now? Then your assistant runs the command.'),
    rows.map(row => h('div', {}, h('h3', {}, row.title + ': ' + row.name), strip(row.ads), row.sentence && h('blockquote', {dir: 'auto'}, row.sentence), h('code', {}, data.commands.agree + ' ' + row.yes))));
}
function labels() {
  const check = data.check, unlike = data.unlike, way = data.labeller;
  const now = name => name.includes(way) && way && chip('You use this', 'good');
  const have = data.ads.filter(ad => ad.labels.length).length;
  return [h('h1', {}, 'Labels'), h('p', {class: 'sub'}, 'Labels say what an ad talks about and how it looks. They put your ads in the groups in the menu. Your results are never shown to the labeller.'),
    tiles([['With labels', whole(have)], ['Ready for labels', whole(howMany(data.ads, 'unlabelled'))], ['Labels to check', whole(check.length + unlike.length)]]),
    check.length > 0 && toCheck(check), data.left_open && leftOpen(data.left_open),
    h('h2', {}, 'Two ways to label'),
    h('div', {class: 'grid2'},
      h('div', {class: 'box'}, h('h3', {}, 'Easy: your AI assistant ', now(['assistant'])), h('p', {}, 'Claude Code, Codex or another assistant that can open your pictures. No extra key.'), h('p', {}, 'Say “Label my ads”. It starts with this command:'), h('code', {}, data.commands.easy)),
      h('div', {class: 'box'}, h('h3', {}, 'Advanced: your own vision agent ', now(['gemini', 'hosted'])), h('p', {}, 'The same model and instructions for every ad. Good for many ads. With your Gemini API key, the kit first shows what it would send. Google may charge you.'), h('code', {}, data.commands.agent),
        h('p', {}, 'Do you host your own agent, such as in Google Cloud? It gets the same list and writes the same JSON file:'), h('code', {}, data.commands.hosted))),
    h('p', {class: 'muted'}, 'You can change it at any time. Both use the same lists and the same checks. To use one for all ads, label them again with --replace.'),
    unlike.length > 0 && [h('h2', {}, 'Look-alike ads with different labels'), h('p', {class: 'sub'}, 'These ads look nearly the same, so this label should be the same too. For labels about words, the words are nearly the same as well. One answer settles it.'),
      unlike.map(row => h('div', {class: 'box'}, h('h3', {}, row.title), h('div', {class: 'grid2'}, row.options.map(option => h('div', {}, h('p', {}, h('b', {}, option.name), ' · ' + many(howManyAds(option.ads), 'ad')), strip(option.ads)))),
        row.differ.length > 0 && h('p', {class: 'note', dir: 'auto'}, 'Their words differ: ' + row.differ.slice(0, 3).join('; ') + (row.differ.length > 3 ? '; and ' + (row.differ.length - 3) + ' more' : '') + '. If that is why the labels differ, keep both.'),
        h('p', {}, 'Which one is right? Tell your assistant, such as “' + row.options[0].name + ' is right for these”. It then runs:'), h('code', {}, data.commands.same + ' ' + row.id + ':' + row.key + '=' + row.options[0].value),
        h('p', {class: 'muted'}, 'Do they differ for a reason? Say “Keep both”.')))],
    h('h2', {}, 'What the labels answer'), h('div', {class: 'box'}, facts(data.pages.filter(p => !['format', 'page'].includes(p.key)).map(p => [p.title, p.question]), true)),
    h('p', {}, h('a', {href: data.docs + 'vision.md'}, 'Read the guide to labels'))];
}
function waiting() {
  const rows = data.ads.filter(stuck), fine = data.ads.filter(ad => ad.todo.length && !stuck(ad));
  return [h('h1', {}, 'Needs something'), h('p', {class: 'sub'}, rows.length ? 'What to add or answer, ad by ad.' : 'Nothing is missing.'),
    rows.length > 0 && [data.next.to === 'briefs' ? h('section', {class: 'next', 'aria-label': 'What to do'}, h('h2', {}, 'What to do'), data.next.said.slice(1).map(text => h('p', {}, text))) : nextStep(), h('div', {class: 'cards'}, rows.map(ad => adCard(ad, everyDay)))],
    fine.length > 0 && [h('h2', {}, 'Good to know'), h('p', {class: 'sub'}, 'These ads are ready. There is one thing to know about each.'), h('div', {class: 'cards'}, fine.map(ad => adCard(ad, everyDay)))]];
}
function campaigns() {
  return [h('h1', {}, 'Campaigns'), h('p', {class: 'sub'}, 'Your ads under the campaign they ran in.'), bar, view.campaigns.map(row =>
    [h('h2', {dir: 'auto'}, row.name || 'No campaign name'), h('div', {class: 'box'}, facts(columns(row)), h('p', {class: 'muted'}, many(row.ads.length, 'ad') + ' · ' + ofSpend(row.share))), strip(row.ads)])];
}
const missing = () => [h('h1', {}, 'That page isn’t here'), h('p', {}, link('home', 'Go to the first page'))];
const nothing = said => h('p', {}, said + ' ', h('button', {type: 'button', on: {click: showAll}}, 'Show everything'));

// One bar for the days and the ads. It stays in place while the numbers around it
// change, so a date that someone types isn't lost.
const bar = h('section', {class: 'bar', 'aria-label': 'Days and ads'}), shownNow = h('p', {role: 'status', id: 'shown'});
const kindsOf = ad => ad.runs.map(run => run[2]);  // An ad can change from a picture to a video.
const valuesOf = (key, name) => [...new Set(data.ads.flatMap(ad => key === 'kind' ? kindsOf(ad) : [ad[key]]))].filter(value => value !== null).map(value => [value, name(value)]);
const CHOICES = [
  ['days', 'Days', data.span && daysIn(data.span) > 1 ? [['all', 'All ' + daysIn(data.span) + ' days'],
    ...[7, 14, 30].filter(n => n < daysIn(data.span)).map(n => [n, 'Last ' + n + ' days']), ['own', 'Own dates']] : []],
  ['campaign', 'Campaign', [[null, 'All campaigns'], ...valuesOf('campaign', name => name || 'No campaign name')]],
  ['kind', 'Kind', [[null, 'All kinds'], ...valuesOf('kind', name => name)]],
  ['running', 'Running', [[null, 'All ads'], ...valuesOf('running', on => on ? 'Running now' : 'Not running')]],
].filter(([, , options]) => options.length > 2);
const fields = h('div', {id: 'bar-fields'}, CHOICES.map(([key, name, options]) => {
  const list = h('select', {id: 'pick-' + key, on: {change: () => {
    pick[key] = options[list.value][0];
    if (pick.days === 'own' && key === 'days') [pick.first, pick.last] = view.span;
    redraw();
  }}}, options.map(([, text], n) => h('option', {value: n}, text)));
  return h('label', {}, name + ' ', list);
}));
const dates = data.span ? [['first', 'From'], ['last', 'to']].map(([key, name]) => {
  const input = h('input', {type: 'date', id: 'pick-' + key, min: data.span[0], max: data.span[1], on: {change: () => {
    if (!input.value || !input.validity.valid) return;  // They are still typing.
    pick[key] = input.value; redraw();
  }}});
  return h('label', {hidden: true}, name + ' ', input);
}) : [];
const barButton = h('button', {type: 'button', id: 'bar-button', 'aria-expanded': 'false', 'aria-controls': 'bar-fields', on: {click: () =>
  barButton.setAttribute('aria-expanded', String(bar.classList.toggle('open')))}}, 'Days and filters');
const clear = h('button', {type: 'button', id: 'clear', hidden: true, on: {click: showAll}}, 'Show everything');
if (CHOICES.length) fields.querySelector('label').after(...dates);
bar.append(barButton, fields, shownNow, clear);
bar.hidden = !CHOICES.length;
function drawBar() {
  for (const label of dates) {
    const input = label.querySelector('input'), value = pick[input.id.slice(5)];
    label.hidden = pick.days !== 'own';
    if (input.value !== value) input.value = value;
  }
  for (const [key, , options] of CHOICES) fields.querySelector('#pick-' + key).value = options.findIndex(([value]) => value === pick[key]);
  const all = data.ads.length, now = view.ads.length;
  shownNow.textContent = [(now < all ? now + ' of ' : all > 1 ? 'All ' : '') + many(all, 'ad'), view.span && span(...view.span)].filter(Boolean).join(' · ');
  clear.hidden = !picked();
  for (const [span, number] of COUNTS) span.textContent = number();
}
function redraw() {
  view = numbers.look(data, choice());
  drawBar(); show(true);
}
function showAll() {
  Object.assign(pick, {days: 'all', campaign: null, kind: null, running: null});
  redraw();
  (barButton.offsetParent ? barButton : fields.querySelector('select')).focus();
}

// The menu
const side = key => data.pages.filter(page => page.side === key).map(page => ['g/' + page.key, page.title, () => view.pages[page.key].filter(g => !g.value.startsWith('@')).length]);
const toDo = data.ads.filter(stuck).length, told = data.ads.some(ad => ad.todo.length), COUNTS = [];
const MENU = [
  ['', [['home', 'Overview']]],
  ['Your ads', [['top', 'Top ads'], ['moved', 'What moved'], ['started', 'New ads', () => view.started.ads.length], ['ads', 'All ads', () => view.ads.length], ['campaigns', 'Campaigns'], ['time', 'Over time']]],
  ['What’s next', [['variety', 'Variety check'], ['meta', 'What Meta says'], ['new', 'Check a new ad', data.fresh.length ? () => data.fresh.length : null], ['briefs', 'Briefs', () => data.briefs.filter(b => b.status !== 'dropped').length], ...(data.briefs.some(b => b.tested) ? [['learned', 'What you learned', () => data.briefs.filter(b => ['worked', 'missed'].includes(b.tested?.state)).length]] : [])]],
  ['Set up', [['labels', 'Labels'], ...(told ? [['todo', 'Needs something', () => toDo]] : []), ...(data.board ? [['board', 'Compare two ads']] : [])]],
  ['What they say', side('say')], ['How they look', side('look')], ['More', side('more'), true],
];
const VIEWS = {home, top: topAds, moved, started: newAds, ads: all, campaigns, time, variety, meta: metaPage, new: fresh, briefs, learned, labels, todo: waiting};
const button = document.getElementById('menu-button');
function drawMenu() {
  const entry = ([to, name, number]) => {
    const n = number && h('span', {}, number());
    if (n) COUNTS.push([n, number]);
    return h('a', {href: to === 'board' ? 'board.html' : '#' + to, 'data-to': to}, name, n);
  };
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
function show(again) {
  const [to, key, value] = (location.hash.slice(1) || 'home').split('/').map(part => { try { return decodeURIComponent(part); } catch { return part; } });
  if (to === 'main') return;
  const made = (to === 'g' ? (!pages.has(key) ? missing() : value ? groupOne(key, value) : groupPage(key)) : to === 'ad' ? onePage(key) : (VIEWS[to] || missing)(key)).flat(3).filter(Boolean);
  if (data.message_review_notice)
    made.splice(1, 0, h('p', {class:'note', role:'status'}, data.message_review_notice));
  const at = made.indexOf(bar);
  if (at >= 0 && to !== 'ad' && data.ads.length && !view.ads.length) made.splice(at + 1, made.length, nothing('No ad ran in these days, or none fits your choice.'));
  if (at >= 0 && bar.parentNode === main) {
    while (main.firstChild !== bar) main.firstChild.remove();
    while (main.lastChild !== bar) main.lastChild.remove();
    bar.before(...made.slice(0, at)); bar.after(...made.slice(at + 1));
  } else main.replaceChildren(...made);
  const now = to === 'g' ? 'g/' + key : to === 'ad' ? 'ads' : to;
  for (const a of menu.querySelectorAll('a[data-to]')) a.toggleAttribute('aria-current', false), a.dataset.to === now && a.setAttribute('aria-current', 'page');
  const here = menu.querySelector('details [aria-current]');
  if (here) here.closest('details').open = true;
  const title = main.querySelector('h1');
  document.title = title.textContent + ' · ' + data.brand;
  if (again) return;
  closeMenu();
  if (started) { scrollTo(0, 0); main.focus({preventScroll: true}); }
  started = true;
}
drawMenu(); drawBar(); show();
addEventListener('hashchange', () => show());
