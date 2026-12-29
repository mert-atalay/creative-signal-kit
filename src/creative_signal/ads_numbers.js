// The numbers of My ads, for the days and ads someone chooses. Nothing here touches the
// page. ad_groups.py, ad_days.py and ad_status.py work out the same for briefs and
// answers, and tests/test_same_numbers.py compares every number.
'use strict';
const numbers = (() => {
  const RESULTS = 5; // Without an amount from the person, enough is what five results cost.
  const FEW = 3; // An ad with one lucky result isn't cheap yet.
  const LOOSE = ['@unclear', '@check', '@none', '@nolink'];
  const UNKNOWN = 1; // A day without its number of results.
  const OPEN = 2; // A day that can still change.
  const HOLE = 3; // So many days without a row from any ad. A weekend off is shorter.
  const DAY = 86400000;

  // Money is counted in millionths, as whole numbers of any size. So no cent gets lost.
  const MILLION = 1000000n, CENT = 10000n;
  function millionths(text) {
    if (typeof text !== 'string' || !/^[0-9]+(?:\.[0-9]{1,6})?$/.test(text)) {
      throw new Error('Spend needs a nonnegative decimal with at most six places.');
    }
    const [whole, part = ''] = text.split('.');
    return BigInt(whole + part.padEnd(6, '0'));
  }

  // One number divided by another, with so many places. A half goes to the even side.
  function fixed(top, bottom, places) {
    if (top < 0n) return '-' + fixed(-top, bottom, places);
    const all = top * 10n ** BigInt(places);
    const twice = (all % bottom) * 2n;
    let whole = all / bottom;
    if (twice > bottom || (twice === bottom && whole % 2n)) whole += 1n;
    const text = String(whole).padStart(places + 1, '0');
    return places ? `${text.slice(0, -places)}.${text.slice(-places)}` : text;
  }

  // Less than a cent keeps its places, because it isn't nothing.
  const amount = (all) => fixed(all, MILLION, all > 0n && all < CENT ? 6 : 2);

  // A part of 1 in percent. A half goes up. The digits move as text, because 0.145 * 100
  // is a little less than 14.5 here. The same as `percent` in ad_groups.py.
  function percent(part, places = 0) {
    const [digits, power = 0] = String(part).split('e');
    const moved = Math.round(Number(`${digits}e${Number(power) + 2 + places}`));
    return `${fixed(BigInt(moved), 10n ** BigInt(places), places)}%`;
  }

  function money(text, currency) {
    const all = millionths(text);
    let plain = fixed(all, MILLION, 2);
    if (all > 0n && all < CENT) plain = fixed(all, MILLION, 6).replace(/0+$/, '');
    return `${currency} ${plain.replace(/\B(?=(\d{3})+\.)/g, ',')}`.trim();
  }

  const less = (one, other) => (one < other ? -1 : one > other ? 1 : 0);
  const iso = (time) => new Date(time).toISOString().slice(0, 10);

  const NOTHING = {
    days: 0,
    spend: 0n,
    paid: 0n,
    impressions: 0,
    clicks: 0,
    seen: 0,
    drawn: 0,
    known: 0,
    count: 0,
    unknown: 0,
    bare: 0,
    blank: 0,
    unseen: 0,
    unclicked: 0,
  };

  // What some days add up to, in a form that adds up again.
  function sums(days) {
    const row = { ...NOTHING };
    for (const day of days) {
      row.days += 1;
      row.spend += day.spend ?? 0n;
      row.blank += day.spend === null;
      row.impressions += day.impressions ?? 0;
      row.unseen += day.impressions === null;
      row.clicks += day.clicks ?? 0;
      row.unclicked += day.clicks === null;
      if (day.impressions !== null && day.clicks !== null) {
        row.seen += day.impressions; // The click rate needs both.
        row.drawn += day.clicks;
      }
      row.unknown += day.unknown;
      if (day.results !== null) {
        row.known += 1;
        row.count += day.results;
        row.paid += day.spend ?? 0n;
        row.bare += day.spend === null;
      }
    }
    return row;
  }

  const spendOf = (rows) => rows.reduce((all, row) => all + row.spend, 0n);

  // All that the ads spent, for `shareOf`. Also on days that belong to no version and on
  // earlier versions, so a share fits the total that people see.
  const spentBy = (ads) => ads.map((ad) => sums(ad.days));

  // Which part of the spend some rows have, or null if nobody can tell. A day without a
  // number for spend leaves the part of its ad open. That's never 0%.
  function shareOf(some, everything) {
    const all = spendOf(everything);
    return !all || some.some((row) => row.blank) ? null : Number(spendOf(some)) / Number(all);
  }

  // One line for the page. The cost stays open if a day could hide a result.
  function total(rows) {
    const all = { ...NOTHING };
    for (const row of rows) for (const key in all) all[key] += row[key];
    const fair = all.count && !all.unknown && !all.bare;
    const results = MILLION * BigInt(all.count);
    const small = all.paid && all.paid * 100n < results; // Less than a cent isn't nothing.
    return {
      days: all.days,
      spend: amount(all.spend),
      exact: fixed(all.spend, MILLION, 6), // For shares and sums. Nobody reads this one.
      blank: all.blank, // So many days without a number for spend.
      impressions: all.impressions,
      unseen: all.unseen, // The same for impressions, and for clicks.
      clicks: all.clicks,
      unclicked: all.unclicked,
      ctr: all.seen ? all.drawn / all.seen : null,
      known: all.known,
      longest: rows.reduce((most, row) => Math.max(most, row.known), 0), // Of one ad.
      results: all.known ? all.count : null,
      unknown: all.unknown,
      paid: fixed(all.paid, MILLION, 6),
      each: fair ? fixed(all.paid, results, small ? 6 : 2) : null,
    };
  }

  // The short rows of the page data, ready to add up. This happens once.
  const made = new WeakMap();
  function prepare(data) {
    if (made.has(data)) return made.get(data);
    const ads = data.ads.map((ad) => {
      const open = new Map(ad.open);
      const days = ad.days.map(([at, spend, impressions, clicks, results, mark, run, video]) => ({
        at,
        spend: spend === null ? null : millionths(spend),
        impressions,
        clicks,
        results,
        unknown: mark & UNKNOWN ? 1 : 0,
        open: Boolean(mark & OPEN),
        run,
        could: open.get(at) ?? (run < 0 ? [] : [run]), // The versions that may have run.
        video: video ?? null,
      }));
      const runs = ad.runs.map(([name, look, kind, page, more, place], n) => {
        const mine = days.filter((day) => day.run === n);
        const cards = look ? [look, ...more] : [];
        const about = { ad, name, look, cards, kind, page, place, n };
        return { ...about, days: mine, sums: sums(mine) };
      });
      return withDays({ ...ad, whole: runs }, days, runs);
    });
    // Who is in which group never depends on the days.
    const groups = {};
    for (const page of data.pages) {
      const value = new Map();
      for (const group of page.groups) for (const name of group.ads) value.set(name, group);
      groups[page.key] = value;
    }
    const start = data.span && Date.parse(data.span[0]);
    const ready = { ads, groups, start, missing: holes(ads) };
    made.set(data, ready);
    return ready;
  }

  // The same ad with fewer days. What it was then can differ from what it is now.
  function withDays(ad, days, runs) {
    const last = runs.at(-1) ?? ad.runs.at(-1);
    const { kind, page } = last;
    return { ...ad, days, runs: runs.length ? runs : [last], kind, page, film: kind === 'Video' };
  }

  // The days when every version that may have run fits.
  const partOf = (ad, fits) =>
    ad.days.filter((day) => day.could.length && day.could.every((n) => fits(ad.whole[n])));

  // Only the days of one kind. An ad can change from a picture to a video.
  function ofKind(ads, kind) {
    const fits = (run) => run.kind === kind;
    return ads
      .map((ad) => withDays(ad, partOf(ad, fits), ad.runs.filter(fits)))
      .filter((ad, n) => ad.days.length || fits(ads[n].runs.at(-1)));
  }

  // Days that may belong to this kind or to another, or null.
  function unsorted(ads, kind, chosen) {
    const fits = (run) => run.kind === kind;
    const days = ads.filter((ad) => ad.whole.some(fits)).flatMap((ad) => {
      const sure = new Set([...partOf(ad, fits), ...partOf(ad, (run) => !fits(run))]);
      return ad.days.filter((day) => !sure.has(day));
    });
    const here = days.filter((day) => !chosen || (day.at >= chosen[0] && day.at <= chosen[1]));
    return here.length ? left(here) : null;
  }
  function left(days) {
    const { spend, blank } = sums(days);
    return { days: days.length, spend: amount(spend), blank };
  }

  // Days in between that nobody loaded, as first and last day of each gap.
  function holes(ads) {
    const all = new Set(ads.flatMap((ad) => ad.days.map((day) => day.at)));
    const there = [...all].sort((a, b) => a - b);
    return there
      .slice(1)
      .map((at, n) => [there[n] + 1, at - 1])
      .filter(([first, last]) => last - first + 2 > HOLE);
  }

  // If people saw the ad that day. An empty cell can hide that they did.
  const ran = (day) =>
    day.spend === null || day.impressions === null || day.spend > 0n || day.impressions > 0;

  // The ads that ran from the first to the last day, with only those days.
  function within(ads, first, last) {
    const here = (day) => day.at >= first && day.at <= last;
    const found = [];
    for (const ad of ads) {
      const days = ad.days.filter(here);
      if (!days.some(ran)) continue;
      const runs = ad.runs.map((run) => {
        const mine = run.days.filter(here);
        return { ...run, days: mine, sums: sums(mine) };
      });
      // On the day of a change nobody knows which one ran. Then the newest stands in.
      const some = runs.filter((run) => run.days.some(ran));
      found.push(withDays(ad, days, some.length ? some : runs.slice(-1)));
    }
    return found;
  }

  const between = (ad, [first, last]) =>
    total([sums(ad.days.filter((day) => day.at >= first && day.at <= last))]);

  // How many days have the result that counts, if that is a week or less. Too few to pick
  // a winner. If no day has one, all of them count. The same as ad_status.py.
  const WEEK = 7;
  const daysOf = (ads) => new Set(ads.flatMap((ad) => ad.days.map((day) => day.at)));
  function quickLook(ads) {
    const measured = ads.map((ad) => ({ days: ad.days.filter((day) => day.results !== null) }));
    const count = daysOf(measured).size || daysOf(ads).size;
    return count <= WEEK ? count : 0;
  }
  const counted = (some, days) =>
    `${some} of ${days} days ${some === 1 ? 'has' : 'have'} a number of results`;

  // If a few days have results and the others of the same ads don't.
  const partly = (row, rule) => !rule.own && row.known < row.days && row.longest <= WEEK;

  // Why there is no average, if it isn't for the days in `blocked`. The same as ad_status.py.
  function noAverage(ads) {
    const rows = ads.map((ad) => sums(ad.days));
    const days = rows.reduce((n, row) => n + row.unknown, 0);
    const came = rows.some((row) => row.count);
    return { key: came ? 'free' : days ? 'unknown' : 'none', days };
  }

  // Why no ad has a cost although results came. ad_status.py says what is in it.
  function blocked(ads, data) {
    const got = ads.filter((ad) => sums(ad.days).count);
    if (!got.length || ruleOf(ads, data, 0, false)) return null;
    const bad = (day) => day.unknown || (day.results !== null && day.spend === null);
    const days = [...daysOf(got.map((ad) => ({ days: ad.days.filter(bad) })))];
    if (!days.length) return null; // The results were free.
    days.sort((a, b) => a - b);
    const all = [...daysOf(ads)].sort((a, b) => a - b);
    const parts = [[all[0], days[0] - 1], [days.at(-1) + 1, all.at(-1)]].filter((span) => {
      const some = span[0] <= span[1] ? within(ads, ...span) : [];
      return ruleOf(some, data, 0, false) && !quickLook(some);
    });
    const long = ([first, last]) => last - first;
    parts.sort((a, b) => long(b) - long(a));
    return { days, span: parts[0] ?? null };
  }

  // What a result costs on average and how much spend is enough, or null.
  function ruleOf(ads, data, quick, some) {
    let count = 0,
      sure = 0,
      paid = 0n;
    for (const ad of ads) {
      const row = sums(ad.days);
      if (!row.known || row.unknown || row.bare) continue;
      sure += 1;
      count += row.count;
      paid += row.paid;
    }
    if (!count || !paid) return null;
    const results = MILLION * BigInt(count);
    const enough = paid * BigInt(RESULTS);
    if (data.minimum) quick = 0;
    const loaded = daysOf(ads).size;
    return {
      average: fixed(paid, results, paid >= results ? 2 : 6),
      minimum: data.minimum || fixed(enough, results, enough >= 10n * results ? 0 : 2),
      own: Boolean(data.minimum),
      goal: data.goal,
      results: RESULTS,
      quick,
      loaded: quick && quick < loaded ? loaded : 0, // Most of them have no results.
      currency: data.currency,
      ads: sure,
      some,
    };
  }

  // If a result cost so many tenths of an amount or less, or at least 12 tenths. A click
  // can cost less than a cent, so this never uses the rounded cost.
  const atMost = (row, amount, tenths) =>
    millionths(row.paid) * 10n <= millionths(amount) * tenths * BigInt(row.results);
  const farOver = (row, amount) =>
    millionths(row.paid) * 10n >= millionths(amount) * 12n * BigInt(row.results);
  const cheap = (row, rule) => row.each !== null && atMost(row, rule.average, 8n);
  const costly = (row, rule) => row.each !== null && farOver(row, rule.average);

  // If a result cost the person's goal or less. Without one, their average counts. That
  // is rounded, so the cost is rounded the same way.
  function met(row, rule) {
    if (row.each === null) return false;
    if (rule.goal) return atMost(row, rule.goal, 10n);
    const places = rule.average.split('.')[1].length;
    const each = fixed(millionths(row.paid), MILLION * BigInt(row.results), places);
    return millionths(each) <= millionths(rule.average);
  }

  // Which ads make up the average, in words.
  function whose(rule) {
    if (!rule.some) return 'your average';
    return `the average of ${rule.ads === 1 ? 'this ad' : `these ${rule.ads} ads`}`;
  }

  // The status of a group or an ad: one of four names, and why.
  // Which numbers are missing. The spend and the results each say so on their own.
  const open = row => [
    row.blank && 'The spend of some days is missing.',
    (row.results === null || row.unknown) && 'Some days have no number of results.',
  ].filter(Boolean).join(' ');
  function statusOf(row, rule, names) {
    if (!rule || (row.value ?? '').startsWith('@')) return null;
    const enough = money(rule.minimum, rule.currency);
    const said = (key, why) => ({ key, name: names.status[key], why });
    if (rule.loaded) {
      return said('early', `Only ${counted(rule.quick, rule.loaded)}. That is too short to say.`);
    }
    if (rule.quick === 1) return said('early', 'One day is too short to say.');
    if (rule.quick) return said('early', `${rule.quick} days are too short to say.`);
    if (millionths(row.spend) < millionths(rule.minimum)) {
      return said('early', row.blank ? 'The spend of some days is missing.' : `It spent less than ${enough}.`);
    }
    if (row.results === null || row.unknown) {
      return said('early', open(row));
    }
    if (millionths(row.paid) < millionths(rule.minimum)) {
      const some = money(row.paid, rule.currency);
      return said('early', `Only ${some} of its spend is from days with a number of results.`);
    }
    if (partly(row, rule)) return said('early', `Only ${counted(row.known, row.days)}.`);
    if (row.results && row.each === null) return said('early', open(row));
    if (!row.results) return said('costly', 'No result came of it yet.');
    if (rule.ads === 1 && !rule.goal) {
      return said('early', 'There is no other ad with results to compare it with.');
    }
    const cost = `A result cost ${money(row.each, rule.currency)}. `;
    if (rule.goal) {
      const why = `${cost}Your goal is ${money(rule.goal, rule.currency)}.`;
      if (farOver(row, rule.goal)) return said('costly', why);
      if (atMost(row, rule.goal, 10n)) return said('good', why);
      return { key: 'usual', name: names.near, why };
    }
    const key = costly(row, rule) ? 'costly' : cheap(row, rule) ? 'good' : 'usual';
    const than = whose(rule).replace(/^./, (first) => first.toUpperCase());
    return said(key, `${cost}${than} is ${money(rule.average, rule.currency)}.`);
  }

  // The new ads week by week, and how far each one got in the chosen days.
  function started(ads, rule, span, names, start) {
    const day = (at) => iso(start + at * DAY);
    const found = ads
      .filter(({ began }) => began !== null && began >= span[0])
      .map((ad) => {
        const row = total([sums(ad.days)]), status = statusOf(row, rule, names);
        const enough = Boolean(status) && status.key !== 'early';
        return { ...row, ad: ad.ad, began: ad.began, status, enough, good: enough && met(row, rule) };
      })
      .sort((a, b) => b.began - a.began || less(millionths(b.spend), millionths(a.spend)));
    // What started from the first to the last day, and how far it got since.
    const fresh = (first, last) => {
      const rows = found.filter((row) => row.began >= first && row.began <= last);
      const those = (key) => rows.filter((row) => row[key]).map((row) => row.ad);
      return {
        first: day(first),
        last: day(last),
        days: last - first + 1,
        ads: those('ad'),
        enough: those('enough'),
        good: those('good'),
      };
    };
    const weeks = [], months = [];
    for (let last = span ? span[1] : -1; span && last >= span[0]; last -= 7) {
      weeks.unshift(fresh(Math.max(span[0], last - 6), last));
    }
    // The months of the calendar. The first and the last one can be cut off.
    for (let last = span ? span[1] : -1; span && last >= span[0]; ) {
      const first = last - new Date(start + last * DAY).getUTCDate() + 1;
      months.unshift(fresh(Math.max(span[0], first), last));
      last = first - 1;
    }
    return {
      weeks,
      months,
      ads: found.map((row) => ({ ...row, began: day(row.began) })),
      unsure: ads.filter((ad) => ad.began === null && ad.days.some(ran)).map((ad) => ad.ad),
    };
  }

  // Each day, or weeks counted back from the last day if there are many.
  function overTime(ads, span, start) {
    if (!span) return { by: 'day', rows: [] };
    const step = span[1] - span[0] + 1 <= 14 ? 1 : 7;
    const rows = [];
    for (let end = span[1]; end >= span[0]; end -= step) {
      const first = Math.max(span[0], end - step + 1);
      const inside = ads.flatMap((ad) =>
        ad.days.filter((day) => day.at >= first && day.at <= end),
      );
      rows.unshift({
        ...total([sums(inside)]),
        first: iso(start + first * DAY),
        last: iso(start + end * DAY),
        days: end - first + 1,
        there: new Set(inside.map((day) => day.at)).size,
      });
    }
    return { by: step === 1 ? 'day' : 'week', rows };
  }

  // The chosen days and as many right before them, or null if those aren't loaded.
  function periods(span, chosen, missing) {
    if (!span) return null;
    const [first, last] = chosen ?? [span[1] - 6, span[1]];
    const before = [first - (last - first + 1), first - 1];
    const hole = missing.some(([from, to]) => from <= last && to >= before[0]);
    return before[0] < span[0] || hole ? null : [[first, last], before];
  }

  // How each ad's spend moved from the days before to the chosen ones.
  function changes(ads, two) {
    const found = {};
    for (const ad of two ? ads : []) {
      const [now, before] = two.map(([first, last]) =>
        ad.days.reduce(
          (all, day) => (day.at >= first && day.at <= last ? all + (day.spend ?? 0n) : all),
          0n,
        ),
      );
      const blank = ad.days.some(
        (day) => day.spend === null && day.at >= two[1][0] && day.at <= two[0][1],
      );
      if (ad.running === false) found[ad.ad] = { kind: 'off' };
      else if (now && ad.began !== null && ad.began >= two[0][0]) found[ad.ad] = { kind: 'new' };
      else if (before && !blank) {
        const up = now * 10n >= before * 12n,
          down = now * 10n <= before * 8n;
        found[ad.ad] = {
          kind: up ? 'up' : down ? 'down' : 'steady',
          spend: Number(fixed(now - before, before, 12)),
        };
      }
    }
    return found;
  }

  // Ads where what they cost and what they got don't go together.
  function uneven(ads, rule) {
    const rows = ads
      .map((ad) => ({ ad, ...total([sums(ad.days)]) }))
      .map((row) => ({ ...row, spent: millionths(row.spend) }))
      .filter((row) => row.spent && !row.blank);
    if (!rows.length || !rule || rule.quick) return [];
    const all = rows.reduce((sum, row) => sum + row.spent, 0n);
    const count = BigInt(rows.length);
    const little = (row) => row.spent * 2n * count < all;
    const much = (row) =>
      row.spent * count >= all && millionths(row.paid) >= millionths(rule.minimum);
    const none = (row) => row.results === 0 && !row.unknown;
    const aim = rule.goal || rule.average, low = rule.goal ? 10n : 8n;
    const cost = (row) => row.each !== null;
    const whole = rows.filter((row) => !partly(row, rule));
    return [
      whole.filter((row) => row.results >= FEW && cost(row) && atMost(row, aim, low) && little(row)),
      whole.filter((row) => much(row) && (none(row) || (cost(row) && farOver(row, aim)))),
    ].map((list) => list.map((row) => row.ad));
  }

  // If a result cost a fifth more or less than before, with enough results.
  function dearer(was, now) {
    if ([was, now].some((row) => row.each === null || row.results < FEW)) return false;
    const old = millionths(was.paid) * BigInt(now.results);
    const late = millionths(now.paid) * BigInt(was.results);
    return old > 0n && (late * 10n >= old * 12n || late * 10n <= old * 8n);
  }

  // Lists of ads that changed, and of ads whose cost and spend don't fit.
  function moved(ads, shown, rule, two, found, said, start) {
    const lists = [];
    const days = (range) => range.map((at) => iso(start + at * DAY));
    if (Object.keys(found).length) {
      const [now, before] = two;
      const spent = (row) => millionths(row.spend);
      const gap = (row) => {
        const change = spent(row.now) - spent(row.before);
        return change < 0n ? -change : change;
      };
      for (const [key, title, about] of said.moved) {
        const rows = ads
          .filter((ad) => found[ad.ad]?.kind === key)
          .filter((ad) => spent(between(ad, [before[0], now[1]])))
          .map((ad) => ({
            ad: ad.ad,
            before: between(ad, before),
            now: between(ad, now),
          }));
        rows.sort((a, b) => less(gap(b), gap(a)));
        lists.push({ key, title, about, ads: rows });
      }
      const [key, title, about] = said.cost;
      const rows = ads
        .map((ad) => ({ ad: ad.ad, before: between(ad, before), now: between(ad, now) }))
        .filter((row) => dearer(row.before, row.now))
        .sort((a, b) => less(spent(b.now), spent(a.now)));
      lists.push({ key, title, about, ads: rows });
    }
    uneven(shown, rule).forEach((ads, n) => {
      const [key, title, about] = said.uneven[n];
      const rows = ads.map((ad) => ({ ad: ad.ad, spent: sums(ad.days).spend }));
      rows.sort((a, b) => less(b.spent, a.spent));
      lists.push({ key, title, about, ads: rows.map(({ ad }) => ({ ad })) });
    });
    return {
      now: two && days(two[0]),
      before: two && days(two[1]),
      lists: lists.filter((row) => row.ads.length),
    };
  }

  // Where an ad loses people. ad_steps.py says what each number means.
  const STEPS = ['stop', 'click', 'result'];
  const PEERS = 3;
  const ENOUGH = { stop: 1000, click: 1000, result: 50 };
  const EXPECT = 25;

  function pairedPlays({ video, impressions }) {
    const plays = video?.[0] ?? null;
    return impressions !== null && plays !== null && plays <= impressions ? plays : null;
  }

  // For each step, how many were left and how many there were before it.
  function counts(days) {
    const found = Object.fromEntries(STEPS.map((key) => [key, [0, 0]]));
    for (const { impressions, clicks, results, video } of days) {
      const plays = pairedPlays({ video, impressions });
      for (const [key, got, base] of [
        ['stop', plays, impressions],
        ['click', clicks, impressions],
        ['result', results, clicks],
      ]) {
        if (got === null || base === null) continue;
        found[key][0] += got;
        found[key][1] += base;
      }
    }
    const hidden = {
      click: days.some((day) => day.clicks === null || day.impressions === null),
      result: days.some((day) => day.unknown || day.clicks === null),
    };
    return { found, hidden };
  }

  // The numbers of an ad from the days when it was of this kind.
  const countsAs = (ad, kind) => counts(partOf(ad, (run) => run.kind === kind));

  function stateOf(got, base, usual) {
    const expected = base * usual, gap = got - expected;
    const clear = gap * gap >= 4 * expected;
    if (clear && got <= 0.8 * expected) return 'weak';
    if (clear && got >= 1.2 * expected) return 'strong';
    return expected >= EXPECT ? 'usual' : 'early';
  }

  function middle(numbers) {
    const sorted = [...numbers].sort((a, b) => a - b), half = sorted.length >> 1;
    return sorted.length % 2 ? sorted[half] : (sorted[half - 1] + sorted[half]) / 2;
  }

  // The steps of one ad next to the others with the same goal and of the same kind.
  function steps(ads, name, day) {
    const ad = ads.find((one) => one.ad === name);
    if (!ad) return null;
    const mine = countsAs(ad, ad.kind);
    const alike = ads
      .filter((one) => one !== ad && ad.goal && one.goal === ad.goal)
      .map((one) => ({ one, ...countsAs(one, ad.kind) }));
    const rows = [];
    for (const key of STEPS) {
      const [got, base] = mine.found[key];
      if (!base || (key === 'stop' && !ad.film)) continue;
      const rates = alike
        .filter((one) => one.found[key][1] >= ENOUGH[key])
        .filter((one) => !one.hidden[key])
        .map((one) => one.found[key][0] / one.found[key][1]);
      const usual = rates.length >= PEERS ? middle(rates) : null;
      const open = mine.hidden[key];
      let state = open ? 'open' : usual === null ? 'few' : 'none';
      if (state === 'none' && usual) state = stateOf(got, base, usual);
      rows.push({ key, got, base, rate: open ? null : got / base, usual, others: rates.length, state });
    }
    const far = (row) => row.rate / row.usual;
    const weak = rows.filter((row) => row.state === 'weak');
    const first = weak.reduce((a, b) => (a && far(a) <= far(b) ? a : b), null);
    const page_works = first?.key === 'result' && works(ad, alike);
    return { steps: rows, first: first && first.key, page_works, ...watched(ad, day) };
  }

  // The steps of the version that advice about an ad can be for: the newest one, or in a
  // look back the last one that may have run then. The same as `advice` in ad_steps.py.
  function advice(ads, name, kind, over, day) {
    const ad = ads.find((one) => one.ad === name);
    if (!ad) return null;
    if (ad.whole.length < 2) return { ...steps(ads, name, day), version: null, past: false };
    const some = ad.whole.filter((run) => kind === null || run.kind === kind);
    const fits = some.length ? some : ad.whole;
    let version = fits.at(-1);
    if (over) {
      const there = new Set(ad.days.flatMap((day) => day.could));
      version = [...fits].reverse().find((run) => there.has(run.n)) ?? version;
    }
    const mine = withDays(ad, ad.days.filter((day) => day.run === version.n), [version]);
    const found = steps(ads.map((one) => (one === ad ? mine : one)), name, day);
    return { ...found, version: version.n + 1, past: version !== ad.whole.at(-1) };
  }

  // If people do go on from this ad's page after two other ads or more.
  function works(ad, alike) {
    const rate = (one) => one.found.result[0] / one.found.result[1];
    const enough = (one) => one.found.result[1] >= ENOUGH.result && !one.hidden.result;
    const all = alike.filter(enough);
    const there = (run) => run.kind === ad.kind && run.page === ad.page;
    const here = (ad.page ? alike : [])
      .map(({ one }) => counts(partOf(one, there)))
      .filter(enough)
      .map(rate);
    return here.length >= 2 && middle(here) > 0.8 * middle(all.map(rate));
  }

  // Views, 3-second plays, and plays to a quarter, half, three quarters and the end.
  // Each is a count of its own. One can be higher than the one before it.
  function watched(ad, day) {
    if (!ad.film) return { watched: null };
    const rows = partOf(ad, (run) => run.kind === 'Video').sort((a, b) => a.at - b.at);
    const totals = Array(6).fill(null), dates = totals.map(() => []), paired = [];
    for (const row of rows) {
      const date = day(row.at);
      if (pairedPlays(row) !== null) paired.push(date);
      [row.impressions, ...(row.video ?? [])].forEach((value, n) => {
        if (value === null) return;
        totals[n] = (totals[n] ?? 0) + value;
        dates[n].push(date);
      });
    }
    if (!dates.slice(1).some((days) => days.length)) return { watched: null };
    return { watched: totals, watched_days: dates, stop_days: paired };
  }

  // The biggest first. Every list of versions starts with this order.
  const sorted = (runs) =>
    [...runs].sort((a, b) => less(b.sums.spend, a.sums.spend) || less(a.name, b.name));

  const sumsOf = (runs) => runs.map((run) => run.sums);
  const bigger = (a, b) => less(spendOf(sumsOf(b)), spendOf(sumsOf(a)));

  // Put each thing in the list of its key. The first key comes first.
  function split(list, keyOf) {
    const found = new Map();
    for (const one of list) {
      const key = keyOf(one);
      if (key === undefined) continue;
      if (!found.has(key)) found.set(key, []);
      found.get(key).push(one);
    }
    return found;
  }

  // The days around a change. If every version that may have run is in the same group,
  // they count there. The others are in no group.
  function openDays(ready, ads, key) {
    const runs = [], rest = [];
    for (const ad of ads) {
      const mine = new Map();
      for (const day of ad.days.filter((one) => one.could.length !== 1)) {
        const some = day.could.map((n) => ad.whole[n]);
        const groups = new Set(some.map((run) => ready.groups[key].get(run.name)));
        const [group] = groups;
        if (groups.size !== 1 || !group) {
          rest.push(day);
          continue;
        }
        if (!mine.has(group)) mine.set(group, { run: some.at(-1), days: [] });
        mine.get(group).days.push(day);
      }
      for (const { run, days } of mine.values()) runs.push({ ...run, days, sums: sums(days) });
    }
    return { runs, rest };
  }

  // Each page of the menu with its groups, the one with the most spend first.
  const READ = ['format', 'page']; // These need no label.
  function groupsOf(data, ready, ads, some, rule) {
    const pages = {}, everything = spentBy(ads);
    for (const { key } of data.pages) {
      const group = ready.groups[key];
      const runs = READ.includes(key) ? [...some, ...openDays(ready, ads, key).runs] : some;
      const rows = [...split(runs, (run) => group.get(run.name))].map(([one, mine]) => {
        const row = {
          ...total(mine.map((run) => run.sums)),
          value: one.value,
          name: one.name,
          about: one.about,
          ads: [...new Set(mine.map((run) => run.name))],
          count: new Set(mine.map((run) => run.ad.ad)).size,
          running: new Set(mine.filter((run) => run.ad.running).map((run) => run.ad.ad)).size,
          share: shareOf(sumsOf(mine), everything),
        };
        return { ...row, status: statusOf(row, rule, data.said) };
      });
      const loose = (row) => LOOSE.indexOf(row.value) + 1;
      rows.sort(
        (a, b) =>
          loose(a) - loose(b) ||
          less(millionths(b.spend), millionths(a.spend)) ||
          b.count - a.count,
      );
      pages[key] = rows;
    }
    return pages;
  }

  // The other labels of the ads in one group, each with what those ads did.
  const members = (ready, runs, axis, value) =>
    runs.filter((run) => ready.groups[axis]?.get(run.name)?.value === value);

  function together(data, ready, runs, axis, value) {
    const inside = members(ready, runs, axis, value);
    const found = {};
    for (const other of data.pairs) {
      if (other === axis || !ready.groups[other]) continue;
      const parts = split(inside, (run) => {
        const group = ready.groups[other].get(run.name);
        return group && !group.value.startsWith('@') ? group : undefined;
      });
      if (!parts.size) continue;
      found[other] = [...parts].map(([group, mine]) => ({
        ...total(mine.map((run) => run.sums)),
        value: group.value,
        name: group.name,
        ads: mine.map((run) => run.name),
      }));
    }
    return found;
  }

  // Each theme next to each visual format. ad_ideas.py says what an idea is.
  const MOST = 5;
  function byLook(data, ready, runs, rule) {
    const [theme, look] = ['messaging_theme', 'visual_format'].map((axis) => (run) => {
      const group = ready.groups[axis]?.get(run.name);
      return group && !group.value.startsWith('@') ? group : null;
    });
    const clear = runs.filter((run) => theme(run) && look(run));
    const boxes = split(clear, (run) => `${theme(run).value}\n${look(run).value}`);
    const [themes, looks] = [theme, look].map((of) =>
      [...split(clear, of)]
        .sort((a, b) => bigger(a[1], b[1]) || (a[0].value < b[0].value ? -1 : 1))
        .map(([{ value, name }]) => ({ value, name })),
    );
    const box = (row, column) => {
      const mine = boxes.get(`${row.value}\n${column.value}`);
      if (!mine) return null;
      const all = total(mine.map((run) => run.sums));
      return { ...all, ads: mine.map((run) => run.name), status: statusOf(all, rule, data.said) };
    };
    const rows = themes.map((row) => ({ ...row, cells: looks.map((column) => box(row, column)) }));
    const names = (some) => new Set(some.map((run) => run.ad.ad));
    const missing = names(runs).size - names(clear).size;
    return { columns: looks, rows, missing, ideas: ideas(data, rows, looks) };
  }

  // Empty boxes in line with one that works well. Those with two reasons go first.
  function ideas(data, rows, looks) {
    const best = (pairs, key = 'good') =>
      pairs
        .filter(([, cell]) => cell?.status?.key === key)
        .map(([name, { spend, each, ads }]) => ({ name, spend, each, ads }))
        .reduce((a, b) => (a && millionths(a.spend) >= millionths(b.spend) ? a : b), null);
    // The look, or the message, has only cost more so far.
    const contrary = (pairs) =>
      pairs.some(([, cell]) => ['good', 'usual'].includes(cell?.status?.key))
        ? null
        : best(pairs, 'costly');
    const found = [];
    for (const { value, name, cells } of rows) {
      looks.forEach((look, n) => {
        if (cells[n] || data.no_idea.includes(value) || data.no_idea.includes(look.value)) return;
        const across = looks.map((one, k) => [one.name, cells[k]]);
        const down = rows.map((other) => [other.name, other.cells[n]]);
        const message = best(across), seen = best(down);
        if (!message && !seen) return;
        const against = contrary(message ? down : across);
        found.push({ theme: { value, name }, look: { ...look }, message, seen, against });
      });
    }
    const reasons = ({ message, seen, against }) =>
      (against ? 3 : 0) + (message && seen ? 0 : message ? 1 : 2);
    const behind = ({ message, seen }) => millionths((message ?? seen).spend);
    return found
      .sort((a, b) => reasons(a) - reasons(b) || less(behind(b), behind(a)))
      .slice(0, MOST);
  }

  // What the ads with the same words did together, if two or more of them ran.
  function repeated(data, runs, rule) {
    const here = new Map(runs.map((run) => [run.name, run]));
    const found = {};
    for (const [field, sets] of Object.entries(data.wordings)) {
      found[field] = sets
        .map(([text, names]) => [text, names.filter((name) => here.has(name)).map((name) => here.get(name))])
        .filter(([, mine]) => new Set(mine.map((run) => run.ad.ad)).size > 1)
        .map(([text, mine]) => {
          const all = total(mine.map((run) => run.sums));
          const differ = new Map();
          for (const { name } of mine) {
            const said = data.reworded[field][name];
            if (said) differ.set(said, [...(differ.get(said) ?? []), name]);
          }
          return { ...all, text, differ: [...differ], ads: mine.map((run) => run.name), status: statusOf(all, rule, data.said) };
        })
        .sort((a, b) => less(millionths(b.spend), millionths(a.spend)));
    }
    return found;
  }

  const bits = (number) => {
    let count = 0;
    for (let rest = number; rest; rest &= rest - 1) count += 1;
    return count;
  };
  // When two pictures count as one. look_alike.py says why, and works out the same.
  // A mark is a fingerprint in halves, or the one of a file for a video or plain picture.
  const halves = (mark) => mark.split('-').map((half) => parseInt(half, 16));
  const stepsApart = (one, other) => bits(one[0] ^ other[0]) + bits(one[1] ^ other[1]);
  function closeTo(marks, limit) {
    const steps = marks.map((mark) => (mark.includes('-') ? halves(mark) : null));
    return new Map(
      marks.map((mark, n) => [
        mark,
        new Map(
          marks.flatMap((other, m) => {
            const gap = n === m ? 0 : steps[n] && steps[m] ? stepsApart(steps[n], steps[m]) : 65;
            return gap <= limit ? [[other, gap]] : [];
          }),
        ),
      ]),
    );
  }
  const sortedMarks = (marks) => [...new Set(marks)].sort(less);
  function families(marks, limit) {
    const all = sortedMarks(marks), close = closeTo(all, limit);
    const left = new Set(all), first = new Map();
    while (left.size) {
      let start;
      for (const one of left) if (!start || close.get(one).size > close.get(start).size) start = one;
      const near = [...close.get(start)].sort(([a, m], [b, n]) => m - n || less(a, b));
      const members = [];
      for (const [one] of near) {
        if (members.every((two) => close.get(one).has(two))) members.push(one);
      }
      for (const one of members) {
        first.set(one, start);
        left.delete(one);
      }
      for (const one of left) members.forEach((two) => close.get(one).delete(two));
    }
    return first;
  }
  // Every two marks that are near each other, but in two families.
  function edges(marks, first, limit) {
    const all = sortedMarks(marks), close = closeTo(all, limit);
    const apart = (one, two) => less(one, two) < 0 && first.get(one) !== first.get(two);
    return all.flatMap((one) =>
      [...close.get(one).keys()].filter((two) => apart(one, two)).map((two) => [one, two]),
    );
  }

  // Ads with nearly the same first picture. The ads keep their order in a family.
  function alike(runs, limit) {
    const seen = runs.filter((run) => run.look);
    const first = families(seen.map((run) => run.look), limit);
    return [...split(seen, (run) => first.get(run.look)).values()];
  }

  // Two ads with pictures near each other that no group names together.
  function nearly(runs, groups, limit) {
    const names = new Map();
    for (const run of [...runs].sort((a, b) => less(a.name, b.name))) {
      for (const card of run.cards) names.set(card, [...(names.get(card) ?? []), run.name]);
    }
    const marks = [...names.keys()], pairs = new Set();
    const together = groups.map((group) => new Set(group));
    const apart = (one, two) => one !== two && !together.some((some) => some.has(one) && some.has(two));
    for (const [one, two] of edges(marks, families(marks, limit), limit)) {
      for (const mine of names.get(one)) {
        const other = names.get(two).find((name) => apart(mine, name));
        if (!other) continue;
        pairs.add([mine, other].sort(less).join('\n'));
        break;
      }
    }
    return [...pairs].sort(less).map((pair) => pair.split('\n'));
  }

  // Ads that share a picture which their first pictures don't show, in any order of cards.
  function reused(runs, groups, limit) {
    const first = families(runs.flatMap((run) => run.cards), limit);
    const group = new Map(groups.flatMap((some, n) => some.map((run) => [run.name, n])));
    const pictures = new Map(), shared = new Map();
    for (const run of runs) {
      for (const card of run.cards) {
        const start = first.get(card);
        pictures.set(start, (pictures.get(start) ?? new Set()).add(run.name));
      }
    }
    for (const names of pictures.values()) {
      if (new Set([...names].map((name) => group.get(name))).size < 2) continue;
      const key = [...names].sort(less).join('\n');
      shared.set(key, (shared.get(key) ?? 0) + 1);
    }
    return [...shared]
      .map(([key, count]) => ({ ads: key.split('\n'), pictures: count }))
      .sort((a, b) => less(a.ads.join('\n'), b.ads.join('\n')));
  }

  // How many really different pictures and messages there are behind the ads.
  function variety(data, ready, ads) {
    const runs = sorted(ads.map((ad) => ad.runs.at(-1)));
    const everything = spentBy(ads);
    const share = (some) => shareOf(sumsOf(some), everything);
    const names = (some) => some.map((run) => run.name);
    const label = (axis, run) => {
      const group = ready.groups[axis]?.get(run.name);
      return group && !group.value.startsWith('@') ? group : undefined;
    };
    const limit = data.alike.near, looks = alike(runs, limit), shared = reused(runs, looks, limit);
    const places = (some) => {
      const here = new Set(some.map((run) => run.place));
      const found = data.places.filter(([place]) => here.has(place)).map(([, name]) => name);
      return found.length > 1 ? found : [];
    };
    const labelled = runs.filter((run) => label('need', run) && label('intended_audience', run));
    const message = (run) =>
      `${label('need', run).value}\n${label('intended_audience', run).value}`;
    const messages = split(labelled, message);

    const clear = (run) => label('awareness_cue', run);
    const told = runs.some(clear);
    const knows = (some) => {
      const parts = split(some, (run) => clear(run)?.value ?? '');
      return [...data.knows, ['', 'Not clear']]
        .filter(([value]) => parts.has(value))
        .map(([value, name]) => [name, share(parts.get(value))]);
    };
    const cell = (some) =>
      some
        ? { count: some.length, share: share(some), knows: told ? knows(some) : [], ads: names(some) }
        : null;

    return {
      ads: runs.length,
      pictures: looks.length,
      no_picture: runs.filter((run) => !run.look).length,
      alike: looks
        .filter((some) => some.length > 1)
        .map((some) => ({ ads: names(some), share: share(some), places: places(some) })),
      edges: nearly(runs, [...looks.map(names), ...shared.map((row) => row.ads)], limit),
      reused: shared,
      messages: messages.size,
      message_unknown: runs.length - labelled.length,
      same_message: [...messages.values()]
        .sort(bigger)
        .filter((same) => same.length > 1)
        .map((same) => ({
          says: [label('need', same[0]).name, label('intended_audience', same[0]).name],
          ads: names(same),
          share: share(same),
          places: places(same),
        })),
      grid: messages.size
        ? {
            columns: data.who.map(([, name]) => name),
            rows: data.needs.map(([need, name]) => ({
              name,
              cells: data.who.map(([who]) => cell(messages.get(`${need}\n${who}`))),
            })),
            missing: runs.length - labelled.length,
            apart: share(runs.filter((run) => !labelled.includes(run))),
          }
        : null,
    };
  }

  // Each campaign with its ads, the one with the most spend first.
  function campaigns(ads) {
    const everything = spentBy(ads);
    return [...split(ads, (ad) => ad.campaign)]
      .map(([name, some]) => [name, some, spentBy(some)])
      .sort(([, , a], [, , b]) => less(spendOf(b), spendOf(a)))
      .map(([name, some, mine]) => ({
        ...total(mine),
        name,
        ads: some.map((ad) => ad.ad),
        share: shareOf(mine, everything),
      }));
  }

  // Everything the page shows for one choice of days, campaign, kind and running.
  function look(data, choice = {}) {
    const ready = prepare(data);
    const { start } = ready;
    const at = (day) => Math.round((Date.parse(day) - start) / DAY);
    const span = data.span && data.span.map(at);
    const chosen = span && choice.first ? [at(choice.first), at(choice.last)] : null;
    const fits = (key, value) => value === undefined || value === null || key === value;
    const near = ready.ads.filter(
      (ad) => fits(ad.campaign, choice.campaign) && fits(ad.running, choice.running),
    );
    const { kind = null } = choice;
    const fit = kind === null ? near : ofKind(near, kind);
    const shown = chosen ? within(fit, ...chosen) : fit;
    const runs = sorted(shown.flatMap((ad) => ad.runs));
    const quick = quickLook(shown);
    const rule = ruleOf(shown, data, quick, fit.length < ready.ads.length);
    const open = blocked(shown, data);
    const two = periods(span, chosen, ready.missing);
    const found = changes(fit, two);
    const day = (n) => iso(start + n * DAY);
    const each = (list) =>
      Object.fromEntries(list.map((ad) => [ad.ad, total([sums(ad.days)])]));
    const old = chosen && two && within(fit, ...two[1]);
    return {
      ads: shown,
      // One group: what else its ads have, how that did, and what started in it.
      detail: (axis, value) => {
        const pairs = together(data, ready, runs, axis, value);
        for (const rows of Object.values(pairs)) {
          for (const row of rows) row.status = statusOf(row, rule, data.said);
        }
        const inside = new Set(members(ready, runs, axis, value).map((run) => run.ad.ad));
        const mine = shown.filter((ad) => inside.has(ad.ad));
        return { pairs, months: started(mine, rule, chosen ?? span, data.said, start).months };
      },
      span: chosen ? [choice.first, choice.last] : data.span,
      missing: ready.missing.map((gap) => gap.map(day)),
      quick,
      rule,
      blocked: open && { days: open.days.map(day), span: open.span && open.span.map(day) },
      none: rule || open ? null : noAverage(shown),
      total: total(shown.map((ad) => sums(ad.days))),
      each: each(shown),
      before: old && {
        first: day(two[1][0]),
        last: day(two[1][1]),
        total: total(old.map((ad) => sums(ad.days))),
        each: each(old),
      },
      time: overTime(shown, chosen ?? span, start),
      changes: found,
      moved: moved(fit, shown, rule, two, found, data.said, start),
      steps: (name) => steps(shown, name, day),
      advice: (name) => advice(shown, name, kind, Boolean(chosen) && chosen[1] < span[1], day),
      started: started(shown, rule, chosen ?? span, data.said, start),
      campaigns: campaigns(shown),
      pages: groupsOf(data, ready, shown, runs, rule),
      // Days that belong to no kind and to no landing page, because an ad changed then.
      open: Object.fromEntries(READ.map((key) => [key, left(openDays(ready, shown, key).rest)])),
      unsorted: kind === null ? null : unsorted(near, kind, chosen),
      variety: variety(data, ready, shown),
      looks: byLook(data, ready, runs, rule),
      words: repeated(data, runs, rule),
    };
  }

  // Calendar dates are already in the reporting timezone. A missing day is not a zero.
  // Delivery is based on positive impressions. Never feed this back into a creative label.
  function delivery(ads, first) {
    if (!first) return [];
    const start = Date.parse(first);
    const months = new Map();
    for (const ad of ads) {
      for (const day of ad.days) {
        const date = iso(start + day.at * DAY), key = date.slice(0, 7);
        if (!months.has(key)) months.set(key, []);
        months.get(key).push({ ad: ad.ad, day, date });
      }
    }
    return [...months.keys()].sort().map((month) => {
      const rows = months.get(month);
      const totals = sums(rows.map((r) => r.day));
      const dates = [...new Set(rows.map((r) => r.date))].sort();
      const delivered = rows.filter((r) => r.day.impressions > 0);
      const last = new Date(month + '-01T00:00:00Z');
      last.setUTCMonth(last.getUTCMonth() + 1, 0);
      const days = last.getUTCDate();
      return {
        month,
        first: dates[0],
        last: dates.at(-1),
        reported_days: dates.length,
        days_in_month: days,
        partial_range: dates.length !== days,
        ad_days: rows.length,
        delivery_days: new Set(delivered.map((r) => r.date)).size,
        delivered_ads: new Set(delivered.map((r) => r.ad)).size,
        missing_impressions: totals.unseen,
        known_impressions: totals.unseen === totals.days ? null : totals.impressions,
        impressions: totals.unseen ? null : totals.impressions,
        missing_spend: totals.blank,
        spend: totals.blank ? null : fixed(totals.spend, MILLION, 6),
      };
    });
  }

  return { look, whose, percent, families, edges, delivery };
})();
