// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* KryoSuite "next" layer (swarm build). Runs on top of app.js (same page, same functions), adds:
   - Model list: one click opens a grouped, searchable, keyboard list (the native #model select stays for app.js)
   - View menu (pick-and-mix, Ctrl+Shift+A): presets Everyday / Power user / Everything, a checklist of pieces;
     unticked pieces MOVE into the "..." menu (same nodes, same handlers) and move back when ticked
   - Top bar grouped: [brand] [this chat] [PC] [view | theme | settings], status row below
   - Engine room tab: cards (memory + load, live graphs), loaded models, KV cache + context, model settings,
     thinking profile, per-program GPU memory, and a live trace of every step
   - A trace line under each answer: read / cached / written tokens, speed, time, tools, thinking */
(() => {
  const qs = s => document.querySelector(s), esc2 = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const get = async p => { const r = await fetch(p, { cache: 'no-store' }); if (!r.ok) throw new Error(p + ' ' + r.status); return r.json(); };
  const post = async (p, b) => { const r = await fetch(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) }); const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || ('error ' + r.status)); return j; };
  const cur = () => (typeof S !== 'undefined' && S.chat) ? S.chat : null;
  const devName = d => { const i = (hwInfo().devices || {})[d] || String(d).replace(/^CUDA/, ''), n = cardNames(); return !/^\d+$/.test(i) || !Object.keys(n).length && !hwInfo().names ? String(d) : n[i] || 'graphics card ' + (+i + 1) + ' (not in this PC)'; };  // cardNames, hwInfo: app.js
  const gb = KSSize.num;

  const isMagic = () => { try { return localStorage.getItem('ks-look') === 'magic' || document.body.classList.contains('magic'); } catch (e) { return false; } };

  /* ---------- Top bar groups: [brand] [this chat] [PC] [view | theme | settings] ---------- */
  function groupTop() {
    const top = qs('#top'); if (!top || qs('#top .ks-pc')) return;
    const mk = cls => { const d = document.createElement('div'); d.className = 'ks-g ' + cls; return d; };
    const pc = mk('ks-pc'), view = mk('ks-view'), modes = qs('#top .modes');
    if (modes) { top.insertBefore(pc, modes); ['#top .modes', '#full-btn', '#kill-btn'].forEach(s => { const el = qs(s); el && pc.appendChild(el); }); }
    const adv = qs('#adv-btn'); if (adv) { top.insertBefore(view, adv); ['#adv-btn', '#more-wrap', '#theme-btn', '#settings-btn'].forEach(s => { const el = qs(s); el && view.appendChild(el); }); }
    const pk = qs('#top .picker'); if (pk) pk.classList.add('ks-g', 'ks-chat');
  }

  /* memory each model needs, shown before you load it */
  let SIZES = {}; fetch('/api/model-sizes').then(r => r.json()).then(d => { SIZES = d || {}; }).catch(() => { });
  function sizeTag(m) {
    const z = SIZES[m.id]; if (!z) return '';
    const total = (last && last.gpus || []).reduce((a, g) => a + (+g.total || 0), 0) / 1024;
    const spill = z.ram_part || (total && z.gb > total - 1.5);
    if (z.ram >= 1) return `<span class="ml-t${spill ? ' ml-spill' : ''}" title="About ${KSSize.saidGb(z.gb)} of files. While it runs it takes about ${KSSize.saidGb(z.ram)} of the PC's normal memory, measured on this PC.">\u2248${KSSize.saidGb(z.gb)} \u00b7 ${KSSize.saidGb(z.ram)} RAM</span>`;
    return `<span class="ml-t${spill ? ' ml-spill' : ''}" title="${spill ? 'About ' + KSSize.saidGb(z.gb) + ': bigger than the graphics cards, so part of it runs from system memory (works, a bit slower)' : 'About ' + KSSize.saidGb(z.gb) + ' of graphics-card memory, plus room for what it remembers'}">≈${KSSize.saidGb(z.gb)}${spill ? ' · uses RAM too' : ''}</span>`;
  }

  /* ---------- Model list (replaces the native dropdown interaction) ---------- */
  const ML = { pop: null, q: '', act: 0, items: [] };
  const cardsOf = m => m.engine ? m.engine : String(m.device || '').split(',').filter(Boolean).map(devName).join(' + ');
  const ctxOf = n => !n ? '' : n >= 1000 ? Math.round(n / 1024) + 'K memory' : n + ' tokens';
  let stateFetched = null;
  async function models() {
    if (typeof S !== 'undefined' && S.state && S.state.models) return S.state.models;
    if (!stateFetched) try { stateFetched = (await get('/api/state')).models || []; } catch (e) { stateFetched = []; }
    return stateFetched;
  }
  function mlDraw() {
    const p = ML.pop; if (!p) return;
    const sel = qs('#model'), curId = sel ? sel.value : '', q = ML.q.trim().toLowerCase();
    const all = ML.all || [];
    const list = all.filter(m => !q || [m.label, m.id, m.group, m.about, m.uncensored ? 'uncensored' : '', cardsOf(m)].join(' ').toLowerCase().includes(q));
    ML.items = list; if (ML.act >= list.length) ML.act = Math.max(0, list.length - 1);
    const groups = [...new Set(list.map(m => m.group || 'Other'))];
    let i = 0;
    const html = groups.map(g => `<div class="ml-g">${esc2(g)}</div>` + list.filter(m => (m.group || 'Other') === g).map(m => {
      const idx = list.indexOf(m), sp = m.speed ? (m.speed_measured ? `${m.speed} tok/s` : `~${m.speed} tok/s`) : '';
      const tags = [sp && `<span class="ml-t" title="${m.speed_measured ? 'measured on this PC' : 'estimate until used a few times'}">${esc2(sp)}</span>`,
        m.uncensored && '<span class="ml-t ml-unc">uncensored</span>', cardsOf(m) && `<span class="ml-t">${esc2(cardsOf(m))}</span>`,
        m.ctx && `<span class="ml-t">${esc2(ctxOf(m.ctx))}</span>`, sizeTag(m), m.vision && '<span class="ml-t">sees pictures</span>',
        m.status === 'loaded' && '<span class="ml-t ml-on">in use</span>'].filter(Boolean).join('');
      i++;
      return `<div class="ml-row${m.id === curId ? ' cur' : ''}${idx === ML.act ? ' act' : ''}" role="option" data-i="${idx}" title="${esc2((m.about || '') + ' (' + m.id + ')')}">
        <span class="ml-chk">${m.id === curId ? '&#10003;' : ''}</span><span class="ml-main"><span class="ml-name">${esc2(m.label || m.name || m.id)}</span><span class="ml-tags">${tags}</span></span></div>`;
    }).join('')).join('') || '<div class="ml-empty">No model matches that.</div>';
    p.querySelector('.ml-list').innerHTML = html;
    const a = p.querySelector('.ml-row.act'); a && a.scrollIntoView({ block: 'nearest' });
  }
  function mlPlace() {
    const p = ML.pop, sel = qs('#model'); if (!p || !sel) return;
    const r = sel.getBoundingClientRect(), w = Math.min(500, innerWidth - 16);
    p.style.width = w + 'px'; p.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + 'px';
    p.style.top = (r.bottom + 6) + 'px'; p.style.maxHeight = Math.max(200, Math.min(640, innerHeight * 0.72, innerHeight - r.bottom - 16)) + 'px';
  }
  async function mlOpen() { fetch('/api/model-sizes').then(r => r.json()).then(d => { SIZES = d || SIZES; }).catch(() => { });
    if (ML.pop) return mlClose();
    closeView();
    ML.all = await models(); ML.q = '';
    const sel = qs('#model'); ML.act = Math.max(0, ML.all.findIndex(m => m.id === (sel && sel.value)));
    const p = ML.pop = document.createElement('div'); p.id = 'ml-pop'; p.setAttribute('role', 'listbox');
    p.innerHTML = '<input class="ml-q" type="search" placeholder="Find a model (name, card, uncensored...)" aria-label="Find a model"><div class="ml-list"></div>';
    document.body.appendChild(p); mlPlace(); mlDraw();
    const inp = p.querySelector('.ml-q'); inp.focus();
    inp.addEventListener('input', () => { ML.q = inp.value; ML.act = 0; mlDraw(); });
    p.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { ML.act = Math.min(ML.act + 1, ML.items.length - 1); mlDraw(); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { ML.act = Math.max(ML.act - 1, 0); mlDraw(); e.preventDefault(); }
      else if (e.key === 'PageDown') { ML.act = Math.min(ML.act + 8, ML.items.length - 1); mlDraw(); e.preventDefault(); }
      else if (e.key === 'PageUp') { ML.act = Math.max(ML.act - 8, 0); mlDraw(); e.preventDefault(); }
      else if (e.key === 'Enter') { e.preventDefault(); ML.items[ML.act] && mlPick(ML.items[ML.act].id); }
      else if (e.key === 'Escape' || e.key === 'Tab') { e.preventDefault(); mlClose(true); }
      e.stopPropagation();  // keep app.js's Esc (stop the answer) and shortcuts out of the list
    });
    p.addEventListener('mousemove', e => { const r = e.target.closest('.ml-row'); if (r && +r.dataset.i !== ML.act) { ML.act = +r.dataset.i; p.querySelectorAll('.ml-row.act').forEach(x => x.classList.remove('act')); r.classList.add('act'); } });
    p.addEventListener('click', e => { const r = e.target.closest('.ml-row'); if (r) mlPick(ML.items[+r.dataset.i].id); });
    qs('#model').classList.add('open');
  }
  function mlClose(focus) { if (!ML.pop) return; ML.pop.remove(); ML.pop = null; const s = qs('#model'); if (s) { s.classList.remove('open'); if (focus) s.focus(); } }
  function mlPick(id) {
    const sel = qs('#model'); mlClose(true); if (!sel || !id) return;
    if (![...sel.options].some(o => o.value === id)) return;
    if (sel.value !== id) { sel.value = id; sel.dispatchEvent(new Event('change', { bubbles: true })); }
  }
  function initModelList() {
    const sel = qs('#model'); if (!sel) return;
    sel.addEventListener('mousedown', e => { if (e.button !== 0) return; e.preventDefault(); sel.focus(); mlOpen(); });
    sel.addEventListener('keydown', e => { if ([' ', 'Enter', 'ArrowDown', 'ArrowUp', 'F4'].includes(e.key)) { e.preventDefault(); e.stopPropagation(); mlOpen(); } });
    document.addEventListener('mousedown', e => { if (ML.pop && !e.target.closest('#ml-pop') && e.target !== sel) mlClose(); }, true);
    addEventListener('resize', () => mlPlace());
    // the closed select shows just the short name (the list has the details); hover title keeps the long text
    const shorten = () => {
      const ms = (typeof S !== 'undefined' && S.state && S.state.models) || stateFetched || [];
      [...sel.options].forEach(o => { const m = ms.find(x => x.id === o.value); if (!m) return; const t = (m.label || m.name || m.id); if (o.textContent !== t) o.textContent = t; });
    };
    // app.js rebuilds the options (fillModels) whenever /api/state changes: re-shorten and keep an open list in step
    new MutationObserver(async () => { shorten(); if (ML.pop) { ML.all = await models(); mlDraw(); } }).observe(sel, { childList: true });
    shorten();
  }

  /* ---------- View menu (pick-and-mix) ---------- */
  const PIECES = [
    { k: 'engine', label: 'Engine room tab', sel: ['#tabs [data-tab="engine"]'], sec: 'info' },
    { k: 'trace', label: 'Trace line under answers', cls: 'v-notrace' },
    { k: 'steps', label: 'Steps under answers', cls: 'v-nosteps' },
    { k: 'status', label: 'Status row (what it is doing)', sel: ['#plain-status'], sec: 'info' },
    { k: 'meters', label: 'Card meters (memory bars)', sel: ['#stats'], sec: 'info' },
    { k: 'harness', label: 'Harness picker', sel: ['#harness', '.hd-harness'], sec: 'chat' },
    { k: 'kind', label: 'Method picker (Chat / Workflow / Plan)', sel: ['#kind', '.hd-kind'], sec: 'chat' },
    { k: 'thinking', label: 'Thinking picker', sel: ['#thinking'], sec: 'chat' },
    { k: 'tools', label: 'Tool row (Studio, Files, ...)', sel: ['#center .chat-tools > label'], sec: 'chat' },
    { k: 'compare', label: 'Compare / Export', sel: ['#compare-btn', '#export-btn'], sec: 'chat' },
    { k: 'modes', label: (window.KS_OFF || []).includes('game') ? 'Priority: AI / Shared' : 'Priority: AI / Shared / Sidekick', sel: ['#top .modes'], sec: 'pc' },
    { k: 'kill', label: 'Kill button', sel: ['#kill-btn'], sec: 'pc' },
  ];
  const ALL = PIECES.map(p => p.k);
  const PRESETS = {
    everyday: { label: 'Everyday', on: ['status', 'thinking', 'tools', 'kill', 'steps'] },
    power: { label: 'Power user', on: ['status', 'meters', 'harness', 'kind', 'thinking', 'tools', 'compare', 'modes', 'kill', 'trace', 'steps'] },
    everything: { label: 'Everything', on: ALL },
  };
  const nodes = {}, holders = new Map();   // piece -> [real elements]; element -> placeholder comment at its home spot
  let V = { preset: 'everything', off: [], perChat: false, chats: {} }, viewChat = null;
  function loadV() { try { const s = JSON.parse(localStorage.getItem('ks-view') || 'null'); if (s && typeof s === 'object') V = Object.assign(V, s); } catch (e) { } V.off = V.off || []; V.chats = V.chats || {}; }
  function saveV() {
    const ks = Object.keys(V.chats); if (ks.length > 300) ks.slice(0, ks.length - 300).forEach(k => delete V.chats[k]);
    try { localStorage.setItem('ks-view', JSON.stringify(V)); } catch (e) { }
  }
  const offFor = preset => preset && PRESETS[preset] ? ALL.filter(k => !PRESETS[preset].on.includes(k)) : null;
  const matchPreset = off => Object.keys(PRESETS).find(p => { const o = offFor(p); return o.length === off.length && o.every(k => off.includes(k)); }) || 'custom';
  function activeView() {   // {preset, off} for the current chat (or the global one)
    const c = cur();
    if (V.perChat && c && V.chats[c.id]) return V.chats[c.id];
    return { preset: V.preset, off: V.off };
  }
  function moveOut(el, sec) {
    if (holders.has(el)) return;
    const ph = document.createComment('ks-view home'); el.parentNode.insertBefore(ph, el); holders.set(el, ph);
    qs(`#more-pop [data-sec="${sec}"] .mp-body`).appendChild(el);
  }
  function moveHome(el) { const ph = holders.get(el); if (!ph) return; if (ph.parentNode) ph.parentNode.replaceChild(el, ph); holders.delete(el); }
  function applyView() {
    const v = activeView(), off = v.off || [];
    PIECES.forEach(p => {
      const hide = off.includes(p.k);
      if (p.cls) { document.body.classList.toggle(p.cls, hide); return; }
      if (p.k === 'engine' && hide && qs('#tab-engine.on') && typeof openTab === 'function') openTab('preview');
      (nodes[p.k] || []).forEach(el => hide ? moveOut(el, p.sec) : moveHome(el));
    });
    const pop = qs('#more-pop');
    pop.querySelectorAll('.mp-sec').forEach(s => s.hidden = !s.querySelector('.mp-body').children.length);
    const any = holders.size > 0;
    qs('#more-wrap').style.display = any ? '' : 'none'; if (!any) pop.classList.add('hidden');
    qs('#more-btn').title = any ? 'The pieces you hid in View (still all here)' : 'More controls';
    if (window.fitTabs) fitTabs();
    drawView();
  }
  function setView(preset, off) {
    const c = cur(), v = { preset: preset === 'custom' ? matchPreset(off) : preset, off: preset === 'custom' ? off : offFor(preset) };
    if (V.perChat && c) V.chats[c.id] = v; else { V.preset = v.preset; V.off = v.off; }
    saveV(); applyView();
  }
  function drawView() {
    const p = qs('#view-pop'); if (!p) return;
    const v = activeView(), off = v.off || [], pre = matchPreset(off);
    p.querySelectorAll('[data-preset]').forEach(b => b.classList.toggle('on', b.dataset.preset === pre));
    p.querySelector('.vp-custom').hidden = pre !== 'custom';
    p.querySelectorAll('input[data-piece]').forEach(i => i.checked = !off.includes(i.dataset.piece));
    p.querySelector('#vp-perchat').checked = !!V.perChat;
    const c = cur(); p.querySelector('.vp-scope').textContent = V.perChat ? (c ? 'Changes apply to this chat only.' : 'Open a chat to keep a view for it.') : 'Changes apply to every chat.';
  }
  function buildView() {
    const p = document.createElement('div'); p.id = 'view-pop'; p.className = 'hidden'; p.setAttribute('role', 'dialog'); p.setAttribute('aria-label', 'View');
    p.innerHTML = `<button class="vp-magic primary">Open Magic</button><div class="vp-msg" hidden></div><div class="vp-h">View <span class="vp-custom" hidden>Custom</span></div>
      <div class="vp-presets">${Object.entries(PRESETS).map(([k, x]) => `<button data-preset="${k}">${esc2(x.label)}</button>`).join('')}</div>
      <div class="vp-list">${PIECES.map(x => `<label><input type="checkbox" data-piece="${x.k}"> ${esc2(x.label)}</label>`).join('')}</div>
      <div class="vp-note">Unticked pieces wait in the &#8943; menu, nothing is lost.</div>
      <label class="vp-pc"><input type="checkbox" id="vp-perchat"> Remember view per chat</label><div class="vp-scope"></div>
`;
    document.body.appendChild(p);
    p.addEventListener('click', e => {
      const b = e.target.closest('[data-preset]'); if (b) return setView(b.dataset.preset);
      if (e.target.closest('.vp-magic')) {
        try { localStorage.setItem('ks-look', 'magic'); } catch (x) { }
        if (window.KSMagic && typeof KSMagic.enter === 'function') { closeView(); KSMagic.enter(); }
        else { const m = p.querySelector('.vp-msg'); m.hidden = false; m.textContent = 'Magic isn\u2019t loaded on this page yet. It opens next time.'; }
      }
    });
    p.addEventListener('change', e => {
      const i = e.target;
      if (i.dataset.piece) { const off = PIECES.map(x => x.k).filter(k => !p.querySelector(`input[data-piece="${k}"]`).checked); setView('custom', off); }
      else if (i.id === 'vp-perchat') {
        V.perChat = i.checked; const c = cur();
        if (V.perChat && c && !V.chats[c.id]) V.chats[c.id] = { preset: V.preset, off: V.off.slice() };
        saveV(); applyView();
      }
    });
    p.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeView(true); } });
  }
  function openView() {
    if (isMagic()) return;
    mlClose(); const p = qs('#view-pop'), b = qs('#adv-btn'); drawView(); p.classList.remove('hidden'); b.classList.add('on');
    const r = b.getBoundingClientRect(); p.style.top = (r.bottom + 6) + 'px'; p.style.right = Math.max(8, innerWidth - r.right) + 'px';
    p.style.maxHeight = (innerHeight - r.bottom - 16) + 'px';
    const f = p.querySelector('[data-preset].on') || p.querySelector('[data-preset]'); f && f.focus();
  }
  function closeView(focus) { const p = qs('#view-pop'); if (!p || p.classList.contains('hidden')) return; p.classList.add('hidden'); qs('#adv-btn').classList.remove('on'); if (focus) qs('#adv-btn').focus(); }
  function initView() {
    document.body.classList.add('adv');   // diagnostics machinery on; pieces are shown/hidden by the View menu
    try { localStorage.removeItem('ks-adv'); } catch (e) { }
    PIECES.forEach(p => { if (p.sel) nodes[p.k] = p.sel.flatMap(s => [...document.querySelectorAll(s)]); });
    const pop = qs('#more-pop');
    pop.innerHTML = [['chat', 'This chat'], ['pc', 'PC'], ['info', 'Info']].map(([k, h]) => `<div class="mp-sec" data-sec="${k}" hidden><div class="mp-h">${h}</div><div class="mp-body"></div></div>`).join('');
    const adv = qs('#adv-btn'); adv.textContent = 'View'; adv.title = 'View: open Magic, or choose which pieces show (Ctrl+Shift+A)'; adv.setAttribute('aria-haspopup', 'dialog');
    buildView(); loadV(); viewChat = (cur() || {}).id || null; applyView();
    adv.onclick = e => { e.stopPropagation(); qs('#view-pop').classList.contains('hidden') ? openView() : closeView(); };
    qs('#more-btn').onclick = e => { e.stopPropagation(); closeView(); pop.classList.toggle('hidden'); };
    pop.addEventListener('click', e => { if (e.target.closest('[data-tab]')) pop.classList.add('hidden'); });
    document.addEventListener('click', e => {
      if (!e.target.closest('#more-wrap')) pop.classList.add('hidden');
      if (!e.target.closest('#view-pop') && !e.target.closest('#adv-btn')) closeView();
    });
    document.addEventListener('keydown', e => {
      if (e.ctrlKey && e.shiftKey && (e.key === 'A' || e.key === 'a') && !isMagic()) { e.preventDefault(); qs('#view-pop').classList.contains('hidden') ? openView() : closeView(true); }
    });
    if (typeof tabLeaves === 'function') { tabLeaves('#view-pop', '#adv-btn', () => closeView()); tabLeaves('#more-pop', '#more-btn', () => pop.classList.add('hidden')); }
    // per-chat views follow the open chat
    setInterval(() => { const id = (cur() || {}).id || null; if (id !== viewChat) { viewChat = id; if (V.perChat) applyView(); else drawView(); } }, 700);
  }

  /* ---------- Preview is always the default side tab ---------- */
  function previewFirst() {
    if (qs('#tab-engine.on') && typeof openTab === 'function') openTab('preview');
    if (!qs('#tabs button.on') && !qs('.tab.on') && typeof openTab === 'function') openTab('preview');
  }

  /* ---------- Engine room ---------- */
  const hist = {};            // card index -> [{u, m}] last 90 samples
  let iniText = '', iniAt = 0, profiles = {}, profAt = 0, users = null, usersAt = 0, last = null;
  function iniSection(id) {
    const out = {}; let sec = null;
    iniText.split(/\r?\n/).forEach(l => { const m = l.match(/^\s*\[([^\]]+)\]/); if (m) { sec = m[1]; return; } if (sec !== '*' && sec !== id) return; const kv = l.match(/^\s*([\w.-]+)\s*=\s*(.*?)\s*$/); if (kv && !l.trim().startsWith('#')) out[kv[1]] = kv[2].replace(/(^|\s+);.*$/, ''); });
    return out;
  }
  function spark(cv, arr, key, max) {
    const dpr = window.devicePixelRatio || 1, w = cv.clientWidth * dpr, h = cv.clientHeight * dpr; if (!w) return; cv.width = w; cv.height = h;
    const g = cv.getContext('2d'); g.clearRect(0, 0, w, h); if (arr.length < 2) return;
    const css = getComputedStyle(document.body), col = key === 'u' ? css.getPropertyValue('--accent') : css.getPropertyValue('--accent2');
    g.strokeStyle = col.trim() || '#7cc4ff'; g.lineWidth = 1.5 * dpr; g.beginPath();
    arr.forEach((p, i) => { const x = i / (arr.length - 1) * w, y = h - (p[key] / max) * (h - 2) - 1; i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke();
  }
  const barCls = p => p > 92 ? 'bad' : p > 80 ? 'warn' : '';
  async function refresh(force) {
    const vis = !!qs('#tab-engine.on') && document.body.classList.contains('adv');
    const seen = !force && typeof S !== 'undefined' && S.lastStatus;  // app.js already asks every 2 s: use its answer, don't ask twice
    let st; if (seen && (document.hidden || Date.now() - seen._at < 2600)) st = seen; else try { st = await get('/api/status'); } catch (e) { return; }
    laterBadge(+((st || {}).later) || 0);
    (st.gpus || []).forEach(g => { const a = hist[g.index] = hist[g.index] || []; a.push({ u: +g.util || 0, m: +g.used || 0 }); if (a.length > 90) a.shift(); });
    if (st.ram) { const a = hist.ram = hist.ram || []; a.push({ u: 0, m: st.ram.used }); if (a.length > 90) a.shift(); }
    last = st; if (!vis && !force) return;
    const now = Date.now();
    try { if (now - iniAt > 30000) { iniText = (await get('/api/models-ini')).text || ''; iniAt = now; } } catch (e) { }
    try { if (now - profAt > 60000) { (await get('/api/model-profiles')).models.forEach(m => profiles[m.id] = m); profAt = now; } } catch (e) { }
    try { if (now - usersAt > 15000) { users = await post('/api/gpu-users'); usersAt = now; } } catch (e) { }
    const chat = cur(); let ctx = null;
    try { ctx = await get('/api/ctx' + (chat ? '?chat=' + encodeURIComponent(chat.id) : '')); } catch (e) { }
    render(st, ctx, chat);
  }
  function render(st, ctx, chat) {
    const el = qs('#eng'); if (!el) return;
    const cards = (st.gpus || []).map(g => {
      const p = Math.round(100 * (+g.used) / (+g.total || 1));
      return `<div class="ecard"><h4>${esc2(cardShort(g))} <span class="dim">· card ${esc2(g.index)}</span></h4>
        <div class="row2"><span>Memory</span><b>${gb(g.used)} / ${gb(g.total)} GB</b></div><div class="bar"><i class="${barCls(p)}" style="width:${p}%"></i></div>
        <div class="row2"><span>Working</span><b>${esc2(g.util)}%</b></div><canvas data-spark="${esc2(g.index)}" data-k="u"></canvas>
        <div class="row2 dim"><span>memory, last 3 min</span></div><canvas data-spark="${esc2(g.index)}" data-k="m" data-max="${esc2(g.total)}"></canvas></div>`;
    }).join('');
    const ram = st.ram ? (p => `<div class="ecard"><h4>RAM <span class="dim">· normal memory</span></h4>
        <div class="row2"><span>Memory</span><b>${gb(st.ram.used)} / ${gb(st.ram.total)} GB</b></div><div class="bar"><i class="${barCls(p)}" style="width:${p}%"></i></div>
        <div class="row2 dim"><span>memory, last 3 min</span></div><canvas data-spark="ram" data-k="m" data-max="${esc2(st.ram.total)}"></canvas></div>`)(Math.round(100 * st.ram.used / st.ram.total)) : '';
    const loaded = (st.models || []).filter(m => m.status === 'loaded' || m.status === 'loading');
    const mods = loaded.map(m => {
      const sec = m.engine ? {} : iniSection(m.id), pr = profiles[m.id] || {};
      const kvk = sec['cache-type-k'] || sec['ctk'] || 'f16', kvv = sec['cache-type-v'] || sec['ctv'] || 'f16';
      const rows = [['Engine', m.engine || 'llama.cpp router'], ['Cards', (m.cards || []).map(devName).join(' + ') || m.device], ...(m.where ? [['Why there', m.where]] : []), ['Memory window', (m.ctx || 0).toLocaleString() + ' tokens'],
        ['KV cache', m.engine ? 'set by its engine' : `${kvk} keys / ${kvv} values`], ['Flash attention', sec['flash-attn'] || sec['fa'] || (m.engine ? '-' : 'auto')], ['Batch', [sec['batch-size'] || sec['b'], sec['ubatch-size'] || sec['ub']].filter(Boolean).join(' / ') || 'default'],
        ['Drafter', sec['model-draft'] || sec['md'] ? 'second model' : (sec['spec-type'] || 'none')], ['Fit target', sec['fit-target'] ? sec['fit-target'] + ' MB kept free' : '-'],
        ['Thinking', pr.thinking ? `${pr.thinking}${pr.levels && pr.levels.length ? ' (' + pr.levels.join(', ') + ')' : ''}` : '-'], ['Write speed', m.speed ? m.speed + ' tok/s' + (m.speed_measured ? ' measured' : ' est.') : '-']];
      return `<div class="ecard"><h4>${esc2(m.label || m.id)} <span class="dim">· ${esc2(m.status)}</span></h4><div class="kv">${rows.map(r => `<span>${esc2(r[0])}</span><span>${esc2(r[1])}</span>`).join('')}</div></div>`;
    }).join('') || (() => {  // fix: say WHY nothing is loaded (picture jobs swap the AI model out and back)
      const jobs = st.jobs || [], now = Date.now() / 1000;
      const pic = jobs.find(j => /image|picture|video/.test(j.tool || j.kind || '') && j.state !== 'done' && j.state !== 'error');
      const recent = jobs.find(j => /image|picture|video/.test(j.tool || j.kind || '') && j.ended && now - j.ended < 180);
      const msg = pic ? 'The AI model stepped aside so the picture maker can use the graphics card. It comes back by itself for the reply.'
        : (recent || st.generating) ? 'The AI model is coming back after the picture.'
        : 'Nothing loaded right now - the first message loads the model.';
      return '<div class="ecard"><h4>Models</h4><span class="dim">' + msg + '</span></div>';
    })();
    let ctxHtml = '';
    if (ctx && ctx.ctx) {
      const p = Math.round(100 * ctx.used / ctx.ctx);
      ctxHtml = `<div class="ecard"><h4>This chat's memory (KV cache)</h4><div class="row2"><span>Used</span><b>${(ctx.used || 0).toLocaleString()} / ${ctx.ctx.toLocaleString()} tokens</b></div>
        <div class="bar"><i class="${barCls(p)}" style="width:${p}%"></i></div>
        <div class="kv"><span>Tidies up at</span><span>${esc2(ctx.auto_pct)}% full</span><span>Stage</span><span>${esc2(ctx.stage)}</span><span>Summary so far</span><span>${(ctx.summary_chars || 0).toLocaleString()} characters (messages 1-${esc2(ctx.summarised_upto || 0)})</span><span>Model</span><span>${esc2(modelName(ctx.model || ''))}</span></div></div>`;
    }
    let procHtml = '';
    if (users && users.procs) {
      const open = !!qs('#eng .cl-more[open]');
      procHtml = `<div class="ecard"><h4>Who is using the cards</h4>${cardList(users)}${cardDetails(users).replace('<details', open ? '<details open' : '<details')}</div>`;
    }
    const pcHtml = `<div class="ecard"><h4>PC</h4><div class="chips"><span class="chip">Priority: ${esc2(PRIO[st.mode] || '-')}</span><span class="chip">${st.generating ? 'Writing an answer' : 'Resting'}</span><span class="chip">Health: ${esc2((st.health || {}).label || '-')}</span>${st.engine_lock ? '<span class="chip">Engine locked for a test</span>' : ''}${(st.jobs || []).length ? `<span class="chip">${st.jobs.length} job(s)</span>` : ''}</div></div>`;
    if (el.querySelector('summary:active')) return; const had = el.contains(document.activeElement) && document.activeElement.matches('.cl-more summary');
    const keepTrace = el.querySelector('.trace-list') ? el.querySelector('.trace-list').innerHTML : '';
    el.innerHTML = pcHtml + cards + ram + ctxHtml + mods + procHtml + `<div class="ecard"><h4>Live trace <span class="dim">· every step, newest first</span></h4><div class="trace-list">${keepTrace || '<div class="dim">Steps show here while the AI works.</div>'}</div></div>`;
    if (had) { const s = el.querySelector('.cl-more summary'); if (s) s.focus({ preventScroll: true }); }
    el.querySelectorAll('canvas[data-spark]').forEach(cv => spark(cv, hist[cv.dataset.spark] || [], cv.dataset.k, cv.dataset.k === 'u' ? 100 : (+cv.dataset.max || 1)));
    if (window.KSHeart) { const pc = el.querySelector('.ecard'); const hc = KSHeart(); if (hc) (pc ? pc.after(hc) : el.prepend(hc)); }  // How it's going, right under PC
  }

  /* ---------- live trace + per-answer trace line ---------- */
  const turn = { t0: 0, think: 0, tools: 0, toolNames: [], usage: null, speed: null };
  function traceLine(cls, text) {
    const list = qs('#eng .trace-list'); if (!list) return;
    if (list.firstElementChild && list.firstElementChild.classList.contains('dim')) list.innerHTML = '';
    const d = document.createElement('div'); d.className = cls; d.textContent = new Date().toLocaleTimeString() + '  ' + text; list.prepend(d);
    while (list.children.length > 200) list.lastElementChild.remove();
  }
  function stampAnswer() {
    const msgs = document.querySelectorAll('#messages .msg.assistant'); const m = msgs[msgs.length - 1]; if (!m) return;
    let t = m.querySelector('.trace'); if (!t) { t = document.createElement('div'); t.className = 'trace'; m.insertBefore(t, m.querySelector('.acts')); }
    const u = turn.usage || {}, sp = turn.speed || {}, secs = turn.t0 ? ((Date.now() - turn.t0) / 1000).toFixed(1) : null, parts = [];
    if (u.prompt) parts.push(`read ${u.prompt.toLocaleString()} tokens` + (sp.cache_tokens ? ` (${sp.cache_tokens.toLocaleString()} reused)` : '') + (sp.full ? ', the whole chat again' : ''));
    if (u.completion) parts.push(`wrote ${u.completion.toLocaleString()}`);
    if (sp.read_tps) parts.push(`reading ${Math.round(sp.read_tps)} tok/s`);
    if (sp.write_tps) parts.push(`writing ${(+sp.write_tps).toFixed(1)} tok/s`);
    if (turn.think) parts.push(`thought ${turn.think.toLocaleString()} chars`);
    if (turn.tools) parts.push(`${turn.tools} tool step${turn.tools > 1 ? 's' : ''}`);
    if (secs) parts.push(`${secs} s`);
    if (sp.model) parts.push(modelName(sp.model));
    t.innerHTML = parts.map(p => `<span>${esc2(p)}</span>`).join('');
  }
  function listen() {
    let es; try { es = typeof ksEvents === 'function' ? ksEvents() : new EventSource('/api/events'); } catch (e) { return; }  // shares app.js's one live connection
    const mine = ev => { const c = cur(); return !ev.chat || (c && ev.chat === c.id); };
    const on = (type, fn) => es.addEventListener(type, e => { let ev; try { ev = JSON.parse(e.data); } catch (x) { return; } if (mine(ev)) fn(ev.data, ev); });
    on('chat', () => { Object.assign(turn, { t0: Date.now(), think: 0, tools: 0, toolNames: [], usage: null, speed: null }); traceLine('t-ok', 'New turn started'); });
    on('thinking', d => { if (!turn.t0) turn.t0 = Date.now(); const n = typeof d === 'string' ? d.length : 0; if (n && turn.think === 0) traceLine('t-think', 'Thinking...'); turn.think += n; });
    on('delta', () => { if (!turn.t0) turn.t0 = Date.now(); if (!turn._wrote) { turn._wrote = 1; traceLine('t-ok', 'Writing the answer'); } });
    on('tool_start', d => { turn.tools++; const n = String((d && (d.name || d.tool)) || 'tool').split('__').pop(); turn.toolNames.push(n); traceLine('t-tool', 'Tool: ' + n + ' ' + JSON.stringify((d && d.args) || {}).slice(0, 140)); });
    on('tool_building', d => traceLine('t-tool', `Writing ${String(d.tool || '').split('__').pop()} (${d.chars} chars)`));
    on('tool_end', d => traceLine(/^Error|declined|Blocked/.test((d && d.text) || '') ? 't-bad' : 't-tool', 'Tool done: ' + String((d && (d.name || '')) || '').split('__').pop() + ' ' + String((d && d.text) || '').slice(0, 120)));
    on('usage', d => { turn.usage = d; traceLine('t-ok', `Tokens: read ${d.prompt}, wrote ${d.completion}`); });
    on('speed', d => { turn.speed = d; traceLine('t-ok', `Speed: reading ${d.read_tps} tok/s, writing ${d.write_tps} tok/s (${modelName(d.model)})`); traceLine(d.full ? 't-warn' : '', `Read ${(d.prompt_tokens || 0).toLocaleString()} new tokens, ${(d.cache_tokens || 0).toLocaleString()} reused${d.full ? ': the whole chat was read again' : ''}`); });
    on('ctx', d => { if (d && d.ctx) traceLine('', `Memory: ${d.used}/${d.ctx} tokens (${d.pct}%) ${d.stage || ''}`); });
    on('model_switch', d => traceLine('t-warn', 'Switched model to ' + modelName((d && d.model) || '')));
    on('notice', d => traceLine('t-warn', 'Notice: ' + (typeof d === 'string' ? d : (d && d.text) || '')));
    on('error', d => traceLine('t-bad', 'Error: ' + String(typeof d === 'string' ? d : JSON.stringify(d)).slice(0, 200)));
    on('done', () => { traceLine('t-ok', 'Turn finished'); setTimeout(stampAnswer, 400); turn._wrote = 0; refresh(); });
  }

  function init() {
    if (!qs('#adv-btn')) return;
    groupTop(); initView(); previewFirst(); listen();    setInterval(refresh, 2000); refresh(true);
    qs('#tabs').addEventListener('click', e => { if (e.target.closest('[data-tab="engine"]')) setTimeout(() => refresh(true), 0); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else setTimeout(init, 0);

  // "Waiting for your OK" - steps that were set aside instead of stopping the job
  function laterBadge(n) {
    let b = qs('#later-btn');
    if (!b) { const ho = qs('#full-btn'); if (!ho) return; b = document.createElement('button'); b.id = 'later-btn'; b.className = 'pill'; b.type = 'button'; ho.after(b); b.onclick = () => ksLater(); }
    b.hidden = !n; b.textContent = '\u23F8 ' + n + ' waiting for you';
    b.title = 'While working on its own, the AI set aside ' + n + ' step' + (n === 1 ? '' : 's') + ' that need your OK (it kept going without them). Click to see them and say yes or skip.';
  }
  window.ksLaterBadge = laterBadge;
  function laterTick() { if (last) laterBadge(+(last.later) || 0); }  // reuses the status the Engine room already fetched (no extra requests)
  setInterval(laterTick, 5000); setTimeout(laterTick, 800);

  // fix: after closing the side panel there was no visible way back. A handle on the right edge brings it back.
  (function panelHandle() {
    if (qs('#panel-open')) return;
    const b = document.createElement('button'); b.id = 'panel-open'; b.type = 'button'; b.title = 'Show the side panel again: Preview, Gallery, Status and more (Ctrl+\\)';
    b.innerHTML = '&#9664; Preview'; b.onclick = () => { document.body.classList.remove('nopanel'); if (typeof openTab === 'function') openTab((qs('#tabs [data-tab].on') || {}).dataset ? qs('#tabs [data-tab].on').dataset.tab : 'preview'); };
    const small = matchMedia('(max-width: 900px), (max-height: 600px)'), put = () => { const row = qs('#chat-head .chat-tools'), n = small.matches && row; b.id = n ? 'panel-row' : 'panel-open'; b.className = n ? 'tiny' : ''; (n || document.body).appendChild(b); };
    small.addEventListener('change', put); put();
  })();

  // Self-improve (Advanced). Talk to it in your own words, or press a button; it looks at this PC, asks at most one
  // simple question, fixes, tests and can undo. Lives in its own side-panel tab; hidden in the Magic look.
  (function improveTab() {
    const tabs = qs('#tabs'), panel = qs('#tab-preview') && qs('#tab-preview').parentElement; if (!tabs || !panel || qs('#tab-improve')) return;
    const t = document.createElement('button'); t.dataset.tab = 'improve'; t.textContent = 'Self-improve'; const help = tabs.querySelector('[data-tab="help"]'); tabs.insertBefore(t, help || null);
    const d = document.createElement('div'); d.className = 'tab'; d.id = 'tab-improve';
    d.innerHTML = '<div class="imp"><h3 style="margin:4px 0 2px">Self-improve</h3><div class="dim" style="font-size:13px;margin-bottom:10px">Tell it what is wrong or what you want better, in your own words. It checks this PC, looks for the cause and repairs it. KryoSuite copies its own files first, so you can undo it: Settings, Versions. Nothing private leaves the PC.</div><p id="imp-strong" style="font-size:13px;margin:0 0 10px">This needs a strong model. <span id="imp-small"></span></p>' +
      '<div class="imp-btns"><button data-imp="errors" title="Errors are showing up: find the cause and fix it">\u26A0 Errors showing up</button><button data-imp="slow" title="Find where the time goes and make it faster, without losing quality">\uD83D\uDC22 It is too slow</button><button data-imp="crash" title="Find what keeps crashing or restarting and stop it">\uD83D\uDCA5 It keeps crashing</button><button data-imp="better" title="Research what people love in similar apps and build the most useful missing piece">\u2728 Make it better</button></div>' +
      '<textarea id="imp-text" rows="3" placeholder="Or just say it: e.g. \'the pictures take forever\' or \'that button does nothing\'"></textarea><div style="display:flex;gap:8px;align-items:center;margin-top:6px"><button id="imp-go" title="Start fixing what you wrote">Fix it</button><label title="When new errors or crashes show up and nothing is being answered, start fixing by itself (at most once an hour)"><input type="checkbox" id="imp-auto"> Fix new problems by itself</label></div>' +
      '<div class="dim" style="font-size:12px;margin:14px 0 4px">How things look right now</div><div id="imp-plain" style="white-space:pre-line;font-size:14px;line-height:1.7">Looking\u2026</div><button id="imp-fixall" hidden title="Fix every problem listed above, one by one, with a backup and a check after each">Fix everything it found</button><details style="margin-top:8px"><summary class="dim" style="font-size:12px">Details (what the AI reads)</summary><pre id="imp-ev" style="white-space:pre-wrap;font-size:11px;max-height:30vh;overflow:auto;margin:4px 0 0">Looking\u2026</pre></details>' +
      '<div class="rad"><div class="rad-head"><h3>New in the AI world</h3><span id="rad-when" class="dim"></span><button id="rad-now" title="Look at Hugging Face, GitHub and the daily research papers right now">Check now</button></div><div class="dim" style="font-size:12px;margin:2px 0 8px">Straight from the places AI news comes from, sorted by what you use. Only public lists are read; nothing about you is sent.</div><div id="rad-list">Looking\u2026</div><label class="dim" style="font-size:12px" title="Look for new models, tools and engine updates every 6 hours"><input type="checkbox" id="rad-on"> Keep checking every 6 hours</label></div></div>';
    panel.appendChild(d);
    const esc = t => String(t || '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    const KIND = { model: 'Model', paper: 'Research', repo: 'Tool', engine: 'Engine update' };
    let radAll = false;
    const radDraw = r => {
      const box = qs('#rad-list'); if (!box) return; qs('#rad-on').checked = r.on !== false;
      qs('#rad-when').textContent = r.checked ? 'checked ' + new Date(r.checked.replace('Z', ':00Z')).toLocaleString([], { weekday: 'short', hour: 'numeric', minute: '2-digit' }) : '';
      const items = (r.items || []).filter(i => !i.seen); const show = radAll ? items : items.slice(0, 8);
      box.innerHTML = show.map(i => '<div class="rad-item' + (i.new ? ' rad-new' : '') + '"><div class="rad-t"><span class="rad-k">' + (KIND[i.kind] || i.kind) + '</span> ' + esc(i.title) + (i.builds > 1 ? ' <span class="dim">+' + (i.builds - 1) + ' other builds</span>' : '') + (i.new ? ' <span class="rad-dot" title="New since the last check">new</span>' : '') + '</div>' +
        '<div class="rad-s dim">' + esc([(i.tags || []).join(' \u00b7 '), i.fit, i.on_pc ? 'you already have a version' : '', i.license ? 'license: ' + i.license : ''].filter(Boolean).join(' \u2014 ')) + '</div>' +
        '<div class="rad-b"><button data-rcheck="' + esc(i.url) + '" title="Research it, check it fits this PC and the license, then ask you before downloading anything">Check it for me</button><a href="' + esc(i.url) + '" target="_blank" rel="noopener" title="Open its page">Open page</a><button data-rhide="' + esc(i.url) + '" title="Hide this one">Hide</button></div></div>').join('') +
        (items.length > 8 ? '<button id="rad-more" class="dim" title="Show or hide the rest of the list">' + (radAll ? 'Show fewer' : 'Show all ' + items.length) + '</button>' : '') +
        (r.errors && r.errors.length ? '<div class="dim" style="font-size:11px">Could not reach: ' + esc(r.errors.join('; ')) + '</div>' : '') || 'Nothing new yet.';
      r.fresh ? t.setAttribute('data-fresh', r.fresh) : t.removeAttribute('data-fresh');
    };
    let radLast = null; const radLoad = async () => { try { radLast = await get('/api/radar'); radDraw(radLast); } catch (e) { } };
    const load = async () => { radLoad(); try { const r = await get('/api/improve'); qs('#imp-ev').textContent = r.evidence; qs('#imp-plain').textContent = r.plain || ''; const fa = qs('#imp-fixall'); if (fa) fa.hidden = !/\u26A0/.test(r.plain || ''); qs('#imp-auto').checked = !!r.auto; qs('#imp-small').textContent = small = r.small || ''; } catch (e) { qs('#imp-ev').textContent = 'Could not look right now: ' + e.message; } };
    let small = ''; const go = async (kind, text) => {
      if (small && typeof toast === 'function') toast(small, 7000);
      const r = await post('/api/improve', { kind, text: text || '' }); if (!r.chat) return;
      if (typeof refreshChats === 'function') await refreshChats();
      await openChat(r.chat); if (S.chat.id === r.chat) send(r.text); else keepDraft(r.chat, r.text);
    };
    d.addEventListener('click', async e => {
      const b = e.target.closest('[data-imp]'); if (b) return go(b.dataset.imp, qs('#imp-text').value.trim());
      const c = e.target.closest('[data-rcheck]'); if (c) { const r = await post('/api/improve', { kind: 'better', radar_url: c.dataset.rcheck }); if (!r.chat) return; if (typeof refreshChats === 'function') await refreshChats(); await openChat(r.chat); if (S.chat.id === r.chat) send(r.text); else keepDraft(r.chat, r.text); return; }
      const h = e.target.closest('[data-rhide]'); if (h) { await post('/api/radar', { seen: h.dataset.rhide }); return radLoad(); }
      if (e.target.id === 'rad-more') { radAll = !radAll; return radDraw(radLast || {}); }
      if (e.target.id === 'rad-now') { e.target.disabled = true; e.target.textContent = 'Checking\u2026'; try { radLast = await post('/api/radar', {}); radDraw(radLast); } finally { e.target.disabled = false; e.target.textContent = 'Check now'; } }
    });
    qs('#rad-on').onchange = e => post('/api/settings', { radar: e.target.checked });
    setTimeout(radLoad, 4000);
    qs('#imp-fixall').onclick = () => go('errors', 'Fix every problem listed (errors, crashes, failed checks), one at a time, checking after each.');
    qs('#imp-go').onclick = () => { const v = qs('#imp-text').value.trim(); if (v) go('talk', v); else qs('#imp-text').focus(); };
    qs('#imp-auto').onchange = e => post('/api/settings', { auto_improve: e.target.checked });
    if (typeof openTab === 'function' && !openTab._imp) { const o = openTab; window.openTab = function (t) { const r = o.apply(this, arguments); if (t === 'improve') load(); return r; }; window.openTab._imp = true; }  // any way of opening the tab (click, ... menu, code) loads it
    if (window.fitTabs) fitTabs();
  })();
})();
