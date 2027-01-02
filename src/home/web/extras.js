// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoSuite extras: the research turned into features. Rule: within arm's reach, never in your face.
// 1 Starter cards on an empty chat + a one-time "new here" strip   2 Ctrl+K reaches every new feature
// 3 Versions: go back to an earlier version of the app (safety net) 4 "How it's going" card in the Engine room (private numbers)
// 5 Magic: a calm reassurance line for the first few visits
(() => {
  const qs = s => document.querySelector(s), esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const get = async p => (await fetch(p, { cache: 'no-store' })).json();
  const post = async (p, b) => { const r = await fetch(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }); const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || ('error ' + r.status)); return j; };
  const magic = () => document.body.classList.contains('magic');
  const ago = t => { return t ? KSTime.ago(Date.now() / 1000 - t) : ''; };

  /* 1 ---------- starters on an empty chat ---------- */
  const STARTERS = [
    ['\uD83C\uDFA8', 'Make a picture', 'Paint a cozy cabin in the snow at night, warm lights in the windows', 'pictures', ['\uD83C\uDF10', 'Make a web page', 'Make a small web page about frogs, with a quiz at the end']],
    ['\uD83D\uDCA1', 'Explain something', 'Explain how a 3D printer works, in simple words'],
    ['\uD83D\uDDA8\uFE0F', 'Design a part to print', 'Help me design a small part to 3D print. Ask me what it is for.', 'parts', ['\uD83C\uDFAE', 'Make a small game', 'Make a small game where I catch falling stars with the mouse']],
    ['\uD83C\uDFB5', 'Write a song', 'Write a short, silly song about a cat who thinks he is a dog'],
  ].map(s => (window.KS_OFF || []).includes(s[3]) ? s[4] : s);
  function starters() {
    const empty = qs('#messages .empty'); if (!empty || magic() || empty.querySelector('.ks-start')) return;
    const d = document.createElement('div'); d.className = 'ks-start';
    d.innerHTML = STARTERS.map(s => `<button type="button" data-start="${esc(s[2])}" title="Try it now: ${esc(s[2])}"><span class="ic">${s[0]}</span><b>${esc(s[1])}</b><span class="dim">${esc(s[2])}</span></button>`).join('');
    empty.appendChild(d);
    if (!localStorage.getItem('ks-firstrun-done')) {
      const f = document.createElement('div'); f.className = 'ks-first';
      f.innerHTML = '<b>New here?</b> Point at any button to see what it does. <kbd>Ctrl</kbd>+<kbd>K</kbd> finds anything. If the app itself stops working after a change, go back in Settings \u203A Versions. <button type="button" class="ks-x" title="Got it, hide this">Got it</button>';
      empty.appendChild(f);
      f.querySelector('.ks-x').onclick = () => { localStorage.setItem('ks-firstrun-done', '1'); f.remove(); };
    }
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-start]'); if (!b) return;
    const inp = qs('#input'); if (!inp) return; inp.value = b.dataset.start; inp.dispatchEvent(new Event('input', { bubbles: true }));
    if (typeof send === 'function') send(); else qs('#send-btn') && qs('#send-btn').click();
  });

  /* 3 ---------- versions (safety net) ---------- */
  async function versionsDialog() {
    if (typeof dialog !== 'function') return;
    dialog('<h3>Versions</h3><div class="dim" style="margin-bottom:8px">KryoSuite saves a copy of its own code (not your chats, pictures or models) every time it changes. If something stopped working after an update, go back to a version from before. Going back can itself be undone.</div><div id="ver-list">Looking\u2026</div><div style="margin-top:10px"><button id="ver-save" title="Save the app as it is right now">Save this version now</button> <button onclick="closeModals()">Close</button></div>');
    const draw = async () => {
      const v = await get('/api/versions');
      qs('#ver-list').innerHTML = v.length ? v.slice(0, 15).map(x => `<div class="ver-row"><span><b>${esc(x.id.replace(/(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2}).*/, '$3/$2 $4:$5'))}</b> \u00B7 ${esc(ago(x.time))} \u00B7 <span class="dim">${esc(x.note)}</span></span>${x.current ? '<span class="dim">this is what you have now</span>' : `<button class="tiny" data-ver="${esc(x.id)}" title="Put KryoSuite back the way it was then. Your chats and files are not touched.">Go back to this</button>`}</div>`).join('') : '<div class="dim">No saved versions yet. One is saved automatically when KryoSuite starts.</div>';
    };
    await draw();
    qs('#ver-save').onclick = async () => { await post('/api/versions', { note: 'saved by you' }); draw(); if (typeof toast === 'function') toast('Saved. You can always come back to this version.', 3000); };
    qs('#ver-list').onclick = async e => {
      const b = e.target.closest('[data-ver]'); if (!b) return;
      if (!await askUser('Go back to the version from ' + b.closest('.ver-row').querySelector('b').textContent + '? Your chats and files are not touched. You can undo this from here too.', { yes: 'Go back' })) return;
      const r = await post('/api/versions', { restore: b.dataset.ver });
      if (typeof toast === 'function') toast(!r.ok ? (r.error || 'Could not do that.') : r.reloads ? 'Done. KryoSuite reloads by itself when it is ready.' : 'Done. Now press Exit and open KryoSuite again.', 6000);
      await draw();
      if (r.ok && !r.reloads) qs('#ver-list').insertAdjacentHTML('afterbegin', '<div id="ver-done" style="margin-bottom:8px"><b>The files from before are back.</b> They run after the next start: press Exit, then open KryoSuite again.</div>');
    };
  }
  window.KSVersions = versionsDialog;
  function settingsButton() {  // a "Versions" button in Settings, next to the other tool buttons
    const anchor = qs('#s-health'); if (!anchor || qs('#s-versions')) return;
    const b = document.createElement('button'); b.id = 's-versions'; b.type = 'button'; b.textContent = 'Versions (undo app changes)';
    b.title = 'Go back to an earlier version of KryoSuite if something stopped working. Your chats and files are not touched.';
    b.onclick = versionsDialog; anchor.after(b); anchor.after(document.createTextNode(' '));
  }

  /* 2 ---------- Ctrl+K and /commands reach every new feature ---------- */
  function commands() {
    if (typeof COMMANDS === 'undefined' || COMMANDS._extras) return;
    COMMANDS.push(
      ['/improve', 'Self-improve: tell it what is wrong, it fixes itself', () => openTab('improve')],
      ['/waiting', 'Steps waiting for your OK', () => ksLater()],
      ['/versions', 'Versions: go back to an earlier version of the app', versionsDialog],
      ['/news', "What's new in the AI world (models, tools, engine updates)", () => { if (typeof openTab === 'function') openTab('improve'); setTimeout(() => { const r = document.querySelector('.rad'); if (r) r.scrollIntoView({ behavior: 'smooth' }); }, 300); }],
      ['/magic', 'Open Magic: one big box, nothing else', () => window.KSMagic && KSMagic.enter()],
      ['/welcome', 'Show the "new here" tips again', () => { localStorage.removeItem('ks-firstrun-done'); if (typeof newChat === 'function') newChat(); }],
      ['/panel', 'Show the side panel again', () => openTab('preview')]);
    COMMANDS._extras = true;
  }

  /* 4 ---------- "How it's going" in the Engine room ---------- */
  let heartData = null, heartAt = 0;
  async function heartFetch() { if (!qs('#tab-engine.on') || Date.now() - heartAt < 60000) return; try { heartData = await get('/api/heart'); heartAt = Date.now(); } catch (e) { } }
  window.KSHeart = () => {  // the Engine room calls this each time it redraws, so the card never flickers
    const h = heartData; if (!h) { heartAt = 0; heartFetch(); return null; }
    const c = document.createElement('div'); c.id = 'ks-heart'; c.className = 'ecard';
    c.title = 'Counted only on this PC from your own use (no words, just numbers). Helps Self-improve spot what to fix.';
    c.innerHTML = '<h4>How it\'s going <span class="dim" style="font-weight:400">(last 7 days)</span></h4>' + (h.n ? `<div class="chips">
      <span class="chip" title="Answers that finished without an error or you pressing Stop">\u2714 ${h.ok_pct}% finished fine (${h.n})</span>
      ${h.first_med != null ? `<span class="chip" title="Typical wait before the first words appear">\u23F1 ${KSTime.said(h.first_med)} to first words</span>` : ''}
      ${h.tool_ok_pct != null ? `<span class="chip" title="Tool steps (pictures, files, screen) that worked">\uD83D\uDEE0 ${h.tool_ok_pct}% of ${h.tools} tool steps worked</span>` : ''}
      <span class="chip" title="Times you pressed Stop">\u23F9 stopped ${h.stopped}\u00D7</span></div>` : '<div class="dim">Numbers appear after a few answers.</div>');
    return c;
  };

  /* 5 ---------- Magic: calm reassurance for the first visits ---------- */
  function magicCalm() {
    if (!magic()) return; const box = qs('#magic .mg-box'); if (!box || qs('.mg-calm')) return;
    const n = +(localStorage.getItem('ks-magic-visits') || 0); if (n > 6) return;
    if (!magicCalm.counted) { localStorage.setItem('ks-magic-visits', n + 1); magicCalm.counted = true; }
    const d = document.createElement('div'); d.className = 'mg-calm'; d.textContent = 'Just say what you want. Steps that could harm your PC or files wait for your OK.';
    box.after(d);
  }

  let queued = false;
  const tick = () => { queued = false; starters(); settingsButton(); commands(); magicCalm(); };
  const start = () => { tick(); new MutationObserver(() => { if (!queued) { queued = true; setTimeout(tick, 200); } }).observe(document.body, { childList: true, subtree: true }); setInterval(heartFetch, 5000); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
