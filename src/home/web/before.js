// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// before.js (0.2.20): one line under an answer that changed files which were there before, with "Put it back" and afterwards "Undo". Nothing is shown when nothing changed.
(() => {
  'use strict';
  const mk = (tag, cls, text) => { const d = document.createElement(tag); if (cls) d.className = cls; if (text) d.textContent = text; return d; };
  const btn = (text, f, cls) => { const b = mk('button', cls || '', text); b.type = 'button'; b.onclick = f; return b; };
  const base = n => n.split('/').pop(), are = n => n === 1 ? ' was ' : ' were ';
  function words(all) {
    const kept = all.files.filter(f => f.what === 'aside' && !f.back), d = { ...all, files: all.files.filter(f => f.what !== 'aside') }, own = kept.length ? (kept.length === 1 ? 'Your own version of ' + base(kept[0].to) + ' is kept.' : 'Your own versions of ' + kept.length + ' files are kept.') : '';
    return [d.files.length ? said(d) : own ? '' : 'Your own version is back beside the other.', own].filter(Boolean).join(' ');
  }
  function said(d) {
    const by = w => d.files.filter(f => f.what === w && !f.back), out = [], n = d.files.filter(f => !f.back).length, bare = d.files.filter(f => !f.copy && !f.back), big = f => f.big ? ': it is bigger than ' + d.most + ' MB.' : '.';
    if (!n) return d.files.length === 1 ? base(d.files[0].name) + ' is back as it was.' : 'All ' + d.files.length + ' files are back as they were.';
    if (n === 1) { const f = d.files.find(f => !f.back); out.push(base(f.name) + ' was ' + f.what + (f.what === 'moved' ? ' to ' + f.to : '') + '.'); }
    else ['changed', 'deleted', 'moved'].forEach(w => { const k = by(w).length; if (k) out.push(out.length ? k + are(k) + w : k + ' of your files' + are(k) + w); });
    let t = n === 1 ? out[0] : out.join(', ') + '.';
    if (bare.length) t += bare.length === n ? (n === 1 ? ' There is no copy of it' + big(bare[0]) : ' There are no copies of them.') : bare.length === 1 ? ' There is no copy of ' + base(bare[0].name) + big(bare[0]) : ' There are no copies of ' + bare.length + ' of them.';
    if (d.part) t += ' This folder is so big that not all of it was looked at.';
    return t;
  }
  // view: '' = the line, 'list' = choose, 'ask' = one file that isn't as the answer left it. at = what gets the keyboard afterwards
  function draw(box, d, chat, id, view, at) {
    const can = d.files.filter(f => f.copy && !f.back), undo = d.files.some(f => f.undo), row = mk('div', 'sb-row'), text = words(d), say = mk('span', 'sb-say', text); say.tabIndex = -1; box.replaceChildren(row); row.append(say);
    const to = (v, a) => draw(box, d, chat, id, v, a);
    const go = async (act, files) => {
      box.querySelectorAll('button,input').forEach(b => { b.disabled = true; }); const r = await api('/api/before', { chat, id, do: act, files, seen: Object.fromEntries(d.files.map(f => [f.name, f.now])) }).catch(e => ({ ok: false, error: e.message }));
      if (!r || !r.ok) { to(view); return toast((r && r.error) || 'That did not work.', 6000); }
      draw(box, r, chat, id, '', 'row'); const why = r.failed.slice(0, 20).map(x => base(x.name) + ' stays as it is: ' + x.why + '.'); if (r.failed.length > 20) why.push('And ' + (r.failed.length - 20) + ' more.');
      if (why.length) { const l = mk('div', 'sb-bad'); why.forEach(t => l.append(mk('div', '', t))); box.append(l); } if (window.KSRead && KSRead.speak) KSRead.speak([words(r), ...why.slice(0, 3)].join(' '));
    };
    if (can.length) { const b = btn('Put it back', () => view ? to('', 'back') : can.length > 1 ? to('list', 'in') : can[0].what === 'aside' ? go('back', [can[0].name]) : can[0].later ? to('ask', 'in') : go('back'), 'sb-back'); if (can.length > 1 || can[0].later && can[0].what !== 'aside') b.setAttribute('aria-expanded', String(!!view)); row.append(b); }
    if (undo) row.append(btn('Undo', () => go('undo'), 'sb-undo'));
    box.onkeydown = e => { if (view && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); to('', 'back'); } };
    if (view === 'ask') {
      const f = can[0], q = mk('div', 'sb-ask'); q.setAttribute('role', 'group'); q.setAttribute('aria-label', 'Put the old ' + base(f.name) + ' back?');
      q.append(mk('div', '', base(f.name) + (f.own ? ' may have been changed by you.' : ' was changed again after the answer.') + ' Put the old one back anyway? Yours is kept, and Undo brings it back.'), btn('Put the old one back', () => go('back', [f.name]), 'sb-these'), btn('Leave it', () => to('', 'back'), 'sb-no')); box.append(q);
    }
    if (view === 'list') {
      const list = mk('div', 'sb-list'); list.setAttribute('role', 'group'); list.setAttribute('aria-label', 'Which files to put back');
      can.slice(0, 300).forEach(f => { const l = mk('label'), c = mk('input'); c.type = 'checkbox'; c.checked = !f.later; c.value = f.name; l.append(c, mk('span', '', f.name), mk('i', '', f.what === 'aside' ? 'your own version, put aside' : f.own ? 'may be your own change' : f.later ? 'changed again after the answer' : f.what)); list.append(l); });
      if (can.length > 300) list.append(mk('div', '', 'and ' + (can.length - 300) + ' more, they go along'));
      const more = can.slice(300).filter(f => !f.later).map(f => f.name), none = can.every(f => f.later);
      if (none) list.prepend(btn('Tick all', () => list.querySelectorAll('input').forEach(c => { c.checked = true; }), 'sb-all'));
      box.append(list); if (can.some(f => f.later && f.what !== 'aside')) box.append(mk('div', 'sb-note', 'Not ticked = changed after the answer, perhaps by you. Tick it if you want the old one: yours is kept, and Undo brings it back.'));
      box.append(btn('Put these back', () => { const pick = [...list.querySelectorAll('input:checked')].map(c => c.value).concat(none && list.querySelectorAll('input:checked').length === 300 ? can.slice(300).map(f => f.name) : more); if (pick.length) go('back', pick); else toast('Nothing is ticked.', 3000); }, 'sb-these'));
    }
    const aim = at === 'in' ? box.querySelector('.sb-ask button,.sb-list input,.sb-list button') : at === 'back' ? row.querySelector('.sb-back') : at === 'row' ? row.querySelector('button') || say : null; if (aim) aim.focus({ preventScroll: true });
    if (view) { const part = box.querySelector('.sb-ask,.sb-list'), seen = document.querySelector('#messages'); if (S.follow && typeof followEnd === 'function') followEnd(); else box.lastElementChild.scrollIntoView({ block: 'nearest', behavior: 'instant' }); if (seen && part.getBoundingClientRect().top < seen.getBoundingClientRect().top) { S.follow = false; part.scrollIntoView({ block: 'start', behavior: 'instant' }); } }          // big text in a small window: the question before its buttons
  }
  window.KSBefore = async (el, id) => {
    const flow = el && el.querySelector('.flow'), chat = S.chat && S.chat.id; if (!flow || !chat || !id) return;
    const d = await api('/api/before', { chat, id, do: 'look' }).catch(() => null); if (!d || !d.ok || !el.isConnected) return;
    el.querySelectorAll('.sb').forEach(x => x.remove()); const box = mk('div', 'sb'), sm = el.querySelector('.sm'); (sm || flow).after(box); draw(box, d, chat, id); if (typeof followEnd === 'function') followEnd();
  };
  document.head.appendChild(Object.assign(document.createElement('style'), { textContent: `
.sb{margin:12px 0 4px;font-size:14px;line-height:1.45;max-width:100%}.sb-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px}.sb-say{min-width:0;overflow-wrap:anywhere;outline:0}.sb button{max-width:100%;white-space:normal}
.sb-list{max-height:min(260px,45vh);overflow:auto;margin:10px 0;padding:8px 10px;border:1px solid var(--line);border-radius:10px}.sb-list label{display:flex;flex-wrap:wrap;gap:2px 8px;align-items:baseline;padding:4px 0;cursor:pointer}.sb-list input{flex:none}.sb-list span{flex:1 1 60%;min-width:0;overflow-wrap:anywhere}.sb-list i{margin-left:auto;color:var(--soft,var(--dim,inherit));font-style:normal}
body:has(.sb-ask:focus-within,.sb-list:focus-within) #jump-latest{visibility:hidden}.sb-ask,.sb-note{margin:10px 0}.sb-ask button{margin:10px 10px 0 0}.sb-bad{margin-top:8px}
body.magic .sb{font-size:17px}body.magic .sb button{font-size:17px;padding:9px 20px;border-radius:14px}` }));
})();
