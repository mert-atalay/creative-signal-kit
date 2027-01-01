// The numbers of My ads, for the days and ads someone chooses. Nothing here touches the
// page. ad_groups.py, ad_days.py and ad_status.py work out the same for briefs and
// answers, and tests/test_same_numbers.py compares every number.
'use strict';
const numbers = (() => {
  const RESULTS = 5; // Without an amount from the person, enough is what five results cost.
  const FEW = 3; // Each period needs at least this many results.
  const PRIOR_RESULTS = 8; // Start with the equivalent of an ordinary ad.
  const READY = 43n; // Enough information to call a small gap ordinary.
  const CLEAR = 0.90;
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

  // What the versions of one ad add up to. They never share a day, so its days add up.
  const ofOne = (rows) => {
    const row = total(rows);
    return { ...row, longest: row.known };
  };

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

  const baseAd = (name) => name.replace(/-v\d+$/, '');

  // What a result costs on average and how much spend is enough, or null.
  function ruleOf(ads, data, quick, some) {
    let count = 0, paid = 0n;
    // Keep the exact contributing totals so each comparison can remove the
    // entire ad, even when the row being judged covers just one of its versions.
    const by_ad = Object.create(null);
    for (const ad of ads) {
      const row = sums(ad.days);
      if (!row.known || row.unknown || row.bare) continue;
      const id = baseAd(ad.ad), prior = by_ad[id];
      by_ad[id] = prior
        ? [String(BigInt(prior[0]) + row.paid), prior[1] + row.count]
        : [String(row.paid), row.count];
      count += row.count;
      paid += row.paid;
    }
    if (!paid || (!count && !(data.goal && data.minimum))) return null;
    const results = MILLION * BigInt(count);
    const enough = paid * BigInt(RESULTS);
    if (data.minimum) quick = 0;
    const loaded = daysOf(ads).size;
    return {
      average: count ? fixed(paid, results, paid >= results ? 2 : 6) : null,
      minimum: data.minimum || fixed(enough, results, enough >= 10n * results ? 0 : 2),
      own: Boolean(data.minimum),
      goal: data.goal,
      results: RESULTS,
      quick,
      loaded: quick && quick < loaded ? loaded : 0, // Most of them have no results.
      currency: data.currency,
      ads: Object.keys(by_ad).length,
      basis: { paid: String(paid), count, by_ad },
      some,
    };
  }

  // If a result cost so many tenths of an amount or less. A click can cost less than a
  // cent, so this never uses the rounded cost.
  const atMost = (row, amount, tenths) =>
    millionths(row.paid) * 10n <= millionths(amount) * tenths * BigInt(row.results);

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

  // Sum both tails from the observed count. The fixed-cost case has no
  // finite upper endpoint. The order of operations matches ad_status.py.
  function chance(paid, results, spend, count = null, times = 1) {
    const m = (Number(paid * BigInt(count ?? 1)) / Number(spend) + PRIOR_RESULTS) / times;
    const top = results + PRIOR_RESULTS - 1;
    const n = count === null ? Infinity : top + count;
    let low = 1, high = 0, term = 1;
    for (let j = top; j > 0; j--) {
      term *= count === null ? j / m : j / (n - j + 1) * count / m;
      low += term;
      if (!Number.isFinite(low)) return 1;
      if (term < 1e-18 * low) break;
    }
    term = 1;
    for (let j = top; j < n; j++) {
      term *= count === null ? m / (j + 1) : (n - j) / (j + 1) * m / count;
      high += term;
      if (!Number.isFinite(high)) return 0;
      if (term < 1e-18 * high) break;
    }
    return 1 / (1 + high / low);
  }

  function peers(rule, id) {
    if (rule.goal) return [millionths(rule.goal), null];
    const { paid, count, by_ad } = rule.basis;
    const [own, came] = by_ad[baseAd(id)] ?? ['0', 0];
    return [BigInt(paid) - BigInt(own), count - came];
  }

  // All money thresholds, including the exact 80% and 120% boundaries,
  // use integer millionths. Only the chance calculation uses floating point.
  function adVerdict(paid, results, spend, count = null) {
    const cost = paid * BigInt(count ?? 1), target = spend * BigInt(results);
    const information = cost + BigInt(PRIOR_RESULTS) * spend;
    const high = !results || 5n * cost >= 6n * target;
    if (count === null) {
      if (results && cost <= target) {
        return { key: chance(paid, results, spend, null, 1.2) >= CLEAR ? 'good' : 'open' };
      }
      if (high) {
        return { key: 1 - chance(paid, results, spend) >= CLEAR ? 'costly' : 'open' };
      }
      return { key: information >= READY * spend ? 'usual' : 'open' };
    }

    const low = results > 0 && 5n * cost <= 4n * target;
    const n = BigInt(count);
    const ordinary = { key: 'usual', leans: null, in_100: null };
    if (!low && !high && information * (n - READY) >= READY * n * spend) return ordinary;
    const cheaper = chance(paid, results, spend, count);
    const dearer = 1 - cheaper;
    if (!low && !high && Math.max(cheaper, dearer) >= CLEAR) return ordinary;

    const key = low && cheaper >= CLEAR ? 'good' : high && dearer >= CLEAR ? 'costly' : 'open';
    const side = cost < target ? 'cheaper' : 'dearer';
    const weight = cost < target ? cheaper : dearer;
    if (cost === target || weight < 0.60) return { key, leans: null, in_100: null };
    return { key, leans: side, in_100: Math.min(99, Math.floor(weight * 100)) };
  }

  function resultPrice(paid, count, currency) {
    const n = BigInt(count);
    if (paid && paid < n) return 'less than ' + money('0.000001', currency);
    return money(fixed(paid, MILLION * n, paid < CENT * n ? 6 : 2), currency);
  }

  function adStatus(row, rule, names, id) {
    const [spend, count] = peers(rule, id);
    if (!spend || count === 0) {
      return { key: 'early', name: names.status.early, why: 'There is no other ad with results to compare it with.' };
    }
    const paid = millionths(row.paid);
    const state = adVerdict(paid, row.results, spend, count);
    const expected = (2n * paid * BigInt(count ?? 1) + spend) / (2n * spend);
    const basis = rule.goal ? 'your goal' : 'the other ads’ cost per result';
    let why = row.results
      ? `A result cost ${resultPrice(paid, row.results, rule.currency)}.`
      : `No result came of it yet. At ${basis}, this spend would normally bring about ${expected} ${expected === 1n ? 'result' : 'results'}.`;
    if (count === null) {
      why += ` Your goal is ${money(rule.goal, rule.currency)}.`;
      if (state.key === 'open') {
        const side = row.results && paid <= spend * BigInt(row.results) ? 'meets' : 'is over';
        why += ` So far it ${side} your goal, but with so few results that can be luck.`;
      }
    } else {
      const aim = resultPrice(spend, count, rule.currency);
      why += ` A result in ${rule.some ? 'the other ads you see' : 'your other ads'} cost ${aim}.`;
      if (state.key === 'open') {
        why += state.leans
          ? ` It looks ${state.leans}, but that could be luck. The chance it really is ${state.leans} is ${state.in_100} in 100.`
          : ' There is no clear difference so far.';
      }
    }
    const name = state.key === 'usual' && rule.goal ? names.near : names.status[state.key];
    return { ...state, name, why };
  }

  // Which numbers are missing. The spend and the results each say so on their own.
  const open = row => [
    row.blank && 'The spend of some days is missing.',
    (row.results === null || row.unknown) && 'Some days have no number of results.',
  ].filter(Boolean).join(' ');
  const short = (rule) =>
    rule.loaded
      ? `Only ${counted(rule.quick, rule.loaded)}. That is too short to say.`
      : `${rule.quick === 1 ? 'One day is' : `${rule.quick} days are`} too short to say.`;

  // Why an ad's numbers can't be judged yet, or nothing if they can.
  function unready(row, rule, ignoreMinimum = false) {
    const least = ignoreMinimum ? 0n : millionths(rule.minimum);
    if (rule.quick) return short(rule);
    if (millionths(row.exact) < least) {
      if (row.blank) return 'The spend of some days is missing.';
      return `It spent less than ${money(rule.minimum, rule.currency)}.`;
    }
    if (row.results === null || row.unknown) return open(row);
    if (millionths(row.paid) < least) {
      return `Only ${money(row.paid, rule.currency)} of its spend is from days with a number of results.`;
    }
    if (partly(row, rule)) return `Only ${counted(row.known, row.days)}.`;
    return row.blank ? open(row) : '';
  }

  // What one ad's own numbers say. Several ads together get a pattern instead.
  function statusOf(row, rule, names, adId, ignoreMinimum = false) {
    if (!rule) return null;
    const why = unready(row, rule, ignoreMinimum);
    return why ? { key: 'early', name: names.status.early, why } : adStatus(row, rule, names, adId);
  }

  // What several ads with one label show together. ad_patterns.py says why, and works out
  // the same. An ad that got no result is the dearest there is.
  const MANY = 5;
  const LUCK = 20n;
  function costlier([paid, count], [spend, results]) {
    if (!count || !results) return (count ? 0 : 1) - (results ? 0 : 1);
    return less(paid * BigInt(results), spend * BigInt(count));
  }

  // The ads that are surely in the cheaper and in the dearer half, the cheapest first.
  function halvesOf(ranked) {
    const size = ranked.length >> 1;
    const same = (a, b) => !costlier(ranked[a].cost, ranked[b].cost);
    let low = size, high = ranked.length - size;
    if (size && same(low - 1, low)) {
      const edge = low;
      while (low && same(low - 1, edge)) low -= 1;
    }
    if (size && same(high - 1, high)) {
      const edge = high - 1;
      while (high < ranked.length && same(high, edge)) high += 1;
    }
    return [ranked.slice(0, low), ranked.slice(high)];
  }

  function choose(n, k) {
    if (k < 0 || k > n) return 0n;
    let ways = 1n;
    for (let j = 1; j <= Math.min(k, n - k); j++) ways = (ways * BigInt(n - j + 1)) / BigInt(j);
    return ways;
  }

  // If random labels put so many of these ads in this half 5 times in 100 or less.
  function rare(ads, labelled, half, found) {
    const rest = ads - half, every = choose(ads, labelled);
    let k = Math.max(found, labelled - rest);
    let term = choose(half, k) * choose(rest, labelled - k), ways = term;
    while (k < Math.min(half, labelled) && LUCK * ways <= every) {
      // One more of them in this half. The division never leaves a remainder.
      term *= BigInt((half - k) * (labelled - k));
      k += 1;
      term /= BigInt(k * (rest - labelled + k));
      ways += term;
    }
    return LUCK * ways <= every;
  }

  const togetherCost = (rows) =>
    rows.reduce(([paid, count], { cost }) => [paid + cost[0], count + BigInt(cost[1])], [0n, 0n]);
  const muchLess = ([paid, count], [spend, results]) =>
    count > 0n && 5n * paid * results <= 4n * spend * count;
  const muchMore = ([paid, count], [spend, results]) =>
    results > 0n && (!count || 5n * paid * results >= 6n * spend * count);

  const adsIn = (count) => `${count} ${count === 1 ? 'ad' : 'ads'}`;

  function tooFew(count, judged, unlike, others) {
    const takes = `It takes ${MANY} to see a pattern.`;
    if (judged >= MANY && unlike < MANY) {
      return `${judged} ads with this can be compared, but some are the same ad again. Only ${unlike} ${unlike === 1 ? 'is' : 'are'} different. ${takes}`;
    }
    if (judged >= MANY && !others) {
      return 'No ad without this can be compared, so there is nothing to see.';
    }
    if (judged === count) return `Only ${adsIn(count)} ${count === 1 ? 'has' : 'have'} this. ${takes}`;
    const some = judged ? `Only ${judged}` : 'None';
    return `${some} of the ${adsIn(count)} with this ${judged === 1 ? 'has' : 'have'} enough spend and complete numbers. ${takes}`;
  }

  function whyPattern(key, count, judged, unlike, [cheaper, dearer], seldom, rule) {
    const all = rule.some ? 'the ads you see' : 'your ads';
    const mine = `${unlike} ${unlike < judged ? 'different ' : ''}ads with this${judged < count ? ' that can be compared' : ''}`;
    const be = (number) => (number === 1 ? 'is' : 'are');
    if (key === 'good') {
      return `${cheaper} of the ${mine} ${be(cheaper)} in the cheaper half of ${all}. Meta chose who saw them, so test it.`;
    }
    if (key === 'costly') {
      return `${dearer} of the ${mine} ${be(dearer)} in the dearer half of ${all}. Meta chose who saw them, so test the idea again before you drop it.`;
    }
    const said = `${cheaper} of the ${mine} ${be(cheaper)} in the cheaper half of ${all} and ${dearer} in the dearer half.`;
    if (!seldom.some(Boolean)) return `${said} Luck alone often gives that.`;
    return `${said} But together they don’t cost at least 20% ${seldom[0] ? 'less' : 'more'} than the others.`;
  }

  // A function that says what one row of these ads shows. A row comes as its versions.
  function judgeOf(ads, rule, names) {
    if (!rule) return () => null;
    const costOf = (row) =>
      unready(row, rule) || row.blank ? null : [millionths(row.paid), row.results];
    const copy = new Map(ads.map((ad) => [ad.ad, ad.copy]));
    const everyone = (rule.quick ? [] : ads)
      .map((ad) => ({ ad: ad.ad, cost: costOf(total([sums(ad.days)])) }))
      .filter((row) => row.cost)
      .sort((a, b) => costlier(a.cost, b.cost));
    // An ad's own answer and its cost. Most ads stand in many rows the same way.
    const kept = new Map();
    const own = (ad, some) => {
      if (some.length === 1 && kept.has(some[0])) return kept.get(some[0]);
      const row = ofOne(some.map((run) => run.sums));
      const found = { key: statusOf(row, rule, names, ad).key, cost: rule.quick ? null : costOf(row) };
      if (some.length === 1) kept.set(some[0], found);
      return found;
    };
    // Copies of one ad together, the cheapest first, so they prove nothing twice.
    const once = (rows) => {
      const sets = split(rows, ({ ad }) => copy.get(ad) ?? ad);
      return [...sets.values()]
        .map((some) => ({ cost: togetherCost(some) }))
        .sort((a, b) => costlier(a.cost, b.cost));
    };
    return (runs) => {
      const inside = split(runs, (run) => run.ad.ad);
      const tally = { good: 0, usual: 0, costly: 0, early: 0, open: 0 }, mine = [];
      for (const [ad, some] of inside) {
        const { key, cost } = own(ad, some);
        tally[key] += 1;
        if (cost) mine.push({ ad, cost });
      }
      const others = once(everyone.filter((row) => !inside.has(row.ad)));
      const different = once(mine), unlike = different.length;
      // Both lists are in order already, so they only need to come together.
      const ranked = [];
      let next = 0;
      for (const row of others) {
        while (next < unlike && costlier(different[next].cost, row.cost) <= 0) ranked.push(different[next++]);
        ranked.push(row);
      }
      const halves = halvesOf([...ranked, ...different.slice(next)]), held = new Set(different);
      const in_ = halves.map((half) => half.filter((row) => held.has(row)).length);
      const parts = names.tally
        .filter(([key]) => tally[key])
        .map(([key, ...forms]) => {
          const [one, more] = key === 'usual' && rule.goal ? names.tally_near : forms;
          return `${tally[key]} ${tally[key] === 1 ? one : more}`;
        });
      const found = {
        tally,
        says: `${adsIn(inside.size)}: ${parts.join(', ')}.`,
        ads: inside.size,
        judged: mine.length,
        cheaper_half: in_[0],
        dearer_half: in_[1],
      };
      if (rule.quick) return { key: 'early', name: names.too_soon, why: short(rule), ...found };
      const say = (key, why) => ({ key, name: names.patterns[key], why, ...found });
      if (unlike < MANY || !others.length) {
        return say('early', tooFew(inside.size, mine.length, unlike, others.length));
      }
      const n = unlike + others.length;
      const seldom = halves.map((half, side) => rare(n, unlike, half.length, in_[side]));
      const [ours, theirs] = [togetherCost(mine), togetherCost(others)];
      const key =
        seldom[0] && muchLess(ours, theirs)
          ? 'good'
          : seldom[1] && muchMore(ours, theirs)
            ? 'costly'
            : 'usual';
      return say(key, whyPattern(key, inside.size, mine.length, unlike, in_, seldom, rule));
    };
  }

  // The new ads week by week, and how far each one got in the chosen days.
  function started(ads, rule, span, names, start) {
    const day = (at) => iso(start + at * DAY);
    const found = ads
      .filter(({ began }) => began !== null && began >= span[0])
      .map((ad) => {
        const row = total([sums(ad.days)]), status = statusOf(row, rule, names, ad.ad);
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

  // How each ad's spend moved from the days before to the chosen ones. An ad that began
  // after the first of the days before is left out, and so is one that got more only
  // because it was on for more days.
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
      else if (before && !blank && (ad.began ?? -1) <= two[1][0]) {
        const up = now * 10n >= before * 12n,
          down = now * 10n <= before * 8n;
        const [on, then] = two.map(([first, last]) =>
          BigInt(ad.days.filter((day) => day.at >= first && day.at <= last && ran(day)).length),
        );
        // One day says little about a week.
        if (up && (then * 2n < on || now * then * 10n < before * on * 12n)) continue;
        found[ad.ad] = {
          kind: up ? 'up' : down ? 'down' : 'steady',
          spend: Number(fixed(now - before, before, 12)),
        };
      }
    }
    return found;
  }

  // Ads where what they cost and what they got don't go together.
  function uneven(ads, rule, names) {
    if (!rule || rule.quick) return [];
    const rows = ads
      .map((ad) => ({ ad, ...total([sums(ad.days)]) }))
      .filter((row) => !row.blank)
      .map((row) => ({ ...row, spent: millionths(row.exact) }));
    // Zero spend can qualify as inexpensive, but it does not set usual spend.
    const positive = rows.filter((row) => row.spent);
    if (!positive.length) return [];
    const all = positive.reduce((sum, row) => sum + row.spent, 0n);
    const count = BigInt(positive.length);
    const on = (some) =>
      BigInt(new Set(some.flatMap((ad) => ad.days.filter(ran).map((day) => day.at))).size);
    const days = on(ads);
    const cheap = [], dear = [];
    for (const row of rows) {
      const share = row.spent * count;
      const little = share * 2n < all;
      if (!little && share < all) continue;
      // On the days it was on, it got more than that.
      const own = on([row.ad]);
      if (little && own && share * days * 2n >= all * own) continue;
      const state = statusOf(row, rule, names, row.ad.ad, little);
      if (little && state.key === 'good') cheap.push(row.ad);
      if (!little && state.key === 'costly') dear.push(row.ad);
    }
    return [cheap, dear];
  }

  // Both the size of the cost change and its direction must be clear.
  function dearer(was, now) {
    if ([was, now].some((row) => row.each === null || row.results < FEW)) return false;
    const paid = millionths(now.paid), spend = millionths(was.paid);
    if (!spend) return false;
    const old = spend * BigInt(now.results);
    const late = paid * BigInt(was.results);
    if (late * 5n <= old * 4n) return chance(paid, now.results, spend, was.results) >= 0.95;
    if (late * 5n >= old * 6n) return 1 - chance(paid, now.results, spend, was.results) >= 0.95;
    return false;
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
    uneven(shown, rule, said).forEach((ads, n) => {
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
  function groupsOf(data, ready, ads, some, judge) {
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
        return { ...row, status: one.value.startsWith('@') ? null : judge(mine) };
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

  function together(data, ready, runs, axis, value, judge) {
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
        status: judge(mine),
      }));
    }
    return found;
  }

  // Each theme next to each visual format. ad_ideas.py says what an idea is.
  const MOST = 5;
  function byLook(data, ready, runs, rule, judge) {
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
      return { ...all, ads: mine.map((run) => run.name), status: judge(mine) };
    };
    // Each ad of a box with its own answer. Only an ad by itself starts an idea.
    const alone = (row, column) =>
      [...split(boxes.get(`${row.value}\n${column.value}`) ?? [], (run) => run.ad.ad)].map(
        ([ad, some]) => {
          // The newest version that has enough to judge speaks for the ad, with its own
          // numbers. If none has, all of them together do, under the name of the ad.
          const tries = [...some].sort((a, b) => b.n - a.n).map((run) => [run.name, [run.sums]]);
          if (some.length > 1) tries.push([ad, some.map((run) => run.sums)]);
          let found;
          for (const [name, sums] of tries) {
            const row = ofOne(sums);
            const key = statusOf(row, rule, data.said, ad)?.key;
            found = { key, ad: name, each: row.each, spend: row.spend };
            if (key !== 'early') break;
          }
          return found;
        },
      );
    const rows = themes.map((row) => ({ ...row, cells: looks.map((column) => box(row, column)) }));
    const names = (some) => new Set(some.map((run) => run.ad.ad));
    const missing = names(runs).size - names(clear).size;
    // If any ad in this table works well by itself, so that it can start an idea.
    const starts = themes.some((row) =>
      looks.some((column) => alone(row, column).some((one) => one.key === 'good')));
    return { columns: looks, rows, missing, starts, ideas: ideas(data, rows, looks, alone) };
  }

  // Empty boxes in line with an ad that works well. Those with two reasons go first.
  function ideas(data, rows, looks, alone) {
    const best = (line, key = 'good') =>
      line
        .filter((one) => one.key === key)
        .map(({ name, ad, each, spend }) => ({ name, ad, each, spend }))
        .reduce((a, b) => (a && millionths(a.spend) >= millionths(b.spend) ? a : b), null);
    // The look, or the message, has only cost more so far.
    const contrary = (line) =>
      line.some((one) => ['good', 'usual'].includes(one.key)) ? null : best(line, 'costly');
    const named = (name, some) => some.map((one) => ({ ...one, name }));
    const found = [];
    for (const { value, name, cells } of rows) {
      looks.forEach((look, n) => {
        if (cells[n] || data.no_idea.includes(value) || data.no_idea.includes(look.value)) return;
        const across = looks.flatMap((one) => named(one.name, alone({ value }, one)));
        const down = rows.flatMap((other) => named(other.name, alone(other, look)));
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
  function repeated(data, runs, judge) {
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
          return { ...all, text, differ: [...differ], ads: mine.map((run) => run.name), status: judge(mine) };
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
              // They answer it too. Only who they speak to isn't clear.
              open: names(
                runs.filter((run) => !labelled.includes(run) && label('need', run)?.value === need),
              ),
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
    const rule = ruleOf(shown, data, quick, Boolean(chosen || kind || fit.length < ready.ads.length));
    const judge = judgeOf(shown, rule, data.said);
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
        const pairs = together(data, ready, runs, axis, value, judge);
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
      // What each ad's own numbers say, for all days in view.
      own: Object.fromEntries(
        shown.map((ad) => [ad.ad, statusOf(total([sums(ad.days)]), rule, data.said, ad.ad)]),
      ),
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
      pages: groupsOf(data, ready, shown, runs, judge),
      // Days that belong to no kind and to no landing page, because an ad changed then.
      open: Object.fromEntries(READ.map((key) => [key, left(openDays(ready, shown, key).rest)])),
      unsorted: kind === null ? null : unsorted(near, kind, chosen),
      variety: variety(data, ready, shown),
      looks: byLook(data, ready, runs, rule, judge),
      words: repeated(data, runs, judge),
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

  // If the newest day is more than so many days back. The same as is_old in week.py.
  const old = (newest, today, after) => (Date.parse(today) - Date.parse(newest)) / DAY > after;

  return { look, whose, percent, families, edges, delivery, old };
})();
