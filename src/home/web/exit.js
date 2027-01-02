// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// exit.js: the word Exit, always in sight, in Developer behind the gear, at the top right, in Magic beside the gear. leave.py does the work.
(() => {
  'use strict';
  const TIP = 'Closes all of KryoSuite: the window, the AI and everything it is making. Your graphics card and memory are free then. The X only closes the window; KryoSuite stays ready in the background.';
  const css = document.createElement('style'); css.textContent = `
    .ks-exit{white-space:nowrap;font-weight:600;flex:none} #top .ks-exit{order:99;min-height:32px}
    .mg-exit{position:fixed;top:10px;right:64px;z-index:50;height:44px;padding:0 18px;font-size:17px;cursor:pointer;border-radius:22px;color:var(--fg);background:var(--bg3);border:1px solid var(--line)}
    body.magic.next[data-th] .mg-exit{top:20px;right:82px;height:52px;border-radius:min(var(--round,26px),26px);color:var(--ink);background:var(--pane);border:1px solid var(--line)}
    .mg-exit:focus-visible,#top .ks-exit:focus-visible{outline:3px solid var(--hot,var(--acc));outline-offset:3px}
    #ks-away,body.magic #ks-away{display:block!important;position:fixed;left:50%;top:10px;transform:translateX(-50%);z-index:2147483000;box-sizing:border-box;max-width:min(620px,calc(100vw - 24px));padding:12px 18px;border-radius:12px;background:#12151c;color:#eef1f6;border:1px solid #5b6680;font:16px/1.45 "Segoe UI",system-ui,sans-serif;text-align:center}
    #ks-gone{position:fixed;inset:0;display:grid;place-content:center;gap:10px;text-align:center;padding:24px;background:#12151c;color:#eef1f6;font:20px/1.5 "Segoe UI",system-ui,sans-serif}
    #ks-gone b{font-size:28px;font-weight:600}`;
  document.head.appendChild(css);
  const magic = () => document.body.classList.contains('magic');
  function gone() {      // the page stands still: it asks nobody any more
    for (let i = setTimeout(() => { }); i > 0; i--) { clearTimeout(i); clearInterval(i); }
    window.ksGone = true; document.title = 'Closed'; document.querySelectorAll('audio,video').forEach(a => a.pause());
    document.body.className = ''; document.body.innerHTML = '<div id="ks-gone" role="status"><b>Closing KryoSuite\u2026</b></div>';      // its own window goes away in a moment; only a page that is still here then is a tab
    setTimeout(() => { const g = document.querySelector('#ks-gone'); if (g) g.innerHTML = '<b>KryoSuite is closed.</b><span>You can close this page.</span>'; }, 6000);
  }
  let going = false;
  // the click shows at once, whatever KryoSuite is busy with. Its own way to ask, not fetch: smooth.js would let that wait in silence
  const face = t => document.querySelectorAll('.ks-exit,.mg-exit').forEach(b => { b.textContent = t || 'Exit'; b.style.opacity = t ? '.7' : ''; if (t) b.setAttribute('aria-busy', 'true'); else b.removeAttribute('aria-busy'); });
  let bar = null; const tell = t => { if (!t) { if (bar) bar.remove(); bar = null; return; } if (!bar) { bar = document.createElement('div'); bar.id = 'ks-away'; bar.className = 'ks-closing'; bar.setAttribute('role', 'status'); document.body.append(bar); } bar.textContent = t; };
  const ask = b => new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open('POST', '/api/exit'); x.setRequestHeader('Content-Type', 'application/json'); x.onload = () => { let j = null; try { j = JSON.parse(x.responseText); } catch (e) { } if (j && x.status < 400) ok(j); else no(new Error(j && j.error || 'no clear answer')); }; x.onerror = () => no(null); x.send(JSON.stringify(b)); });
  async function press(b) {
    let told = false; const t0 = Date.now(), slow = setInterval(() => { const s = (Date.now() - t0) / 1000; if (s > 30 && !told) { told = true; if (window.KSProblems) KSProblems.note('Exit took longer than 30 seconds.', { code: 'exit hangs', part: 'exit' }); } if (s > 3) tell(s < 30 ? 'Closing KryoSuite. It is still busy for a moment.' : 'Still closing. KryoSuite answers very slowly right now. It closes as soon as it can.'); }, 500);
    try { for (let n = 1; ; n++) { try { return await ask(b); } catch (e) { if (e) throw e; if (n > 3) return { ok: true }; await new Promise(r => setTimeout(r, 700)); } } } finally { clearInterval(slow); tell(''); }          // nobody there any more: it is closed
  }
  async function leave() {
    if (going) return; going = true; face('Closing\u2026');
    const box = document.querySelector(magic() ? '#magic .mg-input' : '#input'), b = { text: box ? box.value : '' };
    try { b.chat = S.chat ? S.chat.id : ''; } catch (e) { b.chat = ''; }
    try {
      let r = await press(b);
      if (r.busy) { if (!await askUser(r.busy, { yes: 'Exit', no: 'Stay', danger: true })) return; r = await press(Object.assign(b, { now: true })); }
      if (r.ok) gone(); else toast(r.error || r.busy || 'KryoSuite could not be closed. Please try again.', 12000);
    } catch (e) { toast('KryoSuite could not be closed: ' + e.message, 12000); } finally { going = false; face(''); }
  }
  function put() {
    const mk = c => { const b = document.createElement('button'); b.type = 'button'; b.className = c; b.textContent = 'Exit'; b.title = TIP; b.onclick = leave; return b; };
    const top = document.querySelector('#top'), root = document.querySelector('#magic');
    const at = top && (top.querySelector('.ks-view') || top); let b = document.querySelector('#exit-btn');      // the last one at the top right, behind the gear
    if (at && !b) { b = mk('ks-exit danger'); b.id = 'exit-btn'; }
    if (at && b.parentNode !== at) at.append(b);
    if (root && root.firstChild && !root.querySelector('.mg-exit')) root.insertBefore(mk('mg-exit'), root.firstChild);
  }
  // another page that is still open when KryoSuite closes (Exit in the window, a restart): it says so, and goes on by itself
  let miss = 0;
  async function there() {
    if (document.querySelector('#ks-gone')) return;
    miss = await new Promise(ok => { const x = new XMLHttpRequest(); x.onload = () => ok(0); x.onerror = () => ok(miss + 1); x.open('GET', '/api/hello?n=' + '0'.repeat(32)); x.send(); });      // any answer counts, also a no; not fetch: smooth.js lets that wait in silence until KryoSuite is back
    let a = document.querySelector('#ks-away'); if (a && a.classList.contains('ks-closing')) return;
    if (miss < 3) { if (a) a.remove(); return; }
    if (a) return;
    a = document.createElement('div'); a.id = 'ks-away'; a.setAttribute('role', 'status');
    a.innerHTML = '<b>KryoSuite is not running right now.</b> Open it again and this page goes on by itself.'; document.body.append(a);
  }
  setInterval(there, 3000);
  put(); document.addEventListener('DOMContentLoaded', put); setInterval(put, 2000);
})();
