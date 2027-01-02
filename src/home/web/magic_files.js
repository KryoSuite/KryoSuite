// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// magic_files.js: in Magic, a dropped or pasted file is shown above the box until it is sent. Before, nothing showed that it had arrived. Without a file nothing is added to the screen.
(() => {
  'use strict';
  const src = document.querySelector('#attachments'), box = document.querySelector('#magic .mg-box'); if (!src || !box) return;
  const css = document.createElement('style'); css.textContent = `#magic .mg-att{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;max-width:min(920px,92vw)}#magic .mg-att[hidden]{display:none}#magic .mg-att .att{display:flex;align-items:center;gap:8px;font-size:16px;padding:6px 12px;border-radius:12px;background:var(--bg3);color:var(--fg);max-width:320px;overflow:hidden}#magic .mg-att img{height:40px;border-radius:6px}#magic .mg-att [data-rmatt]{padding:2px 6px}`; document.head.append(css);
  const row = document.createElement('div'); row.className = 'mg-att'; row.hidden = true; row.setAttribute('aria-label', 'Files that go along'); box.before(row);
  const draw = () => { row.innerHTML = src.innerHTML; row.hidden = !src.children.length; row.querySelectorAll('[data-rmatt]').forEach(x => { x.title = 'Leave it out'; x.setAttribute('role', 'button'); }); };
  new MutationObserver(draw).observe(src, { childList: true }); draw();      // the x is app.js's own: data-rmatt
  const ask = e => { if (!row.hidden && document.body.classList.contains('magic') && !box.querySelector('.mg-input').value.trim() && !box.querySelector('.mg-send').classList.contains('stopping')) { e.preventDefault(); e.stopImmediatePropagation(); KSMagic.say('Now tell me what to do with it.', 5000); box.querySelector('.mg-input').focus(); } };
  box.addEventListener('submit', ask, true); box.querySelector('.mg-input').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) ask(e); }, true);
})();
