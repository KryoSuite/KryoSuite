// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// storage.js (0.2.25, P26) - "Room on this PC" in Add features, in both looks: one sentence with Yes and Show me. Developer also sees every part, the days to wait and "by itself".
// When the drive is nearly full and something can go, one line says so, at most once a week. Nothing is removed without a click, unless the person switched that on.
(() => {
  'use strict';
  const e = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), ask = b => api('/api/storage', b).catch(x => ({ ok: false, say: x.message }));
  const gb = n => n >= 107374182.4 ? KSSize.said(n) : 'under 0.1 GB', day = t => t ? new Date(t * 1000).toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' }) : '';
  const but = (t, d, i = '', p) => `<button type="button" data-st="${d}" data-i="${e(i)}"${p ? ' class="p"' : ''}>${t}</button>`, magic = () => document.body.classList.contains('magic');
  const WHAT = { use: 'in use', new: 'not used yet, so it stays', waiting: 'being added, or not finished', keep: 'kept: you said so', shared: 'something else needs it', yours: 'your own file, KryoSuite leaves it alone', replaced: 'can go' };
  let v = null, open = false, timer = 0;
  const line = x => `<div class="kf-c" data-part="${e(x.id)}"><b>${e(x.name)}</b> <span class="dim">${gb(x.bytes)}</span><p class="dim">${e(x.what)}</p><p class="dim">${x.state === 'replaced' ? e(x.why) + '. ' : ''}${x.last ? 'Last used ' + day(x.last) + '. ' : ''}${x.state === 'replaced' ? '' : e(WHAT[x.state] || '') + (x.shared.length ? ' (' + e(x.shared.join(', ')) + ')' : '') + '.'}</p>${x.state === 'replaced' ? but('Keep it', 'keep', x.id) : x.state === 'keep' ? but('May be suggested again', 'unkeep', x.id) : ''}</div>`;
  function draw(el) {
    if (!v || !v.there || !el) return; const can = v.rows.filter(x => x.state === 'replaced'), rest = v.rows.filter(x => x.state !== 'replaced'), gone = v.gone.filter(g => g.state === 'gone'), dev = !magic();
    if (!can.length && !gone.length && !v.low && !v.slow && !dev && !v.going.length) { el.innerHTML = ''; return; }
    el.innerHTML = `<details class="kf-x" data-k="x-room"${open ? ' open' : ''}><summary><b>Room on this PC</b> <span class="dim">${v.going.length ? 'making room\u2026' : can.length ? gb(v.bytes) + ' can be freed' : v.low ? 'a drive is nearly full' : gone.length ? gone.length + ' removed, can come back' : 'nothing to clear'}</span></summary>${v.going.length ? '<p role="status">Making room\u2026</p>' : v.say ? `<p class="kf-n" role="status">${e(v.say)}</p>` : ''}${can.length && !v.going.length ? `<p>${but('Yes, free ' + gb(v.bytes), 'clean', '', 1)} ${but(open ? 'Hide' : 'Show me', 'show')}</p>` : ''}
      ${open ? can.map(line).join('') : ''}${v.slow ? `<p class="dim">${e(v.slow)}</p>` : ''}
      ${gone.length ? `<details data-k="st-gone"><summary>Removed (${gone.length})</summary>${gone.map(g => `<div class="kf-c"><b>${e(g.name)}</b> <span class="dim">${gb(g.bytes)}, ${day(g.when)}</span><p class="dim">${e(g.what)} ${e(g.why)}.</p>${but('Bring back', 'back', g.id)}</div>`).join('')}</details>` : ''}
      ${dev ? `<details data-k="st-all"><summary>Everything KryoSuite put here (${rest.length})</summary>${v.drives.map(d => `<p class="dim">Drive ${e(d.drive)} ${gb(d.free)} free of ${gb(d.total)}</p>`).join('')}${rest.map(line).join('')}
        <p><label>Suggest a replaced part after <input type="number" min="1" max="365" value="${+v.days}" data-days style="width:80px"> days without use</label></p><p><label><input type="checkbox" data-auto${v.auto ? ' checked' : ''}> Remove them by itself. You can still bring them back.</label></p></details>` : ''}</details>`;
  }
  async function fresh(el, keep) {
    clearTimeout(timer); const had = !!el.querySelector('details'), was = [...el.querySelectorAll('details[open]')].map(d => d.dataset.k); if (!keep) v = await ask({}); draw(el); if (window.KSBack) { KSBack.on(el.querySelector('[data-days]'), v.days_default); KSBack.on(el.querySelector('[data-auto]'), false); } el.querySelectorAll('details').forEach(d => { if (d.dataset.k !== 'x-room' || had) d.open = was.includes(d.dataset.k) || d.dataset.k === 'x-room' && open; });
    if (v && v.going && v.going.length && el.isConnected) timer = setTimeout(() => fresh(el), 1500);
  }
  async function act(el, d, i, b) {
    if (d === 'show') { open = !open; return fresh(el, true); }
    if (b) b.disabled = true;
    if (d === 'clean') { const r = await ask({ do: 'clean', ids: v.can }); toast(r.say || r.error, 7000); }
    if (d === 'back') {
      let r = await ask({ do: 'back', id: i });
      if (r.terms) r = await askUser(r.terms.map(t => t.name + ': ' + (t.plain || t.license)).join('\n\n') + '\n\nBring it back?', { yes: 'Yes, bring it back' }) ? await ask({ do: 'back', id: i, agree: true }) : null;
      if (r) toast(r.say, 7000);
    }
    if (d === 'keep' || d === 'unkeep') await ask({ do: 'keep', id: i, on: d === 'keep' });
    return fresh(el);
  }
  function put(el) {
    el.addEventListener('click', ev => { const b = ev.target.closest('[data-st]'); if (b) { ev.stopPropagation(); act(el, b.dataset.st, b.dataset.i, b); } });
    el.addEventListener('change', async ev => { const t = ev.target, r = 'days' in t.dataset ? await ask({ do: 'set', days: Math.round(+t.value) || 14 }) : 'auto' in t.dataset ? await ask({ do: 'set', auto: t.checked }) : null; if (r) { if (r.ok === false || r.error) toast(r.say || r.error, 6000); fresh(el); } });
    return fresh(el);
  }
  async function early() {      // before the drive is full, with the list ready
    const r = await ask({}); if (!r.there || !r.low || r.said || !r.can.length || document.querySelector('#ks-room')) return; v = r;
    const d = document.createElement('div'); d.id = 'ks-room'; d.className = 'kf'; d.setAttribute('role', 'status'); d.style.cssText = 'position:fixed;left:50%;transform:translateX(-50%);bottom:150px;z-index:60;max-width:min(620px,92vw);padding:14px 18px;border:1px solid var(--line);border-radius:14px;background:var(--card,var(--panel,#1b1b22));color:var(--text);box-shadow:0 8px 30px #0006';
    d.innerHTML = `<p style="margin:0 0 10px">${e(r.say)}</p>${but('Yes, free ' + gb(r.bytes), 'yes', '', 1)} ${but('Show me', 'see')} ${but('Not now', 'no')}`; document.body.append(d);
    d.addEventListener('click', async ev => {
      const b = ev.target.closest('[data-st]'); if (!b) return; d.remove(); if (b.dataset.st !== 'yes') ask({ do: 'said' });
      if (b.dataset.st === 'yes') { const r2 = await ask({ do: 'clean', ids: r.can }); toast(r2.say || r2.error, 7000); }
      if (b.dataset.st === 'see') { open = true; if (window.KSMore) KSMore.page(); }
    });
  }
  window.KSStore = { put, early };
  setTimeout(early, 20000); setInterval(early, 6 * 36e5);
})();
