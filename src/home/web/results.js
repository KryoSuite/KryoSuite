// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// results.js (0.2.20): under a finished result the 2 or 3 next steps that fit it, one click each. Everything else is behind "More". The list itself is whatnow.js.
(() => {
  'use strict';
  const W = window.KSWhat; if (!W) return;
  const q = (s, r = document) => r.querySelector(s), low = p => String(p || '').toLowerCase(), mk = (cls, text, tag = 'button') => { const d = document.createElement(tag); if (tag === 'button') d.type = 'button'; if (cls) d.className = cls; if (text) d.textContent = text; return d; };
  const magic = () => !!(window.KSMagic && KSMagic.on), say = (t, ms = 5000) => { if (magic()) KSMagic.say(t, ms); else toast(t, ms); };
  const MAKERS = ['change', 'bigger', 'video', 'model3d', 'addsound', 'split'];
  MAKERS.forEach(k => { W.ready[k] = 'wait'; });
  let pending = null;       // "Change it" was pressed: the next message in this chat belongs to that picture

  // ---------- doing it ----------
  function step(id, item, words) {
    if (S.busy) return say('Wait until this answer is finished.', 3000);
    const box = q('#input'), typed = box.value, held = S.attachments; S.attachments = []; pending = null;
    send(words, { raw: true, ...(id ? { step: { id, path: item.path } } : {}) });
    box.value = typed; S.attachments = held; renderAttachments(); autosize();       // what was half written stays in the box
  }
  function change(item) {
    if (S.busy) return say('Wait until this answer is finished.', 3000);
    pending = { id: item.kind === 'picture' ? 'change' : '', path: item.path, chat: S.chat.id };      // '' = a program, a page, 3D: an ordinary message, only it stays in this chat
    const h = item.where === 'result' && hold();
    if (h) { const no = mk('', 'Never mind'); no.onclick = () => { pending = null; fill(); const b = q('button', hold() || document.body); if (b) b.focus(); }; line(h, 'Say in the box below what should be different.', no); }
    else say('Say in the box what should be different.');
    const i = q(magic() ? '.mg-input' : '#input'); if (i) i.focus();
  }
  async function asDocument(item) {
    const chat = S.chat.id, r = await api('/api/result-document', { chat, text: item.text, private: !!S.chat.private }).catch(e => ({ error: e.message }));
    if (!r || !r.path) return say((r && r.error) || 'That did not work.');
    const h = S.chat.id === chat && !S.busy && hold(); if (!h) return say('Saved as ' + r.name);
    const o = mk('', 'Open'), f = mk('', 'Show in folder'); o.onclick = () => fileDo('open', r.path); f.onclick = () => fileDo('folder', r.path);
    line(h, 'Saved as ' + r.name, o, f); o.focus({ preventScroll: true });
  }
  const file = what => item => fileDo(what, item.path), both = { where: ['dropped', 'result'] }, res = { where: ['result'] };
  W.add('picture', { id: 'change', label: 'Change it', order: 15, ...both, when: i => !!i.path, go: change });
  W.add('picture', { id: 'bigger', label: 'Make it bigger', order: 30, ...both, when: i => !!i.path && i.tool !== 'enlarge_image', go: i => step('bigger', i, 'Make this picture bigger.') });
  W.add('picture', { id: 'video', label: 'Make a video of it', order: 35, ...both, when: i => !!i.path, go: i => step('video', i, 'Make a video of this picture.') });
  W.add('picture', { id: 'model3d', label: 'Make it 3D', order: 45, ...both, when: i => !!i.path, go: i => step('model3d', i, 'Make a 3D model of this picture.') });
  W.add('program page', { id: 'alter', label: 'Change something', order: 31, ...res, go: change });
  W.add('model3d', { id: 'alter', label: 'Change it', order: 31, ...res, go: change });
  W.add('model3d', { id: 'print', label: 'Get print file', order: 30, ...res, when: i => !!i.print, go: i => fileDo('copy', i.print) });
  W.add('video', { id: 'addsound', label: 'Give it sound', order: 55, ...both, when: i => !!i.path && i.tool !== 'make_sound', go: i => step('addsound', i, 'Give this video sound.') });
  W.add('sound', { id: 'split', label: 'Split the song', order: 15, ...both, when: i => !!i.path && (i.where !== 'result' || i.tool === 'make_song'), go: i => step('split', i, 'Split this song into its instruments.') });
  W.add('program page', { id: 'open', label: 'Open', order: 30, ...res, go: file('open') });
  W.add('program page', { id: 'copy', label: 'Save a copy to share', order: 32, ...res, go: file('copy') });
  W.add('picture video sound pdf word table slides text model3d zip', { id: 'copy', label: 'Save a copy', order: 60, ...res, go: file('copy') });
  W.add('picture video sound pdf word table slides text', { id: 'open', label: 'Open', order: 62, ...res, go: file('open') });
  W.add('picture video sound pdf word table slides text model3d zip program page', { id: 'folder', label: 'Show in folder', order: 70, ...res, go: file('folder') });
  W.add('answer', { id: 'shorter', label: 'Shorter', order: 30, ...res, when: i => i.text.length > 700, go: i => step('', i, 'Make your last answer shorter. Keep what matters.') });
  W.add('answer', { id: 'document', label: 'Save as a document', order: 35, ...res, when: i => i.text.length > 250, go: asDocument });

  // ---------- what the last answer brought ----------
  const MADE = /^(write_file|make_|edit_image|edit_video|enlarge_|cut_out_|split_|speak|design_voice|sing|lip|quick_)/;
  const FILES = /[A-Za-z]:\\[^\s"'<>|*?][^"'<>|*?\n\r]*?\.(?:png|jpe?g|webp|gif|mp4|webm|wav|mp3|glb|stl|html?|exe|pdf|docx|xlsx|pptx|csv|txt|md|zip)(?![\w.])/gi;
  const kindOf = p => /\.exe$/i.test(p) ? 'program' : W.kind(p);
  function result() {
    const c = S.chat, ms = (c && c.messages) || []; if (!ms.length || c.failed || c.go_on) return null;
    const last = ms.filter(m => m.role !== 'notice').pop(); if (!last || last.role !== 'assistant' || !last.complete || (last.tool_calls || []).length || last.again) return null;
    let from = ms.length - 1; while (from >= 0 && !(ms[from].role === 'user' && !ms[from].auto)) from--;
    const names = {}; let got = null, print = '';
    ms.slice(from + 1).forEach(m => {
      (m.tool_calls || []).forEach(t => { names[t.id] = t.function.name; });
      if (m.role !== 'tool') return; const tool = String(m.name || names[m.tool_call_id] || '').split('__').pop(), t = String(m.content || '').replace(/\\\\/g, '\\');
      if (!MADE.test(tool) || /^(Error|Not done|Set aside|Blocked|The user declined)/.test(t)) return;
      const all = t.match(FILES) || []; if (!all.length) return;
      const stl = all.find(p => /\.stl$/i.test(p)), main = all.find(p => /\.exe$/i.test(p)) || all.find(p => /\.glb$/i.test(p)) || all.find(p => !/\.stl$/i.test(p)) || stl;
      got = { path: main, tool }; print = stl || '';
    });
    const base = { chat: c.id, private: !!c.private, where: 'result' }, text = typeof last.content === 'string' ? last.content : '';
    if (got) return { ...base, ...got, print, kind: kindOf(got.path), name: got.path.split('\\').pop(), text };
    return /\*\*Error:\*\*/.test(text) ? null : { ...base, kind: 'answer', text };
  }

  // ---------- drawing it: the place is kept while the answer is written, so nothing moves when the buttons come ----------
  let ready = {}, was = '', turn = 0;
  const lastMsg = () => [...document.querySelectorAll('#messages .msg.assistant')].pop();
  const hold = () => q('#messages .rs');
  function place(el) { let h = hold(); if (h && h.parentNode === el) { if (el.lastElementChild !== h) el.appendChild(h); return h; } if (h) h.remove(); h = mk('rs', '', 'div'); h.setAttribute('role', 'group'); h.setAttribute('aria-label', 'What next'); el.appendChild(h); return h; }
  const line = (h, text, ...b) => { h.replaceChildren(mk('rs-say', text, 'span'), ...b); h.firstChild.setAttribute('role', 'status'); };
  function shut(back) { const p = q('.rs-more'); if (!p) return; const b = q('#messages .rs-dots'); p.remove(); if (b) { b.setAttribute('aria-expanded', 'false'); if (back) b.focus({ preventScroll: true }); } }
  function go(e, item) {
    shut(); if (item.chat !== S.chat.id) return; if (S.busy) return say('Wait until this answer is finished.', 3000);
    try { const r = e.go(item); if (r && r.catch) r.catch(x => say(x.message)); } catch (x) { console.warn('[results]', e.id, x); say('That did not work.'); }
  }
  const button = (e, item) => { const b = mk('', e.label); b.dataset.next = e.id; b.onclick = () => go(e, item); return b; };
  function more(h, rest, item, keys) {
    if (q('.rs-more')) return shut(true);
    const p = mk('rs-more', '', 'div'); p.id = 'rs-more'; p.setAttribute('role', 'group'); p.setAttribute('aria-label', 'More');
    rest.forEach(e => {
      const why = W.ready[e.id] || '', b = button(e, item);
      if (why) { b.setAttribute('aria-disabled', 'true'); b.appendChild(mk('rs-why', why, 'small')); b.onclick = () => say(why); }
      p.appendChild(b);
    });
    p.style.setProperty('display', 'flex', 'important'); p.style.left = p.style.top = 0; p.style.visibility = 'hidden'; document.body.appendChild(p); q('.rs-dots', h).setAttribute('aria-expanded', 'true');      // over everything: in a low window the answers have no room for it. Magic hides what it doesn't know
    const r = h.getBoundingClientRect(), z = r.height / (h.offsetHeight || 1) || 1, W2 = innerWidth, up = r.top, down = innerHeight - r.bottom, tall = p.getBoundingClientRect().height, under = up < tall + 16 && down > up, room = (under ? down : up) - 16;
    p.style.maxHeight = room / z + 'px'; p.style.maxWidth = Math.min(420, (W2 - 16) / z) + 'px'; const b = p.getBoundingClientRect();
    p.style.left = Math.max(8, Math.min(r.left, W2 - b.width - 8)) / z + 'px'; p.style.top = (under ? r.bottom + 6 : r.top - 6 - b.height) / z + 'px'; p.style.visibility = '';
    if (keys) q('button', p).focus({ preventScroll: true });
  }
  async function fill() {
    shut(); const el = lastMsg(), my = ++turn; if (!el) return;
    const on = !(S.state && S.state.settings) || S.state.settings.suggestions !== false, item = on && !S.busy && !q('.approve', el) ? result() : null, h = item ? place(el) : hold(); if (!h) return;
    const cid = S.chat.id;
    if (item && item.path) {        // only what is really there and can be opened
      const r = await fetch('/api/' + (/^(model3d|page|program)$/.test(item.kind) ? 'ready?' : 'file?there=1&') + 'path=' + encodeURIComponent(item.path)).then(x => x.json()).catch(() => ({}));
      if (my !== turn || S.chat.id !== cid || S.busy) return; if (!r.ok) return h.replaceChildren();
    }
    if (!item) return h.replaceChildren();
    const all = W.list(item, 'result').filter(e => W.ready[e.id] !== 'wait'), first = all.filter(e => !W.ready[e.id]).slice(0, 3), rest = all.filter(e => !first.includes(e));
    if (!first.length) return h.replaceChildren();
    const draw = () => { const d = mk('rs-dots', 'More'); d.setAttribute('aria-expanded', 'false'); d.setAttribute('aria-controls', 'rs-more'); d.onclick = e => more(h, rest, item, e.detail === 0); h.replaceChildren(...first.map(e => button(e, item)), ...(rest.length ? [d] : [])); };
    draw(); while (h.scrollWidth > h.clientWidth + 1 && first.length > 1) { rest.unshift(first.pop()); draw(); }     // one line, always: what has no room goes behind More
  }
  document.addEventListener('click', e => { const p = q('.rs-more'); if (p && !e.target.closest('.rs,.rs-more')) shut(); }, true);
  ['scroll', 'wheel'].forEach(k => q('#messages') && q('#messages').addEventListener(k, () => shut(), { passive: true })); window.addEventListener('resize', () => shut());
  document.addEventListener('keydown', e => {
    const p = q('.rs-more'); if (!p) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); return shut(true); } if (e.key === 'Tab' && p.contains(document.activeElement)) { e.preventDefault(); return shut(true); }
    const l = [...p.querySelectorAll('button')], i = l.indexOf(document.activeElement); if (i < 0 || !/^Arrow(Up|Down)$/.test(e.key)) return;
    e.preventDefault(); l[(i + (e.key === 'ArrowDown' ? 1 : l.length - 1)) % l.length].focus();
  }, true);

  async function ask() { const r = await fetch('/api/whatnow').then(x => x.json()).catch(() => null); if (!r || !r.ready) return setTimeout(ask, 5000); const s = JSON.stringify(r.ready); MAKERS.forEach(k => { W.ready[k] = r.ready[k] === r.wait ? 'wait' : r.ready[k] || ''; }); if (s !== JSON.stringify(ready)) { ready = r.ready; was = ''; } setTimeout(ask, MAKERS.some(k => W.ready[k] === 'wait') ? 5000 : 120000); }
  let lastEl = null, since = 0;
  setInterval(() => {
    if (typeof S !== 'object' || !S.chat) return; if (pending && pending.chat !== S.chat.id) pending = null; if (q('.rs-more') && !q('#messages .rs-dots')) shut();
    const el = lastMsg(), ms = S.chat.messages || [];
    if (S.busy) { pending = null; if (el && el !== lastEl) { const u = [...document.querySelectorAll('#messages .msg.user')].pop(); if (!u || u.compareDocumentPosition(el) & 4) { lastEl = el; turn++; place(el).replaceChildren(); if (typeof followEnd === 'function') followEnd(); } } was = ''; since = Date.now(); return; }
    if (Date.now() - since < 1000) return;       // the app still puts its own lines under the answer: the buttons come when nothing moves any more
    const w = q('#messages').clientWidth, now = [S.chat.id, ms.length, (ms[ms.length - 1] || {}).complete, S.state && S.state.settings && S.state.settings.suggestions, w, document.documentElement.style.zoom].join('|');
    if (now === was && el === lastEl && (!el || hold() || !result())) return; if (pending && el === lastEl && hold()) return;
    was = now; lastEl = el; fill();
  }, 300);
  ask();

  // app.js asks here when a message goes out: does it belong to a picture?
  window.KSResults = { take(opts, chat) { const p = pending; pending = null; if (opts.step) return { step: opts.step }; return p && p.id && !opts.resend && !opts.cut && !opts.again && p.chat === chat.id ? { step: { id: p.id, path: p.path } } : {}; }, get waiting() { return !!pending && !!S.chat && pending.chat === S.chat.id; }, result };
  document.head.appendChild(Object.assign(document.createElement('style'), { textContent: `
.rs{position:relative;display:flex;flex-wrap:nowrap;align-items:center;gap:8px;height:34px;margin-top:8px;clear:both}.rs>button{flex:none;height:34px;padding:0 14px;border-radius:10px;font-size:14px;white-space:nowrap}
.rs .rs-say{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:14px}.rs button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.rs-more{position:fixed;z-index:8000;box-sizing:border-box;display:flex;flex-direction:column;gap:2px;min-width:220px;padding:6px;overflow:auto;background:var(--bg2);color:var(--fg);border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 28px #0006}
.rs-more button{flex:none;text-align:left;border:0;background:transparent;border-radius:8px;padding:8px 12px;font-size:14px;color:inherit}.rs-more button:hover,.rs-more button:focus-visible{background:var(--bg3)}.rs-more button[aria-disabled]{cursor:default}.rs-why{display:block;font-size:12px;color:var(--fg);opacity:.85;margin-top:2px}
body.magic .rs{height:48px;gap:8px;margin:12px 84px 0 0}body.magic .rs>button{height:48px;padding:0 15px;border-radius:14px;font-size:17px}body.magic .rs .rs-say,body.magic .rs-more button{font-size:18px}body.magic .rs-why{font-size:15px}` }));
})();
