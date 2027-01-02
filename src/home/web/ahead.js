// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* the model is ready before you ask. Picking one loads it (after 1.5 s, so flicking through the list loads only the last one);
   opening KryoSuite brings back the model you used last, when the card has room. Magic never shows any of this. */
(() => {
  const q = s => document.querySelector(s), say = t => { const n = note(); if (n.textContent !== t) n.textContent = t; n.hidden = !t; };
  const post = b => fetch('/api/ahead', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).catch(() => { });
  let t = 0, picked = '', readyAt = 0, waitSay = '';
  function note() {
    let n = q('#model-ready');
    if (!n) { n = document.createElement('span'); n.id = 'model-ready'; n.setAttribute('role', 'status'); n.hidden = true; n.style.cssText = 'font-size:12px;opacity:.8;white-space:nowrap;align-self:center'; q('#model').after(n); }
    return n;
  }
  const magic = () => document.body.classList.contains('magic');
  function pick(id) { picked = id; readyAt = 0; waitSay = ''; clearTimeout(t); t = setTimeout(() => post({ model: id, how: 'picked' }), 1500); say('Loading\u2026'); }
  document.addEventListener('change', e => { if (e.target && e.target.id === 'model' && e.target.value) pick(e.target.value); }, true);
  // st = /api/status, called by app.js each time it arrives
  window.ksAhead = st => {
    if (!picked || !q('#model')) return;
    if (q('#model').value !== picked) { picked = ''; say(''); return; }        // another chat was opened
    const m = (st.models || []).find(x => x.id === picked), l = (st.loading || []).find(x => x.id === picked), a = st.ahead || {};
    if (m && m.status === 'loaded') { if (!readyAt) readyAt = Date.now(); say(Date.now() - readyAt < 6000 ? 'Ready' : ''); if (Date.now() - readyAt >= 6000) picked = ''; return; }
    if (l) { const left = l.eta ? Math.round(l.eta - l.elapsed) : 0; say(left > 3 ? 'Loading, about ' + left + ' seconds' : l.eta ? 'Loading, almost there' : 'Loading, first time here'); return; }
    say(a.model === picked && a.say ? a.say : 'Loading\u2026');
  };
  let n = 0; const open = setInterval(() => { let there = false; try { there = !!(S.state && S.chat); } catch (e) { } if (!there && ++n < 50) return; clearInterval(open); post(magic() && q('#model') ? { how: 'open', model: q('#model').value } : { how: 'open' }); }, 100);      // as soon as the page knows which one
})();
