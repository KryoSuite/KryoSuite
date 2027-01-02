// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* backto.js: every setting says whether it stands at its default, and has a way back to it. The defaults come from /api/defaults, never typed in here.
   KSBack.add([[selector, key, show?], …], 'settings' | 'studio') is called by the window that holds the settings; pressing the button changes the field itself, so it is checked and saved the same way as by hand. */
(() => {
  'use strict';
  const q = s => document.querySelector(s); let got = null;
  const css = document.createElement('style'); css.textContent = '.ks-dv{display:block;margin:-4px 0 6px;font-size:12.5px;color:var(--dim)} .ks-dv button{font-size:12.5px;min-height:26px;padding:2px 10px;cursor:pointer;max-width:100%;white-space:normal;text-align:left} .ks-df{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px} .ks-df button{font-size:12.5px;min-height:26px;padding:2px 10px;cursor:pointer} .ks-dv[hidden],.ks-gone{display:none!important} .row .ks-dv{margin:2px 0 4px} .looks+.ks-dv,.th-tone+.ks-dv{margin:4px 0}';
  document.head.append(css);
  const same = (a, b) => String(a === null || a === undefined ? '' : a).replace(/\r/g, '').trim() === String(b === null || b === undefined ? '' : b).replace(/\r/g, '').trim();
  const now = e => e.type === 'checkbox' ? e.checked : e.value;
  function said(e, v) {
    if (e.type === 'checkbox') return v ? 'on' : 'off';
    if (e.tagName === 'SELECT') { const o = [...e.options].find(x => x.value === String(v)); return o ? o.textContent.replace(/^\uD83D\uDD13\s*/, '').trim() : ''; }
    return String(v).trim().split('\n').join(', ') || 'empty';
  }
  // the line at the top of a window with several settings: how many aren't at their default, and a button that leaves only those on the page
  const bars = new WeakMap();
  function bar(e, d) {
    const body = e.closest('#dialog-body'), head = body && body.querySelector('h3'), form = head || e.closest('.form'); if (!form) return () => { }; let b = bars.get(form);      // one line for the whole window, also when it has several parts
    if (!b) {
      b = { items: [], only: false, el: document.createElement('div') }; bars.set(form, b); b.el.className = 'ks-df'; b.el.setAttribute('role', 'status');
      b.live = () => b.items.filter(x => x.parts.some(y => y.isConnected));
      b.hide = () => {
        const all = b.live(); all.forEach(x => { const gone = b.only && !x.differs; x.parts.forEach(y => y.classList.toggle('ks-gone', gone)); });
        if (body) body.querySelectorAll('.ks-set').forEach(s => { const mine = all.filter(x => x.parts.some(y => s.contains(y))), some = mine.some(x => x.differs); [...s.children].forEach(c => { if (!mine.some(x => x.parts.some(y => c === y || c.contains(y)))) c.classList.toggle('ks-gone', b.only && !(some && c.tagName === 'H4')); }); });
      };
      b.draw = () => {
        const all = b.live(), n = all.filter(x => x.differs).length, t = document.createElement('span'), k = document.createElement('button'); k.type = 'button';
        t.textContent = n ? `${n} of ${all.length} settings ${n === 1 ? 'isn\u2019t at its' : 'aren\u2019t at their'} default.` : 'Everything here is at its default.';
        k.textContent = b.only ? 'Show all settings' : n === 1 ? 'Show only this one' : 'Show only these';
        k.onclick = ev => { ev.preventDefault(); b.only = !b.only; b.hide(); b.draw(); b.el.querySelector('button')?.focus({ preventScroll: true }); };
        const key = t.textContent + (n || b.only ? k.textContent : ''); if (b.key === key) return; b.key = key; b.el.replaceChildren(t, ...(n || b.only ? [k] : []));
      };
    }
    const row = e.closest('.row'), l = row || e.closest('label') || (e.previousElementSibling && e.previousElementSibling.tagName === 'LABEL' ? e.previousElementSibling : null), it = { differs: false, parts: [l, e, d].filter(Boolean) }; b.items.push(it);
    if (b.live().length > 2 && !b.el.isConnected) head ? head.after(b.el) : form.prepend(b.el);          // one or two settings are seen at a glance
    return differs => { it.differs = differs; b.draw(); };          // one put back stays in sight until the button is pressed again: nothing jumps away under the mouse
  }
  function one(sel, v, o = {}) {          // o.empty = what an empty field means, o.inside = the line stands inside this element
    const e = typeof sel === 'string' ? q(sel) : sel; if (!e || v === undefined || v === null) return; if (Array.isArray(v)) v = v.join('\n'); if (e.type === 'checkbox') v = !!v; if (e.tagName === 'SELECT' && ![...e.options].some(o => o.value === String(v))) return;      // not to be had on this PC: then there is nothing to go back to
    const at = e.type === 'checkbox' ? e.closest('label') || e : e, d = document.createElement('span'); d.className = 'ks-dv'; d.dataset.of = typeof sel === 'string' ? sel : e.dataset.a || ''; o.inside ? o.inside.append(d) : at.after(d);
    const tell = bar(e, d), gone = () => e.tagName === 'SELECT' && [...e.options].some(x => x.value === String(v) && x.disabled), draw = () => {
      if (!e.isConnected) return; d.hidden = gone(); tell(!same(now(e), v)); if (same(now(e), v)) { if (d.dataset.is !== '1') { d.dataset.is = '1'; d.textContent = 'This is the default'; } return; } if (d.dataset.is === '0') return; d.dataset.is = '0'; d.replaceChildren();
      const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Back to default: ' + (v === '' && o.empty || said(e, v)); b.onclick = ev => { ev.preventDefault(); if (e.type === 'checkbox') e.checked = v; else e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); draw(); e.focus({ preventScroll: true }); }; d.append(b);
    };
    e.addEventListener('input', draw); e.addEventListener('change', () => { draw(); setTimeout(draw, 700); setTimeout(draw, 2500); }); draw(); return draw;      // a value that wasn't accepted jumps back by itself
  }
  // the look, the sounds and the text size: these are drawn by themes.js, scenes-dev.js and readable.js, and have switches of their own
  const rows = []; let soon = 0; const again = () => { for (let i = rows.length; i--;) rows[i].at.isConnected ? rows[i].draw() : rows.splice(i, 1); }; for (const t of ['click', 'change', 'input']) document.addEventListener(t, () => { clearTimeout(soon); soon = setTimeout(again, 60); setTimeout(again, 900); });
  function own(el, quiet) {
    const line = (e, name, is, says, back) => {
      if (!e || e._ksdv) return; e._ksdv = true; const d = document.createElement('span'), row = e.closest('.row'), at = row && row.querySelector(':scope > span'); d.className = 'ks-dv'; d.dataset.of = name; at ? at.append(d) : e.after(d); const tell = quiet ? () => { } : bar(e, d); let last = null;
      const draw = () => { const y = !!is(), t = y ? '' : says(); tell(!y); if (last === t) return; last = t; d.replaceChildren(); d.hidden = y && quiet; if (y) { d.textContent = quiet ? '' : 'This is the default'; return; } const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Back to default: ' + t; b.onclick = ev => { ev.preventDefault(); ev.stopPropagation(); back(); again(); setTimeout(again, 900); (row ? row.querySelector('.sw,input,[data-rd]') : e.querySelector('[aria-pressed=true],[aria-checked=true]'))?.focus({ preventScroll: true }); }; d.append(b); };
      rows.push({ at: d, draw }); draw();
    };
    const list = el.querySelector('.looks'), first = list && list.querySelector('[data-k="kryosuite"]'); if (first) line(list, 'theme', () => first.getAttribute('aria-pressed') === 'true', () => first.innerText.trim() || 'KryoSuite', () => first.click());
    const tone = el.querySelector('.th-tone'); if (tone) line(tone, 'tone', () => !document.body.classList.contains('light'), () => 'dark', () => tone.querySelector('[data-tone=dark]').click());
    line(el.querySelector('#mg-notes'), 'notes', () => el.querySelector('#mg-notes').getAttribute('aria-checked') === 'true', () => 'on', () => el.querySelector('#mg-notes').click());
    el.querySelectorAll('[data-sw]').forEach(s => line(s, s.dataset.sw, () => s.getAttribute('aria-checked') === 'true', () => 'on', () => s.click()));
    const vol = el.querySelector('[data-vol]'); line(vol, 'volume', () => +vol.value === 100, () => '100%', () => { vol.value = 100; for (const t of ['input', 'change']) vol.dispatchEvent(new Event(t, { bubbles: true })); });
    const R = window.KSRead, U = R && R.usual; if (U) { line(el.querySelector('.ks-steps'), 'text size', () => R.size === U.size, () => U.size + '%', () => U.back('size')); line(el.querySelector('[data-rd=strong]'), 'contrast', () => R.strong === U.strong, () => U.strong ? 'on' : 'off', () => U.back('strong')); }
  }
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) setTimeout(() => { document.querySelectorAll('.mg-leave .th-set, .mg-leave').forEach(s => own(s, true)); }, 80); }, true);      // the simple screen stays calm: only what was changed has a line
  const parts = () => document.querySelectorAll('#dialog-body .ks-set').forEach(s => own(s)); new MutationObserver(parts).observe(document.querySelector('#dialog-body'), { childList: true });      // each part comes when its own script is ready
  // a row of ticks that are all on by default (Create: which instruments)
  function ticks(box, at) {
    const d = document.createElement('span'), all = () => [...box.querySelectorAll('input[type=checkbox]')]; d.className = 'ks-dv'; d.dataset.of = 'ticks'; at.append(d);
    const draw = () => { const off = all().filter(x => !x.checked), is = off.length ? '0' : '1'; d.hidden = !all().length; if (d.dataset.is === is) return; d.dataset.is = is; if (!off.length) { d.textContent = 'This is the default'; return; } const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Back to default: all'; b.onclick = ev => { ev.preventDefault(); const l = all().filter(x => !x.checked); l.forEach(x => { x.checked = true; }); if (l[0]) { l[0].dispatchEvent(new Event('input', { bubbles: true })); l[0].focus({ preventScroll: true }); } draw(); }; d.replaceChildren(b); };
    box.addEventListener('input', draw); draw(); return draw;
  }
  window.KSBack = { on: one, ticks, async add(list, part) { try { got = await api('/api/defaults'); } catch (e) { return; } const d = got[part]; if (d) list.forEach(([sel, key]) => one(sel, d[key])); } };
})();
