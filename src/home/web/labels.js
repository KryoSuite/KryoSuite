// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// labels.js: "How to read a model name", Developer only. The words come from labels.json through /api/labels, nothing is explained here.
(() => {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), q = (s, e = document) => e.querySelector(s), magic = () => document.body.classList.contains('magic');
  const ask = async b => { try { return await (await fetch('/api/labels', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) })).json(); } catch (e) { return { ok: false, error: 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' }; } };
  const css = document.createElement('style'); css.textContent = `
body.magic .lb-go,body.magic .lb-link{display:none!important}body.magic a[data-label]{pointer-events:none;color:inherit;text-decoration:none}
.lb{font-size:15px;line-height:1.5;min-width:0}.lb p{margin:6px 0}.lb .dim{color:var(--dim)}.lb form{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.lb input{flex:1 1 220px;min-width:0;box-sizing:border-box;font:inherit;padding:9px 11px;border-radius:9px;border:1px solid var(--line);background:transparent;color:inherit}
.lb button,.lb-go{font:inherit;font-size:14px;border:1px solid var(--accent);color:color-mix(in srgb,var(--accent) 72%,var(--text));background:transparent;border-radius:9px;padding:6px 13px;cursor:pointer}.lb details{border-bottom:1px solid var(--line);padding:8px 2px}.lb summary{cursor:pointer}.lb summary .dim{font-weight:400}
.lb>input{display:block;width:100%;margin:10px 0}.lb dl{margin:6px 0;display:grid;grid-template-columns:minmax(90px,max-content) 1fr;gap:5px 14px}.lb dt{font-weight:600;overflow-wrap:anywhere;max-width:220px}.lb dd{margin:0;min-width:0;overflow-wrap:anywhere}.lb dt.hit,.lb dd.hit{background:color-mix(in srgb,var(--accent) 22%,transparent);border-radius:5px}.lb dd.un{color:var(--dim)}
@media(max-width:560px){.lb dl{grid-template-columns:1fr;gap:1px}.lb dd{margin-bottom:7px}}
.lb-w{font:inherit;color:inherit;background:none;border:0;padding:0;margin:0;cursor:help;text-decoration:underline dotted;text-underline-offset:3px;text-decoration-thickness:1px}.lb-w:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.lb-pop{position:fixed;z-index:2147483000;max-width:min(340px,calc(100vw - 20px));box-sizing:border-box;padding:10px 13px;border:1px solid var(--line);border-radius:10px;background:var(--solid,var(--bg2,#151b26));color:var(--text,var(--ink));font-size:14px;line-height:1.45;box-shadow:0 8px 24px rgba(0,0,0,.35)}.lb-pop a{color:var(--accent)}`; document.head.append(css);

  // ---------- a label inside a name: one sentence, "More" opens its place ----------
  let pop = null, from = null, leave = 0, hush = false; const known = {};
  const later = (f, ms) => { clearTimeout(leave); leave = setTimeout(f, ms); };          // one clock only: a second one left running brought a closed explanation back
  const shut = back => { clearTimeout(leave); if (pop) pop.remove(); pop = null; if (back && from && from.isConnected) from.focus(); from = null; };
  function tell(w) {
    if (from === w && pop) return; shut(); from = w; pop = document.createElement('div'); pop.className = 'lb-pop'; pop.setAttribute('role', 'tooltip'); pop.innerHTML = `<b>${esc(w.textContent)}</b><br>${esc(w.dataset.say)}${w.dataset.id ? ` <a href="#" data-label="${esc(w.dataset.id)}">More</a>` : ''}`; document.body.append(pop);
    const r = w.getBoundingClientRect(), b = pop.getBoundingClientRect(); pop.style.left = Math.max(10, Math.min(innerWidth - b.width - 10, r.left)) + 'px'; pop.style.top = (r.bottom + 6 + b.height < innerHeight ? r.bottom + 6 : Math.max(10, r.top - b.height - 6)) + 'px';
    pop.onmouseenter = () => clearTimeout(leave); pop.onmouseleave = () => later(shut, 250);
  }
  function parts(b, ps) {          // the full name stays as it is, letter for letter
    const t = b.textContent, low = t.toLowerCase(); let at = 0, h = '';
    for (const p of ps) { const i = low.indexOf(p.piece.toLowerCase(), at); if (i < 0) continue; h += esc(t.slice(at, i)) + `<button type="button" class="lb-w" data-say="${esc(p.say)}" data-id="${esc(p.id)}">${esc(t.slice(i, i + p.piece.length))}</button>`; at = i + p.piece.length; }
    b.innerHTML = h + esc(t.slice(at));
  }
  async function dress(el) {
    if (magic()) return; const bs = [...el.querySelectorAll('[data-nm]:not([data-dressed])')]; if (!bs.length) return; bs.forEach(b => { b.dataset.dressed = 1; });
    const ns = [...new Set(bs.map(b => b.dataset.nm))].filter(n => !known[n]); for (let i = 0; i < ns.length; i += 80) { const r = await ask({ do: 'names', names: ns.slice(i, i + 80) }); Object.assign(known, r.names || {}); }
    bs.forEach(b => { const ps = known[b.dataset.nm]; if (ps && b.isConnected && !b.querySelector('.lb-w')) parts(b, ps); });
  }
  document.addEventListener('click', e => {
    const t = e.target; if (!t.closest) return; const w = t.closest('.lb-w'), a = t.closest('[data-label]'), x = t.closest('[data-explain]');
    if (w) { e.preventDefault(); e.stopPropagation(); return tell(w); } if (a) { e.preventDefault(); shut(); if (!magic()) page({ at: a.dataset.label }); return; } if (x) { e.preventDefault(); e.stopPropagation(); return page({ name: x.dataset.explain, id: x.dataset.exid }); }
    if (pop && !t.closest('.lb-pop')) shut();
  }, true);
  document.addEventListener('mouseover', e => { if (hush) return; const w = e.target.closest && e.target.closest('.lb-w'); if (w) later(() => tell(w), 250); else if (pop) { if (!e.target.closest('.lb-pop')) later(shut, 400); } else clearTimeout(leave); });
  window.addEventListener('keydown', e => { if (e.key !== 'Escape') return; hush = true; if (pop) { e.stopPropagation(); shut(true); } else clearTimeout(leave); }, true);          // closed with Esc stays closed until the mouse really moves; on window, because other parts of the page take Esc before document sees it
  document.addEventListener('mousemove', e => { if (e.movementX || e.movementY) hush = false; }, true); addEventListener('scroll', () => shut(), true);

  // ---------- the page ----------
  let all = null;
  const dl = (l, hit) => `<dl>${l.map(x => `<dt data-at="${esc(x.id)}"${hit === x.id ? ' class="hit"' : ''}>${esc(x.name || x.piece)}</dt><dd class="${x.known === false ? 'un' : ''}${hit === x.id ? ' hit' : ''}">${esc(x.say)}${x.also ? ` <span class="dim">People also say: ${esc(x.also)}.</span>` : ''}${x.known !== undefined && x.id ? ` <a href="#" data-at-go="${esc(x.id)}">More</a>` : ''}</dd>`).join('')}</dl>`;
  function list(box, find, hit) {
    const w = find.toLowerCase().split(/\s+/).filter(Boolean), ok = (g, x) => w.every(a => (x.name + ' ' + (x.also || '') + ' ' + x.say + ' ' + g.title).toLowerCase().includes(a)), gs = all.groups.map(g => ({ g, l: w.length ? g.items.filter(x => ok(g, x)) : g.items })).filter(x => x.l.length), start = all.start.map(i => all.groups.flatMap(g => g.items).find(x => x.id === i)).filter(Boolean);
    box.innerHTML = (w.length ? '' : `<h4>Start here</h4>${dl(start)}<details><summary><b>How to choose</b></summary>${all.choose.map(c => `<p>${esc(c)}</p>`).join('')}</details>`) +
      gs.map(({ g, l }) => `<details data-g="${esc(g.id)}"${w.length || l.some(x => x.id === hit) ? ' open' : ''}><summary><b>${esc(g.title)}</b> <span class="dim">${l.length}</span></summary>${g.say ? `<p class="dim">${esc(g.say)}</p>` : ''}${dl(l, hit)}${g.more ? `<p class="dim">${esc(g.more)}</p>` : ''}</details>`).join('') + (gs.length ? '' : '<p>Nothing found. The list doesn\u2019t know every name: the model\u2019s own page says more.</p>') +
      (w.length ? '' : `<details><summary><b>Where this comes from</b></summary><p class="dim">${esc(all.limits)}</p>${all.sources.map(s => `<p><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}</a></p>`).join('')}</details>`);
    const d = hit && box.querySelector(`details dt[data-at="${CSS.escape(hit)}"]`); if (d) setTimeout(() => d.scrollIntoView({ block: 'center' }), 30);
  }
  function fits(p, code) {
    const s0 = code && p.sizes.find(s => (s.quant || '').toUpperCase() === code), best = p.sizes.find(s => s.key === p.best), near = mb => KSSize.saidMb(mb), one = s => s.runs === 'big' ? 'Too big for this PC.' : `Takes about ${s.card_mb ? near(s.card_mb) + ' of graphics memory (VRAM) and ' : ''}${near(s.ram_mb)} of normal memory (RAM)${s.pace ? `, writes about ${(s.pace < 20 ? s.pace.toFixed(1) : Math.round(s.pace))} tokens per second` : ''}.`;
    return `<p class="dim">Estimated from the file sizes and this PC, not measured.${p.old ? ' The page doesn\u2019t answer: these are the sizes from last time.' : ''}</p>${s0 && s0 !== best ? `<p><b>${esc(s0.quant)}</b> (${esc(s0.size)}): ${one(s0)}</p>` : ''}${best ? `<p data-best="${esc(best.key)}"><b>Best for this PC: ${esc(best.quant || best.size)}</b>${best.quant ? ` (${esc(best.size)})` : ''}. ${one(best)} ${esc(p.best_why || '')}</p>` : ''}`;
  }
  async function explain(box, name, id) {
    box.innerHTML = '<p>Looking\u2026</p>'; const r = await ask({ do: 'apart', name, id }); if (!r.ok) { box.innerHTML = `<p role="alert">${esc(r.error)}</p>`; return; }
    if (!r.pieces.length) { box.innerHTML = '<p>That isn\u2019t a model name yet.</p>'; return; }
    const can = r.repo || r.id; box.innerHTML = `${dl(r.pieces)}<h4>On this PC</h4><div data-p="fits">${can ? '<p><button type="button" data-fits="1">Does it fit here?</button></p><p class="dim">Asks huggingface.co for the file sizes, nothing else.</p>' : '<p>The file size is missing, so KryoSuite can\u2019t tell yet. Paste the link of its page, or the name with its uploader, for example: uploader/model-GGUF</p>'}</div>`;
    const b = q('[data-fits]', box); if (b) b.onclick = async () => { b.disabled = true; b.textContent = 'Looking\u2026'; const f = await ask({ do: 'fits', repo: r.repo, id: r.repo ? '' : r.id }), o = q('[data-p=fits]', box); if (o) o.innerHTML = f.ok ? fits(f.list, r.code) : `<p role="alert">${esc(f.error || 'The sizes can\u2019t be read right now.')}</p>`; };
  }
  async function page(o = {}) {
    if (magic()) return; all = all || await ask({ do: 'all' }); if (!all.ok) { const t = all.error; all = null; return toast(t, 6000); }
    dialog(`<div class="lb" id="lb-page"><h3>How to read a model name</h3><p class="dim">${esc(all.say)}</p><form><input name="n" aria-label="Paste a model name" placeholder="Paste a model name" maxlength="300" autocomplete="off" spellcheck="false"><button>Explain</button></form><div data-p="one" aria-live="polite"></div><input type="search" data-p="find" aria-label="Search the labels" placeholder="Search the labels" autocomplete="off"><div data-p="list"></div></div>`);
    const el = q('#lb-page'), f = q('form', el), one = q('[data-p=one]', el), box = q('[data-p=list]', el), s = q('[data-p=find]', el); list(box, '', o.at);
    f.onsubmit = e => { e.preventDefault(); if (f.n.value.trim()) explain(one, f.n.value.trim()); }; s.oninput = () => list(box, s.value.trim());
    el.addEventListener('click', e => { const a = e.target.closest('[data-at-go]'); if (a) { e.preventDefault(); s.value = ''; list(box, '', a.dataset.atGo); } });
    if (o.name) { f.n.value = o.name; explain(one, o.name, o.id); } else if (!o.at) f.n.focus();
  }
  window.KSLabels = { page, dress, button: (n, id) => magic() ? '' : `<button type="button" class="lb-go" data-explain="${esc(n)}"${id ? ` data-exid="${esc(id)}"` : ''}>Explain this name</button>`, link: () => '<p class="lb-link"><a href="#" data-label="">How to read a model name</a></p>' };
  new MutationObserver(ms => { if (!magic() && ms.some(m => m.addedNodes.length)) { clearTimeout(window.KSLabels._t); window.KSLabels._t = setTimeout(() => dress(document), 120); } }).observe(document.body, { childList: true, subtree: true });
})();
