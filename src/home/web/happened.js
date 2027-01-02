// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// happened.js: "What happened?", KryoSuite's own record of the last seven days in plain sentences. happened.py reads it; nothing of a chat is in it. Developer: in Health & Fix it. Magic: behind the gear.
(() => {
  'use strict';
  const css = document.createElement('style'); css.textContent = `
    .hp-row{display:grid;grid-template-columns:4.2em 1fr;gap:4px 12px;padding:5px 0;font-size:15px;line-height:1.45} .hp-row time{color:var(--dim);font-variant-numeric:tabular-nums} .hp-row small{color:var(--dim)}
    .hp-row.fixed span::before{content:"\\2713  ";color:var(--ok)} .hp-row.look span::before{content:"\\2022  ";color:var(--hot,var(--acc))} .hp-day{margin:14px 0 2px;font-size:16px;font-weight:600}
    .hp-end{display:flex;justify-content:flex-end;margin-top:14px} .hp-close{min-height:34px;padding:0 16px} body.magic .hp-close{min-height:46px;font-size:17px;padding:0 22px} body.magic .hp-row{font-size:18px} body.magic .hp-day{font-size:20px} body.magic .mg-leave .hp-open{min-height:46px;font-size:17px;padding:0 20px}`;
  document.head.appendChild(css);
  window.happenedDialog = async () => {
    dialog('<h3>What happened?</h3><div class="form"><div id="hp-list" aria-live="polite">One moment…</div><div class="hp-end"><button type="button" class="hp-close">Close</button></div></div>'); let r; document.querySelector('.hp-close').onclick = () => closeModals();
    try { r = await api('/api/happened'); } catch (e) { r = { error: e.message }; }
    const el = document.querySelector('#hp-list'); if (!el) return;
    if (r.error) { el.textContent = 'The record can’t be read right now. Please try again.'; return; }
    el.innerHTML = (r.days || []).map(d => `<div class="hp-day">${esc(d.day)}</div>` + d.rows.map(x => `<div class="hp-row ${x.kind}"><time>${esc(x.t)}</time><span>${esc(x.text)}${x.n > 1 ? ` <small>${x.n} times</small>` : ''}</span></div>`).join('')).join('') || 'Nothing special in the last seven days.';
  };
  function put() {
    const l = document.querySelector('.mg-leave'); if (!l || l.querySelector('.hp-open')) return;
    const b = document.createElement('button'); b.type = 'button'; b.className = 'hp-open'; b.textContent = 'What happened?'; b.title = 'What KryoSuite did by itself in the last days: what stopped, what it repaired'; b.onclick = () => { l.hidden = true; happenedDialog(); };
    l.insertBefore(b, l.querySelector('.mg-stay'));
  }
  put(); document.addEventListener('DOMContentLoaded', put); setInterval(put, 2000);
})();
