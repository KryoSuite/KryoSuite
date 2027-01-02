// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* the model list. One line per real model, its variants as plain choices in the line, and a card with the facts for the line you point at
   (mouse or keyboard). The hidden work stays with the normal #model field, so everything that listens to it keeps working. */
(() => {
  const q = s => document.querySelector(s), esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const KEY = 'ks-model-choice', kept = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
  const keep = (line, id) => { try { localStorage.setItem(KEY, JSON.stringify({ ...kept(), [line]: id })); } catch (e) { } };
  const all = () => (typeof S !== 'undefined' && S.state && S.state.models) || [];
  let pop = null, find = '', act = '', lines = [];
  const css = document.createElement('style');
  css.textContent = `#kmodels{position:fixed;z-index:1003;display:flex;gap:10px;align-items:flex-start;color:var(--text);font-size:14px}
#kmodels .km-list,#kmodels .km-card{background:var(--card);border:1px solid var(--line);border-radius:14px;box-shadow:0 14px 40px rgba(0,0,0,.35)}
#kmodels .km-list{width:min(540px,calc(100vw - 16px));max-height:inherit;overflow:auto;padding:0 6px 8px}
#kmodels input{position:sticky;top:0;z-index:2;box-sizing:border-box;width:100%;margin:0;padding:12px;border:0;border-bottom:1px solid var(--line);background:var(--card);color:var(--text);font-size:14px;outline:none}
#kmodels .km-g{color:var(--dim);font-size:12px;padding:10px 8px 2px}
#kmodels .km-row{padding:7px 8px;border-radius:10px;cursor:pointer}
#kmodels .km-row.act{background:var(--card2)}
#kmodels .km-row.cur .km-n{color:color-mix(in srgb,var(--accent) 72%,var(--text))}
#kmodels .km-n{font-weight:600}#kmodels .km-s{float:right;color:var(--dim);font-size:12px;margin:2px 0 0 10px;font-variant-numeric:tabular-nums}
#kmodels .km-c{display:flex;flex-wrap:wrap;gap:6px;margin-top:5px}
#kmodels .km-c button{font:inherit;font-size:12px;padding:2px 10px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--text);cursor:pointer}
#kmodels .km-c button.on{border-color:var(--accent);color:color-mix(in srgb,var(--accent) 72%,var(--text))}
#kmodels .km-c button.kb{outline:2px solid var(--accent);outline-offset:1px}
#kmodels .km-k{color:var(--dim);font-size:12px;font-weight:400;margin-left:8px}#kmodels .km-use{color:var(--ok);font-size:12px;font-weight:400;margin-left:8px}
#kmodels .km-card{width:min(320px,calc(100vw - 16px));padding:14px 16px;box-sizing:border-box}
#kmodels .km-card h4{margin:0 0 8px;font-size:15px}
#kmodels dl{display:grid;grid-template-columns:auto 1fr;gap:5px 12px;margin:0}
#kmodels dt{color:var(--dim)}#kmodels dd{margin:0}
#kmodels .km-held .km-g{padding-left:0}#kmodels .km-held{margin-top:10px;border-top:1px solid var(--line);padding:0 8px 8px}#kmodels .km-held small{overflow-wrap:anywhere}#kmodels .km-old{margin-top:10px;border-top:1px solid var(--line);padding:8px}#kmodels .km-old summary{cursor:pointer;color:var(--dim)}#kmodels .km-a{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:6px 0}#kmodels .km-a small{display:block;color:var(--dim)}
#kmodels .km-a button,#kmodels .km-put{font:inherit;font-size:12px;padding:4px 12px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--text);cursor:pointer;white-space:nowrap}#kmodels .km-put{margin-top:12px;color:var(--dim)}
@media (max-width:920px){#kmodels{flex-direction:column}#kmodels .km-list{flex:none;max-height:calc(var(--km-h)*.64 - 10px)}#kmodels .km-card{flex:none;max-height:calc(var(--km-h)*.36);overflow:auto}}`;
  document.head.appendChild(css);

  function build() {
    const w = find.trim().toLowerCase().split(/\s+/).filter(Boolean), by = new Map();
    for (const m of all()) { const k = m.line || m.id; by.has(k) ? by.get(k).push(m) : by.set(k, [m]); }
    const text = m => [m.label, m.old, m.id, m.choice, m.cards, m.best, m.about, m.uncensored ? 'uncensored' : 'official'].join(' ').toLowerCase();
    const at = {}; lines.forEach(l => { at[l.k] = l.at; });
    lines = [...by].map(([k, ms]) => ({ k, ms, at: at[k] })).filter(l => l.ms.some(m => w.every(x => text(m).includes(x))));
    { const h = heads(lines.map(l => l.ms[0])); lines.sort((a, b) => h.indexOf(fam(a.ms[0])) - h.indexOf(fam(b.ms[0]))); }          // the arrow keys go the way the eye goes
    if (!lines.some(l => l.k === act)) act = (lines[0] || {}).k || '';
  }
  // a family stands where its best model stood, "Other models" last
  const fam = m => (m.family || {}).title || 'Other models', heads = ms => { const h = [...new Set(ms.map(fam))], o = h.filter(t => t === 'Other models'); return [...h.filter(t => t !== 'Other models'), ...o]; };
  const kind = m => m.section === 'Game' ? '<span class="km-k">Sidekick</span>' : m.section === 'Official' ? '<span class="km-k">official</span>' : '';
  const curId = () => (q('#model') || {}).value;
  function pickOf(l) { return l.ms.find(m => m.id === l.at) || l.ms.find(m => m.id === curId()) || l.ms.find(m => m.id === kept()[l.k]) || l.ms[0]; }
  const NOT = 'not measured yet', pace = m => m.pace ? m.pace.n + ' tok/s' + (m.pace.on ? ' ' + m.pace.on : '') : '';
  function card(m) {
    const gb = m.gb ? Object.keys(m.gb).filter(k => /^\d+$/.test(k)).map(k => KSSize.saidMb(m.gb[k]) + ' on ' + ((typeof cardNames === 'function' && cardNames()[k]) || 'card ' + (+k + 1))).join(', ') : NOT;
    const rows = [['Best at', m.best], ['Weak spot', m.weak], ['Speed', m.pace ? pace(m) + (m.pace.on || !m.pace.own ? ' in a test' : ' in your own answers') + (m.pace.on && m.pace.own ? ', ' + m.pace.own + ' in your own answers' : '') : NOT], ['Tested', m.tested], ['Context size', Math.round(m.ctx / 1024) + 'K, about ' + Math.round(m.ctx * 0.72 / 1000) + ',000 words'], ['Drafter', m.drafter],
      ['Cards', (m.cards || 'its own engine')], ['Right now', m.place || ''], ['Uses', gb], ['Why there', m.where], ['Loads in', m.load_s ? 'about ' + m.load_s + ' seconds' : NOT], ['Pictures', m.vision ? 'can read them' : 'can\u2019t read them'], ['Version', m.uncensored ? 'uncensored' : 'official'], ...(m.shrink ? [['Shrunk', m.shrink]] : [])];
    return `<h4>${esc(m.name || m.label)}</h4>${m.choice ? `<p style="margin:0 0 10px;color:var(--dim)">${esc(m.choice)}</p>` : ''}<dl>${rows.filter(r => r[1] && r[1] !== NOT).map(r => `<dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd>`).join('')}</dl>`;
  }
  const coming = () => { const e = pop && pop.querySelector('[data-p=coming]'), t = e && window.KSLoads ? KSLoads.coming() : ''; if (e && e._t !== t) e.innerHTML = e._t = t; };          // a model that is still on its way
  document.addEventListener('ks-loads', coming);
  function draw() {
    if (!pop) return; build(); const li = pop.querySelector('.km-list'), a0 = pop.querySelector('.km-row.act'), was = a0 && a0.dataset.k === act ? a0.offsetTop - li.scrollTop : null;
    const secs = heads(lines.map(l => l.ms[0]));
    coming();
    pop.querySelector('.km-in').innerHTML = secs.map(s => `<div class="km-g">${esc(s)}</div>` + lines.filter(l => fam(l.ms[0]) === s).map(l => {
      const p = pickOf(l), on = l.ms.find(m => m.status === 'loaded');
      return `<div class="km-row${l.k === act ? ' act' : ''}${l.ms.some(m => m.id === curId()) ? ' cur' : ''}" role="option" aria-selected="${l.k === act}"${l.ms.length > 1 || kp() ? ` aria-expanded="${isOpen(l)}"` : ''} data-k="${esc(l.k)}"><span class="km-s">${esc(pace(p))}</span><span class="km-n">${esc(l.ms[0].name || l.ms[0].label)}</span>${l.ms.length > 1 && !isOpen(l) && l.ms.some(m => m.id === curId()) ? `<small class="km-now" style="color:var(--dim);margin-left:8px">${esc((m => m.choice + (m.preset ? ' \u00b7 ' + m.preset : ''))(l.ms.find(m => m.id === curId())))}</small>` : ''}${l.ms.length < 2 && !isOpen(l) && p.preset ? `<small class="km-now" style="color:var(--dim);margin-left:8px">${esc(p.preset)}</small>` : ''}${kind(l.ms[0])}${on ? '<span class="km-use">in use</span>' : ''}` +
        (isOpen(l) && l.ms.length > 1 ? `<div class="km-c">${l.ms.map(m => `<button type="button" tabindex="-1" data-id="${esc(m.id)}" class="${m.id === p.id ? 'on' : ''}${l.k === act && l.at === m.id ? ' kb' : ''}">${esc(m.choice)}</button>`).join('')}</div>` : '') + (isOpen(l) && kp() ? kp().html(p.id, p.id === curId()) : '') + '</div>';
    }).join('')).join('') || (all().length ? shelf() ? '' : '<div class="km-g">No model matches that.</div>' : '<div style="padding:14px"><p style="margin:0 0 12px">There is no model here yet. KryoSuite finds one that fits this PC.</p><button type="button" class="primary" data-first-model>Add a model</button></div>');
    { const b = pop.querySelector('[data-first-model]'); if (b) b.onclick = () => { shut(); if (window.KSMore) KSMore.page(); }; }
    const no = heldBox(); if (no) pop.querySelector('.km-in').insertAdjacentHTML('beforeend', no);
    const old = shelf(); if (old) pop.querySelector('.km-in').insertAdjacentHTML('beforeend', old);
    const a1 = pop.querySelector('.km-row.act'); if (was !== null && a1) { li.scrollTop = a1.offsetTop - was; const d = was - (a1.offsetTop - li.scrollTop), box = pop.querySelector('.km-in'); if (Math.abs(d) > 1) box.style.paddingTop = Math.max(0, (parseFloat(box.style.paddingTop) || 0) + d) + 'px'; }        // whatever comes or goes above, the line under your eyes stays put
    { const b = kb && pop.querySelector('.km-row.act ' + kb); if (b) b.classList.add('kb'); } if (kp() && kp().editing() && kp().focus()) return facts();
    facts(); if (document.activeElement === document.body || !document.activeElement) pop.querySelector('input').focus({ preventScroll: true });        // a button that was just pressed is gone: the keys still work
  }
  function heldBox() {          // saved in models.ini, but not in the list: says why instead of leaving it out
    const a = (typeof S !== 'undefined' && S.state && S.state.held) || [], w = find.trim().toLowerCase(), hit = a.filter(x => !w || (x.name + ' ' + x.id).toLowerCase().includes(w)); if (!hit.length) return ''; const mg = document.body.classList.contains('magic');
    return `<div class="km-held"><div class="km-g">Saved, but not ready</div>${hit.map(x => `<div class="km-a"><span>${esc(x.name)}${mg ? '' : `<small>in models.ini: [${esc(x.section)}]</small>`}<small>${x.why === 'drive' ? 'The drive ' + esc(x.drive) + ' isn\u2019t connected. Plug it in, then this model is back by itself.' : x.why === 'file' ? 'This file isn\u2019t there: ' + esc(x.file) : 'The running AI engine doesn\u2019t know it yet.'}</small></span></div>`).join('')}${hit.some(x => x.why === 'engine') ? '<button type="button" class="km-put" data-anew="1">Restart engine</button>' : ''}</div>`;
  }
  async function anew(b) { b.disabled = true; b.textContent = 'Starting it again\u2026'; try { const r = await fetch('/api/models-ini', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"anew":true}' }); if (!r.ok) throw 0; } catch (e) { b.disabled = false; b.textContent = 'Restart engine'; toast('The engine could not be started again. Exit KryoSuite and open it again.', 8000); } }
  let kb = '', openK = '';       // the one model whose versions are shown; the list always opens with all of them closed
  const kp = () => window.KSPresets && KSPresets.on() ? KSPresets : null, mineOf = l => l.ms.some(m => m.id === curId());
  const isOpen = l => l.k === openK && (l.ms.length > 1 || !!kp()), openUp = k => { openK = k; kb = ''; const l = lines.find(x => x.k === k), P = kp(); if (l && P) { const id = pickOf(l).id; P.load(id).then(v => { if (!pop || openK !== k) return; if (l.ms.length < 2 && !mineOf(l) && (!v.can || v.rows.length < 2)) return take(id); draw(); }); } draw(); const r = pop.querySelector('.km-row.act'); r && r.scrollIntoView({ block: 'nearest' }); };
  const shelfOpen = () => pop && (pop.querySelector('.km-old') || {}).open;
  function shelf() {
    const a = (typeof S !== 'undefined' && S.state && S.state.archived) || [], w = find.trim().toLowerCase(), hit = a.filter(x => !w || JSON.stringify(x).toLowerCase().includes(w));
    return hit.length && !document.body.classList.contains('magic') ? `<details class="km-old"${shelfOpen() ? ' open' : ''}><summary>Archived (${hit.length})</summary>${hit.map(x => `<div class="km-a"><span>${esc(x.name)}<small>${KSSize.saidGb(x.gb)}, since ${esc(x.date.slice(0, 10))}</small></span><button type="button" data-back="${esc(x.line)}">Bring back</button></div>`).join('')}</details>` : '';
  }
  async function move(path, line, b) {
    b.disabled = true; b.textContent = path === 'archive' ? 'Archiving\u2026' : 'Bringing it back\u2026'; let r;
    try { r = await (await fetch('/api/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ line }) })).json(); } catch (e) { r = { ok: false, error: 'KryoSuite did not answer. Nothing was changed.' }; }
    if (r.ok) toast(path === 'archive' ? r.name + ' is archived. \u201CBring back\u201D is at the end of the list.' : r.name + ' is back.', 6000); else toast(r.error, 8000); draw();
  }
  function facts(id) { const l = lines.find(x => x.k === act), c = pop.querySelector('.km-card'); c.hidden = !l; if (!l) return; const m = l.ms.find(m => m.id === id) || pickOf(l), s = pop.querySelector('.km-row.act .km-s'); c.innerHTML = card(m) + '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px">' + (m.engine ? (window.KSModelPage ? `<button type="button" class="km-put" data-page="${esc(m.id)}" title="This model has an engine of its own. Here are the settings it starts with">Change settings</button>` : '') : window.KSTune && m.cards && m.section !== 'Game' ? `<button type="button" class="km-put" data-fast="${esc(m.id)}" title="Tries on this PC which settings and which drafter finish an answer soonest">Make it faster</button>` : '') + (window.KSLabels ? KSLabels.button(m.name || m.label) : '') + (canShelve(l) ? `<button type="button" class="km-put" data-put="${esc(l.k)}">${l.ms.length > 1 ? 'Archive this model with all its ' + l.ms.length + ' versions' : 'Archive this model'}</button>` : '') + '</div>'; if (s) s.textContent = pace(m); }
  function place() {
    const s = q('#model'); if (!pop || !s) return; const r = s.getBoundingClientRect(), wide = innerWidth > 920 ? 870 : 540;
    pop.style.left = Math.max(8, Math.min(r.left, innerWidth - wide - 8)) + 'px'; const top = innerWidth > 920 ? r.bottom + 6 : Math.max(8, Math.min(r.bottom + 6, innerHeight - 460)), high = Math.max(220, innerHeight - top - 14); pop.style.top = top + 'px'; pop.style.maxHeight = high + 'px'; pop.style.setProperty('--km-h', high + 'px');          // narrow: list and facts stand one above the other, each with its own share
  }
  function open() {
    if (pop) return shut(); openK = kb = ''; if (window.KSPresets) KSPresets.forget(); find = ''; lines = []; const c = all().find(m => m.id === curId()); act = c ? c.line || c.id : '';
    pop = document.createElement('div'); pop.id = 'kmodels'; pop.innerHTML = '<div class="km-list" role="listbox" aria-label="Models"><input type="search" placeholder="Find a model" aria-label="Find a model"><div data-p="coming"></div><div class="km-in"></div></div><div class="km-card" aria-live="polite"></div>';
    document.body.appendChild(pop); place(); draw(); const a = pop.querySelector('.km-row.act'); a && a.scrollIntoView({ block: 'nearest' });
    const i = pop.querySelector('input'); i.focus(); i.oninput = () => { find = i.value; act = ''; draw(); };
    pop.addEventListener('keydown', e => {
      const n = lines.findIndex(l => l.k === act), l = lines[n]; e.stopPropagation(); if (e.key === 'Enter' && !all().length && pop.querySelector('[data-first-model]')) { e.preventDefault(); return pop.querySelector('[data-first-model]').click(); } if (e.target.dataset.pn) { if (e.key === 'Enter') pop.querySelector('[data-pd=' + e.target.dataset.pn + '-go]').click(); else if (e.key === 'Escape') pop.querySelector('[data-pd=cancel]').click(); else return; return e.preventDefault(); }
      const chain = l && isOpen(l) && kp() ? [...pop.querySelectorAll('.km-row.act .kp button:not(:disabled)')] : [], keyOf = b => b.dataset.pu ? `[data-pu="${b.dataset.pu}"]` : `[data-pd="${b.dataset.pd}"]` + (b.dataset.id ? `[data-id="${b.dataset.id}"]` : '');
      if (chain.length && !find && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { const i = kb ? chain.findIndex(b => b.matches(kb)) : -1, j = i + (e.key === 'ArrowDown' ? 1 : -1); if (i >= 0 || e.key === 'ArrowDown') { if (j >= -1 && j < chain.length) { chain.forEach(b => b.classList.remove('kb')); kb = j < 0 ? '' : keyOf(chain[j]); if (j >= 0) { chain[j].classList.add('kb'); chain[j].scrollIntoView({ block: 'nearest' }); } return e.preventDefault(); } kb = ''; } }
      if (kb && e.key === 'Enter') { const b = pop.querySelector('.km-row.act ' + kb); if (b) { b.click(); return e.preventDefault(); } }        // Esc stops an answer elsewhere, not from in here
      const go = d => { act = (lines[Math.max(0, Math.min(lines.length - 1, n + d))] || {}).k || ''; draw(); const r = pop.querySelector('.km-row.act'); r && r.scrollIntoView({ block: 'nearest' }); };
      if (e.key === 'ArrowDown') go(1); else if (e.key === 'ArrowUp') go(-1);
      else if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && l && (l.ms.length > 1 || kp()) && !isOpen(l)) openUp(l.k);
      else if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && l && l.ms.length > 1 && !find) { const at = l.ms.indexOf(pickOf(l)); const to = l.ms[(at + (e.key === 'ArrowRight' ? 1 : l.ms.length - 1)) % l.ms.length].id; draw(); const x = lines.find(y => y.k === act); x.at = to; mark(x); }
      else if (e.key === 'Enter') { if (l && (l.ms.length > 1 || kp()) && !isOpen(l)) openUp(l.k); else if (l) take(pickOf(l).id); } else if (e.key === 'Escape' || e.key === 'Tab') shut(true); else return;
      e.preventDefault();
    });
    let mx = -1, my = -1;       // the list being drawn again under a mouse that lies still is not a choice
    pop.addEventListener('mousemove', e => { if (e.clientX === mx && e.clientY === my) return; mx = e.clientX; my = e.clientY; const r = e.target.closest('.km-row'); if (!r) return; if (r.dataset.k !== act) { act = r.dataset.k; pop.querySelectorAll('.km-row').forEach(x => { x.classList.toggle('act', x === r); x.setAttribute('aria-selected', x === r); }); } const b = e.target.closest('button'); facts(b && b.dataset.id); });
    pop.addEventListener('click', e => { const an = e.target.closest('[data-anew]'); if (an) return void anew(an); if (e.target.closest('.km-held')) return; const mv = e.target.closest('[data-back],[data-put]'); if (mv) return void move(mv.dataset.back ? 'bring-back' : 'archive', mv.dataset.back || mv.dataset.put, mv); const ff = e.target.closest('[data-fast]'); if (ff) { shut(); return void KSTune.show(ff.dataset.fast); } const pg = e.target.closest('.km-card [data-page]'); if (pg) { shut(); return void KSModelPage.open(pg.dataset.page); } if (e.target.closest('.km-old')) return; const b = e.target.closest('button'), r = e.target.closest('.km-row'); if (b && r && b.closest('.kp')) { const l = lines.find(l => l.k === r.dataset.k); act = l.k; return void kp().press(b, pickOf(l).id, take); } if (e.target.closest('.kp')) return; if (b) take(b.dataset.id); else if (r) { const l = lines.find(l => l.k === r.dataset.k); act = l.k; if (l.ms.length > 1 || kp()) openUp(isOpen(l) ? '' : l.k); else take(pickOf(l).id); } });
  }
  const canShelve = l => !l.ms.some(m => m.section === 'Game' || m.engine || m.status === 'loaded' || m.status === 'loading' || m.id === S.state.settings.default_model);
  function mark(l) { pop.querySelectorAll('.km-row.act button').forEach(b => { b.classList.toggle('on', b.dataset.id === l.at); b.classList.toggle('kb', b.dataset.id === l.at); }); facts(l.at); }
  function shut(focus) { if (!pop) return; pop.remove(); pop = null; if (focus) q('#model').focus(); }
  function take(id) {
    const s = q('#model'), m = all().find(x => x.id === id); shut(true); if (!s || !m) return; keep(m.line || m.id, id);
    if (s.value !== id) { s.value = id; s.dispatchEvent(new Event('change', { bubbles: true })); }
  }
  // the list as it looks when it is open, for the picture in Help: at most five models, the chosen one among them. Nothing in it can be clicked.
  function look() {
    const by = new Map(); for (const m of all()) { const k = m.line || m.id; by.has(k) ? by.get(k).push(m) : by.set(k, [m]); }
    const hs = heads([...by.values()].map(l => l[0])), ls = [...by.values()].sort((a, b) => hs.indexOf(fam(a[0])) - hs.indexOf(fam(b[0]))), i = Math.max(0, ls.findIndex(l => l.some(m => m.id === curId()))), from = Math.max(0, Math.min(i - 1, ls.length - 5)), some = ls.slice(from, from + 5), w = document.createElement('div'); w.className = 'hp-models'; let was = null;
    w.innerHTML = some.map(l => { const s = fam(l[0]), p = l.find(m => m.id === curId()) || l[0], g = s !== was ? `<div class="g">${esc(s)}</div>` : ''; was = s; return g + `<div class="m${l.some(m => m.id === curId()) ? ' on' : ''}"><span>${esc(pace(p))}</span><b>${esc(l[0].name || l[0].label)}</b>${l.length > 1 ? '<p>' + l.map(m => `<i${m.id === p.id ? ' class="on"' : ''}>${esc(m.choice)}</i>`).join('') + '</p>' : ''}</div>`; }).join('') + (ls.length > some.length ? `<div class="g">and ${ls.length - some.length} more</div>` : ''); return w;
  }
  const sel = q('#model'); if (!sel) return;
  sel.addEventListener('mousedown', e => { if (e.button) return; e.preventDefault(); sel.focus(); open(); });
  sel.addEventListener('keydown', e => { if ([' ', 'Enter', 'ArrowDown', 'ArrowUp', 'F4'].includes(e.key)) { e.preventDefault(); e.stopPropagation(); open(); } });
  document.addEventListener('mousedown', e => { if (pop && !e.target.closest('#kmodels') && e.target !== sel) shut(); }, true);
  // the box is often too narrow for the whole name: resting on it shows all of it, and what the model is best at
  const whole = () => { const m = all().find(x => x.id === sel.value); sel.title = m ? 'Model: ' + (m.label || m.id) + (m.best ? '\nBest at: ' + m.best : '') + '\nClick to see all models and compare them.' : 'Model (brain) for this chat'; };
  ['pointerenter', 'focus', 'change'].forEach(e => sel.addEventListener(e, whole));
  document.addEventListener('keydown', e => { if (pop && e.key === 'Escape' && !pop.contains(e.target)) { e.preventDefault(); e.stopPropagation(); shut(true); } }, true);          // also when something else took the keyboard while the list was opening
  addEventListener('resize', place);
  new MutationObserver(() => { if (pop) draw(); }).observe(sel, { childList: true });
  window.ksModels = { open, shut, fresh: () => draw(), look };
})();
