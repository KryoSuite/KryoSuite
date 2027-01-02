// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// smooth.js ("they don't have to worry about restarting the server ... close the window and reopen it or press CTRL+R").
// Loaded before app.js. If KryoSuite's own server is briefly away (an update, a self-repair), nothing fails on screen:
// requests wait and are sent again by themselves, and one calm line says what is happening.
(() => {
  const raw = window.fetch.bind(window), sleep = ms => new Promise(r => setTimeout(r, ms));
  const ours = u => { try { const x = new URL(typeof u === 'string' ? u : u.url, location.href); return x.origin === location.origin && x.pathname.startsWith('/api/'); } catch (_) { return false; } };
  let waiting = null, bar = null;
  function show(t) {
    if (!t) { if (bar) bar.remove(); bar = null; return; }
    if (!bar) { bar = document.createElement('div'); bar.id = 'ks-moment'; bar.setAttribute('role', 'status');
      bar.style.cssText = 'position:fixed;left:50%;bottom:96px;transform:translateX(-50%);z-index:9999;padding:9px 16px;border-radius:999px;background:var(--panel,#23262d);color:var(--fg,#e8e8e8);border:1px solid var(--line,#3a3f4a);box-shadow:0 6px 24px rgba(0,0,0,.35);font-size:14px;pointer-events:none';
      (document.body || document.documentElement).appendChild(bar); }
    bar.textContent = t;
  }
  const up = async () => { try { const r = await raw('/api/build', { cache: 'no-store' }); return r.ok; } catch (_) { return false; } };
  // Wait until the server answers again. Shared, so 20 waiting requests make one line and one probe.
  function back() {
    if (waiting) return waiting;
    waiting = (async () => {
      const t0 = Date.now();
      for (;;) {
        if (await up()) break;
        const s = (Date.now() - t0) / 1000;
        if (s > 1.5) show(s < 40 ? 'One moment, KryoSuite is getting ready\u2026 You don\u2019t need to do anything.' : 'Still getting ready. KryoSuite is fixing this by itself, and what you typed is safe.');
        await sleep(s < 20 ? 600 : 2000);
      }
      show('');
    })().finally(() => { waiting = null; });
    return waiting;
  }
  const doneStream = () => new Response('event: done\ndata: {}\n\n', { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
  // Did the server already get this message before it went away? Then don't send it twice.
  async function gotIt(body) {
    try {
      const b = JSON.parse(body); if (b.uid || b.cut) return false;      // no guessing: it is sent again, and KryoSuite counts it once
      const r = await raw('/api/chats/' + b.chat_id); if (!r.ok) return false;
      const m = (await r.json()).messages || [], u = m.filter(x => x.role === 'user').pop(); if (!u) return false;
      const t = typeof u.content === 'string' ? u.content : (u.content || []).filter(x => x.type === 'text').map(x => x.text).join('\n');
      const mine = String(b.text || '').trim();
      return (t.trim() === mine || t.trim().startsWith(mine + '\n\n[Attached file ')) && !((b.chat || {}).messages || []).some(x => x.role === 'user' && x.id && x.id === u.id) && m.length > ((b.chat || {}).messages || []).length;
    } catch (_) { return false; }
  }
  window.fetch = async (u, o) => {
    if (!ours(u)) return raw(u, o);
    for (let i = 0; ; i++) {
      try { return await raw(u, o); }
      catch (e) {
        if (i >= 4 || (o && o.signal && o.signal.aborted) || document.visibilityState === 'hidden' && i > 1) throw e;
        const get = !o || !o.method || o.method === 'GET', wasDown = !(await up());
        const path = new URL(typeof u === 'string' ? u : u.url, location.href).pathname;
        if (path === '/api/send') { await back(); if (await gotIt(o.body)) return doneStream(); continue; }
        if (!get && !wasDown) throw e;   // the server is up, so this one may have been done already: never repeat it blindly
        await back();
      }
    }
  };
  window.ksBack = back;
  // How the heavy job of this chat is getting on ("about 40 seconds left"), from times measured on THIS PC. st = /api/status
  window.ksLeft = (st, chat) => (((st || {}).jobs || []).find(j => j.state === 'running' && chat && j.chat === chat && /left$|longer than usual$|so far$|^waiting/.test(j.stage || '')) || {}).stage || '';
  // Plain words for a model being put on the card, with the time measured on THIS PC. st = /api/status
  window.ksLoading = st => {
    const l = ((st || {}).loading || [])[0]; if (!l) return '';
    const gone = l.elapsed + (Date.now() - (st._at || Date.now())) / 1000, left = l.eta ? Math.round(l.eta - gone) : null;
    return (l.again ? 'Getting ' + l.label + ' ready again' : 'Switching to ' + l.label) + (left === null ? '\u2026 first time, so I don\u2019t know yet how long it takes' : left > 4 ? '\u2026 about ' + (left >= 90 ? Math.round(left / 60) + ' min' : left + ' s') + ' left' : gone > l.eta + 20 ? '\u2026 taking a bit longer than usual' : '\u2026 almost there');
  };
})();
