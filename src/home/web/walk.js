// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// walk.js: the first time in Developer, a short walk along the switches. One small bubble at the switch itself, never over it; Skip or Esc ends it for good; /switches or "Show me the switches" opens it again.
(() => {
  'use strict';
  const q = s => document.querySelector(s), STEPS = [
    ['[data-group="studio"]', 'Studio', 'Makes pictures, videos, songs, voices and 3D models. When it is off and a job needs it, KryoSuite switches it on for that job and tells you.'],
    ['[data-group="files"]', 'Files', 'Reads and writes files, and builds programs and pages. Like Studio, it is switched on for a job that needs it.'],
    ['[data-group="desk"]', 'Desktop', 'Sees your screen and works with your mouse and keyboard. Only you switch it on.'],
    ['[data-group="pc"]', 'PC control', 'Opens your programs and works in their windows. Only you switch it on.'],
    ['[data-group="browser"]', 'Browser', 'Opens web pages in a browser of its own, clicks and fills in. Plain web searches need Studio only.'],
    ['#private', 'Private', 'This chat goes nowhere: it is saved on this PC, and web search is off. Its name and its files don’t say what they are about.'],
    ['#full-btn', 'Full control', 'In this chat nothing asks you any more until you switch it off. Leave it off while you get to know KryoSuite.']];
  const css = document.createElement('style'); css.textContent = `
    #ks-walk{position:fixed;z-index:60;width:min(340px,calc(100vw - 24px));box-sizing:border-box;padding:14px 16px;border-radius:12px;font-size:15px;line-height:1.45;color:var(--fg);background:var(--bg3);border:1px solid var(--acc);box-shadow:0 8px 28px rgba(0,0,0,.35)}
    #ks-walk b{display:block;font-size:16px;margin-bottom:4px} #ks-walk .w-go{display:flex;align-items:center;gap:8px;margin-top:12px} #ks-walk .w-n{margin-right:auto;color:var(--dim);font-size:13px} #ks-walk button{min-height:32px;padding:0 12px;cursor:pointer}
    .ks-walk-at{outline:2px solid var(--acc);outline-offset:3px;border-radius:6px}`;
  document.head.appendChild(css);
  const spot = s => { const e = q(s), l = e && (e.closest('label') || e), r = l && l.getBoundingClientRect(); return r && r.width && r.height && r.right > 0 && r.left < innerWidth ? l : null; };
  const magic = () => document.body.classList.contains('magic'), covered = () => document.body.classList.contains('th-first') || !!q('.modal:not(.hidden)') || !!q('.approve') || !!q('.lb-pop');
  let box = null, at = 0, list = [];
  function end() { if (!box) return; box.remove(); box = null; const o = q('.ks-walk-at'); if (o) o.classList.remove('ks-walk-at'); localStorage.setItem('ks-walk', '1'); const i = q('#input'); if (i && !covered()) i.focus(); }      // a box that is open keeps the keyboard: what is typed belongs there
  function show() {
    const o = q('.ks-walk-at'); if (o) o.classList.remove('ks-walk-at'); const s = list[at], l = s && spot(s[0]); if (!l) return end();
    l.classList.add('ks-walk-at'); box.innerHTML = '<b></b><span class="w-t"></span><div class="w-go"><span class="w-n"></span><button type="button" class="w-skip">Skip</button><button type="button" class="w-next"></button></div>';
    box.querySelector('b').textContent = s[1]; const away = STEPS.filter(x => !list.includes(x) && q(x[0])).map(x => x[1]); box.querySelector('.w-t').textContent = s[2] + (at === list.length - 1 && away.length ? ' ' + away.join(' and ') + (away.length > 1 ? ' are' : ' is') + ' tucked away: click View to show ' + (away.length > 1 ? 'them.' : 'it.') : ''); box.querySelector('.w-n').textContent = (at + 1) + ' of ' + list.length; const last = at === list.length - 1, n = box.querySelector('.w-next'), k = box.querySelector('.w-skip'); n.textContent = last ? 'Done' : 'Next'; k.hidden = last;
    n.onclick = () => { at++; at < list.length ? show() : end(); }; k.onclick = end; place(l); n.focus({ preventScroll: true });
  }
  function place(l) {
    const r = l.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight; box.style.left = Math.max(12, Math.min(innerWidth - w - 12, r.left)) + 'px';
    box.style.top = (r.bottom + 12 + h < innerHeight ? r.bottom + 12 : Math.max(12, r.top - h - 12)) + 'px';
  }
  window.ksWalk = () => {
    if (magic() || box) return; list = STEPS.filter(s => spot(s[0])); if (!list.length) return; at = 0; box = document.createElement('div'); box.id = 'ks-walk'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'What the switches do'); document.body.appendChild(box); show();
  };
  addEventListener('keydown', e => { if (e.key === 'Escape' && box) { e.stopPropagation(); e.preventDefault(); end(); } }, true);
  addEventListener('resize', () => { const l = box && q('.ks-walk-at'); if (box) l && l.getBoundingClientRect().width ? place(l) : end(); });
  setInterval(() => {
    if (box && (magic() || covered())) { const was = localStorage.getItem('ks-walk'); end(); if (!was) localStorage.removeItem('ks-walk'); return; }      // something more important came: it begins again another time
    if (!box && !localStorage.getItem('ks-walk') && !localStorage.getItem('ks-firstrun-done') && !magic() && !covered() && typeof S !== 'undefined' && S.chat && !S.busy && document.hasFocus() && q('#input') && !q('#input').value) ksWalk();
    const f = q('.ks-first'); if (f && !f.querySelector('.w-open')) { const b = document.createElement('button'); b.type = 'button'; b.className = 'w-open'; b.textContent = 'Show me the switches'; b.title = 'A short walk: what each switch above the chat does'; b.onclick = ksWalk; f.insertBefore(b, f.querySelector('.ks-x')); }
    if (typeof COMMANDS !== 'undefined' && !COMMANDS._walk) { COMMANDS._walk = true; COMMANDS.push(['/switches', 'What each switch does: a short walk', ksWalk]); }
  }, 1500);
})();
