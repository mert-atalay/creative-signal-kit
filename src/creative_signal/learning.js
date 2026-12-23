'use strict';
const $ = (id) => document.getElementById(id);
const data = JSON.parse($('snapshot').textContent);
const nodes = (tag, css, ...parts) => {
  const node = document.createElement(tag);
  if (css) node.className = css;
  node.append(...parts);
  return node;
};
const text = (s) => nodes('p', '', s);
const note = (s) => nodes('p', 'small', s);
const key = (s) => nodes('code', '', s);
const fold = (title, ...parts) => nodes('details', 'evidence', nodes('summary', '', title), ...parts);
const button = (label, handler, css = '') => {
  const b = nodes('button', css, label);
  b.type = 'button';
  b.onclick = handler;
  return b;
};
const words = (s) =>
  String(s ?? '')
    .replaceAll('_', ' ').replaceAll('-', ' ')
    .replace(/^./, (x) => x.toUpperCase());
const join = (rows) => rows.filter(Boolean).join(' · ');
const unique = (values) => Array.from(new Set(values.filter(Boolean))).sort();
const count = (n, unit) => n + ' ' + unit + (n === 1 ? '' : 's');
const stamp = (value) =>
  value
    ? new Date(String(value).slice(0, 10) + 'T00:00:00Z').toLocaleDateString('en-GB', {
        timeZone: 'UTC',
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      })
    : 'Date unavailable';
const metric = (k) => (k === 'outbound_ctr_pct' ? 'Outbound CTR' : words(k));
const number = (v) => (v == null ? '—' : Number(v).toLocaleString('en-US'));
const format = (k, v, currency) => {
  if (v == null) return '—';
  if (k === 'outbound_ctr_pct') return Number(v).toFixed(2) + '%';
  return k.startsWith('cost_') ? join([currency, Number(v).toFixed(2)]).replace(' · ', ' ') : number(v);
};
const labels = {
  test: 'Test planned',
  hold: 'On hold',
  discard: 'Discarded',
  supported: 'Supported',
  contradicted: 'Contradicted',
  inconclusive: 'Inconclusive',
};
function shortName(id) {
  const market=records.get(id)?.location_id;
  return words(market && id.startsWith(market+'-') ? id.slice(market.length+1) : id);
}
const outcomes = ['supported', 'contradicted', 'inconclusive'];
const directions = {
  lead_with_question: 'Lead with a question',
  lead_with_demonstration: 'Lead with a demonstration',
  lead_with_benefit: 'Lead with a benefit',
  avoid_question: 'Avoid a question opening',
  avoid_demonstration: 'Avoid a demonstration opening',
  use_close_view: 'Use a close view',
  use_wide_view: 'Use a wide view',
  avoid_close_view: 'Avoid a close view',
  avoid_wide_view: 'Avoid a wide view',
};
const reusable = (action) => action === 'supported' || action === 'contradicted';
function showDirection(parent, d) {
  if (d.historical || d.historical_evidence?.length) {
    parent.append(note('Earlier evidence · Check the current comparison before reusing this outcome.'));
    return;
  }
  if (reusable(d.decision) && Object.hasOwn(directions, d.direction)) {
    parent.append(nodes('p', '', nodes('strong', '', 'Next ad · '), directions[d.direction]));
  }
}

const chip = (key, title) => nodes('span', 'chip ' + key, title || labels[key] || words(key));
const proposals = data.suggestions || [],
  decisions = data.decisions || [],
  uses = data.uses || [];
const records = new Map(data.revisions.map((v) => [v.revision_id, v]));
const latest = new Map(decisions.map((d) => [d.signal_id, d]));
const evidence = (id) => (Object.hasOwn(data.evidence, id) ? data.evidence[id] : null);
const baseFor = (r) =>
  records.get(r.revisions?.[0] || r.comparison?.reference || evidence(r.evidence?.[0])?.identity?.revision);
const marketOf = (r) => r.market || r.location || baseFor(r)?.location_id;
const objectiveOf = (r) => r.objective || baseFor(r)?.intent?.objective;
function inScope(row) {
  return (
    (!$('market').value || marketOf(row) === $('market').value) &&
    (!$('objective').value || objectiveOf(row) === $('objective').value)
  );
}
function deliveryGroup(row) {
  if (!row) return '';
  if (row.group_label) return row.group_label;
  const group = row.delivery_group || row;
  return join([
    group.campaign_id && 'Campaign ' + group.campaign_id,
    group.adset_id && 'Ad set ' + group.adset_id,
    group.comparison_group && 'Group ' + group.comparison_group,
  ]);
}
const scopeOf = (row) => join([words(marketOf(row)), words(objectiveOf(row)), deliveryGroup(row)]);
const open = (s) => !(s.decision || latest.get(s.signal_id));
const planned = (s) => (s.decision || latest.get(s.signal_id))?.decision === 'test';
const currentIds = new Set(proposals.map((s) => s.signal_id));
const earlierTests = decisions
  .filter((d) => d.decision === 'test' && !currentIds.has(d.signal_id))
  .map((d) => ({ ...d, classification: 'hypothesis', historical: true, decision: d }));
function selectOptions(id, values, all) {
  $(id).replaceChildren(
    ...(all ? [new Option(all, '')] : []),
    ...values.map((v) => new Option(words(v), v)),
  );
}
function initScope(id, getter, locked, title) {
  const choices = unique([...data.revisions, ...decisions, ...uses, ...proposals].map(getter));
  selectOptions(id, locked ? [locked] : choices, locked ? null : title);
  $(id).disabled = Boolean(locked);
  $(id).onchange = draw;
}
function fact(id) {
  const source = evidence(id);
  const block = nodes('div', 'record');
  if (!source) {
    block.append(note('See the earlier snapshot for this reference.'), key(id));
    return block;
  }
  const identity = source.identity;
  block.append(
    nodes(
      'strong',
      '',
      join([words(identity?.revision), words(identity?.format), words(identity?.placement)]),
    ),
  );
  if (source.totals) {
    const t = source.totals,
      s = source.scope;
    block.append(
      note(join([s.platform, s.account_ref, deliveryGroup(s), s.attribution, s.timezone])),
      note(join([stamp(s.first_day) + ' – ' + stamp(s.last_day), 'Data through ' + stamp(s.data_through)])),
      text(
        join([
          number(t.impressions) + ' impressions',
          number(t.outbound_clicks) + ' outbound clicks',
          number(t.inquiries) + ' inquiries',
          number(t.qualified_inquiries) + ' qualified',
          t.spend != null ? s.currency + ' ' + Number(t.spend).toFixed(2) + ' spend' : 'Spend unavailable',
        ]),
      ),
    );
  } else {
    block.append(
      note(join([words(source.observed?.source), 'Through ' + stamp(source.through)])),
      text(
        join([
          'Need · ' + words(source.need || 'unknown'),
          'Angle · ' + words(source.angle || 'unknown'),
          'Hook · ' + words(source.hook || 'unknown'),
        ]),
      ),
    );
  }
  if (source.flags?.length) block.append(note(source.flags.map(words).join(' · ')));
  block.append(key(id));
  return block;
}
function inspect(r) {
  const refs = [...(r.evidence || r.evidence_ids || []), ...(r.historical_evidence || [])];
  const result = fold('Inspect evidence' + (refs.length ? ' (' + refs.length + ')' : ''));
  if (r.signal_id) result.append(key(r.signal_id));
  if (r.prior_signal) result.append(note('Prior decision · ' + r.prior_signal));
  if (r.context_id) result.append(key(r.context_id));
  if (r.trace?.length) {
    const sources = fold('Sources considered (' + r.trace.length + ')');
    for (const item of r.trace) {
      const line = nodes('div', 'record',
        nodes('strong', '', join([words(item.classification), words(item.decision),
          item.recorded_on && stamp(item.recorded_on)])),
        note((item.revisions || []).join(' / ')));
      if (item.signal_id) line.append(key(item.signal_id));
      if (item.direction && Object.hasOwn(directions, item.direction))
        line.append(text('Direction considered · ' + directions[item.direction]));
      for (const ref of [...(item.evidence || []), ...(item.historical_evidence || [])])
        line.append(key(ref));
      sources.append(line);
    }
    result.append(sources);
  } else if (r.signals?.length) {
    for (const signal of r.signals) result.append(key(signal));
  }
  if (!refs.length) result.append(note('No linked evidence in this snapshot.'));
  for (const id of refs) result.append(fact(id));
  return result;
}
function chart(s) {
  const c = s.comparison;
  const facts = s.evidence.map(evidence).filter((v) => v?.scope);
  const sc = facts[0]?.scope;
  const figure = nodes(
    'section',
    'figure',
    nodes('h3', 'figure-label', metric(c.metric) + ' · observed results'),
  );
  const limit = Math.max(c.reference_value || 0, c.peer_value || 0);
  for (const [name, value] of [
    [c.reference, c.reference_value],
    [c.peer, c.peer_value],
  ]) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('aria-hidden', 'true');
    if (value != null && limit > 0) {
      const rect = document.createElementNS(svg.namespaceURI, 'rect');
      rect.setAttribute('width', (100 * value) / limit + '%');
      rect.setAttribute('height', '9');
      rect.setAttribute('rx', '4.5');
      rect.setAttribute('fill', name === c.reference ? '#067458' : '#647d70');
      svg.append(rect);
    }
    figure.append(
      nodes(
        'div',
        'reading',
        nodes('span', '', shortName(name)),
        svg,
        nodes('strong', '', format(c.metric, value, sc?.currency)),
      ),
    );
  }
  if (sc)
    figure.append(
      note(join([stamp(sc.first_day) + ' – ' + stamp(sc.last_day), words(sc.platform), sc.currency])),
    );
  return figure;
}
function topic(s) {
  if (s.kind === 'check_message') return 'Check the audience need';
  if (s.kind === 'resolve_review') return 'Resolve reviewer feedback';
  if (s.comparison) return shortName(s.comparison.reference) + ' versus ' + shortName(s.comparison.peer);
  if (s.revisions?.length) return s.revisions.map(words).join(' / ');
  return words(s.kind);
}
function testCard(s) {
  const plan = planned(s),
    review = s.classification === 'review';
  const item = nodes(
    'article',
    'panel',
    nodes(
      'div',
      'row',
      nodes('span', 'eyebrow', scopeOf(s)),
      chip(
        plan ? 'test' : review ? 'review' : 'neutral',
        plan ? 'Test planned' : review ? 'Review first' : 'Proposed test',
      ),
    ),
    nodes('h3', '', topic(s)),
    text(s.question || 'Check the original study before reporting an outcome.'),
  );
  if (s.mix_warning)
    item.append(nodes('p', 'mix-warning', s.mix_warning));
  if (s.historical)
    item.append(
      note(
        'Earlier proposal · Evidence through ' +
          stamp(s.evidence_through) +
          '. Review the historical snapshot before recording a result.',
      ),
    );
  if (s.comparison && (!s.historical || s.evidence.some((k) => evidence(k)?.scope))) item.append(chart(s));
  const prior = latest.get(s.signal_id);
  const today = new Date().toISOString().slice(0, 10);
  const action =
    plan && prior?.metric !== data.primary_metric
      ? note('Use the original metric · ' + metric(prior?.metric))
      : plan && prior?.recorded_on >= today
        ? note('Record the outcome on a later date.')
        : button(plan ? 'Review outcome' : 'Record decision', () => record(s), 'primary');
  item.append(nodes('div', 'row bottom', inspect(s), action));
  return item;
}
function outcomeCard(d) {
  const item = nodes(
    'article',
    'panel',
    nodes('div', 'row', nodes('span', 'eyebrow', scopeOf(d)), chip(d.decision)),
    nodes('h3', '', d.revisions.map(shortName).join(' / ')),
  );
  const signal = proposals.find((s) => s.signal_id === d.signal_id);
  const question = d.question || signal?.question;
  if (d.lesson) item.append(text(d.lesson));
  showDirection(item, d);
  if (question) item.append(note('Original question · ' + question));
  if (!d.lesson && !question) item.append(note('Consult the referenced study for the conclusion.'));
  item.append(
    note(join([metric(d.metric), stamp(d.recorded_on), 'Study · ' + (d.reference || 'No reference')])),
    inspect(d),
  );
  return item;
}
function logRow(at, label, body, extra, detail) {
  const line = nodes(
    'article',
    'panel log',
    nodes('div', 'stamp', nodes('time', '', stamp(at)), label),
    body,
    extra,
  );
  if (detail) line.append(detail);
  return line;
}
function decisionRow(d) {
  const body = nodes(
    'div',
    '',
    nodes('h3', '', d.revisions.map(shortName).join(' / ')),
    note(join([scopeOf(d), metric(d.metric)])),
  );
  if (d.lesson) body.append(text(d.lesson));
  showDirection(body, d);
  if (d.question) body.append(note(d.question));
  return logRow(
    d.recorded_on,
    chip(d.decision),
    body,
    nodes(
      'div',
      'right',
      nodes('strong', '', d.reference || 'Decision'),
      note('Evidence through ' + stamp(d.evidence_through)),
    ),
    inspect(d),
  );
}
function useRow(u) {
  const action =
    { 'create-ad': 'Static ad', write: 'Assisted writing', packet: 'Brief packet' }[u.operation] ||
    words(u.operation);
  const body = nodes(
    'div',
    '',
    nodes('h3', '', join([action, u.revision || u.source])),
    note(join([scopeOf(u), words(u.need), metric(u.metric)])),
  );
  for (const line of u.summary || []) body.append(text(line));
  if (!u.summary?.length) body.append(note('No guidance recorded for this run.'));
  if (u.status === 'cold_start' || u.status === 'abstain')
    body.append(note('Import a verified batch and delivery, then regenerate the next brief.'));
  const detail = inspect(u);
  detail.prepend(note(join([u.operation, u.source ? 'Source · ' + u.source : '', u.id])));
  return logRow(
    u.at,
    chip('neutral', words(u.status)),
    body,
    nodes(
      'div',
      'right',
      nodes('strong', '', u.shared ? 'Memory shared' : 'Memory kept local'),
      note('History through ' + stamp(u.as_of)),
    ),
    detail,
  );
}
function importRow(r) {
  const added = Object.entries(r.added || {})
    .filter(([, n]) => n > 0)
    .map(([k, n]) => words(k) + ' ' + number(n));
  const body = nodes(
    'div',
    '',
    nodes(
      'h3',
      '',
      r.status === 'rejected'
        ? (r.active === false ? 'Past rejection' : 'Import rejected')
        : added.length
          ? added.join(' · ')
          : 'No additions recorded',
    ),
    note(
      join([
        r.reason ? words(r.reason) : '',
        r.status !== 'rejected' && r.duplicate_rows != null ? 'Duplicate rows · ' + number(r.duplicate_rows) : '',
      ]),
    ),
  );
  if (r.status === 'rejected' && r.active !== false)
    body.append(
      note('Check the source file and the ad version in each row. Correct the input before the next import.'),
    );
  body.append(key(r.source || ''));
  return logRow(
    r.at,
    chip(r.status === 'rejected' && r.active !== false ? 'rejected' : 'neutral', r.active === false ? 'Historical' : words(r.status)),
    body,
    nodes(
      'div',
      'right',
      nodes('strong', '', r.data_through ? 'Data through ' + stamp(r.data_through) : 'No data cutoff'),
      note(r.at ? String(r.at).slice(11, 19) + ' UTC' : 'Current scan'),
    ),
  );
}

let view = 'tests',
  target;
function performanceRow([id,entry]){
  const s=entry.scope, t=entry.totals, rev=records.get(entry.identity.revision);
  const block=nodes('article','panel',
    nodes('div','row',nodes('h3','',shortName(entry.identity.revision)),
      chip('neutral',join([words(entry.identity.location),words(s.objective)]))),
    note(join([stamp(s.first_day)+' – '+stamp(s.last_day),s.currency,s.platform,s.account_ref,deliveryGroup(s),s.attribution,s.timezone])),
    nodes('div','kpi-row',...['spend','outbound_ctr_pct','inquiries','qualified_inquiries',data.primary_metric].map((v,i,keys)=>{
      const key=i===4&&keys.slice(0,4).includes(v)?'cost_per_qualified_inquiry':v;
      const n=key==='spend'?s.currency+' '+Number(t[key]).toFixed(2):format(key,t[key],s.currency);
      return nodes('div','',note(metric(key)),nodes('strong','',n))
    })),
    note(join(['Through '+stamp(s.data_through),rev?.revision_id,words(rev?.status),...(entry.flags||[]).map(words)])),
    fold('Check the numbers',fact(id))
  );
  return block
}
function showReadiness(visible, noTests) {
  const area=$('checks'), report=data.readiness;
  area.replaceChildren();
  area.hidden=!visible || !report;
  if (area.hidden) return;
  const items=report.checks.filter(item=>inScope({revisions:[item.revision]}));
  if(!items.length) {area.hidden=true;return;}
  const ads=unique(items.map(item=>item.revision));
  const who=rows=>{
    const names=unique(rows.map(row=>row.revision));
    return names.length===ads.length && ads.length>1 ? 'All '+ads.length+' ads' : names.map(shortName).join(', ');
  };
  // One line for each task, however many ads share it.
  const shared=pick=>{
    const tasks=new Map();
    for(const item of items)for(const task of pick(item))tasks.set(task,[...(tasks.get(task)||[]),item]);
    return [...tasks].sort((a,b)=>b[1].length-a[1].length);
  };
  const lines=rows=>nodes('ul','tasks',...rows.map(([title,small])=>nodes('li','',nodes('strong','',title),note(small))));
  const todo=shared(item=>item.reasons), short=items.filter(item=>item.waiting.length);
  const waiting=short.filter(item=>!item.ended), ended=short.filter(item=>item.ended);
  const guide=shared(item=>item.memory ? [item.memory] : []);
  const title=report.reporting_only ? 'Reporting only · Choose a rate or cost to compare ads' :
    todo.length ? 'Before you compare · '+count(todo.length,'thing')+' to do' :
    waiting.length ? 'Still collecting results · '+who(waiting) :
    ended.length ? 'Ended without enough to compare · '+who(ended) : 'Ready to compare · '+who(items);
  const panel=nodes('details','', nodes('summary','',title));
  panel.open=noTests && (report.reporting_only || todo.length+short.length>0);
  if (report.reporting_only) {
    panel.append(text(metric(data.primary_metric)+' measures volume. For a fairer comparison, choose outbound CTR or cost per click, inquiry or qualified inquiry.'));
    panel.append(key('python kit.py --workspace private/my-brand learn sync --metric outbound_ctr_pct'));
    panel.append(note('Replace the workspace path. This command changes the current view. Set primary_metric in workspace.json to use a different metric for future drafts.'));
  }
  if(todo.length)panel.append(lines(todo.map(([task,rows])=>[task,who(rows)])));
  const gaps=(rows,title,text)=>{
    if(rows.length)panel.append(nodes('h3','',title),note(text),
      lines(rows.map(item=>[join([shortName(item.revision),deliveryGroup(item.scope)]),item.waiting.join(' ')])));
  };
  gaps(waiting,'Still collecting results','Nothing to do here. These ads need more days or more people first.');
  gaps(ended,'Ended without enough to compare','No more results will come for these ads. Run one again if you want to compare it.');
  if(guide.length)panel.append(nodes('h3','','To guide a new draft'),lines(guide.map(([task,rows])=>[task,who(rows)])));
  const each=nodes('details','', nodes('summary','','Every check, ad by ad'));
  for(const item of items){
    const scope=item.scope, reasons=[...item.reasons,...item.waiting];
    const label=join([item.revision,scope && words(scope.platform),scope?.account_ref,deliveryGroup(scope),scope?.currency,
      scope?.attribution,scope?.timezone,scope && stamp(scope.first_day)+' – '+stamp(scope.last_day),scope && 'Through '+stamp(scope.data_through)]);
    const block=nodes('div','record',nodes('strong','',label));
    if(reasons.length) block.append(nodes('ul','',...reasons.map(reason=>nodes('li','',reason))));
    else if(!report.reporting_only)block.append(text('Meets the comparison checks. Only the strongest and weakest ad ideas in a group are suggested.'));
    if(item.memory)block.append(note(item.memory));
    each.append(block);
  }
  each.append(note('Match market, format, placement, objective, delivery group, account, currency, attribution, dates, time zone and reporting cutoff. Comparisons are ideas to test.'));
  panel.append(each);
  area.append(panel);
}

function draw() {
  const scoped = proposals.filter(inScope);
  const pending = scoped.filter(open),
    running = [...scoped.filter(planned), ...earlierTests.filter(inScope)];
  const resolved = decisions.filter((d) => outcomes.includes(d.decision) && inScope(d));
  const selected = $('result').value;
  const totals = [data.pending_imports ? 0 : pending.length, ...outcomes.map((k) => resolved.filter((d) => d.decision === k).length)];
  const cards = ['Open items', 'Supported', 'Contradicted', 'Inconclusive'];
  const hints = [data.pending_imports ? 'Paused for imports' : 'Awaiting a decision', 'Evidence in favour', 'Evidence against', 'No clear result'];
  const focused = document.activeElement?.dataset?.stat;
  $('stats').replaceChildren(
    ...cards.map((title, i) => {
      const b = button('', () => choose(i ? 'outcomes' : 'tests', outcomes[i - 1]), 'stat');
      b.dataset.stat = String(i);
      b.append(
        nodes('span', '', title),
        nodes('strong', '', String(totals[i])),
        nodes('span', 'small', hints[i]),
      );
      b.setAttribute(
        'aria-pressed',
        String(i ? view === 'outcomes' && selected === outcomes[i - 1] : view === 'tests'),
      );
      return b;
    }),
  );
  if (focused != null) $('stats').children[Number(focused)].focus({ preventScroll: true });
  $('result').hidden = view !== 'outcomes';
  const dest = $('content');
  dest.replaceChildren();
  dest.classList.toggle('grid', view === 'tests' || view === 'outcomes');
  let title, subtitle, empty;
  function add(list, method) {
    for (const row of list) dest.append(method(row));
  }
  if (view === 'tests') {
    title = 'What to check next';
    subtitle = join([
      metric(data.primary_metric),
      count(pending.length, 'open item'),
      count(running.length, 'planned test'),
    ]);
    empty =
      'No open tests here. See what your ads still need above, or check earlier decisions.';
    if (data.pending_imports) {
      subtitle = metric(data.primary_metric);
      empty = 'Review the rejected files under Imports and run learn sync to resume decisions.';
    } else {
      add([...pending, ...running], testCard);
    }
  } else if (view === 'outcomes') {
    title = 'Reviewed outcomes';
    subtitle = 'Each result is a human decision linked to a study. Check the evidence before reusing it.';
    empty = 'No reviewed outcomes match these filters.';
    add(resolved.filter((d) => !selected || d.decision === selected).reverse(), outcomeCard);
  } else if (view === 'decisions') {
    title = 'Decision history';
    subtitle = 'Latest decisions determine the outcome counts. Earlier decisions remain here.';
    empty = 'No decisions recorded for this selection.';
    add([...(data.decision_log || decisions)].reverse().filter(inScope), decisionRow);
  } else if (view === 'uses') {
    title = 'Memory use';
    subtitle = 'Inspect the guidance selected for a brief or ad and check whether it was shared.';
    empty = 'No generation records match this selection.';
    add(uses.filter(inScope), useRow);
  } else if(view==='performance'){
    title='Performance by ad version';
    subtitle='Each row covers one market, delivery group and reporting window. A dash means the outcome is unknown.';
    empty='No matched delivery in this selection. Check the inventory and import receipts.';
    const facts=Object.entries(data.evidence).filter(([,v])=>v.totals && inScope(v.identity));
    add(facts,performanceRow);
  } else {
    title = 'Workspace imports';
    subtitle =
      'Import receipts cover the entire workspace. Market and objective filters apply only to the other views.';
    empty =
      data.location_filter || data.objective_filter
        ? 'Open an unfiltered workspace report for import receipts.'
        : 'No automatic imports have been logged yet.';
    add(data.imports || [], importRow);
  }
  showReadiness((view==='tests'||view==='performance') && !data.pending_imports, view==='tests' && !dest.childElementCount);
  $('title').textContent = title;
  $('subtitle').textContent = subtitle;
  $('status').textContent = '';
  if (!dest.childElementCount) {
    const box = nodes('div', 'blank', empty);
    if (!data.revisions.length)
      box.append(
        note('Import verified ad versions and their daily results, then reopen the updated dashboard.'),
      );
    else if (
      view !== 'imports' &&
      ((!$('market').disabled && $('market').value) || (!$('objective').disabled && $('objective').value))
    ) {
      box.append(
        button('Reset filters', () => {
          for (const id of ['market', 'objective', 'result']) if (!$(id).disabled) $(id).value = '';
          draw();
          $('title').focus();
        }),
      );
    }
    dest.append(box);
  }
  $('status').textContent = dest.querySelectorAll('.panel').length + ' records displayed.';
}
function choose(next, filter = '') {
  view = next;
  $('result').value = filter || '';
  for (const b of document.querySelectorAll('nav button'))
    b.setAttribute('aria-pressed', String(b.dataset.view === next));
  draw();
}
function setOutcome() {
  const needed = outcomes.includes($('choice').value);
  $('study').hidden = $('takeaway').hidden = !needed;
  $('reuse').hidden = !reusable($('choice').value);
  $('direction').value = '';
  $('reference').required = needed;
  $('error').hidden = true;
  $('saved').textContent = '';
}
function record(s) {
  target = s;
  $('topic').textContent = join([scopeOf(s), topic(s)]);
  $('decision-form').reset();
  selectOptions(
    'choice',
    s.classification === 'review'
      ? ['hold', 'discard']
      : planned(s)
        ? [...outcomes, 'hold', 'discard']
        : ['test', 'hold', 'discard'],
    'Choose a decision',
  );
  const today = new Date().toISOString().slice(0, 10);
  const prior = latest.get(s.signal_id);
  const earliest = prior
    ? new Date(Date.parse(prior.recorded_on) + 86400000).toISOString().slice(0, 10)
    : data.as_of;
  $('day').min = earliest > data.as_of ? earliest : data.as_of;
  $('day').max = today;
  $('day').value = today;
  $('choice').required = true;
  setOutcome();
  $('record').showModal();
}
function saveDecision(event) {
  event.preventDefault();
  const decision = $('choice').value,
    finished = outcomes.includes(decision);
  const reference = finished ? $('reference').value.trim() : null;
  const lesson = finished ? $('lesson').value.trim() : '';
  const fail = (message) => {
    $('error').textContent = message;
    $('error').hidden = false;
  };
  if (finished && !/^[a-z][a-z0-9_-]{0,70}$/.test(reference)) return fail('Choose a valid study alias.');
  if (
    lesson &&
    /[\p{C}\p{Zl}\p{Zp}]|:\/\/|@|www\.|(?:[+]?\d[(). -]*){9,}|\b(?:token|password|secret|api[_ -]?key)\s*[:=]/iu.test(
      lesson,
    )
  )
    return fail('Use a single line without links, contact details or identifiers.');
  const payload = {
    schema: 'creative-signal/decision-v1',
    workspace_id: data.workspace_id,
    context_id: data.context_id,
    as_of: data.as_of,
    location_filter: data.location_filter ?? null,
    objective_filter: data.objective_filter ?? null,
    primary_metric: data.primary_metric,
    signal_id: target.signal_id,
    decision,
    recorded_on: $('day').value,
    reference,
    ...(lesson ? { lesson } : {}),
    ...(reusable(decision) && Object.hasOwn(directions, $('direction').value)
      ? { direction: $('direction').value }
      : {}),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2) + '\n'], { type: 'application/json' });
  const link = nodes('a', '');
  link.href = URL.createObjectURL(blob);
  link.download = 'decision-' + target.signal_id + '.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  $('saved').textContent = 'File downloaded. Review it before importing it into the workspace.';
  $('error').hidden = true;
}
if(data.pending_imports){
  $('attention').hidden=false;
  $('attention').append(count(data.pending_imports, 'rejected file') +
    ' in the latest scan. Decisions and draft guidance are paused. Numbers reflect accepted files only.',
    button('Check imports',()=>choose('imports')))
}
$('brand').textContent = data.brand || data.workspace_id;
$('mode').textContent = data.synthetic ? 'Fictional example' : 'Private snapshot';
$('period').textContent =
  'As of ' +
  stamp(data.as_of) +
  ' · ' +
  count(data.revisions.length, 'ad version') +
  ' in this snapshot';
$('footer').textContent = join([data.workspace_id, data.taxonomy_version, data.context_id]);
initScope('market', (r) => r.location_id || marketOf(r), data.location_filter, 'All markets');
initScope(
  'objective',
  (r) => r.intent?.objective || objectiveOf(r),
  data.objective_filter,
  'All objectives',
);
selectOptions('result', outcomes, 'All outcomes');
$('direction').replaceChildren(
  new Option('No reusable direction', ''),
  ...Object.entries(directions).map(([id, name]) => new Option(name, id)),
);
for (const b of document.querySelectorAll('nav button')) b.onclick = () => choose(b.dataset.view);
$('result').onchange = draw;
$('choice').onchange = setOutcome;
$('close').onclick = () => $('record').close();
$('decision-form').addEventListener('submit', saveDecision);
draw();
