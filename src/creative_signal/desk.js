// The form on Check a new ad. It comes after ads.js, and only when desk.py serves the page.
const deskData = JSON.parse(document.getElementById('desk').textContent);
desk = (() => {
  const {drafts, places, limits} = deskData;
  const TYPES = {'image/png': 'image', 'image/jpeg': 'image', 'image/webp': 'image', 'video/mp4': 'video'};
  let files = [], editing = '', dirty = false, sending = false, stopped = false;

  // What people fill in
  const field = (name, label, input, ...more) => h('div', {class: 'field'}, h('label', {for: 'new-' + name}, label), input, more);
  const headline = h('input', {id: 'new-headline', maxlength: limits.headline, autocomplete: 'off', dir: 'auto'});
  const text = h('textarea', {id: 'new-text', maxlength: limits.text, rows: 4, dir: 'auto'});
  const words = h('input', {id: 'new-button', maxlength: limits.button, autocomplete: 'off', dir: 'auto'});
  const list = (id, options) => h('select', {id: 'new-' + id}, options.map(([value, name]) => h('option', {value}, name)));
  const market = list('market', [['', 'I don’t know yet'], ...places.map(place => [place, start(place.replaceAll('_', ' '))])]);
  const testing = list('testing', [['none', 'Nothing special. It’s a new ad'], ['picture', 'Only the picture'], ['headline', 'Only the headline'], ['text', 'Only the post text'], ['button', 'Only the button']]);
  const without = (input, label) => {
    const tick = h('input', {type: 'checkbox', on: {change: () => { input.disabled = tick.checked; }}});
    return {tick, row: h('label', {class: 'tick'}, tick, label)};
  };
  const noHeadline = without(headline, 'This ad has no headline'), noText = without(text, 'This ad has no post text');
  const RIGHTS = [['yes', 'Yes. I made it, or I have permission'], ['no', 'No. Keep it hidden'], ['', 'I don’t know yet']];
  const rights = RIGHTS.map(([value, name]) => {
    const input = h('input', {type: 'radio', name: 'rights', value});
    return {input, row: h('label', {class: 'tick'}, input, name)};
  });

  // The files, in the order of the cards
  const title = h('h2', {id: 'new-title', tabindex: '-1'}), about = h('p', {class: 'hint'});
  const heard = h('p', {class: 'hint', role: 'status'}), problem = h('p', {class: 'problem', role: 'alert', tabindex: '-1'});
  const wait = h('p', {role: 'status'});
  const input = h('input', {type: 'file', id: 'new-files', multiple: true, accept: Object.keys(TYPES).join(','), on: {change: () => { add([...input.files]); input.value = ''; }}});
  const shown = h('ol', {class: 'files', 'aria-label': 'Files of the new ad'});
  const zone = h('div', {class: 'drop'}, h('b', {}, 'Drop the new ad here'), h('p', {}, 'One picture, one video, or the cards of a carousel in their order'), h('label', {for: 'new-files'}, 'Choose files'), input);
  const size = file => file.size < 1048576 ? Math.max(1, Math.round(file.size / 1024)) + ' KB' : (file.size / 1048576).toFixed(1) + ' MB';
  function complain(said) { problem.textContent = said; if (said) problem.focus(); }
  function add(more) {
    if (sending || !more.length) return sending || complain('That was no file. Drop a picture or a video.');
    const all = [...files.map(one => one.file), ...more];
    const odd = more.find(file => !TYPES[file.type]), video = all.some(file => TYPES[file.type] === 'video');
    const big = more.find(file => TYPES[file.type] && file.size > limits[TYPES[file.type]]);
    if (odd) return complain('“' + odd.name + '” doesn’t work here. Use PNG, JPEG, WebP or MP4. Save a HEIC photo or a MOV video as one of these first.');
    if (big) return complain('“' + big.name + '” is over ' + limits[TYPES[big.type]] / 1048576 + ' MB. Make it smaller.');
    if (video && all.length > 1) return complain('Check a video on its own, without other files.');
    if (all.length > limits.cards) return complain('A carousel has up to ' + limits.cards + ' cards.');
    complain('');
    files.push(...more.map(file => ({file, url: TYPES[file.type] === 'image' ? URL.createObjectURL(file) : ''})));
    changed(many(more.length, 'file') + ' added. ' + (files.length > 1 ? 'The ad has ' + files.length + ' cards now.' : ''));
    if (editing) for (const {input} of rights) input.checked = false;
  }
  function move(n, by) {
    [files[n], files[n + by]] = [files[n + by], files[n]];
    changed('Card ' + (n + 1) + ' is card ' + (n + by + 1) + ' now.');
    const buttons = shown.children[n + by].querySelectorAll('button'), same = buttons[by < 0 ? 0 : 1];
    (same.disabled ? buttons[by < 0 ? 1 : 0] : same).focus();
  }
  function drop(n) {
    const [gone] = files.splice(n, 1);
    if (gone.url) URL.revokeObjectURL(gone.url);
    changed(gone.file.name + ' removed.');
    (shown.children[Math.min(n, files.length - 1)]?.querySelector('button:last-child') ?? input).focus();
  }
  function changed(said) {
    dirty = true; heard.textContent = said || '';
    const cards = files.length > 1;
    shown.replaceChildren(...files.map(({file, url}, n) => {
      const name = cards ? 'Card ' + (n + 1) + ' of ' + files.length : TYPES[file.type] === 'video' ? 'Your video' : 'Your picture';
      const image = url && h('img', {src: url, alt: '', on: {error: () => image.replaceWith('Can’t be shown')}});
      const act = (label, aloud, run, off) => h('button', {type: 'button', 'aria-label': aloud, disabled: off, on: {click: run}}, label);
      return h('li', {}, h('span', {class: 'pic'}, image || 'Video'), h('div', {}, h('p', {}, h('b', {}, name)), h('p', {class: 'name'}, file.name + ' · ' + size(file))),
        h('div', {class: 'moves'}, cards && act('Earlier', 'Move card ' + (n + 1) + ' earlier', () => move(n, -1), n === 0), cards && act('Later', 'Move card ' + (n + 1) + ' later', () => move(n, 1), n === files.length - 1),
          act('Remove', 'Remove ' + (cards ? 'card ' + (n + 1) : file.name), () => drop(n))));
    }));
    shown.hidden = !files.length;
  }

  // Send it, and show the page with the answer
  const send = h('button', {class: 'go'}), leave = h('button', {type: 'button', on: {click: () => { fill(''); title.focus(); }}}, 'Check another ad instead');
  async function submit(event) {
    event.preventDefault();
    if (sending) return;
    const may = rights.find(one => one.input.checked);
    if (!files.length && !editing) return complain('Add a picture or a video first.');
    if (!may) return complain('Answer if you may use ' + (files.length > 1 ? 'these pictures.' : 'it.'));
    complain(''); sending = send.disabled = true;
    send.textContent = 'Checking…'; wait.textContent = 'The kit compares it with your ads. This can take a minute.';
    const head = new TextEncoder().encode(JSON.stringify({
      ad: editing, seen: editing && drafts[editing].seen,
      headline: noHeadline.tick.checked ? 'none' : headline.value, text: noText.tick.checked ? 'none' : text.value, button: words.value,
      market: market.value, testing: testing.value, permission: may.input.value, files: files.map(one => one.file.size)}));
    const long = new Uint8Array(4);
    new DataView(long.buffer).setUint32(0, head.length);
    try {
      const reply = await fetch('check', {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: new Blob([long, head, ...files.map(one => one.file)])});
      const said = await reply.json();
      if (!reply.ok) throw new Error(said.error);
      history.replaceState(null, '', '#new/' + said.ad);
      return location.reload();
    } catch (error) {
      complain(error instanceof TypeError ? GONE + ' If you changed or moved a file after you added it, remove it and add it again.' : error.message);
    }
    sending = send.disabled = false; wait.textContent = ''; label();
  }
  const GONE = 'My ads doesn’t answer. Ask your assistant to open it again. What you typed stays here until you close this page.';
  function label() { send.textContent = editing ? 'Save and check again' : 'Check this ad'; }

  // A new ad, or one that is here already
  function fill(id) {
    const old = drafts[id];
    editing = id; files.forEach(one => one.url && URL.revokeObjectURL(one.url)); files = [];
    title.textContent = id ? 'Change ' + id : 'Check one before you publish it';
    about.textContent = id ? 'Its ' + (old.cards > 1 ? old.cards + ' cards stay as they are. To replace them, add all cards again.' : 'picture or video stays as it is, unless you add another one.') : 'Nothing leaves this computer, and nothing gets published.';
    for (const [key, entry, none] of [['headline', headline, noHeadline], ['text', text, noText]]) {
      const was = old?.[key] ?? '', empty = was === '(no ' + (key === 'text' ? 'post text' : key) + ')';
      entry.value = empty ? '' : was; none.tick.checked = entry.disabled = empty;
    }
    words.value = old?.button === '(no button)' ? 'none' : old?.button ?? '';
    market.value = old?.market ?? ''; testing.value = old?.testing || 'none';
    market.options[0].disabled = Boolean(old?.market);
    for (const {input} of rights) input.checked = Boolean(old) && input.value === {documented: 'yes', restricted: 'no'}[old.permission];
    leave.hidden = !id; changed(); dirty = false; complain(''); label();
  }
  const form = h('form', {class: 'box desk', 'aria-labelledby': 'new-title', novalidate: true, on: {submit, input: () => { dirty = true; }}},
    title, about, zone, heard, shown,
    h('div', {class: 'fields'},
      field('headline', 'Headline', headline, noHeadline.row), field('button', 'Button, if you know it', words, h('p', {class: 'hint'}, 'Such as “Learn more”')),
      h('div', {class: 'field wide'}, h('label', {for: 'new-text'}, 'Post text, the words above the picture'), text, noText.row),
      places.length > 1 && field('market', 'Where will it run?', market),
      field('testing', 'What do you change on purpose, next to an ad you have?', testing),
      h('fieldset', {class: places.length > 1 ? 'wide' : ''}, h('legend', {}, 'May you use what this ad shows?'), rights.map(one => one.row), h('p', {class: 'hint'}, 'Your assistant only looks at it after a yes, because that sends it to the company behind the assistant.'))),
    problem, h('div', {class: 'send'}, send, leave, wait));

  // Each new ad says whose turn it is
  function turn(ad) {
    const now = drafts[ad.id];
    if (ad.different?.kind) return null;
    if (!ad.different) return ['Your turn', 'Its saved picture is missing or was changed. Add it again.'];
    if (!now.headline || !now.text) return ['Your turn', 'Add its headline and post text, or say that it has none.'];
    if (now.permission !== 'documented') return ['Your turn', now.permission ? 'You said that you may not use this picture. So your assistant can’t look at it.' : 'Say if you may use this picture. Then your assistant can look at it.'];
    return ['Your assistant’s turn', (ad.waits ? ad.waits + ' ' : 'It has to read this ad next to your closest ones. ') + 'Until then, nobody can say if it’s really different. Say this in the chat:', 'Go on with ' + ad.id];
  }
  function next(ad) {
    if (!drafts[ad.id]) return null;
    const [who, what, say] = turn(ad) ?? ['Somebody read it', 'The answer is below. If you change the ad, check it again.'];
    return h('div', {class: 'ask'}, h('div', {}, h('h3', {}, who), h('p', {}, what), say && h('code', {}, say)),
      h('button', {type: 'button', 'aria-label': 'Change ' + ad.id, on: {click: () => { fill(ad.id); form.scrollIntoView(); title.focus({preventScroll: true}); }}}, 'Change this ad'));
  }

  // A file can land anywhere on this page. Elsewhere the browser would open it.
  const here = () => form.isConnected && !sending;
  for (const name of ['dragenter', 'dragover']) addEventListener(name, event => { event.preventDefault(); zone.classList.toggle('over', here()); });
  addEventListener('dragleave', event => { if (!event.relatedTarget) zone.classList.remove('over'); });
  addEventListener('drop', event => { event.preventDefault(); zone.classList.remove('over'); if (here()) add([...event.dataTransfer.files]); });

  // The assistant can change something while the page is open
  const notice = h('p', {role: 'status'}), again = h('button', {type: 'button', hidden: true, on: {click: () => location.reload()}}, 'Show it');
  document.body.append(h('div', {class: 'changed'}, notice, again));
  async function look() {
    if (document.hidden || sending) return;
    let said = '';
    try {
      const reply = await fetch('state'), {version} = await reply.json();
      if (version !== deskData.version) said = 'There is something new on this page.' + (dirty ? ' What you typed below goes away when you load it.' : '');
      stopped = false;
    } catch { stopped = true; said = GONE; }
    if (notice.textContent === said) return;
    again.hidden = !said || stopped; notice.textContent = said;
  }
  setInterval(look, 10000);
  addEventListener('visibilitychange', look); addEventListener('focus', look);

  fill('');
  return {form, next};
})();
// The pages around My ads are files, so their links lead nowhere from here.
menu.querySelector('[data-to=board]')?.remove();
document.getElementById('home-link').setAttribute('href', '#home');
document.getElementById('home-link').textContent = data.brand;
show(true);
{
  const id = location.hash.startsWith('#new/') && location.hash.slice(5), card = id && document.getElementById('card-' + id);
  if (card) {
    card.tabIndex = -1; card.setAttribute('aria-label', id + ' is saved. Its answer is here.');
    card.scrollIntoView(); card.focus({preventScroll: true});
  }
}
