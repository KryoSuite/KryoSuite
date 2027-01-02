// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// package.js - only on PCs that got KryoSuite as a package: the button "Models and setup". The server adds this file to the page; the first install never loads it.
(() => {
  'use strict';
  // Work and Desk: two buttons when this PC can really do both, else one plain sentence in their place
  const css = document.createElement('style'); css.textContent = 'html:not(.ks-two) .modes button[data-mode],html.ks-noshare .modes button[data-mode=desk],html.ks-noside .modes button[data-mode=game]{display:none!important} html:not(.ks-two) #mode-now{display:inline!important;white-space:normal;width:auto!important}'; document.head.appendChild(css);
  window.ksModes = m => {
    if (!m) return; const now = document.querySelector('#mode-now');
    { const h = document.documentElement.classList, d = m.side || {}; h.toggle('ks-two', !!m.on); h.toggle('ks-noshare', m.shared === false); h.toggle('ks-noside', !(d.ready || d.offer)); }
    if (now) { now.textContent = m.on ? 'Priority: ' + ({ desk: 'Shared', game: 'Sidekick' }[m.now] || 'AI') : 'The AI fits this PC as it is'; now.title = m.on ? '' : m.why; }
    if (window.ksGame) ksGame(!!m.game, !!m.on);
    for (const k in m.say) document.querySelectorAll('.modes button[data-mode=' + k + ']').forEach(b => { b.title = m.say[k]; });
  };
  if (!window.KS_SETUP) return;      // the setup is not on this PC: no button
  const q = s => document.querySelector(s), TIP = 'Opens the setup again: add a model, choose folders, pick a theme.';
  const go = async e => {
    const b = e.currentTarget; b.disabled = true; setTimeout(() => { b.disabled = false; }, 4000);      // one press, one window
    try { await api('/api/setup', {}); toast('The setup opens here in a moment.', 4000); } catch (x) { toast(x.message, 6000); }
  };
  const button = id => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.title = TIP; b.textContent = 'Models and setup'; b.onclick = go; return b; };
  const put = () => {
    const h = q('#s-health'); if (h && !q('#s-setup')) h.after(button('s-setup'));                                     // Settings
    const m = q('#magic .th-set'); if (m && !q('#mg-setup')) {                                                       // Settings in Magic
      const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), b = button('mg-setup'); t.textContent = 'Models'; r.className = 'row'; w.textContent = 'Add a model or change folders'; b.className = 'plain'; r.append(w, b); m.append(t, r);
    }
  };
  // the setup, inside this window: it lies over KryoSuite, which goes on below it
  const show = () => {
    if (q('#ks-setup')) return;
    const w = document.createElement('div'), bar = document.createElement('div'), b = document.createElement('button'), f = document.createElement('iframe');
    w.id = 'ks-setup'; w.setAttribute('role', 'dialog'); w.setAttribute('aria-label', 'Setup'); w.style.cssText = 'position:fixed;inset:0;z-index:2147483000;display:flex;flex-direction:column;background:#0d1117';
    bar.style.cssText = 'padding:8px 14px;background:#161d29;border-bottom:1px solid #2b374d'; b.type = 'button'; b.id = 'ks-setup-back'; b.textContent = '\u2190 Back to KryoSuite';
    b.style.cssText = 'font:600 14px "Segoe UI",sans-serif;color:#e6edf6;background:#1b2433;border:1px solid #2b374d;border-radius:10px;padding:7px 14px;cursor:pointer';
    f.src = '/setup'; f.title = 'Setup'; f.style.cssText = 'flex:1;border:0;width:100%';
    const away = () => { w.remove(); removeEventListener('message', heard); };
    const heard = e => { if (e.origin !== location.origin || e.source !== f.contentWindow || !e.data || !e.data.kryoSetup) return; away(); if (e.data.kryoSetup === 'done') location.reload(); };
    addEventListener('message', heard);
    b.onclick = () => { let live = false; try { live = !!f.contentDocument.querySelector('#bye') && !f.contentDocument.querySelector('footer').hidden; } catch (x) {} if (live) f.contentWindow.postMessage('kryo-setup-close', location.origin); else away(); };
    bar.append(b); w.append(bar, f); document.documentElement.append(w); b.focus();      // beside the body: the first look and the start movie hide everything in it
  };
  const look = async () => { try { if ((await api('/api/setup-page')).open) show(); } catch (x) {} };
  if (window.ksEvents) ksEvents().addEventListener('setup', show);
  look();
  put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) put(); }, true);
})();
