// Read an AI chat's answer to the label prompt. Text in, plain data out. No page, no network.
// Nothing is guessed. What doesn't match stays out until a person picks.
const chatLabels = (() => {
  const SOURCES = ['headline', 'primary', 'platform_cta', 'ocr', 'pixels'];
  // How a chat names the words typed under the prompt, and the picture.
  const NAMES = {
    headline: /\bheadlines?\b/i,
    primary: /\b(?:text|copy|post|caption|body)\b/i,
    platform_cta: /\bbuttons?\b/i,
  };
  const PICTURE = /\b(?:picture|image|photo|photograph|scene|background|foreground)\b/i;
  const IN_PICTURE = /^\W*(?:picture|image|photo)\b/i;
  const NOT_IN_PICTURE = /\([^()]*\boutside the (?:picture|image|photo)\b[^()]*\)/gi;
  const JOINED = /^(?:\P{L}|\b(?:and|or|then|plus|the|a)\b)*$/iu;
  // The prompt asks for the ad's name in the top left cell.
  const NAME = /^[\s|*_#]*(ad)[^\S\r\n]([a-z])(?:[\s*_:]*$|\b[^|\t\n]{0,30}[|\t])/im;
  const LETTER = /[\p{L}\p{N}]/u;
  // Marks nobody sees, such as a soft hyphen. Web pages and chats leave them in a copy.
  const HIDDEN = /[\u00AD\u200B\u2060\uFEFF]/g;
  const LABEL = /^(?:question|q|#)?\s*(\d{1,2})(?:\s*[.):](?!\d)|\s|$)/i;
  const BARE = /^(?:question|q|#)?\s*\d{1,2}\s*[.):]?$/i;
  const SURE =
    /^(?:[~≈]|about|around|approx\.?)?\s*(\d{1,3}(?:[.,]\d+)?)\s*(%|percent|\/\s*100)?(?:\s+sure)?$/i;

  // Compare words only. Case, punctuation and spacing differ between a chat and a form.
  const plain = (s) =>
    s
      .replace(HIDDEN, '')
      .normalize('NFKC')
      .toLowerCase()
      .replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ')
      .trim();
  const tidy = (s) =>
    s
      .replace(/<br\s*\/?>/gi, ' ')
      // Some chats escape their marks, as in 1\. or 95\%.
      .replace(/\\([!-/:-@[-`{-~])/g, '$1')
      .replace(/\*+|`+|__+/g, '')
      .replace(/\s+/g, ' ')
      .trim();

  // Copied from the chat's copy button (bars) or from its window (tabs).
  function cells(line) {
    if (line.replace(/\\\|/g, '').includes('|'))
      return line
        .trim()
        .replace(/\\\|/g, '\u0001')
        .replace(/^\||\|$/g, '')
        .split('|')
        .map((s) => tidy(s.replace(/\u0001/g, '|')));
    return line.includes('\t') ? line.split('\t').map(tidy) : null;
  }
  const lines = (text) => text.split(/\r\n?|\n/).filter((line) => line.trim());
  function tables(text) {
    const found = [];
    let open = null;
    for (const line of lines(text)) {
      const row = cells(line);
      if (row && !open) found.push((open = []));
      if (row) open.push(row);
      else open = null;
    }
    // A narrower table is something else, such as a list of answers to check.
    return found.filter((rows) => rows.some((row) => row.length >= 4));
  }
  // Some pages copy every cell onto a line of its own.
  function stacked(text, questions) {
    const rows = [];
    for (const line of lines(text).map(tidy)) {
      const q = question([line], questions);
      // Numbers that start again belong to the lists under the table.
      if (q && rows.length && q.n <= rows.at(-1).q.n) break;
      if (q) rows.push({ q, row: [line] });
      else if (rows.length && rows.at(-1).row.length < 4) rows.at(-1).row.push(line);
    }
    return rows.filter(({ row }) => row.length > 1);
  }

  // Chats shorten the questions, so the number leads. The exact words also count.
  function question(row, questions) {
    const number = LABEL.exec(row[0]);
    return number
      ? questions.find((q) => q.n === Number(number[1]))
      : questions.find((q) => plain(q.ask) === plain(row[0]));
  }

  function answers(text, questions) {
    const parts = tables(text)
      .map((rows) => rows.map((row) => ({ q: question(row, questions), row })))
      .map((rows) => rows.filter(({ q }) => q));
    if (!parts.flat().length) return stacked(text, questions);
    // One full table is the answer. A second, shorter one repeats what to check.
    const full = parts.filter((rows) => new Set(rows.map(({ q }) => q)).size === questions.length);
    return full.length === 1 ? full[0] : parts.flat();
  }

  function percent(s) {
    // Some chats write a number as a formula, as in $95%$.
    const found = SURE.exec(s.replace(/^\$(.+)\$$/, '$1'));
    if (!found) return null;
    const n = Number(found[1].replace(',', '.')),
      part = !found[2] && /[.,]/.test(found[1]) && n <= 1;
    // A bare 1 could be 1% or all of it.
    if (n > 100 || (!found[2] && n === 1 && !part)) return null;
    return part ? Math.round(n * 1000) / 10 : n;
  }

  // The whole answer, or the answer before a remark in brackets.
  function choose(said, options) {
    for (const words of [said, said.split('(')[0]]) {
      const fits = options.filter(
        ([key, name]) =>
          plain(words) && [plain(key), plain(name), plain(key + ' ' + name)].includes(plain(words)),
      );
      if (fits.length === 1) return fits[0][0];
    }
    return null;
  }

  // Takes the quotes out, so the words around them can be read on their own.
  function unquote(where) {
    const quotes = [];
    const double = /["“„«]([^"“”„«»]+)["”“»]/g,
      single = /(^|[^\p{L}\p{N}])['‘](.+?)['’](?![\p{L}\p{N}])/gu;
    // Leaves the apostrophe in "the rider's back" alone.
    const marked = (double.test(where) ? where : where.replace(single, '$1"$2"')).replace(
      double,
      (_, words) => {
        // Some chats write "Headline: Made for rain."
        const label = /^\s*(?:headline|text|button|picture):/i.exec(words)?.[0] ?? '';
        return label + '\u0001' + (quotes.push(words.slice(label.length)) - 1) + '\u0001';
      },
    );
    return { marked, quotes };
  }

  // Which words or picture the answer rests on. Quotes are checked against the ad's own words
  // (typed) and the words the chat lists as text in the picture (shown).
  function evidence(where, q, typed, shown) {
    const from = new Set(),
      wrong = [],
      { marked, quotes } = unquote(where.replace(NOT_IN_PICTURE, ' '));
    let own = false;
    const named = (words) => Object.keys(NAMES).filter((s) => NAMES[s].test(words));
    for (const part of marked.split(';')) {
      const bits = part.split('\u0001'),
        outside = bits.filter((_, i) => i % 2 === 0),
        quoted = bits.length > 1;
      let pictured = false;
      for (let i = 1; i < bits.length; i += 2) {
        const pieces = quotes[bits[i]].split(/…|\.{3,}/).map(plain).filter(Boolean),
          homes = SOURCES.filter((s) => typed[s] && pieces.every((p) => typed[s].includes(p))),
          [before, after] = [bits[i - 1], bits[i + 1]],
          source = named(before);
        // One "Picture" can lead a list of quotes.
        if (i === 1 || !JOINED.test(before)) pictured = PICTURE.test(before);
        if (!pieces.length) continue;
        if (q.group === 'frames') {
          if (!homes.length) from.add('ocr');
        } else if (homes.length) {
          from.add(homes.find((s) => [...source, ...named(after)].includes(s)) || homes[0]);
          // Many ads share a button, so that alone doesn't show which ad this is.
          if (homes.some((s) => s !== 'platform_cta')) own = true;
        } else if (
          pictured ||
          (!source.length && PICTURE.test(after)) ||
          pieces.every((p) => shown.some((words) => words.includes(p)))
        )
          from.add('ocr');
        // Nothing says it is text in the picture, so a person has to look.
        else wrong.push(quotes[bits[i]]);
      }
      if (!LETTER.test(outside.join(''))) continue;
      if (q.group === 'frames') {
        from.add('pixels');
        continue;
      }
      // Before a quote, a name only says where that quote is from. A picture has a headline
      // and a button of its own.
      const rest = IN_PICTURE.test(outside[0]) ? [] : named(outside.at(-1));
      rest.forEach((s) => from.add(s));
      if (PICTURE.test(outside.join(' ')) || (!quoted && !rest.length)) from.add('pixels');
    }
    if (q.group === 'frames' && quotes.length && !from.size) from.add('ocr');
    return { from: SOURCES.filter((s) => from.has(s)), wrong, own };
  }

  // A quote can stand in the ad word for word and still say the opposite. This finds the
  // clause that turns it, or null. The same rules as `turned` in quotes.py, and
  // tests/cases/quote_context.json holds the answers for both.
  const list = (words) => new Set(words.split(' '));
  const NO = list('no without zero except excluding excludes exclude nor');
  const NOT = list('not never cannot neither dont doesnt isnt cant wont');
  const ASKS = list(
    'obligation obligations risk deposit contract contracts commitment commitments hassle stress pressure fuss strings mess catch waitlist waitlists waiting worries experience',
  );
  const BEST = list('better easier greater finer safer quicker faster nicer');
  const PAYS = list('need require pay');
  const IDIOM = list(
    'miss wait forget worry hesitate settle skip delay beat only just merely simply matter wonder one other regret',
  );
  const ENDS = list('and but so because while plus if when until then');
  const ENDS_NO = list(
    'for on in at with by to from before after during than is are was were can will do does has have may get gets',
  );
  const FOR = list('need reason room chance');
  const HELPS = list(
    'is are was were be been being has have can do does did will may to any yet also still now always longer',
  );
  const GONE = list('unavailable excluded expired');
  const OFFERED = list(
    'available included offered valid possible provided guaranteed applicable covered allowed accepted required needed necessary given free part apply applies include exist',
  );
  const BREAK = /[.!?;:…|•()[\]\n—–]|\s-\s/;
  const STOPS = /[.!?;…|•\n]/;
  // An amount is one word with its signs, so its dot ends no sentence.
  const TOKEN =
    /(?:\p{Sc}\s?)?\d+(?:[.,:/×+\-'’‘ʼ`´′＇]\d+)*[\p{L}\p{M}\p{N}]*(?:\s?[%‰°])?(?:[+×](?![\p{L}\p{N}]))?|(?:non[-‐‑])?[\p{L}\p{M}\p{N}]+(?:['’‘ʼ`´′＇][\p{L}\p{M}\p{N}]+)*/giu;
  function tokens(text) {
    const found = text.matchAll(TOKEN);
    return [...found].map((hit) => ({
      word: hit[0].normalize('NFKC').toLowerCase().replace(/[’‘ʼ`´′＇]/g, "'").replace(/\s/g, ''),
      start: hit.index,
      end: hit.index + hit[0].length,
    }));
  }
  function reaches(look, no, at, listed) {
    const after = look.slice(no + 1, at),
      next = look[no + 1];
    if (IDIOM.has(next) || look[no - 1] === 'why') return false;
    if (next === 'go' && look[no + 2] === 'wrong') return false;
    if (NO.has(look[no])) {
      if (BEST.has(next)) return false;
      const lists = listed || after.includes('or') || after.includes('nor');
      if (ASKS.has(after[0]) && !lists) return false;
    }
    if (after.some((word) => ENDS.has(word))) return false;
    const only = NO.has(look[no]) && after[0] !== 'longer';
    return !after.some(
      (word, n) =>
        (only && ENDS_NO.has(word) && !(word === 'for' && FOR.has(after[n - 1]))) ||
        (!only && n > 1 && (word === 'to' || (word === 'for' && PAYS.has(after[0])))),
    );
  }
  function takenBack(look) {
    let turn = null;
    for (const [n, word] of look.slice(0, 7).entries()) {
      if (GONE.has(word)) return turn === null ? n : null;
      if (OFFERED.has(word)) return turn;
      if (NOT.has(word) || word.endsWith("n't") || (word === 'no' && look[n + 1] === 'longer'))
        turn = n;
      else if (!HELPS.has(word) && !word.endsWith('ly')) return null;
    }
    return null;
  }
  function turned(quoted, text) {
    text = text.replace(HIDDEN, '').normalize('NFC');
    const read = tokens(text),
      look = read.map(({ word }) => word),
      spots = look.map((_, n) => n).slice(1),
      gap = (n) => text.slice(read[n - 1].end, read[n].start),
      ends = spots.filter((n) => BREAK.test(gap(n))),
      split = new Set(spots.filter((n) => gap(n).includes(',') && !ends.includes(n))),
      places = [],
      covered = new Set();
    // “We don't, sadly, offer” is one clause.
    for (const n of [...split]) {
      const close = [n + 1, n + 2].find((k) => split.has(k));
      if (split.has(n) && close && (NOT.has(look[n - 1]) || look[n - 1].endsWith("n't")))
        [n, close].forEach((k) => split.delete(k));
    }
    const commas = [...split];
    for (const piece of quoted.flatMap((words) => words.split(/…|\.{3}/))) {
      const mine = tokens(piece).map(({ word }) => word);
      for (let n = 0; mine.length && n + mine.length <= look.length; n++) {
        if (!mine.every((word, k) => look[n + k] === word)) continue;
        places.push([n, n + mine.length]);
        mine.forEach((_, k) => covered.add(n + k));
      }
    }
    places.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const before = (spots, n) => Math.max(0, ...spots.filter((k) => k <= n));
    const after = (spots, n) => Math.min(look.length, ...spots.filter((k) => k >= n));
    for (const [start, end] of places) {
      let first = before([...ends, ...commas], start),
        last = after([...ends, ...commas], end),
        listed = false;
      // “No deposit, refund or exchange” is one list, so its commas end nothing.
      const sentence = before(ends, start),
        close = after(ends, end);
      if (
        look.slice(first, close).some((word) => word === 'or' || word === 'nor') &&
        look.slice(sentence, first).some((word) => NO.has(word))
      ) {
        const short = [sentence, ...commas.filter((c) => c > sentence && c < close), close];
        if (short.slice(1).every((n, k) => n - short[k] <= 4))
          [first, last, listed] = [sentence, close, true];
      }
      const turns = (n) =>
        (NO.has(look[n]) || NOT.has(look[n]) || look[n].endsWith("n't")) &&
        !covered.has(n) &&
        reaches(look, n, start, listed);
      const within = spots.concat(0).filter((n) => n >= first && n < start);
      let back = takenBack(look.slice(end, last));
      if (back === null && last === end && end < look.length && !STOPS.test(gap(end))) {
        // “Free trial (not available)” and “Free trial: not available”.
        const next = after([...ends, ...commas], end + 1);
        back = takenBack(look.slice(end, next));
        if (back !== null) last = next;
      }
      if (within.some(turns) || (back !== null && !covered.has(end + back))) {
        const stop = read[last - 1].end,
          shown = text.slice(read[first].start, stop);
        return shown + (shown.includes('(') && text[stop] === ')' ? ')' : '');
      }
    }
    return null;
  }

  // The labels that say what an ad means. The same list as vision_audit.py.
  const MEANING = list(
    'need messaging_theme intended_audience angle objection benefit proof_type seasonality offer_type use_case mechanism awareness_cue',
  );
  const FIELD = { headline: 'Headline', primary: 'Text', platform_cta: 'Button' };
  function halfQuoted(q, where, raw, from) {
    if (!MEANING.has(q.field)) return null;
    const { quotes } = unquote(where);
    // Only the fields that the answer rests on. Another one can say no to something else.
    for (const source of Object.keys(FIELD).filter((name) => from.includes(name))) {
      const clause = turned(quotes, raw[source]);
      if (clause) return { source, clause };
    }
    return null;
  }

  // The same rules as vision_audit.py. A test compares them for every choice.
  function enough(q, value, from) {
    if (q.field === 'headline_tactic') return from.includes('headline');
    if (q.group === 'axes') return from.some((s) => s !== 'platform_cta');
    const words =
      ['layout', 'text_density', 'role'].includes(q.field) ||
      (['subject', 'visible_cta'].includes(q.field) && value === 'text');
    return from.includes('pixels') || (words && from.includes('ocr'));
  }

  function judge(row, floor) {
    if (!row.said) return 'missing';
    if (plain(row.said.split('(')[0]) === 'unclear') return 'unclear';
    if (!row.value) return 'unlisted';
    if (row.wrong.length) return 'misquoted';
    if (!enough(row, row.value, row.from)) return 'unsourced';
    if (row.turned) return 'turned';
    if (row.sure == null) return 'unrated';
    return row.sure / 100 >= floor ? 'ready' : 'unsure';
  }

  // setup: { questions, floor, ad, headline, primary, cta }
  function read(text, setup) {
    const result = { status: 'empty', twice: [], ad: null, rows: [] };
    text = text.replace(HIDDEN, '');
    if (!text.trim()) return result;
    const found = new Map(),
      twice = new Set();
    for (const { q, row } of answers(text, setup.questions)) {
      // Some chats put the number in a column of its own.
      if (BARE.test(row[0]) && row.length > 4) row.splice(1, 1);
      // A bar inside a cell or a column of remarks makes the row longer.
      let last = Math.max(3, row.length - 1);
      while (last > 3 && percent(row[last]) == null) last--;
      const answer = {
          said: row[1] || '',
          where: row.slice(2, last).filter(Boolean).join(' | '),
          rate: row[last] || '',
        },
        before = found.get(q.n);
      if (before && Object.keys(answer).some((k) => before[k] !== answer[k])) twice.add(q.n);
      else found.set(q.n, answer);
    }
    if (!found.size) return { ...result, status: 'no_table' };
    if (twice.size)
      return { ...result, status: 'twice', twice: [...twice].sort((a, b) => a - b) };

    const raw = { headline: setup.headline, primary: setup.primary, platform_cta: setup.cta };
    const typed = {
      headline: plain(setup.headline),
      primary: plain(setup.primary),
      platform_cta: plain(setup.cta),
    };
    const given = (q) => found.get(q.n) || { said: '', where: '', rate: '' };
    // Some chats call a headline in the picture "Headline". These answers list its words.
    const shown = setup.questions
      .filter((q) => ['text_density', 'brand_mark', 'visible_cta'].includes(q.field))
      .filter((q) => !['zero', 'absent', null].includes(choose(given(q).said, q.options)))
      .flatMap((q) => unquote(given(q).where).quotes.map(plain));
    result.rows = setup.questions.map((q) => {
      const { said, where, rate } = given(q),
        row = {
          n: q.n,
          field: q.field,
          group: q.group,
          said: said.slice(0, 400),
          value: choose(said, q.options),
          sure: percent(rate),
          where: where.slice(0, 400),
          ...evidence(where, q, typed, shown),
        };
      row.turned = halfQuoted(q, where, raw, row.from);
      return { ...row, state: judge(row, setup.floor) };
    });
    const name = NAME.exec(text),
      ad = name && 'Ad ' + name[2].toUpperCase();
    if (ad !== setup.ad) result.ad = ad;
    // One wrong quote is a slip. More than one looks like another ad's answer, and so does
    // an answer that never quotes this ad.
    const wrong = result.rows.filter((row) => row.wrong.length).length,
      quoted = result.rows.some((row) => row.own);
    result.status = result.ad || wrong > 1 || !quoted ? 'other_ad' : 'ready';
    return result;
  }

  // What to save. picks holds only what a person changed, with '' for "leave it out".
  function labels(rows, picks) {
    const kept = {};
    for (const row of rows) {
      const picked = row.field in picks,
        own = row.state === 'ready' || row.state === 'unsure' ? row.value : null,
        value = picked ? picks[row.field] : own;
      if (!value) continue;
      const from = row.wrong.length ? [] : [...row.from],
        whole = row.turned && `${FIELD[row.turned.source]}: “${row.turned.clause}”`,
        // Whoever picked it has read the whole clause, so that is the evidence.
        where = row.wrong.length ? '' : whole || row.where;
      // Only a person who looked at the ad can stand in for missing evidence.
      if (picked && !enough(row, value, from))
        from.push(row.field === 'headline_tactic' ? 'headline' : 'pixels');
      kept[row.field] = { value, said: row.said, sure: row.sure, where, from, picked };
    }
    return { checked: Object.keys(picks).length > 0, labels: kept };
  }

  return { read, labels, turned };
})();
