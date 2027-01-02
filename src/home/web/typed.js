// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Words typed but not sent come back after the window was closed, KryoSuite ended or the PC lost its power. They stay on this PC, in this page's own store,
// and are gone from there as soon as they are sent or deleted. Only what stands in the message box; passwords and other fields are never looked at.
(() => {
  const KEY = 'ks-typed', LONG = 200000, box = () => document.querySelector(document.body.classList.contains('magic') ? '#magic .mg-input' : '#input');
  let open = false, last = '', timer = 0;      // open = the old words were looked at; before that nothing is written, or the empty box of a fresh page would wipe them
  const read = () => { try { const v = JSON.parse(localStorage.getItem(KEY) || 'null'); return v && typeof v.t === 'string' ? v.t : ''; } catch (e) { return ''; } };
  const keep = () => {
    if (!open) return; const b = box(); if (!b) return; const t = b.value; if (t === last) return;
    try { if (t.trim()) localStorage.setItem(KEY, JSON.stringify({ t: t.slice(0, LONG) })); else if (read() === last.slice(0, LONG)) localStorage.removeItem(KEY); last = t; } catch (e) { }      // another window's words are not ours to clear
  };
  document.addEventListener('input', e => { if (e.target !== box()) return; if (e.isTrusted || e.target.value) open = true; clearTimeout(timer); timer = setTimeout(keep, 200); });
  addEventListener('pagehide', keep); setInterval(keep, 1000);      // sending empties the box without an input event
  // a second page beside an open one: the words stand in the first one already
  let taken = false; const line = 'BroadcastChannel' in window ? new BroadcastChannel(KEY) : null;
  if (line) line.onmessage = e => { if (e.data === 'who' && open && last.trim()) line.postMessage('me'); else if (e.data === 'me') taken = true; };
  const back = n => {
    if (open) return; const b = box();
    if (!b || typeof S !== 'object' || !S.state || !S.chat) { if (n < 120) setTimeout(back, 250, n + 1); else open = true; return; }
    const t = read(); if (t && !b.value && !taken) { b.value = t; last = t; b.dispatchEvent(new Event('input', { bubbles: true })); } open = true;
  };
  if (line) line.postMessage('who'); setTimeout(back, 300, 0);
})();
