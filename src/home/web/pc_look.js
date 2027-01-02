// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// pc_look.js (0.2.25, P3) - what KryoSuite saw when it looked at this PC: in Health, with /pc, and once as a line when there is something new. Both looks. It only says it, it changes nothing.
(() => {
  'use strict';
  const e = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), ask = b => api('/api/pc-look', b).catch(x => ({ error: x.message, notes: [] }));
  const html = v => `${v.notes.map(n => `<div style="border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:8px 0"><p style="margin:0 0 6px">${e(n.text)}</p><p style="margin:0 0 8px;color:var(--dim)">${e(n.do)}</p><button type="button" class="tiny" data-pc="hide" data-i="${e(n.id)}">I know, hide this</button></div>`).join('') || `<p style="color:var(--dim)">${v.when ? 'Nothing holds this PC back, as far as KryoSuite can see.' : 'KryoSuite hasn\u2019t looked at this PC yet.'}</p>`}
    <p style="color:var(--dim);font-size:12px">${v.when ? 'Looked on ' + new Date(v.when * 1000).toLocaleString([], { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) + '. ' : ''}KryoSuite only reads this and changes nothing. <button type="button" class="tiny" data-pc="look">Look again</button>${v.hidden ? ` <button type="button" class="tiny" data-pc="all">Show hidden ones (${v.hidden})</button>` : ''}</p>`;
  async function put(el) {
    const draw = v => { if (el.isConnected) { el.innerHTML = html(v); if (v.error) toast(v.error, 5000); } };
    el.onclick = async ev => { const b = ev.target.closest('[data-pc]'); if (!b) return; b.disabled = true; if (b.dataset.pc === 'look') b.textContent = 'Looking\u2026'; draw(await ask({ do: b.dataset.pc, id: b.dataset.i })); };
    const v = await ask({}); draw(v); if (v.new) ask({ do: 'told' });
  }
  const show = () => { dialog('<h3>This PC</h3><div id="pc-look"></div>'); return put(document.querySelector('#pc-look')); };
  async function early() {
    if (document.querySelector('#ks-pc') || document.querySelector('#ks-room')) return; const v = await ask({}); if (!v.new) return;
    const d = document.createElement('div'); d.id = 'ks-pc'; d.setAttribute('role', 'status'); d.style.cssText = 'position:fixed;left:50%;transform:translateX(-50%);bottom:150px;z-index:60;max-width:min(620px,92vw);padding:14px 18px;border:1px solid var(--line);border-radius:14px;background:var(--card,var(--panel,#1b1b22));color:var(--text);box-shadow:0 8px 30px #0006';
    d.innerHTML = '<p style="margin:0 0 10px">KryoSuite noticed something about this PC that you can put right.</p><button type="button" data-y="1">Show me</button> <button type="button">Not now</button>'; document.body.append(d);
    d.onclick = ev => { const b = ev.target.closest('button'); if (!b) return; d.remove(); if (b.dataset.y) show(); else ask({ do: 'told' }); };
  }
  window.KSPc = { put, show, early };
  if (typeof COMMANDS !== 'undefined') COMMANDS.push(['/pc', 'This PC: shows what may slow it down or make it crash, like slow memory or a badly connected graphics card. Changes nothing', show]);
  setTimeout(early, 30000); setInterval(early, 36e5);
})();
