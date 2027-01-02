// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// (P15): KryoSuite in the person's own browser. The page proves that KryoSuite opened it (ourtab.py), and says once why it isn't in its own window.
(() => {
  const real = window.fetch.bind(window), KEY = 'ks-page', m = /[#&]ks=([\w-]{20,100})/.exec(location.hash);
  let me = {}; try { me = JSON.parse(sessionStorage.getItem(KEY) || '{}'); } catch (e) { }
  let ready = Promise.resolve();
  if (m) {
    const c = /[#&]chat=([a-z0-9]{1,40})/.exec(location.hash);       // the chat the person was in
    try { if (c) { localStorage.setItem('lastChat', c[1]); localStorage.setItem('ks-magic-chat', c[1]); } } catch (e) { }
    history.replaceState(history.state, '', location.pathname + location.search);       // out of the address and the history
    ready = real('/api/page-key', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ticket: m[1] }) })
      .then(r => r.ok ? r.json() : null).then(j => { if (j && j.key) { me = j; sessionStorage.setItem(KEY, JSON.stringify(j)); } }).catch(() => { });
  }
  // a browser that has never shown KryoSuite starts where the last one was: look, open chat, tips seen
  const KEEP = ['ks-look', 'ks-magic-chat', 'lastChat', 'ks-firstrun-done', 'ks-walk', 'ks-view', 'ks-magic-visits']; let last = '';
  try { if (!localStorage.getItem('ks-look')) for (const k of KEEP) if ((window.KSKept || {})[k] && !localStorage.getItem(k)) localStorage.setItem(k, KSKept[k]); } catch (e) { }
  const keep = () => { try {
    const b = {}; KEEP.forEach(k => { const v = localStorage.getItem(k); if (v) b[k] = v; }); const s = JSON.stringify(b);
    if (s !== last && b['ks-look']) { last = s; real('/api/page-kept', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: s, keepalive: true }).catch(() => { }); }
  } catch (e) { } };
  setInterval(keep, 5000); addEventListener('pagehide', keep);
  const ours = u => { try { return new URL(u && u.url || u, location.href).origin === location.origin; } catch (e) { return false; } };
  window.fetch = async (u, o) => {
    if (!o || !o.method || o.method === 'GET' || !ours(u)) return real(u, o);
    await ready; let r;
    if (!me.key) r = await real(u, o); else { const h = new Headers(o.headers || {}); h.set('X-KryoSuite-Page', me.key); r = await real(u, { ...o, headers: h }); }
    if (r.status === 403) r.clone().json().then(j => { if (String(j.error).startsWith("This page wasn't opened by KryoSuite")) byhand(); }).catch(() => { });
    return r;
  };
  window.ksPage = { ready: () => ready, tab: () => me.kind === 'tab' };
  // a normal tab: the question comes in a small window of Windows, so the card here only says so
  window.ksAskOutside = (card, answer) => ready.then(() => {
    if (me.kind !== 'tab' || !card.isConnected) return;
    const ok = card.querySelector('[data-ok]'); if (!ok) return;
    const p = document.createElement('span'); p.className = 'dim'; p.textContent = 'KryoSuite asks you in a small window of its own. Answer there.'; ok.replaceWith(p); answer();
  });
  // opened by its address: chatting works, a yes doesn't count. One button opens KryoSuite's own page with the same chat; what waits for an OK is there, too
  const bar = t => { const d = document.createElement('div'); d.id = 'window-note'; d.setAttribute('role', 'status'); d.innerHTML = '<span></span><button type="button">OK</button>'; d.firstChild.textContent = t; return d; };
  // never over the message box: the note moves above it, also when the box grows or the look changes
  const place = d => {
    const put = () => {
      if (!d.isConnected) return clearInterval(t); d.style.bottom = '';
      const boxes = [document.querySelector('#composer'), document.querySelector('#magic .mg-input')?.parentElement].map(e => e && e.getBoundingClientRect()).filter(r => r && r.height && r.width), a = d.getBoundingClientRect();
      const r = boxes.find(r => a.top < r.bottom && a.bottom > r.top && a.left < r.right && a.right > r.left);
      if (r) d.style.bottom = Math.round(Math.max(8, Math.min(innerHeight - r.top + 10, innerHeight - a.height - 8))) + 'px';
      const b = d.getBoundingClientRect(), card = !d.querySelector('[data-right]') && [...document.querySelectorAll('.approve')].map(e => e.getBoundingClientRect()).some(r => r.height && b.top < r.bottom && b.bottom > r.top && b.left < r.right && b.right > r.left);
      d.style.visibility = card ? 'hidden' : '';       // a waiting question goes first
    }, t = setInterval(put, 400); put();
  };
  const byhand = () => {
    if (document.querySelector('#window-note [data-right]')) return; document.querySelector('#window-note')?.remove();
    const d = bar('You can chat here. Full control and your OK only count on the page KryoSuite opens itself.'), b = document.createElement('button'), no = d.lastChild;
    b.type = 'button'; b.className = 'primary'; b.dataset.right = ''; b.textContent = 'Open it properly'; no.textContent = 'Not now'; d.insertBefore(b, no);
    no.onclick = () => d.remove();
    b.onclick = async () => {
      b.disabled = true; let id = ''; try { id = S.chat && S.chat.id || ''; } catch (e) { } let j = {};
      try { j = await (await real('/api/open-window', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chat: id }) })).json(); } catch (e) { }
      if (!j.ok) { d.firstChild.textContent = j.error || 'That didn\u2019t work. Please try again in a moment.'; b.disabled = false; return; }
      b.remove(); no.textContent = 'OK'; d.firstChild.textContent = 'KryoSuite has opened its own page with this chat. Go on there; you can close this one.';
    };
    document.body.appendChild(d); place(d);
  };
  const note = async () => {
    await ready; let t = '', hand = false; try { const j = await (await real('/api/window-note', { cache: 'no-store', headers: me.key ? { 'X-KryoSuite-Page': me.key } : {} })).json(); t = j.text; hand = j.byhand; } catch (e) { }
    if (hand) return byhand();
    if (!t || document.querySelector('#window-note')) return;
    const d = bar(t);
    d.lastChild.onclick = () => { d.remove(); window.fetch('/api/window-note', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }).catch(() => { }); };
    document.body.appendChild(d); place(d);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', note); else note();
})();
