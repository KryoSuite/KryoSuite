// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// plan.js (0.2.21): the ONE card before work that downloads, installs, runs or changes something. Start, Change, Cancel. quiet.py asks and checks every step against it.
(() => {
  const old = window.approvalCard; if (typeof old !== 'function') return;
  const mk = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const KIND = { download: 'Download', install: 'Install', run: 'Run', change: 'Change a file' };
  const css = mk('style', '', `.pl-l{margin:10px 0;padding:0;list-style:none;display:grid;gap:9px}.pl-l li{border-left:3px solid var(--line);padding-left:10px;overflow-wrap:anywhere}.pl-l .d{color:var(--dim);font-size:13px;display:block;margin-top:2px}.pl-l code{font-size:12.5px;white-space:pre-wrap}.pl-l .w{color:var(--warn);font-size:13px;display:block;margin-top:2px}.approve textarea.pl-t{width:100%;box-sizing:border-box;min-height:62px;margin:8px 0;font:inherit;color:var(--text);background:transparent;border:1px solid var(--line);border-radius:9px;padding:8px 10px}`); document.head.append(css);
  window.approvalCard = (el, d) => {
    if (!d || !/(^|__)plan$/.test(d.tool || '') || !(d.args || {}).steps) return old(el, d);
    if (openCard(d.id)) return;
    const a = d.args, c = mk('div', 'approve'), n = a.steps.length; c.dataset.rid = d.id; c.dataset.step = 'plan'; c.dataset.mg = '1';
    c.append(mk('b', '', a.more ? (n === 1 ? 'One more step wasn\u2019t on the list. Do it, too?' : n + ' more steps weren\u2019t on the list. Do them, too?') : 'This is the plan. Nothing starts before you say so.'));
    if (a.goal && !a.more) c.append(mk('div', '', a.goal));
    const l = mk('ul', 'pl-l');
    a.steps.forEach(s => {
      const li = mk('li'), line = (k, t) => { const x = mk('span', 'd', k + ': '); x.append(/^(Command)$/.test(k) ? mk('code', '', t) : t); li.append(x); };
      li.append(mk('b', '', KIND[s.kind] || 'Step'), ': ' + s.what);
      if (s.kind === 'download') { line('From', s.url); line('Size', s.size || 'not known'); line('To', s.path); if (s.licence && !s.note) line('License', s.licence); }
      if (s.command) line('Command', s.command); if (s.folder) line('In the folder', s.folder); if (s.kind === 'change') line('File', s.path);
      if (s.changes) line('Afterwards', s.changes);
      if (s.warn) li.append(mk('span', 'w', s.warn)); if (s.note) li.append(mk('span', 'w', s.note)); l.append(li);
    });
    c.append(l); if (a.total && n > 1) c.append(mk('div', 'd', 'Download together: ' + a.total));
    const row = mk('div', 'btns'), b = (t, cl, f) => { const x = mk('button', cl, t); x.type = 'button'; x.onclick = f; row.append(x); return x; };
    b('Start', 'primary', () => answerCard(c, d.id, true)).dataset.ok = '1';
    b('Change', '', () => {
      const t = mk('textarea', 'pl-t'); t.placeholder = 'What should be different?'; t.setAttribute('aria-label', 'What should be different?');
      const send = b('Send the change', 'primary', async () => { const w = t.value.trim(); if (!w) return t.focus(); try { const r = await api('/api/approve', { id: d.id, ok: false, change: w }); c.textContent = r.ok === false ? 'This step is no longer waiting, so nothing was done.' : 'OK, the plan is being changed. A new card comes in a moment.'; } catch (e) { toast('KryoSuite did not get your answer. Press the button again in a moment.', 6000); } });
      row.children[1].remove(); row.children[0].remove(); row.prepend(send); row.before(t); t.focus();
    }).dataset.change = '1';
    b('Cancel', '', () => answerCard(c, d.id, false)).dataset.no = '1';
    if (window.ksFull && !ksFull.on()) row.append(ksFull.card());
    c.append(row); el.querySelector('.flow').appendChild(c); if (S.follow) c.scrollIntoView({ block: 'nearest' });
  };
})();
