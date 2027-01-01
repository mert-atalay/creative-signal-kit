// The form of the pilot. It measures the time, sends nothing, and saves one file.
const key = JSON.parse(document.getElementById('tasks').textContent).tasks;
const $ = id => document.getElementById(id), made = {}, UNSURE = 'I can’t tell';
function el(tag, props, ...inside) {
  const one = Object.assign(document.createElement(tag), props);
  one.append(...inside); return one;
}
Object.entries(key).forEach(([name, task], n) => {
  const answers = el('fieldset', {hidden: true}), said = el('p', {role: 'status'});
  const go = el('button', {type: 'button', textContent: 'Show the question and start the time'});
  let from = 0;
  go.onclick = () => { from = performance.now(); go.hidden = true; answers.hidden = false; answers.querySelector('input').focus(); };
  const done = el('button', {type: 'button', textContent: 'That’s my answer', onclick: () => {
    const chosen = answers.querySelector('input:checked');
    if (!chosen) { said.textContent = 'Choose an answer first. “' + UNSURE + '” is one too.'; return; }
    made[name] = {answer: chosen.value, seconds: Math.round((performance.now() - from) / 1000)};
    answers.disabled = true; said.textContent = 'Saved in this page. The time has stopped.'; done.hidden = true;
  }});
  answers.append(el('legend', {textContent: task.ask}), ...[...Object.entries(task.answers), ['unsure', UNSURE]].map(([value, text]) =>
    el('label', {}, el('input', {type: 'radio', name, value}), text)), done);
  $('questions').append(el('section', {}, el('h2', {textContent: 'Question ' + (n + 1)}), go, answers, said));
});
const chosen = name => document.querySelector(`input[name=${name}]:checked`)?.value;
function turn() { for (const one of document.querySelectorAll('[data-round]')) one.hidden = one.dataset.round !== chosen('round'); }
for (const one of document.querySelectorAll('input[name=round]')) one.onchange = turn;
turn();
$('save').onclick = () => {
  const round = chosen('round'), first = round === 'first', open = Object.keys(key).filter(name => !made[name]);
  const gaps = [!$('person').value && 'your number', !round && 'which time it is', first && !$('minutes').value && 'the minutes for the setup',
    first && !chosen('help') && 'if somebody helped you', round === 'later' && !chosen('used') && 'if you used it in between',
    open.length && 'the questions', !chosen('private') && 'if something private appeared'].filter(Boolean);
  const whole = (name, most) => $(name).validity.valid && /^\d+$/.test($(name).value) && Number($(name).value) >= 1 && Number($(name).value) <= most;
  const odd = [!whole('person', 99) && 'Your number has to be a whole number from 1 to 99.', first && !whole('minutes', 600) && 'The minutes have to be a whole number from 1 to 600. Round them.'].filter(Boolean);
  if (gaps.length) { $('said').textContent = 'Still open: ' + gaps.join(', ') + '.'; return; }
  if (odd.length) { $('said').textContent = odd.join(' '); return; }
  const now = new Date(), day = [now.getFullYear(), now.getMonth() + 1, now.getDate()].map(n => String(n).padStart(2, '0')).join('-');
  const form = {schema: 'creative-signal/pilot-form-v1', made_up: false, person: Number($('person').value), round, day,
    setup_minutes: first ? Number($('minutes').value) : null, setup_help: first ? chosen('help') === 'yes' : null,
    used_between: first ? null : chosen('used') === 'yes', private_seen: chosen('private') === 'yes', tasks: made};
  const link = el('a', {href: URL.createObjectURL(new Blob([JSON.stringify(form, null, 2) + '\n'], {type: 'application/json'})), download: `pilot-${form.person}-${round}.json`});
  link.click(); $('said').textContent = 'Saved as ' + link.download + '. Give that file to the person who invited you.';
};
