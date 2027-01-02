// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// steps.js: how many steps an answer took, under each answer in the Developer look. One step = the model worked once, with the tools it used in that round.
// Counts up live from one small 'step' event per step; nothing here runs per word. Afterwards it shows the record kept with the message (steps.py says what the letters mean).
(() => {
  const box = document.querySelector('#messages'), st = () => typeof S === 'undefined' ? {} : S, here = () => (st().chat || {}).id || '';
  const mk = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const many = (n, one, more) => `${n} ${n === 1 ? one : more || one + 's'}`;
  const time = s => s == null ? '' : s < 9.95 ? (Math.round(s * 10) / 10) + ' s' : s < 59.5 ? Math.round(s) + ' s' : s < 3600 ? `${Math.floor(Math.round(s) / 60)} min ${Math.round(s) % 60} s` : `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min`;
  const whole = s => s < 0.95 ? 'under 1 s' : time(s < 59.5 ? Math.round(s) : s);
  const HARNESS = { claude: 'Claude Code', opencode: 'OpenCode' }, who = h => ((st().harnesses || []).find(x => x.id === h) || {}).label || HARNESS[h] || h;

  // ---------- plain words: [what it did, what it tried to do]; # = the file, command or search ----------
  const SAY = {
    write_file: ['Wrote #', 'write #'], edit_file: ['Changed #', 'change #'], read_file: ['Read #', 'read #'], list_dir: ['Looked in the folder #', 'look in the folder #'], search_files: ['Searched the files for "#"', 'search the files for "#"'],
    run_command: ['Ran the command: #', 'run the command: #'], recall_chats: ['Looked through earlier chats', 'look through earlier chats'], project_board: ['Used the project board', 'use the project board'], kryosuite_text: ['Changed KryoSuite\u2019s text', 'change KryoSuite\u2019s text'],
    web_search: ['Looked online for "#"', 'look online for "#"'], webfetch: ['Read the web page #', 'read the web page #'], make_image: ['Made a picture', 'make a picture'], edit_image: ['Changed a picture', 'change a picture'], view_image: ['Looked at a picture', 'look at a picture'],
    make_video: ['Made a video', 'make a video'], edit_video: ['Changed a video', 'change a video'], speak: ['Spoke a text', 'speak a text'], make_3d: ['Made a 3D model', 'make a 3D model'], make_part: ['Made a 3D part', 'make a 3D part'], make_song: ['Made a song', 'make a song'],
    make_sound: ['Made a sound', 'make a sound'], use_in_page: ['Put something into its page', 'put something into its page'], look_at_page: ['Looked at what it made', 'look at what it made'], split_work: ['Split the work between # helpers', 'split the work between # helpers'],
    read_page: ['Read the web page #', 'read the web page #'], find_photos: ['Looked for photos of "#"', 'look for photos of "#"'], download: ['Downloaded a file', 'download a file'], plan: ['Showed you the plan', 'show you the plan'],
    todowrite: ['Updated its to-do list', 'update its to-do list'], screenshot: ['Looked at the screen', 'look at the screen'] };
  const SAME = { write: 'write_file', edit: 'edit_file', multiedit: 'edit_file', patch: 'edit_file', read: 'read_file', ls: 'list_dir', list: 'list_dir', glob: 'search_files', grep: 'search_files', bash: 'run_command', shell: 'run_command', powershell: 'run_command', websearch: 'web_search', fetch: 'webfetch', browser_take_screenshot: 'screenshot' };
  function words(t, tried) {
    const k = String(t.t || '').toLowerCase(), w = SAY[SAME[k] || k], name = String(t.t || 'a tool').replace(/_/g, ' ');
    if (!w) return tried ? 'use ' + name : 'Used ' + name;
    const x = w[tried ? 1 : 0], s = SAME[k] || k;
    if (s === 'list_dir' && !t.x) return (tried ? 'look' : 'Looked') + ' in the working folder';
    if (s === 'search_files' && t.w != null) return (tried ? 'search ' : 'Searched ') + (t.w ? 'the folder ' + t.w : 'the working folder') + (t.x ? ' for "' + t.x + '"' : '');
    return t.x ? x.replace('#', () => t.x) : x.replace(/ for "#"$|: #$|(?<=folder|page) #$/, '').replace('# helpers', 'helpers').replace('#', 'a file');
  }
  const reason = b => /Errno 2\b|No such file/i.test(b) ? 'it is not there' : /Errno 13\b|Permission denied/i.test(b) ? 'Windows did not allow it' : /^The user declined/.test(b) ? 'you said no' : b.replace(/^(Error|Blocked): */, '');
  const STATE = { w: 'waiting', k: 'working', p: 'paused', d: 'ready', s: 'stopped', f: 'not finished' };

  // ---------- the small button ----------
  const total = r => (r.n || r.hn ? many(r.n, 'step') : '') + (r.hn ? ' + ' + r.hn + ' by helpers' : '');
  function label(r, live) {
    const p = live && (st().chat || {}).manage; if (p && p.state === 'run' && (p.steps || []).length) return 'What it did so far';      // the plan's own line counts, two numbers would only confuse
    if (live) return `Step ${r.n}` + (r.hn ? ` + ${r.hn} by helpers` : '');
    const tools = (r.lt || []).length;
    if (!r.n) return (tools ? many(tools, 'tool') : 'Steps not known') + ', ' + whole(r.s);
    if (r.w === 'L' && r.lim) return `${r.n} of ${r.lim} steps${r.hn ? ` + ${r.hn} by helpers` : ''}, ${whole(r.s)}, stopped at the limit`;
    return total(r) + (r.p ? ' or more' : '') + ', ' + whole(r.s) + ({ S: ', stopped', P: ', paused', E: ', ended with an error', X: ', cut off' }[r.w] || '');
  }
  const TIP = 'One step = the model worked once, with the tools it used in that round. Click to see what each step did.';
  const tip = r => TIP + (r.lim ? ` One answer may take ${r.lim} steps at most.` : '');

  // ---------- the list ----------
  function why(r) {
    const h = r.h ? who(r.h) : '';
    return [
      r.w === 'L' ? `It stopped because it reached the most steps allowed for one answer${r.lim ? ' (' + r.lim + ')' : ''}. Nothing is lost: write "go on" to carry on.` : '',
      r.w === 'S' ? 'You stopped this answer.' : r.w === 'P' ? 'KryoSuite paused this answer and carries it on by itself.' : r.w === 'E' ? 'This answer ended with an error.' : r.w === 'X' ? 'This answer was cut off before it was finished.' : '',
      r.p ? 'Some steps happened while KryoSuite was away. They are not counted here.' : '',
      !r.n ? (h || 'This way of working') + ' did not say how many steps it took.' + ((r.lt || []).length ? ' These are the tools it used.' : '') : '',
    ].filter(Boolean);
  }
  function toolRow(t, live, alone) {
    const d = mk('div', 'sp-tool'), busy = live && t === live, bad = !!t.b;
    d.append(mk('div', 'sp-did', t.z ? 'Set aside for your OK: ' + words(t, true) : bad ? 'Tried to ' + words(t, true) : words(t)));
    const small = [busy ? 'at work' : t.s == null ? 'no result came back' : alone ? '' : time(t.s), t.a ? `waited ${time(t.a)} for your OK` : ''].filter(Boolean).join(', ');
    d.append(mk('div', 'sp-small', String(t.t) + (small ? ', ' + small : '')));
    if (bad) d.append(mk('div', 'sp-bad', 'Did not work: ' + reason(t.b)));
    if ((t.hs || []).length) {
      const ul = mk('ul', 'sp-help');
      t.hs.forEach(h => { const li = mk('li'); li.append(mk('span', '', h.x), mk('span', 'sp-small', [h.n ? many(h.n, 'step') : h.e === 'd' ? 'was ready before' : 'no steps yet', h.n ? time(h.s) : '', h.o ? `about ${h.o.toLocaleString()} tokens` : '', h.r ? 'tried again ' + (h.r === 1 ? 'once' : h.r + ' times') : '', STATE[h.e] || ''].filter(Boolean).join(', '))); ul.append(li); });
      if (t.c) { const li = mk('li'); li.append(mk('span', '', 'Checking the pieces'), mk('span', 'sp-small', many(t.c, 'step'))); ul.append(li); }
      d.append(ul);
    }
    return d;
  }
  // where the time went: one bar, and the same in words
  function split(r) {
    const all = [...(r.l || []).flatMap(s => s.t || []), ...(r.lt || [])], wait = all.reduce((n, t) => n + (t.a || 0), 0), k = r.k, tools = all.reduce((n, t) => n + (t.s || 0), 0) - wait;
    const p = [['loading the model', k.lo], ['reading', k.rd], ['thinking', k.th], ['writing', k.wr], ['tools', tools], ['waiting for you', wait]].filter(x => x[1] >= 0.1); if (!p.length || r.s < 1) return [];
    const sum = p.reduce((n, x) => n + x[1], 0), bar = mk('div', 'sp-bar'); bar.setAttribute('aria-hidden', 'true');
    p.forEach(([n, s], i) => { const e = mk('i'); e.style.flexGrow = s / sum; e.style.opacity = 1 - i * .14; e.title = n + ' ' + time(s); bar.append(e); });
    return [bar, mk('div', 'sp-small', (k.f != null ? 'First sentence after ' + time(k.f) + '. ' : '') + 'Where the time went: ' + p.map(x => x[0] + ' ' + time(x[1])).join(', ') + '.')];
  }
  // what the person added during this answer: the messages with the "added" mark right above it
  function addedHere(w) { const out = []; for (let e = w.parentNode; e; e = e.previousElementSibling) if (e.classList.contains('user')) { if (!e.querySelector('.midtag')) break; out.unshift(String(e._text || (e.querySelector('.md,.bubble,.text') || e).innerText || '').trim().slice(0, 300)); } return out.filter(Boolean); }
  // what was said before each step, from the chat itself: only when card and step surely belong together
  function saidBefore(w, steps) {
    const cards = []; let m = w.parentNode, all = []; for (let e = m; e && !(e.classList.contains('user') && !e.querySelector('.midtag')); e = e.previousElementSibling) if (e.classList.contains('assistant')) all.unshift(e);
    all.forEach(e => cards.push(...e.querySelectorAll('details.tool'))); let k = 0;
    return steps.map(s => { const n = (s.t || []).length + (s.m || 0), c = cards[k]; k += n; if (!n || !c || String((s.t[0] || {}).t || '').split('__').pop() !== c.dataset.step) return ''; const b = c.previousElementSibling; return b && b.classList.contains('step-note') ? (b._raw || b.textContent || '').trim() : ''; });
  }
  function draw(w) {
    const r = w._rec, live = w._live, list = w._list; if (!list || !r) return;
    const kids = [], head = live ? 'Working on s' + label(r, true).slice(1) : r.n ? `${total(r)}${r.p ? ' or more' : ''} in ${whole(r.s)}` : whole(r.s);
    kids.push(mk('div', 'sp-head', head + (r.n && r.lim && !live && r.w !== 'L' ? `. One answer may take ${r.lim} steps at most.` : !r.lim && r.h ? `. KryoSuite sets no step limit for ${who(r.h)}.` : '')));
    if (r.hn && r.n) kids.push(mk('div', 'sp-small', `${r.n + r.hn} in all, helpers and checking included.`));
    if (!live) why(r).forEach(x => kids.push(mk('div', r.w === 'L' || r.w === 'E' ? 'sp-why sp-warn' : 'sp-why', x)));
    if (!live && r.k) kids.push(...split(r));
    const extra = addedHere(w); if (extra.length) { const b = mk('div', 'sp-added'), u = mk('ul', ''); b.append(mk('div', 'sp-small', 'You added while it worked:')); extra.forEach(t => u.append(mk('li', '', '\u2713 ' + t))); b.append(u, mk('div', 'sp-small', '\u2713 = passed on to the AI, word for word. It doesn\u2019t say that it is finished.')); kids.push(b); }      //
    const ol = mk('ol', 'sp-list'), steps = r.l || [];
    const words0 = saidBefore(w, steps);
    steps.forEach((s, i) => {
      const li = mk('li', 'sp-step'), last = i === steps.length - 1, mid = mk('div', 'sp-mid'), run = live && last, tools = s.t || [];
      const open = run && tools.length ? tools[tools.length - 1] : null, half = s.q && !run;
      tools.forEach(t => mid.append(toolRow(t, open && open.s == null ? open : null, tools.length === 1)));
      if (words0[i]) mid.prepend(mk('div', 'sp-small sp-note', words0[i]));
      if (s.m) mid.append(mk('div', 'sp-small', `and ${many(s.m, 'more tool')}`));
      if (!tools.length) mid.append(mk('div', 'sp-did', run ? 'Thinking or writing' : half ? 'Did not get finished' : last && (!r.w || r.w === 'X') ? 'Wrote the answer' : last ? 'Wrote what you see' : 'Wrote a part of the answer'));
      else if (half) mid.append(mk('div', 'sp-small', 'did not get finished'));
      if (s.r) mid.append(mk('div', 'sp-small', `The model went away or ran out of room and was asked again ${s.r === 1 ? 'once' : s.r + ' times'}.`));
      if (s.g) mid.append(mk('div', 'sp-small', 'Picked up again after an interruption.'));
      const nums = mk('div', 'sp-nums'); nums.append(mk('span', 'sp-time', run ? 'running' : time(s.s)));
      if (s.o) nums.append(mk('span', 'sp-small', `wrote ${s.o.toLocaleString()} ${s.r || s.g ? 'or more ' : ''}tokens`));
      if (s.i) nums.append(mk('span', 'sp-small', `read ${s.i.toLocaleString()}`));
      if (!s.o && !s.i && !run) nums.append(mk('span', 'sp-small', 'tokens not known'));
      li.append(mk('span', 'sp-n', i + 1), mid, nums); ol.append(li);
    });
    if (steps.length) kids.push(ol);
    if (r.n > steps.length && steps.length) kids.push(mk('div', 'sp-small', `The first ${steps.length} steps are listed.`));
    (r.lt || []).forEach(t => kids.push(toolRow(t, null, false)));
    const at = list.scrollTop; list.replaceChildren(...kids); list.scrollTop = at;
  }
  let no = 0;
  function toggle(w, on) {
    w._btn.setAttribute('aria-expanded', String(on)); w.classList.toggle('open', on);
    if (!on) { if (w._list) w._list.hidden = true; return; }
    if (!w._list) { w._list = mk('div', 'sp-pop'); w._list.id = 'steps-' + (++no); w._list.tabIndex = 0; w._list.setAttribute('role', 'region'); w._list.setAttribute('aria-label', 'Steps of this answer'); w._btn.setAttribute('aria-controls', w._list.id); w.append(w._list); }
    w._list.hidden = false; draw(w); if (w._live) more(w);
    if (!st().follow) w._list.scrollIntoView({ block: 'nearest' }); else if (typeof followEnd === 'function') followEnd();
  }
  function make() {
    const w = mk('div', 'steps'), b = mk('button', 'steps-btn'); b.type = 'button'; b.setAttribute('aria-expanded', 'false'); w._btn = b; w.append(b);
    b.onclick = () => toggle(w, b.getAttribute('aria-expanded') !== 'true');
    w.addEventListener('keydown', e => { if (e.key === 'Escape' && w.classList.contains('open')) { e.preventDefault(); e.stopPropagation(); toggle(w, false); b.focus(); } });   // only closes the list, the answer goes on
    return w;
  }
  function put(el, rec, live) {
    let w = el.querySelector(':scope > .steps'); if (!w) { w = make(); el.insertBefore(w, el.querySelector(':scope > .trace') || el.querySelector(':scope > .acts')); }
    w._rec = rec; w._live = !!live; w._btn.textContent = label(rec, live); w._btn.title = tip(rec); w.classList.toggle('live', !!live); w.classList.toggle('limit', !live && rec.w === 'L'); w.classList.toggle('one', !live && !rec.w && !rec.hn && (rec.n || 0) < 2 && !(rec.lt || []).length);
    if (w.classList.contains('open')) live ? more(w) : draw(w);
    return w;
  }

  // ---------- an answer at work ----------
  const live = new Map(); let shown = null, seen = null;       // chat -> its newest 'step' event; the button that counts; the chat as it was last drawn
  const ask = id => api('/api/steps?chat=' + encodeURIComponent(id)).catch(() => ({}));
  async function more(w) {           // the open list of a running answer: read again once per step, never two at a time
    if (w._ask) { w._late = true; return; }
    w._ask = true; const id = here(), d = await ask(id); w._ask = false;
    if (w._live && d.live && here() === id) { w._rec = Object.assign(d.rec, { n: Math.max(d.rec.n, w._rec.n) }); draw(w); }
    if (w._late) { w._late = false; if (w._live) more(w); }
  }
  function target() {                // the newest answer; none when your message is still the last thing there
    for (let e = box.lastElementChild; e; e = e.previousElementSibling) {
      if (e.classList.contains('assistant')) return e;
      if (e.classList.contains('user') && !e.querySelector('.midtag')) return null;
    }
    return null;
  }
  function place() {
    const r = live.get(here()), el = r && target(); if (!el) return;
    if (shown && shown.isConnected && shown._live && shown.parentNode !== el) { const old = el.querySelector(':scope > .steps'); if (old) old.remove(); el.insertBefore(shown, el.querySelector(':scope > .trace') || el.querySelector(':scope > .acts')); }
    shown = put(el, shown && shown.parentNode === el && shown._rec.l ? Object.assign({}, shown._rec, r) : r, true);
  }
  async function join() {            // a chat was opened or drawn again while its answer may still be running
    const id = here(), d = await ask(id); if (here() !== id) return;
    if (d.live) { if (d.rec.n) { live.set(id, { n: d.rec.n, lim: d.rec.lim, hn: d.rec.hn }); place(); } } else live.delete(id);
  }
  function look() {
    box.querySelectorAll(':scope > .assistant').forEach(el => { if (el._stp) { put(el, el._stp); el._stp = null; } });
    const c = st().chat; if (c && c !== seen) { seen = c; if (c._steps || live.has(c.id)) join(); }
    place();
  }
  new MutationObserver(look).observe(box, { childList: true });     // only whole messages coming and going, never their words
  const es = ksEvents(), on = (t, f) => es.addEventListener(t, e => { try { f(JSON.parse(e.data)); } catch (x) { } });
  on('chat', ev => { live.delete(ev.chat); if (ev.chat === here()) shown = null; });
  on('step', ev => { live.set(ev.chat, ev.data); if (ev.chat === here()) place(); });
  on('done', async ev => {
    live.delete(ev.chat); if (ev.chat !== here()) return;
    const el = target(), d = await ask(ev.chat), w = el && el.querySelector(':scope > .steps');
    if (!el || !el.isConnected || (w && !w._live)) return;            // drawn again in the meantime: then it has its record already
    if (d.rec && !d.live && (d.rec.n || d.rec.lt || d.rec.u)) put(el, d.rec); else if (w) w.remove();
  });
  look();
})();
