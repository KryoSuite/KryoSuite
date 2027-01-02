// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// keepsafe.js: "Automatic backups", a part of the page "Save or bring back everything".
(() => {
  'use strict';
  const mk = (tag, cls, text) => { const d = document.createElement(tag); if (cls) d.className = cls; if (text) d.textContent = text; return d; };
  const size = n => KSSize.said(n), when = t => new Date(t * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }), chats = n => n === 1 ? '1 chat' : Number(n).toLocaleString() + ' chats';
  const call = async b => { try { return await api('/api/keep', b); } catch (e) { return { ok: false, said: e.message || 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' }; } };
  const css = mk('style'); css.textContent = `.ks-keep{border-top:1px solid var(--line);margin-top:22px;padding-top:4px}.ks-keep .kp-row{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:9px 0;border-top:1px solid var(--line)}.ks-keep .kp-row:first-child{border-top:0}.ks-keep .kp-row>span{flex:1 1 220px;min-width:0;overflow-wrap:anywhere}.ks-keep .kp-row small{display:block;color:var(--dim);font-size:13px}.ks-keep .kp-list{max-height:34vh;overflow:auto;margin:8px 0}.ks-keep .kp-room{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:8px 0}.ks-keep select{font:inherit;font-size:14.5px;color:var(--text);background:var(--card2,transparent);border:1px solid var(--line);border-radius:9px;padding:8px 10px;max-width:100%}.ks-keep input[type=range]{flex:1 1 220px;min-width:140px;accent-color:var(--accent)}.ks-keep .kp-room b{min-width:84px}`;
  // the steps of the slider: small ones are as easy to hit as big ones
  const STEPS = [10, 25, 50, 75, 100, 150, 200, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 5000, 7500, 10000, 20000, 50000];
  const near = mb => STEPS.reduce((a, x, i) => Math.abs(Math.log(x / mb)) < Math.abs(Math.log(STEPS[a] / mb)) ? i : a, 0), mbs = mb => size(mb * 1048576);
  function section() {
    if (!css.isConnected) document.head.append(css);
    const box = mk('section', 'ks-keep'); box.id = 'kp'; let open = '', busy = false;
    const button = (text, go, main) => { const b = mk('button', main ? 'p' : '', text); b.type = 'button'; b.onclick = async () => { if (busy) return; busy = true; b.disabled = true; try { await go(); } finally { busy = false; b.disabled = false; } }; return b; };
    const bring = async (row, chat, line) => {
      let r = await call({ do: 'back', id: row.id, chat }); if (r.ask) { if (!await askUser(r.said, { yes: 'Bring them back' })) return; r = await call({ do: 'back', id: row.id, chat, yes: true }); }
      line.textContent = r.said + (r.both ? ' ' + (r.both === 1 ? 'One chat went on here since then, so you have both now.' : r.both + ' chats went on here since then, so you have both versions now.') : ''); line.className = r.ok ? 'good' : 'bad';
      if (r.ok && r.came) { const b = button('Load KryoSuite\u2019s page again', async () => location.reload()); line.append(' ', b); }
    };
    async function one(row, into, line) {
      const r = await call({ do: 'chats', id: row.id }); into.replaceChildren(); if (!r.chats) { line.textContent = r.said || r.error || ''; return; }
      const l = mk('div', 'kp-list'); r.chats.forEach(c => { const d = mk('div', 'kp-row'), s = mk('span', '', c.title); s.append(mk('small', '', (c.messages === 1 ? '1 message' : c.messages + ' messages') + (c.here ? ', still here' : ', not here any more') + (c.whole ? '' : ', damaged'))); d.append(s, button('Bring this chat back', () => bring(row, c.id, line))); l.append(d); });
      if (!r.chats.length) l.append(mk('p', 'dim', 'There is no chat in this one.')); into.append(l);
    }
    function draw(j) {
      const told = mk('p', ''); told.setAttribute('role', 'status'); if (j.told) { told.textContent = j.told; told.className = j.good ? 'good' : 'bad'; } else if (j.said && !j.rows) { told.textContent = j.said; told.className = 'bad'; }
      box.replaceChildren(mk('h4', '', 'Automatic backups')); if (!j.rows) { box.append(told); return; }
      const l = mk('label'), i = mk('input'), t = mk('span', '', 'Keep small backups by itself'); i.type = 'checkbox'; i.id = 'kp-on'; i.checked = j.on; t.append(mk('small', '', 'About once an hour when something has changed, only while KryoSuite has nothing to do and no game runs.')); l.append(i, t); i.onchange = async () => draw(await call({ do: 'set', on: i.checked }));
      box.append(l); if (window.KSBack) KSBack.on(i, true); box.append(mk('p', '', 'In them: your chats, settings, own rules, what KryoSuite has learned, and the model list. Each thing is stored once, so they stay small.'),
        mk('p', 'dim', 'Not in them: models, pictures, videos, music, project files, passwords and keys. For everything in one file, use Save everything.'));
      if (j.on && !j.away) {
        const r = mk('div', 'kp-room'), s = mk('input'), b = mk('b', '', mbs(j.mb)); s.type = 'range'; s.id = 'kp-mb'; s.min = 0; s.max = STEPS.filter(x => x <= Math.max(500, (j.free + j.used) / 1048576 / 4)).length - 1; s.value = near(j.mb); s.setAttribute('aria-label', 'Room the automatic backups may use'); s.setAttribute('aria-valuetext', mbs(j.mb));
        s.oninput = () => { b.textContent = mbs(STEPS[s.value]); s.setAttribute('aria-valuetext', b.textContent); }; s.onchange = async () => draw(await call({ do: 'set', mb: STEPS[s.value] }));
        r.append(mk('span', '', 'They may use up to'), s, b); box.append(r, mk('p', 'dim', 'In use now: ' + size(j.used) + '. Free on the drive: ' + size(j.free) + '. When it gets tight, the oldest go first; the last good one stays.'));
        if (j.own) box.append(button('Back to default: ' + mbs(j.start), async () => draw(await call({ do: 'set', mb: 0 })))); else box.append(mk('p', 'dim', 'This is the default for this drive.'));
      }
      const w1 = mk('div', 'kp-room'), sel = mk('select'), add = (v, t) => { const o = mk('option', '', t); o.value = v; sel.append(o); }; sel.id = 'kp-to'; sel.setAttribute('aria-label', 'Where the automatic backups lie'); add('', 'With KryoSuite (default)'); (j.places || []).filter(x => !x.same).forEach(x => add(x.at, 'Drive ' + x.at.slice(0, 2) + ', ' + size(x.free) + ' free')); if (j.to && ![...sel.options].some(o => o.value === j.to)) add(j.to, j.to); add('?', 'Another folder\u2026'); sel.value = j.to || '';
      const own = mk('div', 'kp-room'), f = mk('input'); f.type = 'text'; f.id = 'kp-own'; f.placeholder = 'For example E:\\Backups'; f.setAttribute('aria-label', 'The folder'); f.spellcheck = false; own.hidden = true; const put = async to => { told.textContent = 'Moving them\u2026'; told.className = ''; draw(await call({ do: 'place', to })); }; own.append(f, button('Use this folder', () => put(f.value))); f.onkeydown = e => { if (e.key === 'Enter') put(f.value); };
      sel.onchange = () => { own.hidden = sel.value !== '?'; if (own.hidden) put(sel.value); else f.focus(); }; w1.append(mk('span', '', 'Where they lie'), sel); box.append(w1, own, mk('p', 'dim', j.to ? 'In ' + j.at + '. Anybody who gets that drive can read them: there is no password on them.' : 'Another drive is safer: when this one breaks, they are still there.'));
      if (j.away) { const w = mk('p', 'bad', j.away); w.setAttribute('role', 'alert'); box.append(w, told); return; }
      if (j.said) { const w = mk('p', 'bad', j.said); w.setAttribute('role', 'alert'); box.append(w); }
      const two = mk('div', 'two'); two.append(button('Back up now', async () => draw(await call({ do: 'make' })))); box.append(two, told);
      if (!j.rows.length) { box.append(mk('p', 'dim', 'There is none yet.')); return; }
      const list = mk('div', 'kp-list'); list.id = 'kp-list';
      for (const x of j.rows) {
        const d = mk('div', 'kp-row'), s = mk('span', '', when(x.at)), into = mk('div'); into.hidden = true; s.append(mk('small', '', chats(x.chats) + ', ' + size(x.bytes) + (x.other ? ', from another PC' : '')));
        const c = button('Choose a chat', async () => { into.hidden = !into.hidden; c.setAttribute('aria-expanded', String(!into.hidden)); c.textContent = into.hidden ? 'Choose a chat' : 'Close the list'; if (!into.hidden) await one(x, into, told); }); c.setAttribute('aria-expanded', 'false');
        d.append(s, button('Bring all of it back', () => bring(x, undefined, told)), c); list.append(d, into);
      }
      box.append(mk('h4', '', 'Bring something back'), list); if (j.more) box.append(mk('p', 'dim', j.more + ' older ones aren\u2019t shown.'));
      box.append(mk('p', 'dim', 'A chat you delete for good also leaves these backups. A file you made with Save everything stays as it is.'));
    }
    call({ do: 'now' }).then(draw); return box;
  }
  window.KSKeep = { section };
})();
