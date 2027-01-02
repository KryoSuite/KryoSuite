// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// moveit.js (0.2.19): "Save or bring back everything": one button in Settings (both layouts), and below an answer that names it.
(() => {
  'use strict';
  const NAME = 'Save or bring back everything', q = (s, e = document) => e.querySelector(s), nap = ms => new Promise(r => setTimeout(r, ms));
  const mk = (tag, cls, text) => { const d = document.createElement(tag); if (cls) d.className = cls; if (text) d.textContent = text; return d; };
  const css = mk('style'); css.textContent = `.mv{font-size:15px;line-height:1.55}.mv h4{margin:20px 0 4px;font-size:16.5px}.mv p{margin:4px 0}.mv .dim{color:var(--dim);font-size:13.5px}.mv button{font:inherit;font-size:14.5px;border:1px solid var(--line);border-radius:9px;padding:8px 16px;background:transparent;color:var(--text);cursor:pointer}.mv button:hover{border-color:var(--accent)}
.mv button.p{border-color:var(--accent);color:var(--accent);font-weight:600}.mv button:disabled{opacity:.5;cursor:default}.mv .two{display:flex;gap:12px;flex-wrap:wrap;margin:10px 0}.mv label{display:flex;gap:9px;align-items:flex-start;margin:7px 0;color:var(--text);font-size:14.5px}.mv label input[type=checkbox]{margin-top:4px;flex:none;width:auto}.mv label small{display:block;color:var(--dim);font-size:13px}
.mv input[type=text],.mv input[type=password]{font:inherit;font-size:14px;color:var(--text);background:var(--card2,transparent);border:1px solid var(--line);border-radius:9px;padding:8px 10px;flex:1 1 220px;min-width:0;max-width:100%;box-sizing:border-box}.mv .row2{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}.mv .bar{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin:12px 0 6px}.mv .bar i{display:block;height:100%;background:var(--accent);transition:width .3s}
.mv .bad{border-left:3px solid var(--bad);padding-left:10px}.mv .good{border-left:3px solid var(--ok);padding-left:10px;overflow-wrap:anywhere}.mv ul{margin:6px 0;padding-left:20px}.mv li{margin:3px 0}.mv summary{cursor:pointer;color:var(--dim);font-size:13.5px}.mv-list{max-height:42vh;overflow:auto;border:1px solid var(--line);border-radius:9px;padding:2px 12px;overflow-wrap:anywhere}.mv [hidden]{display:none!important}.mv-here{margin:10px 0 0;display:block}`;
  const call = async b => { try { return await api('/api/moveit', b); } catch (e) { return { ok: false, error: e.message || 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' }; } };
  const count = (n, one, many) => n === 1 ? '1 ' + one : Number(n).toLocaleString() + ' ' + many;
  const size = KSSize.said;
  let box = null, turn = 0;
  const view = (...n) => { box.replaceChildren(...n.filter(Boolean)); const h = q('h4,button', box); return h; };
  const button = (text, go, main) => { const b = mk('button', main ? 'p' : '', text); b.type = 'button'; b.onclick = go; return b; };
  const row = (...n) => { const d = mk('div', 'two'); d.append(...n.filter(Boolean)); return d; };
  const tick = (id, text, small, on) => { const l = mk('label'), i = mk('input'), s = mk('span', '', text); i.type = 'checkbox'; i.id = 'mv-' + id; i.checked = !!on; if (small) s.append(mk('small', '', small)); l.append(i, s); return l; };
  const on = id => !!(q('#mv-' + id, box) || {}).checked;
  const note = (text, cls) => { const p = mk('p', cls, text); if (cls === 'bad') p.setAttribute('role', 'alert'); return p; };
  const say = lines => { const u = mk('ul'); lines.filter(Boolean).forEach(t => u.append(mk('li', '', t))); return u; };

  // follows the job that is running; the window may be closed meanwhile, the job goes on
  async function follow(title, kind) {
    const me = ++turn, bar = mk('div', 'bar'), fill = mk('i'), text = mk('p', 'dim', 'Looking\u2026'), stop = button('Stop', () => { stop.disabled = true; call({ do: 'stop' }); }); fill.style.width = '0'; bar.append(fill); text.setAttribute('role', 'status');
    view(mk('h4', '', title), bar, text, row(stop));
    for (;;) {
      const j = await call({ do: 'now' }); if (me !== turn || !box.isConnected) return null;
      if (j.ok === false && !j.state) { text.textContent = j.error; await nap(1500); continue; }
      if (j.state !== 'busy') return j;
      fill.style.width = Math.min(100, 100 * j.done / j.of) + '%'; if (j.say && text.textContent !== j.say) text.textContent = j.say; await nap(kind === 'look' ? 250 : 500);
    }
  }
  const job = async (b, title) => { const r = await call(b); return r.ok === false ? r : follow(title, b.do); };
  const back = () => button('Back', home);

  function home(told, good) {
    const me = ++turn; call({ do: 'now' }).then(r => { const x = me === turn && box.isConnected && question(r.waits); if (x) box.append(x); }); const s = button('Save everything', () => saving(), true), b = button('Bring everything back', () => choosing(), true); s.id = 'mv-save'; b.id = 'mv-back';
    view(typeof told === 'string' && told ? note(told, 'bad') : null, good ? note(good, 'good') : null, mk('p', '', 'For a new PC, or to be on the safe side: everything you have in KryoSuite fits into one file.'), row(s, b),
      note('The AI models aren\u2019t in the file, they are big. A new PC gets the ones that suit it. Passwords, keys and records of what ran never go in.', 'dim'), window.KSKeep ? KSKeep.section() : null);
  }

  // ---------- save ----------
  async function saving(priv, told, also, hand) {          // hand = the lock as the person ticked it
    const j = await job({ do: 'look', private: !!priv }, 'Looking at what you have'); if (!j) return; if (j.error) return home(j.error);
    if (also && priv) also = null; const p = j.parts, sum = Object.values(p).reduce((a, x) => a + x[1], 0) + (priv ? j.private[1] : 0), at = (n, s) => [n, size(s)].filter(Boolean).join(', ');
    const place = mk('input'); place.type = 'text'; place.id = 'mv-place'; place.value = j.place; place.setAttribute('aria-label', 'Where the file goes'); place.spellcheck = false;
    let asks = 0, late = 0; const fits = async () => { const n = ++asks, ps = ['chats', 'projects', 'made', 'work'].filter(on); const r = await call({ do: 'room', path: place.value, size: ps.reduce((a, k) => a + p[k][1] + (k === 'chats' && priv ? j.private[1] : 0), 0), files: ps.reduce((a, k) => a + (k === 'projects' ? p[k][2] : p[k][0]), 0) }); if (n !== asks) return; if (r.no) no(r.no); else err.hidden = true; go.disabled = !!r.no; }; place.oninput = () => { clearTimeout(late); late = setTimeout(fits, 400); };
    const pick = button('Choose a place\u2026', async () => { pick.disabled = true; const r = await call({ do: 'pick', kind: 'save' }); pick.disabled = false; if (r.path) { place.value = r.path; fits(); } else if (r.error) toast(r.error, 7000); });
    const more = mk('details'), sm = mk('summary', '', 'Choose what goes in'); more.append(sm, tick('chats', 'Chats', at(count(p.chats[0], 'chat', 'chats'), p.chats[1]), true), tick('projects', 'Projects with their files', at(count(p.projects[0], 'project', 'projects') + ', ' + count(p.projects[2], 'file', 'files'), p.projects[1]), true),
      tick('made', 'Things you made', at(count(p.made[0], 'file', 'files') + ': pictures, videos, voices, songs, 3D', p.made[1]), true), tick('work', 'Files you gave KryoSuite, and its working folder', at(count(p.work[0], 'file', 'files'), p.work[1]), true), tick('settings', 'Settings, themes, skills and scheduled jobs', '', true));
    const pr = j.private[0] ? tick('private', 'Private chats too', count(j.private[0], 'private chat stays', 'private chats stay') + ' out unless you tick this, with everything made in them.', priv) : null;
    if (pr) q('input', pr).onchange = e => saving(e.target.checked, '', null, hand);
    const lock = j.lock ? tick('lock', 'Lock the file with a password (recommended)', 'Passwords and other secrets you typed into a chat are in the file too, so a lock is a good idea. Without the password nobody can open it, not even you. There is no way to get it back.', !!(priv || hand)) : null, w1 = mk('input'), w2 = mk('input'), words = mk('div', 'row2'), bare = note('Without a password, anybody who has this file can read your private chats.', 'bad'); bare.id = 'mv-bare';
    for (const [w, t] of [[w1, 'Password, at least 8 letters or numbers'], [w2, 'The same once more']]) { w.type = 'password'; w.autocomplete = 'new-password'; w.placeholder = t; w.setAttribute('aria-label', t); words.append(w); } w1.id = 'mv-w1'; w2.id = 'mv-w2';
    const locked = () => { const y = !!lock && q('input', lock).checked; words.hidden = !y; bare.hidden = y || !priv; }; locked(); if (lock) q('input', lock).onchange = e => { hand = e.target.checked; locked(); fits(); if (hand) w1.focus(); };
    also = also || new Set(); const maybe = !priv && j.maybe ? mk('div') : null;
    if (maybe) { const b = button('Look at them', async () => { b.disabled = true; const was = [place.value, on('lock'), ['chats', 'projects', 'made', 'work', 'settings'].filter(on)]; const r = await job({ do: 'unsure' }, 'Looking'); if (!r) return; if (r.error) return saving(priv, r.error, also); listed(r, also, was); }); b.id = 'mv-maybe';
      maybe.append(mk('p', '', count(j.maybe, 'file', 'files') + ' made while a private program was open ' + (j.maybe === 1 ? 'was' : 'were') + ' left out.' + (also.size ? ' You ticked ' + also.size + ' to go in.' : ' If some are ordinary work, you can tick them.')), row(b)); }
    const err = note('', 'bad'); err.hidden = true; const no = t => { err.textContent = t; err.hidden = false; };
    const go = button('Save now', async () => {
      const word = on('lock') ? w1.value : ''; if (on('lock') && word.length < 8) return no('Take a password of at least 8 letters or numbers.'); if (on('lock') && word !== w2.value) return no('The two passwords aren\u2019t the same.');
      const parts = ['chats', 'projects', 'made', 'work', 'settings'].filter(on); if (!parts.length) return no('Tick at least one thing to save.');
      const r = await call({ do: 'save', path: place.value, parts, private: !!priv, word, also: [...also] }); if (r.ok === false) return no(r.error); saved(await follow('Saving everything', 'save'), priv);
    }, true); go.id = 'mv-go';
    view(told ? note(told, 'bad') : null, mk('h4', '', 'Save everything'), mk('p', '', (sum ? 'About ' + size(sum) + '. ' : '') + 'A USB drive is a good place when you move to a new PC.'), (() => { const d = mk('div', 'row2'); d.append(place, pick); return d; })(), pr, priv || !(p.made[0] + p.work[0]) ? null : note('Things that private chats made stay out, also when the chat is deleted. Only if a private chat was deleted for good before this KryoSuite kept a list of them, its things can\u2019t be recognized and go in with the rest.', 'dim'), priv || !(S.harnesses || []).some(h => h.id === 'opencode') ? null : note('If you use OpenCode in private chats: when it leaves a program running after its answer, what that program makes later can\u2019t be recognized and goes in with the rest.', 'dim'), lock, words, bare, more, maybe, j.left.length ? note('This stays out:', 'dim') : null, j.left.length ? say(j.left) : null, err, row(go, back())); more.onchange = fits; fits();
  }
  // files made while a private chat's program was open: names only here, after the click
  function listed(r, also, was) {
    turn++; const l = mk('div', 'mv-list'), all = tick('all', 'All of them', '', r.rows.length && r.rows.every(x => also.has(x.id))), boxes = [];
    for (const x of r.rows) { const t = tick('x', x.name + (x.n > 1 ? ' (' + x.n + ' files)' : ''), x.path + ', ' + new Date(x.time * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }), also.has(x.id)), i = q('input', t); i.removeAttribute('id'); i.dataset.id = x.id; boxes.push(i); l.append(t); }
    q('input', all).onchange = e => boxes.forEach(i => { i.checked = e.target.checked; });
    const ok = button('Done', async () => { await saving(false, '', new Set(boxes.filter(i => i.checked).map(i => i.dataset.id))); const p = q('#mv-place', box); if (!p) return; p.value = was[0]; for (const k of ['chats', 'projects', 'made', 'work', 'settings']) { const i = q('#mv-' + k, box); if (i) i.checked = was[2].includes(k); } const k = q('#mv-lock', box); if (k && was[1]) k.click(); p.oninput(); }, true); ok.id = 'mv-ticked';
    view(mk('h4', '', 'Made while a private program was open'), mk('p', '', 'Tick what may go into the file. Everything else stays out.'), all, l, r.more ? note(count(r.more, 'older file isn\u2019t', 'older files aren\u2019t') + ' shown and stay out.', 'dim') : null, row(ok));
  }
  function saved(j, priv) {
    if (!j) return; if (j.error) return saving(priv, j.error); const h = j.have;
    const show = button('Show the file', async () => { const r = await call({ do: 'show' }); if (r.ok === false) toast(r.error, 6000); });
    view(mk('h4', '', 'Everything is saved'), note(j.path + ' (' + j.size + ')', 'good'), mk('p', '', 'The file was read again and is whole.' + (j.locked ? ' It is locked: keep the password in a safe place.' : ' It isn\u2019t locked: whoever has it can read it.')), inside(h), j.maybe ? mk('p', '', count(j.maybe, 'file', 'files') + ' made while a private program was open ' + (j.maybe === 1 ? 'was' : 'were') + ' left out.') : null, j.left.length ? note('This stayed out:', 'dim') : null, j.left.length ? say(j.left) : null,
      mk('p', '', 'On the new PC: install KryoSuite, open this page there and choose Bring everything back. Before you pull out a USB drive, eject it in Windows.'), row(show, button('Done', () => closeModals(), true)));
  }
  const inside = h => say([count(h.chats, 'chat', 'chats') + (h.private ? ', ' + h.private + ' of them private' : ''), h.projects ? count(h.projects, 'project', 'projects') + (h.names.length ? ': ' + h.names.join(', ') + (h.projects > h.names.length ? ' \u2026' : '') : '') : '', h.things ? count(h.things, 'file', 'files') + ' you made: pictures, videos, voices, songs, 3D' : '',
    h.files + h.work ? count(h.files + h.work, 'other file', 'other files') : '', h.settings ? 'Settings and themes' : '', h.skills ? count(h.skills, 'skill', 'skills') : '', h.jobs ? count(h.jobs, 'scheduled job', 'scheduled jobs') : '']);

  // ---------- bring back ----------
  function choosing(told, path) {
    turn++; const place = mk('input'); place.type = 'text'; place.id = 'mv-file'; place.value = path || ''; place.placeholder = 'For example E:\\KryoSuite everything.kryosave'; place.setAttribute('aria-label', 'The file'); place.spellcheck = false;
    const pick = button('Choose the file\u2026', async () => { pick.disabled = true; const r = await call({ do: 'pick', kind: 'open' }); pick.disabled = false; if (r.path) { place.value = r.path; look(r.path, ''); } else if (r.error) toast(r.error, 7000); }, true);
    const d = mk('div', 'row2'), go = button('Look inside', () => look(place.value, '')); go.id = 'mv-look'; d.append(place, go); place.onkeydown = e => { if (e.key === 'Enter') go.click(); };
    view(told ? note(told, 'bad') : null, mk('h4', '', 'Bring everything back'), mk('p', '', 'Choose the file from the old PC. It is checked first, and you see what is in it. Only bring back a file you made yourself.'), row(pick), d, row(back()));
  }
  async function look(path, word) {
    const j = await job({ do: 'open', path, word }, 'Checking the file'); if (!j) return;
    if (j.error === 'PASSWORD' || word && /password doesn/.test(j.error || '')) {
      const w = mk('input'), d = mk('div', 'row2'), go = button('Open', () => look(path, w.value), true); w.type = 'password'; w.id = 'mv-word'; w.autocomplete = 'off'; w.setAttribute('aria-label', 'Password'); w.onkeydown = e => { if (e.key === 'Enter') go.click(); }; go.id = 'mv-open'; d.append(w, go);
      view(j.error === 'PASSWORD' ? null : note(j.error, 'bad'), mk('h4', '', 'This file is locked'), mk('p', '', 'Type the password you chose when you saved it.'), d, row(back())); return w.focus();
    }
    if (j.error) return choosing(j.error, path); const h = j.have, when = h.made ? new Date(h.made * 1000).toLocaleString([], { dateStyle: 'long', timeStyle: 'short' }) : '';
    const go = button('Bring everything back', async () => { const r = await call({ do: 'back', path, word, replace: on('replace') }); if (r.ok === false) return choosing(r.error, path); done(await follow('Bringing everything back', 'back'), path); }, true); go.id = 'mv-bring';
    view(mk('h4', '', 'The file is whole. This is in it:'), when ? note('Saved on ' + when + ', ' + h.size, 'dim') : null, inside(h), mk('p', '', 'Everything here stays. What is here already isn\u2019t doubled, and when two things have the same name you keep both.'),
      j.differ ? tick('replace', 'Use the theme and other settings from the file', 'Some are different here. Without the tick, the ones on this PC stay.', false) : null, note('Texts, pictures, sound, video, 3D and office files come in at once. Skills, project instructions, scheduled jobs and all other files wait until you say yes to one question. How the AI works stays as it is set on this PC.', 'dim'), row(go, back()));
  }
  // what tells the AI what to do or can start programs came in switched off: one question
  const offs = w => [w.skill || w.learned ? count((w.skill || 0) + (w.learned || 0), 'skill', 'skills') : '', w.project ? 'the instructions of ' + count(w.project, 'project', 'projects') : '', w.job ? count(w.job, 'scheduled job', 'scheduled jobs') : '', w.tool ? count(w.tool, 'file', 'files') + ' that aren\u2019t plain texts, pictures, sound, video, 3D or office files' : ''].filter(Boolean);
  const question = w => { const l = offs(w || {}); if (!l.length) return null; const d = mk('div', 'mv-off'), yes = button('Yes, switch them on', async () => { const r = await job({ do: 'on' }, 'Switching on'); if (r) { home(r.error || '', r.error ? '' : r.skipped ? 'Switched on, except for ' + count(r.skipped, 'file', 'files') + ': the folder is blocked in Settings or leads somewhere else.' : 'Everything is switched on.'); box.append(row(button('Load KryoSuite\u2019s page again', () => location.reload()))); } }), not = button('Leave them off', () => { d.replaceChildren(note('They stay off. You find this question here again.', 'dim')); }); yes.id = 'mv-on'; not.id = 'mv-off';
    d.append(mk('h4', '', 'Did you make this file yourself?'), mk('p', '', 'From the file you brought back, these are still switched off, because they can tell the AI what to do or start programs. Switch them on only if you made the file:'), say(l), row(yes, not)); return d; };
  const names = l => l.slice(0, 5).join(', ') + (l.length > 5 ? ' and ' + (l.length - 5) + ' more' : '');
  const PLANS = n => [(n.unread || []).length ? mk('p', '', 'The time of ' + (n.unread.length === 1 ? 'this scheduled job' : 'these scheduled jobs') + ' could not be read, so ' + (n.unread.length === 1 ? 'it stays' : 'they stay') + ' off. Please type it again with the time: ' + names(n.unread)) : null, (n.over || []).length ? mk('p', '', 'The time was over already, so ' + (n.over.length === 1 ? 'it stays' : 'they stay') + ' off: ' + names(n.over)) : null];
  function done(j, path) {
    if (!j) return; if (j.error) return choosing(j.error, path); const n = j.n, miss = [...j.features, ...j.models];
    const again = button('Load KryoSuite\u2019s page again', () => location.reload(), true); again.id = 'mv-again';
    const get = miss.length && window.KSMore && KSMore.page ? button('Add features', () => KSMore.page()) : null;
    view(mk('h4', '', n.chats + n.files + n.projects + n.skills + n.jobs + n.settings ? 'Everything is back' : 'Everything was here already'), say([n.chats ? count(n.chats, 'chat', 'chats') : '', n.projects ? count(n.projects, 'project', 'projects') : '', n.files ? count(n.files, 'file', 'files') : '', n.skills ? count(n.skills, 'skill', 'skills') : '', n.jobs ? count(n.jobs, 'scheduled job', 'scheduled jobs') + ', switched off' : '', n.settings ? 'Your settings' : '',
      n.both ? count(n.both, 'thing was', 'things were') + ' here under the same name: you have both now.' : '']), ...PLANS(n), miss.length ? mk('p', '', 'The old PC also had this. Add features finds the version that suits this PC:') : null, miss.length ? say(miss.slice(0, 20)) : null, question(j.off), row(again, get));
  }

  // ---------- the buttons ----------
  async function page() {
    const m = q('#more-pop'); if (m) m.classList.add('hidden'); dialog(`<h3>${NAME}</h3><div class="mv" id="mv-page"></div>`); box = q('#mv-page');
    const j = await call({ do: 'now' }); if (!box.isConnected) return;
    if (j.state === 'busy' && j.kind === 'save') return saved(await follow('Saving everything', 'save')); if (j.state === 'busy' && j.kind === 'back') return done(await follow('Bringing everything back', 'back')); home();
  }
  const put = () => {
    if (!css.isConnected) document.head.append(css);
    const h = q('#s-health'); if (h && !q('#s-moveit')) { const b = button(NAME, page); b.id = 's-moveit'; b.title = 'One file with your chats, projects, pictures and settings, for a new PC or to be safe'; h.parentNode.append(' ', b); h.parentNode.style.flexWrap = 'wrap'; }
    const m = q('#magic .th-set'); if (m && !q('#mg-moveit')) { const t = mk('h3', '', 'New PC'), r = mk('div', 'row'), w = mk('span', '', NAME), b = button('Open', page); b.id = 'mg-moveit'; b.className = 'plain'; w.append(mk('small', '', 'One file with all you have here')); r.append(w, b); m.append(t, r); }
  };
  put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true);
  // an answer that names the button gets the button
  const below = () => { const all = document.querySelectorAll('#messages .msg.assistant'), el = all[all.length - 1]; if (!el || q('.mv-here', el)) return; const f = q('.flow', el) || el; if (f.textContent.includes(NAME)) { const b = button(NAME, page); b.className = 'mv-here primary'; f.after(b); } };
  const ms = q('#messages'); let late = 0; if (ms) new MutationObserver(() => { clearTimeout(late); late = setTimeout(below, 250); }).observe(ms, { childList: true, subtree: true, characterData: true });
  window.KSMoveIt = { page };
})();
