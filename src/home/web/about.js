// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// about.js - Settings says which KryoSuite this is, and what's new in it.
(() => {
  'use strict';
  let info = null; const q = s => document.querySelector(s);
  const box = id => {
    const d = document.createElement('div'); d.id = id; d.style.cssText = 'margin-top:14px;font-size:14px';
    const b = document.createElement('b'); b.textContent = info.name; d.append(b);
    if (info.maker) { const m = document.createElement('div'); m.className = 'by'; m.textContent = 'Made by ' + info.maker; d.append(m); }
    if (info.home) { const l = document.createElement('div'), a = document.createElement('a'); l.className = 'by'; l.append('Beta: it isn\u2019t finished, and everybody who uses it is a tester. Free software under the GNU GPL, version 3 or later, without any warranty. ');
    a.href = info.home; a.target = '_blank'; a.rel = 'noopener'; a.textContent = 'Source code'; l.append(a, '. The parts made by others are listed in Help, Readme.'); d.append(l); }
    if (info.news.length) {
      const x = document.createElement('details'), s = document.createElement('summary'), l = document.createElement('ul'); s.textContent = 'What\u2019s new'; s.style.cursor = 'pointer'; l.style.cssText = 'margin:6px 0;padding-left:20px';
      info.news.forEach(t => { const i = document.createElement('li'); i.textContent = t; l.append(i); }); x.append(s, l); d.append(x);
    }
    return d;
  };
  const put = () => {
    if (!info) return;
    const h = q('#s-health'); if (h && !q('#s-about')) h.parentElement.after(box('s-about'));      // Settings
    const m = q('#magic .th-set'); if (m && !q('#mg-about')) m.append(box('mg-about'));            // Settings in Magic
  };
  const start = async () => {
    try { info = await (await fetch('/api/about')).json(); } catch (e) { return; }
    put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
    document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) put(); }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
