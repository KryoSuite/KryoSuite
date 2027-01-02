// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// setup_here.js - "Models and setup" on the first install, where the setup program isn't: four doors to what is here already. Nothing here changes a model or a folder by itself.
(() => {
  'use strict';
  if (window.KS_SETUP !== undefined) return;      // a PC with the setup has the real button (package.js)
  const q = s => document.querySelector(s), TIP = 'Add a model, look at the model list, choose folders, pick a theme.';
  const add = async () => {      // the person's own words go in, and the person sends them: this only starts the sentence
    const say = 'Find the best model or tool for this PC and set it up for me. I want to: ', m = q('.mg-input'), magic = m && m.getClientRects().length; closeModals(); { const l = q('#magic .mg-leave'); if (magic && l && l.getClientRects().length) q('#magic .mg-gear').click(); }
    if (!magic) await newChat(); const t = magic ? m : q('#input'); t.value = say; t.dispatchEvent(new Event('input', { bubbles: true })); t.focus(); t.setSelectionRange(say.length, say.length);
  };
  const doors = [
    ['Add a model or a feature', 'Say what you want to do. KryoSuite looks for the best one for this PC and asks before it downloads anything.', add],
    ['The models that are here', 'The list with every model and its settings. A copy is kept each time you save.', () => modelsDialog()],
    ['Folders', 'Where the AI works, and what it may never touch.', async () => { await settingsDialog(); const w = q('#s-ws'); if (w) w.focus(); }],
    ['Theme', 'All themes, with their colors and movement.', () => { closeModals(); const g = q('#magic .mg-gear'), b = q('#adv-btn'), m = g && g.getClientRects().length ? g : b; if (m) setTimeout(() => m.click(), 60); }]];
  const open = () => {
    dialog('<h3>Models and setup</h3><div class="form" id="sh-doors"></div>'); const f = q('#sh-doors');
    for (const [name, say, go] of doors) { const b = document.createElement('button'), s = document.createElement('div'); b.type = 'button'; b.textContent = name; b.onclick = go; s.className = 'dim'; s.style.cssText = 'font-size:13px;margin:-4px 0 8px'; s.textContent = say; f.append(b, s); }
  };
  const button = id => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.title = TIP; b.textContent = 'Models and setup'; b.onclick = open; return b; };
  const more = id => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.title = 'More things KryoSuite can do, and more models. Nothing is fetched before you say so.'; b.textContent = 'Add features'; b.onclick = add; return b; };
  const put = () => {
    const h = q('#s-health'); if (h && !q('#s-setup')) h.after(button('s-setup')); if (h && !q('#s-more')) h.before(more('s-more'), document.createTextNode(' '));
    const n = q('#new-chat'); if (n && !q('#side-more')) n.after(more('side-more'));
    const f = q('#magic'); if (f && !q('#mg-add')) { const b = more('mg-add'); b.className = 'mg-new'; f.append(b); }
    const m = q('#magic .th-set'); if (m && !q('#mg-setup')) { const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), b = button('mg-setup'); t.textContent = 'Models'; r.className = 'row'; w.textContent = 'Add a model or change folders'; b.className = 'plain'; r.append(w, b); m.append(t, r); }
    if (m && !q('#mg-more')) { const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), b = more('mg-more'); t.textContent = 'Add features'; r.className = 'row'; w.textContent = 'More models and more things to make'; b.className = 'plain'; b.textContent = 'Open'; r.append(w, b); m.append(t, r); }
  };
  { const c = document.createElement('style'); c.textContent = '#side-more{width:100%;border-radius:var(--r,10px);padding:9px 10px;flex:none}#mg-add{position:fixed;left:50%;bottom:12px;transform:translateX(-50%);z-index:2}body.magic:not(.mg-empty) #mg-add{display:none}'; document.head.append(c); }      // the same places as with the setup (more.js)
  put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) setTimeout(put, 60); }, true);
})();
