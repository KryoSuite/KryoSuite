// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* loads.js - downloads, wherever somebody looks for them: the button at the top of the window, the top of Add features, the Jobs tab and the model list.
   All of them draw the one list the program keeps (setup/more.py loads); nothing is counted here. Each place shows something only while it matters there. */
window.KSLoads = (() => {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), size = n => KSSize.said(n);
  let list = [], noted = null, box = null, asked = {}, tick = 0;
  const pct = r => r.total ? Math.min(100, Math.floor(100 * r.done / r.total)) : null, live = r => r.state === 'running' || r.state === 'waiting';
  const left = s => s == null ? '' : s < 60 ? 'less than a minute left' : s < 5400 ? 'about ' + Math.round(s / 60) + (Math.round(s / 60) === 1 ? ' minute left' : ' minutes left') : 'about ' + (s / 3600).toFixed(1).replace(/\.0$/, '') + ' hours left';
  const when = t => t ? new Date(t * 1000).toLocaleString([], { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '';
  const style = () => { if (document.getElementById('ks-loads-css')) return; const s = document.createElement('style'); s.id = 'ks-loads-css'; s.textContent = `
.ld h4{margin:12px 0 6px;font-size:14px}.ld-r{border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:0 0 8px}.ld-r p{margin:3px 0;font-size:13px;color:var(--dim);overflow-wrap:anywhere}.ld-r p.bad{color:var(--bad)}.ld-t{display:flex;gap:10px;align-items:baseline;justify-content:space-between;flex-wrap:wrap}.ld-t b{overflow-wrap:anywhere;min-width:0}
.ld-bar{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin:7px 0 4px}.ld-bar i{display:block;height:100%;background:var(--accent);transition:width .6s linear}.ld-bar.still i{opacity:.5}.ld-btns{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.ld-come{display:flex;gap:12px;justify-content:space-between;align-items:baseline;padding:7px 8px;border-radius:10px;cursor:pointer}.ld-come b{font-weight:600;min-width:0;overflow-wrap:anywhere}.ld-come span{color:var(--dim);font-size:12px;white-space:nowrap}.ld-come:hover{background:var(--card2)}
.ld-spot{min-width:190px;max-width:260px}.ld-spot p{margin:2px 0;font-size:12.5px;color:var(--dim)}
#dl-btn{white-space:nowrap;font-size:12.5px;padding:4px 10px;border-radius:99px;border:1px solid var(--accent);background:transparent;color:var(--text);cursor:pointer;background-image:linear-gradient(var(--accent),var(--accent));background-size:var(--p,0%) 2px;background-position:left bottom;background-repeat:no-repeat}#dl-btn[hidden]{display:none}#dl-btn{flex:none}#dl-btn.free{position:fixed;top:14px;left:50%;transform:translateX(-50%);z-index:40;background-color:var(--panel,var(--card,#16161c))}#dl-btn.bad{border-color:var(--bad)}
#dl-box{width:min(620px,calc(100vw - 24px));max-height:80vh;overflow:auto;border:1px solid var(--line);border-radius:14px;padding:16px 18px;background:var(--panel,var(--card,#16161c));color:var(--text)}#dl-box::backdrop{background:#0008}
#dl-note{position:fixed;right:18px;bottom:18px;z-index:60;max-width:min(420px,calc(100vw - 36px));border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:12px;padding:12px 14px;background:var(--panel,var(--card,#16161c));color:var(--text);box-shadow:0 8px 30px #0006}#dl-note p{margin:0 0 8px}`; document.head.appendChild(s); };
  const b = (t, act, r, p) => `<button type="button" ${p ? 'class="p primary"' : ''} data-ld="${act}" data-id="${esc(r.id)}">${t}</button>`;
  const bar = r => `<div class="ld-bar${r.state === 'running' ? '' : ' still'}" role="progressbar" aria-label="${esc(r.name)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct(r) || 0}"><i style="width:${pct(r) || 0}%"></i></div>`;
  const facts = r => r.total ? [`${size(r.done)} of ${size(r.total)}`, pct(r) + ' %', r.pace ? KSSize.pace(r.pace) : '', left(r.left)].filter(Boolean).join(', ') : '';
  const sure = r => asked[r.id] ? `<p>What has arrived of it (${size(r.done)}) is removed.</p><div class="ld-btns">${b('Cancel the download', 'cancel', r)}${b('Keep it', 'keep', r, 1)}</div>` : '';
  function row(r) {
    const top = t => `<div class="ld-t"><b>${esc(r.name)}</b><span class="dim">${t}</span></div>`;
    if (r.state === 'running') return `<div class="ld-r">${top(r.pausing ? 'Pausing' : '')}${r.total ? bar(r) + `<p role="status">${esc(facts(r))}</p>` : `<p role="status">${esc(r.text)}</p>`}${r.own ? '<p>It loads quietly and goes on by itself.</p>' : sure(r) || `<div class="ld-btns">${b('Pause', 'pause', r)}${r.kit ? '' : b('Cancel', 'sure', r)}</div>`}</div>`;
    if (r.state === 'waiting') return `<div class="ld-r">${top(r.total ? size(r.total) : '')}<p>${esc(r.text)}</p><div class="ld-btns">${b('Not now', 'pause', r)}</div></div>`;
    if (r.state === 'paused') return `<div class="ld-r">${top('Paused')}${r.total ? bar(r) + `<p>${esc(facts(r))}</p>` : ''}${sure(r) || `<div class="ld-btns">${b('Go on', 'add', r, 1)}${b('Cancel', 'sure', r)}</div>`}</div>`;
    if (r.state === 'failed') return `<div class="ld-r">${top('')}<p class="bad" role="status">${esc(r.text)}${window.KSReadme ? KSReadme.report(r.text, 'add') : ''}</p>${r.total && r.done && r.done < r.total ? `<p>${esc(size(r.done))} of ${esc(size(r.total))} are here. It goes on from there.</p>` : ''}${sure(r) || `<div class="ld-btns">${b('Try again', 'add', r, 1)}${b('Cancel', 'sure', r)}</div>`}</div>`;
    return `<div class="ld-r">${top(esc(when(r.at)))}<p>${r.bytes ? size(r.bytes) + '. ' : ''}${r.here === false ? 'Removed since then.' : 'Ready.'}</p>${r.model && r.here !== false ? `<div class="ld-btns">${b('Use it now', 'use', { id: r.model }, 1)}</div>` : ''}</div>`;
  }
  const PARTS = [['Downloading now', ['running']], ['Paused', ['paused']], ['Waiting', ['waiting']], ['Didn\u2019t work', ['failed']], ['Finished', ['done']]];
  // where: 'all' = the whole list, 'top' = Add features: what still runs or needs somebody, and what was finished and not looked at yet
  function html(where, rows = list) {
    const out = PARTS.map(([t, st]) => { let l = rows.filter(r => st.includes(r.state)); if (where === 'top') l = l.filter(r => !r.kit && (r.state !== 'done' || !r.seen)); if (!l.length) return ''; const few = l.slice(0, 5), more = l.slice(5); return `<h4>${t}</h4>${few.map(row).join('')}${more.length ? `<details data-k="ld-more"><summary>${more.length} more</summary>${more.map(row).join('')}</details>` : ''}`; }).join('');
    return out ? `<div class="ld">${out}</div>` : where === 'all' ? '<div class="ld"><p class="dim">No downloads yet. Everything you add shows up here while it arrives.</p></div>' : '';
  }
  // the spot where Add was clicked: the button turns into the bar
  const spot = id => { const r = list.find(r => r.id === id && r.state === 'running'); return r ? `<div class="ld-spot">${r.total ? bar(r) + `<p role="status">${esc(facts(r))}</p>` : `<p role="status">${esc(r.text)}</p>`}${sure(r) || `<div class="ld-btns">${b('Pause', 'pause', r)}${r.kit ? '' : b('Cancel', 'sure', r)}</div>`}</div>` : ''; };
  // the model list: a model that is still on its way stands there with its percentage
  const coming = () => { const l = list.filter(r => r.chat && ['running', 'waiting', 'paused', 'failed'].includes(r.state)); return l.length ? '<div class="km-g">On the way</div>' + l.map(r => `<div class="ld-come" data-ld="open" role="button" tabindex="0"><b>${esc(r.name)}</b><span>${{ running: pct(r) == null ? 'getting ready' : 'downloading, ' + pct(r) + ' %', waiting: 'waiting to download', paused: 'download paused', failed: 'download stopped' }[r.state]}</span></div>`).join('') : ''; };
  function put(el, h) { if (!el || el._ld === h) return; const f = document.activeElement, k = f && el.contains(f) && f.dataset ? [f.dataset.ld, f.dataset.id] : null, o = [...el.querySelectorAll('details[open]')].length; el.innerHTML = el._ld = h; if (o) el.querySelectorAll('details').forEach(d => { d.open = true; }); if (k) { const n = [...el.querySelectorAll('[data-ld]')].find(x => x.dataset.ld === k[0] && x.dataset.id === k[1]); if (n) n.focus({ preventScroll: true }); } }
  function button() {
    let e = document.getElementById('dl-btn'); const top = document.getElementById('top'); if (!top) return;
    if (!e) { e = document.createElement('button'); e.id = 'dl-btn'; e.type = 'button'; e.dataset.ld = 'open'; e.title = 'Your downloads. Click to see them, pause them or use what is ready.'; top.appendChild(e); }
    const row = document.getElementById('statusrow'), shown = row && row.getClientRects().length > 0, home = shown ? row : document.body;          // in the line with the cards, where it pushes nothing into a new row; Magic has no such line: free at the top
    if (e.parentNode !== home) home.insertBefore(e, home.firstChild); e.classList.toggle('free', !shown);
    const run = list.filter(r => r.state === 'running').sort((a, b) => !!a.own - !!b.own), wait = list.filter(r => r.state === 'waiting'), bad = list.filter(r => r.state === 'failed'), fresh = list.filter(r => r.state === 'done' && !r.seen), r = run[0], p = r && pct(r);
    const t = r ? `Downloading${run.length + wait.length > 1 ? ' 1 of ' + (run.length + wait.length) : ''}${p == null ? '' : ', ' + p + ' %'}` : bad.length ? (x => bad.length === 1 ? (x ? 'A download stopped' : 'Something couldn\u2019t be added') : x ? bad.length + ' downloads stopped' : bad.length + ' things couldn\u2019t be added')(bad.every(r => r.total && r.done < r.total)) : fresh.length ? (fresh.length === 1 ? 'Download ready' : fresh.length + ' downloads ready') : '';
    e.hidden = !t; if (e.textContent !== t) e.textContent = t; e.classList.toggle('bad', !r && !!bad.length); e.style.setProperty('--p', (p || 0) + '%');
  }
  // Create and the gallery: what can't be made yet because its files are still on their way
  function pages() {
    const l = list.filter(r => !r.chat && (r.gives || []).length && ['running', 'waiting', 'paused', 'failed'].includes(r.state)), word = r => ({ running: pct(r) == null ? 'getting ready' : pct(r) + ' %' + (r.left ? ', ' + left(r.left) : ''), waiting: 'waiting for its turn', paused: 'paused', failed: 'stopped' })[r.state];
    const h = l.length ? '<div class="ld-r"><p role="status">The files for this are still coming:</p>' + l.map(r => `<div class="ld-come" data-ld="open" role="button" tabindex="0"><b>${esc(r.name)}</b><span>${esc(word(r))}</span></div>`).join('') + '</div>' : '';
    ['ks-create', 'tab-gallery'].forEach(id => { const at = document.getElementById(id); if (!at) return; let e = at.querySelector(':scope > [data-p=comes]'); if (!e && !h) return; if (!e) { e = document.createElement('div'); e.dataset.p = 'comes'; at.insertBefore(e, at.firstChild); } put(e, h); });
  }
  function jobs() { const at = document.getElementById('jobs'); if (!at) return; let e = document.getElementById('dl-jobs'); if (!e) { e = document.createElement('div'); e.id = 'dl-jobs'; at.after(e); } put(e, list.length ? '<h4 class="dim">Downloads</h4>' + html('all') : ''); const none = at.querySelector('.empty'); if (none) none.hidden = list.length > 0; }
  function draw(rows) { if (rows) list = rows; style(); button(); jobs(); pages(); if (box && box.open) put(box.querySelector('[data-p=ld]'), html('all')); document.querySelectorAll('[data-p=loads]').forEach(e => put(e, html('top'))); note(); document.dispatchEvent(new CustomEvent('ks-loads')); clearTimeout(tick); if (list.some(live) && !document.hidden && !window.KSUnseen) tick = setTimeout(fresh, 1000); }          // while something is coming in, every second; else with the page's own look at the state
  // one short note when something is ready: once, only in KryoSuite's own window, and it goes by itself
  function note() {
    const done = list.filter(r => r.state === 'done' && !r.seen && r.here !== false); if (noted === null) { noted = new Set(done.map(r => r.id + r.at)); return; }
    const r = done.find(r => !noted.has(r.id + r.at)); if (!r || document.fullscreenElement || box && box.open) { done.forEach(r => noted.add(r.id + r.at)); return; } done.forEach(r => noted.add(r.id + r.at));
    const o = document.getElementById('dl-note'); if (o) o.remove(); const e = document.createElement('div'); e.id = 'dl-note'; e.setAttribute('role', 'status');
    e.innerHTML = `<p><b>${esc(r.name)}</b> is ready.</p><div class="ld-btns">${r.model ? b('Use it now', 'use', { id: r.model }, 1) : ''}${b('Close', 'shut', r)}</div>`; document.body.appendChild(e); setTimeout(() => e.remove(), 20000);
  }
  async function call(body) { try { const r = await (await fetch('/api/more', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json(); if (r.ok === false && r.error && window.ksToast) ksToast(r.error, 7000); return r; } catch (e) { if (window.ksToast) ksToast('KryoSuite doesn\u2019t answer right now. Try again in a moment.', 6000); return {}; } }
  async function fresh() { const r = await call({ do: 'loads' }); if (r.loads) draw(r.loads); }
  function open() {
    style(); if (!box) { box = document.createElement('dialog'); box.id = 'dl-box'; box.setAttribute('aria-label', 'Downloads'); box.innerHTML = '<div class="ld-t"><b style="font-size:17px">Downloads</b><button type="button" data-ld="close" aria-label="Close">\u2715</button></div><div data-p="ld"></div>'; document.body.appendChild(box); box.addEventListener('click', e => { if (e.target === box) box.close(); }); box.addEventListener('close', async () => { asked = {}; if (list.some(r => r.state === 'done' && !r.seen)) { const r = await call({ do: 'loads_seen' }); if (r.loads) draw(r.loads); } }); }
    put(box.querySelector('[data-p=ld]'), html('all')); if (!box.open) box.showModal(); fresh();
  }
  document.addEventListener('click', async ev => {
    const e = ev.target.closest && ev.target.closest('[data-ld]'); if (!e) return; const a = e.dataset.ld, id = e.dataset.id; ev.stopPropagation(); ev.preventDefault();
    if (a === 'open') return open(); if (a === 'close') return box && box.close(); if (a === 'shut') return e.closest('#dl-note').remove();
    if (a === 'sure') { asked[id] = 1; return draw(); } if (a === 'keep') { delete asked[id]; return draw(); }
    if (a === 'use') { const n = document.getElementById('dl-note'); if (n) n.remove(); if (box && box.open) box.close(); return window.KSUseModel && KSUseModel(id); }
    delete asked[id]; e.disabled = true; const r = await call({ do: a, id }); if (r.terms && window.KSMore) { if (box && box.open) box.close(); KSMore.page(); return; } if (r.loads) draw(r.loads); setTimeout(fresh, 250);
  }, true);
  document.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('[data-ld="open"][role=button]')) { e.preventDefault(); open(); } });
  return { draw, fresh, open, html, spot, coming, get list() { return list; } };
})();
