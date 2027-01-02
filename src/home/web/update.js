// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// update.js (P40) - a newer KryoSuite: one quiet line on the page when it is ready, the rest under Settings (Magic and Developer). What may happen is decided in update.py; every press here is the person's own click.
(() => {
  'use strict';
  const q = (s, e = document) => e.querySelector(s), el = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x !== undefined) n.textContent = x; return n; };
  const css = document.createElement('style'); css.textContent = `#up-line,#up-bad{position:fixed;right:14px;top:58px;z-index:60;max-width:min(430px,calc(100vw - 28px));padding:12px 14px;border-radius:12px;border:1px solid var(--line);background:var(--panel,var(--bg));color:var(--fg);box-shadow:0 6px 24px rgba(0,0,0,.3);font-size:14px;line-height:1.45;overflow-wrap:anywhere}#up-line p,#up-bad p{margin:0 0 8px}.up-b{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.up-b button{min-height:32px}#up-line .up-x{background:none;border:0;color:inherit;text-decoration:underline;cursor:pointer;padding:4px}.up-set{margin:12px 0}.up-set p{margin:6px 0}body.magic #up-bad{top:64px;max-width:min(360px,calc(100vw - 28px))}body.magic #up-line{top:auto;bottom:14px;max-width:min(330px,calc(100vw - 28px))}@media (max-width:640px){#up-line,body.magic #up-line,#up-bad,body.magic #up-bad{left:8px;right:8px;top:auto;bottom:8px;max-width:none;padding:9px 11px;font-size:13px}}`;
  document.head.append(css);
  const button = (t, f, main) => { const b = el('button', main ? 'primary' : '', t); b.type = 'button'; b.onclick = f; return b; };
  let st = null, later = '', timer = 0, began = false;
  const post = b => api('/api/update', b).catch(e => ({ ...st, said: e && e.message && e.message.length < 200 ? e.message : 'That didn\u2019t work. Please try again.' }));
  const first = () => (st.news[0] || '').replace(/[.\s]+$/, '');
  // one click is enough: what goes on is shown before KryoSuite has answered, in every place with the button, and more clicks do nothing
  let taken = '';
  const step = () => taken || (!st || !st.step ? '' : st.step === 'check' ? 'Checking the file' + (st.check > 0 ? ' (' + Math.round(st.check * 100) + '%)' : '') + ' \u2026' : 'Starting the setup \u2026');
  async function now(over) {
    if (step() && !over) return; taken = 'Getting ready \u2026'; draw();
    let r = await post({ do: 'now', now: !!over });
    if (r.busy) { const yes = await askUser(r.busy, { yes: 'Update anyway' }); if (yes) return now(true); taken = ''; draw(); return; }
    while (r.going && r.step) {          // the file is checked and the setup started; KryoSuite is closed by it, so no answer means it goes on
      st = r; taken = ''; draw(); await new Promise(f => setTimeout(f, 400));
      try { r = await api('/api/update'); } catch (e) { r = { going: true }; break; } if (r.fault) { r.said = r.fault; r.going = false; } else r.going = true;
    }
    taken = '';
    if (r.going) { going = true; st = null; draw(); watch(); const d = q('#up-line') || document.body.appendChild(el('div')); d.id = 'up-line'; d.setAttribute('role', 'status'); d.textContent = 'KryoSuite is being updated now, that takes a minute or two. A small window shows how far it is, then KryoSuite opens again by itself.'; return; }
    st = r; if (/didn.t start|ended before/.test(r.said || '')) trouble = r.said; draw(); if (r.said && !trouble) toast(r.said, 7000);
  }
  // the setup is at work: its button stays away. Should it end without doing anything, the words say so and the button is back
  let going = false; const watch = () => setTimeout(async () => { try { const s = await api('/api/update'); if (s.fault) { going = false; q('#up-line') && q('#up-line').remove(); st = s; trouble = s.fault; draw(); return; } } catch (e) { } if (going) watch(); }, 3000);
  function news() {
    dialog('<div class="rm" id="up-news"></div>'); const b = q('#up-news'); b.append(el('h3', '', 'What\u2019s new in ' + st.new)); const u = el('ul'); st.news.forEach(x => u.append(el('li', '', x))); b.append(st.news.length ? u : el('p', '', 'There is no list for this version.'));
    const f = el('div', 'up-b'); if (st.ready) f.append(button('Update now', () => { closeModals(); now(); }, true)); f.append(button('Close', () => closeModals())); b.append(f);
  }
  const choices = () => {
    const o = []; if (step()) return o; if (st.ready) { o.push(button('Update now', () => now(), true)); if (!st.closing) o.push(button('When I close KryoSuite', async e => { const b = e.currentTarget; if (b.dataset.busy) return; st = await KSPress(b, 'One moment \u2026', () => post({ do: 'closing' })); later = st.new; draw(); toast('Good. It is updated when you close KryoSuite.', 5000); })); } return o;
  };
  // an update that didn't work says so once, with the yellow button. Before, it stood only in Settings
  const FELL = 'ks-fell'; let trouble = '';
  function wrong() {
    let d = q('#up-bad'), seen = ''; try { seen = localStorage.getItem(FELL) || ''; } catch (e) { }
    const t = trouble || (st && st.fell && seen !== st.new ? st.new + ' didn\u2019t start on this PC, so the version before is back. Nothing is lost.' : '');
    if (!t || q('.modal:not(.hidden)')) { if (d) d.remove(); return; } if (d && d.dataset.t === t) return; if (d) d.remove();
    d = el('div'); d.id = 'up-bad'; d.dataset.t = t; d.setAttribute('role', 'alert'); d.append(el('p', '', t)); const f = el('div', 'up-b'); if (window.KSReadme) f.innerHTML = KSReadme.report(t, 'update');
    f.append(button('Close', () => { if (!trouble) try { localStorage.setItem(FELL, st.new); } catch (e) { } trouble = ''; wrong(); })); d.append(f); document.body.append(d);
  }
  function line() {
    let d = q('#up-line'); if (going) return; if (st && step() && !q('.modal:not(.hidden)')) { if (!d) { d = el('div'); d.id = 'up-line'; d.setAttribute('role', 'status'); document.body.append(d); } d.dataset.k = 'step'; if (d.textContent !== step()) d.textContent = step(); return; }
    const want = st && (st.line || st.call) && !st.closing && later !== st.new && !q('.modal:not(.hidden)') && !q('body.magic .mg-leave:not([hidden])');
    if (!want) { if (d && st) d.remove(); return; }
    const key = st.new + st.ready + st.call; if (d && d.dataset.k === key) return; if (d) d.remove(); d = el('div'); d.id = 'up-line'; d.dataset.k = key; d.setAttribute('role', 'status');
    d.append(el('p', '', (st.ready ? 'A new KryoSuite is ready' : 'There is a new KryoSuite, ' + st.new) + (first() ? ': ' + first() + '.' : '.') + (st.call ? ' A program is using your microphone, so it isn\u2019t loaded yet.' : ''))); const f = el('div', 'up-b'); f.append(...choices()); if (st.call) f.append(button('Load it now', load, true));
    const more = button('What\u2019s new', news), x = button('Not now', () => { later = st.new; line(); }); more.className = x.className = 'up-x'; f.append(more); if (st.mode !== 'auto' || !st.ready) f.append(x); d.append(f); document.body.append(d);
  }
  async function load() { if (!st || st.doing) return; st = { ...st, doing: 'asking', said: '' }; draw(); st = await post({ do: 'look' }); draw(); soon(); }
  const words = () => step() ? step() : !st.on ? 'This KryoSuite has no page to look for updates.' : st.doing === 'asking' ? 'Looking \u2026' : st.doing === 'loading' ? 'Loading ' + st.new + ' (' + Math.round(st.part * 100) + '%). You can go on working.' : st.said ? st.said : st.fell ? st.new + ' didn\u2019t start on this PC, so the version before is back. Nothing is lost.' : !st.new ? (st.asked ? 'This is the newest version. Looked: ' + st.asked + '.' : 'Not looked yet.')
    : st.skip ? st.new + ' is skipped.' : st.closing || st.ready && st.mode === 'auto' ? st.new + ' is loaded. It is put in when you close KryoSuite.' : st.ready ? st.new + ' is loaded and ready.' : st.self ? st.new + ' is there.' : st.new + ' is there. This KryoSuite wasn\u2019t made by the setup, so it can\u2019t change itself.';
  function fill() {
    for (const w of document.querySelectorAll('.up-set')) {
      const at = w.contains(document.activeElement) ? document.activeElement.dataset.a : ''; w.textContent = ''; if (!st) continue; const s = el('select'), l = el('label', '', 'New versions of KryoSuite '); s.dataset.a = 'mode'; s.setAttribute('aria-label', 'New versions of KryoSuite');
      for (const [k, t] of [['auto', 'Load them, put in when I close KryoSuite'], ['tell', 'Only tell me'], ['off', 'Don\u2019t look']]) { const o = el('option', '', t); o.value = k; s.append(o); } s.value = st.mode; s.onchange = async () => { st = await post({ do: 'mode', mode: s.value }); draw(); }; l.append(s);
      const p = el('p', '', words()), f = el('div', 'up-b'); p.setAttribute('role', 'status'); f.append(...choices().slice(0, st.mode === 'auto' ? 1 : 2)); if (st.new && !step()) f.append(button('What\u2019s new', news), button(st.skip ? 'Don\u2019t skip it' : 'Skip this version', async () => { st = await post({ do: 'skip' }); draw(); }));
      if (st.on && !st.doing && !step()) { const b = button(st.new && !st.ready && st.self ? 'Load it now' : 'Look now', load); b.dataset.a = 'look'; f.append(b); } w.append(l, p, f); if (window.KSBack && st.mode0) KSBack.on(s, st.mode0); if (at) { const x = w.querySelector('[data-a="' + at + '"]'); if (x) x.focus(); }
    }
  }
  const draw = () => { line(); wrong(); fill(); };
  const soon = () => { clearTimeout(timer); timer = setTimeout(look, 1500); };
  async function look(first) { if (going) return; try { const s = await api('/api/update' + (first === true ? '?opened' : '')); if (st === null && q('#up-line') && !s.new) q('#up-line').remove(); st = s; } catch (e) { return; } draw(); if (st.doing || st.step) soon(); }
  const put = () => {
    const mk = () => { const w = el('div', 'up-set'); return w; }; let is = false;
    const h = q('#s-health'); if (h && !q('.up-set', q('#dialog'))) { h.parentElement.after(mk()); is = true; }
    const m = q('#magic .th-set'); if (m && !q('.up-set', m)) { m.append(mk()); is = true; }
    if (is) { fill(); if (began) look(); }
  };
  function begin() {
    const d = q('#dialog'); if (d) new MutationObserver(() => { put(); if (st) line(); }).observe(d, { childList: true, subtree: true, attributes: true });
    document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(() => { put(); if (st) line(); }, 50); } }, true);
    put(); began = true; look(true); setInterval(() => document.hidden || look(), 300000); setTimeout(look, 90000);
  }
  window.KSUpdate = { look, state: () => st };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', begin); else begin();
})();
