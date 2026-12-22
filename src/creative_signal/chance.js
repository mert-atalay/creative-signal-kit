// Could luck alone explain the gap between two ads? Exact tests, no libraries, no network.
// "Clear" means luck would give a result this unusual less than 5 times in 100.
const chance = (() => {
  const CLEAR = 0.05;
  const MOST = 1e9; // Larger counts would freeze the page.
  const ENOUGH = 20; // Results per ad. The formulas for a target are wrong below this.
  // Textbook targets for that cut-off. Exact tests on whole leads are a little stricter,
  // so in practice a real gap turns out clear about 3 times out of 4.
  const SURE = 1.96 + 0.8416;

  // Walk outward from the most likely split until the rest no longer matters.
  // The answer is the share of splits no more likely than the one that was seen.
  function unusual(seen, low, high, peak, ratio) {
    const weights = [1];
    let found = seen === peak ? 1 : 0;
    for (const side of [1, -1]) {
      let k = peak,
        w = 1;
      while (side > 0 ? k < high : k > low) {
        w = side > 0 ? w * ratio(k) : w / ratio(k - 1);
        k += side;
        if (w < 1e-18) break;
        weights.push(w);
        if (k === seen) found = w;
      }
    }
    let all = 0,
      tail = 0;
    for (const w of weights) {
      all += w;
      if (w <= found * (1 + 1e-9)) tail += w;
    }
    return found ? tail / all : 0;
  }

  // If both ads really cost the same per result, results split the way spend did.
  function cost(resultsA, resultsB, spendA, spendB) {
    const n = resultsA + resultsB,
      odds = spendB / spendA,
      peak = Math.min(n, Math.floor((n + 1) * (spendB / (spendA + spendB))));
    return unusual(resultsB, 0, n, peak, (k) => ((n - k) / (k + 1)) * odds);
  }

  // If both ads bring equally good leads, good ones split the way leads did (Fisher).
  function share(goodA, allA, goodB, allB) {
    const good = goodA + goodB,
      low = Math.max(0, good - allA),
      high = Math.min(allB, good),
      typical = Math.floor(((good + 1) * (allB + 1)) / (allA + allB + 2)),
      peak = Math.min(high, Math.max(low, typical));
    return unusual(
      goodB,
      low,
      high,
      peak,
      (k) => ((good - k) / (k + 1)) * ((allB - k) / (allA - good + k + 1)),
    );
  }

  // Results per ad for a clear answer, if the real gap is the one on screen.
  function neededForCost(a, b) {
    const gap = Math.log(a / b);
    return gap ? 2 * (SURE / gap) ** 2 : null;
  }
  function neededForShare(a, b) {
    if (a === b) return null;
    const mid = (a + b) / 2,
      same = Math.sqrt(2 * mid * (1 - mid)),
      apart = Math.sqrt(a * (1 - a) + b * (1 - b));
    return ((1.96 * same + 0.8416 * apart) / (a - b)) ** 2;
  }

  function compare(first, second) {
    const ads = [first, second],
      given = (n) => Number.isFinite(n) && n >= 0;
    if (!ads.every((ad) => given(ad.spend) && given(ad.leads))) return { status: 'missing' };
    if (!ads.every((ad) => ad.spend > 0)) return { status: 'spend' };
    const graded = ads.filter((ad) => given(ad.good)).length;
    if (graded === 1) return { status: 'one_good' };
    if (graded && ads.some((ad) => ad.good > ad.leads)) return { status: 'good' };
    if (ads.some((ad) => ad.leads > MOST)) return { status: 'large' };

    const spend = ads.map((ad) => ad.spend),
      leads = ads.map((ad) => ad.leads),
      good = graded ? ads.map((ad) => ad.good) : null,
      results = good || leads,
      unit = good ? 'good lead' : 'lead';
    if (!results[0] && !results[1]) return { status: 'empty', unit };

    // Reports can hold part of a lead. Costs keep it. The tests count whole ones.
    const whole = (list) => list.map((n) => Math.round(n)),
      each = results.map((n, i) => (n ? spend[i] / n : null)),
      p = cost(...whole(results), ...spend),
      both = each[0] != null && each[1] != null,
      cheaper = each[0] === each[1] ? null : each[1] == null || each[0] < each[1] ? 'A' : 'B';
    // "needed" is always in leads per ad. It stays empty when there is too little to go on.
    const target = both && p >= CLEAR ? neededForCost(...each) : null;
    const money = {
      a: each[0],
      b: each[1],
      p,
      clear: p < CLEAR,
      better: each[0] == null ? 'B' : cheaper,
      gap: both ? 1 - Math.min(...each) / Math.max(...each) : null,
      needed: target >= ENOUGH ? target : null,
    };

    let quality = null;
    if (good && leads[0] && leads[1]) {
      const [a, b] = good.map((n, i) => n / leads[i]),
        [goodA, goodB] = whole(good),
        q = share(goodA, whole(leads)[0], goodB, whole(leads)[1]),
        enough = q >= CLEAR ? neededForShare(a, b) : null;
      quality = {
        a,
        b,
        p: q,
        clear: q < CLEAR,
        better: a === b ? null : a > b ? 'A' : 'B',
        needed: enough >= ENOUGH ? enough : null,
      };
      if (money.needed) money.needed *= (1 / a + 1 / b) / 2;
    }
    return { status: 'ready', unit, spend, leads, good, cost: money, quality };
  }

  // Finishes the sentence "With two identical ads, a result this unusual happens ..."
  function often(p) {
    if (p < 0.001) return 'less than 1 time in 1,000';
    if (p < 0.01) return 'less than 1 time in 100';
    const times = Math.round(p * 100);
    // Say which side of the cut-off it is, so the words never contradict the verdict.
    if (times === 5)
      return (p < CLEAR ? 'just under' : p > CLEAR ? 'just over' : 'exactly') + ' 5 times in 100';
    if (times > 99) return 'almost every time';
    return 'about ' + times + (times === 1 ? ' time' : ' times') + ' in 100';
  }
  return { CLEAR, cost, share, neededForCost, neededForShare, compare, often };
})();
