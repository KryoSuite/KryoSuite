// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// usage.js - "View my usage": one page for everything about used tokens, for this chat and for all of KryoSuite. Opened from the context line, from Settings and by search, in both looks.
(() => {
  'use strict';
  const q = (s, e = document) => e.querySelector(s), e = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), num = n => Number(n || 0).toLocaleString('en-US'), NAME = 'View my usage';
  const css = document.createElement('style');
  css.textContent = `.us{font-size:15px;line-height:1.5}.us p{margin:6px 0}.us .dim,.us small{color:var(--dim);font-size:13.5px}.us button{font:inherit;font-size:14px;padding:7px 15px;border:1px solid var(--line);border-radius:999px;background:transparent;color:var(--text);cursor:pointer}.us button:hover{border-color:var(--accent)}.us button:focus-visible,.us summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.us-sw{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 14px}.us-sw button[aria-pressed=true]{border-color:var(--accent);background:var(--card2);font-weight:600}.us table{width:100%;border-collapse:collapse}.us td,.us th{padding:8px 0;border-bottom:1px solid var(--line);text-align:left;vertical-align:baseline;font-weight:400}.us .n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;padding-left:14px}.us tr.sum>*{font-weight:650;border-bottom:0;font-size:16.5px}.us th small{display:block}
.us details{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}.us summary{cursor:pointer;color:var(--dim)}.us thead th{color:var(--dim);font-size:13px}.us-more{overflow-x:auto}.us th{overflow-wrap:anywhere}@media(max-width:520px){.us .n{padding-left:8px;font-size:13.5px}.us thead th{font-size:12px}}`;
  let v = null, tab = 'chat', part = 'today', id = '', ask = false;
  const day = t => new Date(t * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' });
  const time = s => s < 90 ? Math.round(s) + ' seconds' : s < 5400 ? Math.round(s / 60) + ' minutes' : num(Math.round(s / 360) / 10) + ' hours';
  const row = (a, s, n, c) => `<tr${c ? ` class="${c}"` : ''}><th scope="row">${a}${s ? `<small>${s}</small>` : ''}</th><td class="n">${num(n)}</td></tr>`;
  const four = c => `<table>${row('Reading', 'Your messages, files and the chat so far', c.reading)}${row('Thinking', '', c.thinking)}${row('Writing', c.mixed ? c.mixed === c.writing ? 'With the thinking in it, which wasn\u2019t counted apart' : `${num(c.mixed)} of it with the thinking in it, which wasn\u2019t counted apart` : '', c.writing)}${row('Total', '', c.total, 'sum')}</table>`;
  const more = (c, models) => `<details${q('#us-page details[open]') ? ' open' : ''}><summary>More numbers</summary><table>${row('Still in memory', 'Text the model didn\u2019t have to read again. Not in the total', c.kept)}${row('KryoSuite\u2019s own work', 'Summaries, checks and helpers. In the total', c.own)}<tr><th scope="row">Average speed<small>While writing</small></th><td class="n">${c.speed ? num(c.speed) + ' tok/s' : 'Not known yet'}</td></tr><tr><th scope="row">Working time</th><td class="n">${time(c.secs)}</td></tr></table>${models && models.length ? `<div class="us-more"><table style="margin-top:12px"><thead><tr><th scope="col">Since the start, by model</th><th scope="col" class="n">Reading</th><th scope="col" class="n">Thinking</th><th scope="col" class="n">Writing</th><th scope="col" class="n">Total</th></tr></thead><tbody>${models.map(m => `<tr><th scope="row">${e(m.name)}</th><td class="n">${num(m.reading)}</td><td class="n">${num(m.thinking)}</td><td class="n">${num(m.writing)}</td><td class="n">${num(m.total)}</td></tr>`).join('')}</tbody></table></div>` : ''}</details>`;
  function html() {
    if (!v) return '<p role="status">Counting\u2026</p>'; if (v.error) return `<p role="alert">${e(v.error)}</p>`;
    const sw = (l, on, k) => `<div class="us-sw" role="group">${l.map(([a, t]) => `<button type="button" data-${k}="${a}" aria-pressed="${a === on}">${t}</button>`).join('')}</div>`, all = tab === 'all', c = all ? v[part] : v.chat;
    const from = `Counted from ${day(v.since)}.${v.apart - v.since > 86400 ? ` Thinking has been counted apart since ${day(v.apart)}.` : ''}`;
    return `<p class="dim">In tokens, the pieces of words a model works with. Counted by the engine, all on this PC.</p>${id ? sw([['chat', 'This chat'], ['all', 'All of KryoSuite']], tab, 'tab') : ''}${all ? sw([['today', 'Today'], ['month', 'This month'], ['ever', 'Since the start']], part, 'part') : ''}
      ${c.total ? four(c) + more(c, all ? v.models : null) : `<p>${all ? part === 'today' ? 'Nothing has been used today.' : 'Nothing has been counted yet.' : 'Nothing has been counted in this chat yet. Chats from before this version start at zero.'}</p>`}
      ${all ? `<p class="dim" style="margin-top:14px">${from}</p>${ask ? `<p role="alert">Set all numbers of KryoSuite back to zero? They can\u2019t be brought back. Each chat keeps its own numbers.</p><button type="button" data-do="reset">Set back to zero</button> <button type="button" data-do="keep">Keep them</button>` : '<button type="button" data-do="ask">Start counting again</button>'}` : ''}`;
  }
  const draw = at => { const b = q('#us-page'); if (!b) return; b.innerHTML = html(); const f = at && q(at, b); if (f) f.focus(); };
  const load = async () => { v = await api('/api/usage' + (id ? '?chat=' + encodeURIComponent(id) : '')).catch(x => ({ error: x.message })); draw(); };
  function page(chat = '') {
    const m = q('#more-pop'); if (m) m.classList.add('hidden'); id = chat || ''; tab = id ? 'chat' : 'all'; part = 'today'; ask = false; v = null; dialog(`<h3>My usage</h3><div class="us" id="us-page"></div>`); draw(); load();
    q('#us-page').addEventListener('click', async ev => {
      const b = ev.target.closest('button'); if (!b) return; const d = b.dataset;
      if (d.tab) { tab = d.tab; ask = false; return draw(`[data-tab="${tab}"]`); } if (d.part) { part = d.part; return draw(`[data-part="${part}"]`); }
      if (d.do === 'ask') { ask = true; return draw('[data-do=keep]'); } if (d.do === 'keep') { ask = false; return draw('[data-do=ask]'); }
      if (d.do === 'reset') { const r = await api('/api/usage', { do: 'reset' }).catch(x => ({ error: x.message })); ask = false; if (r.error) toast(r.error, 6000); await load(); }
    });
  }
  const button = (text, id_) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.id = id_; b.onclick = () => page(window.S && S.chat && S.chat.id !== 'new' ? S.chat.id : ''); return b; };
  const put = () => {
    if (!css.isConnected) document.head.append(css);
    const h = q('#s-health'); if (h && !q('#s-usage')) { const b = button(NAME, 's-usage'); b.title = 'How many tokens were used, and where they went'; h.parentNode.append(' ', b); h.parentNode.style.flexWrap = 'wrap'; }
    const m = q('#magic .th-set'); if (m && !q('#mg-usage')) { const h3 = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), s = document.createElement('small'), b = button('Open', 'mg-usage'); r.className = 'row'; h3.textContent = 'My usage'; w.textContent = 'Tokens used'; s.textContent = 'And where they went: reading, thinking, writing'; b.className = 'plain'; w.append(s); r.append(w, b); m.append(h3, r); }
  };
  put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
  document.addEventListener('click', ev => { if (ev.target.closest && ev.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true);
  window.KSUsage = { page };
})();
