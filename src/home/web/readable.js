// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// readable.js (0.2.19): KryoSuite is comfortable for everybody. Text size and stronger contrast (Settings, a sentence, or as Windows has it), everything with the keyboard, and what a screen reader says.
// Loaded in the head, before anything is drawn. At the normal size nothing on the page is touched. In any other size the page itself is enlarged, at once and without loading it anew, so nothing that was typed can get lost.
// For that everything has to agree on the smaller room there is then: the CSS (limits for narrow windows, vw and vh) and what the scripts ask the browser (size of the window, place of the mouse and of things). Both are taken care of here, in one place.
(() => {
  'use strict';
  const H = document.documentElement, SIZES = [90, 100, 110, 125, 150, 175, 200], saved = window.KSRead || {}, more = matchMedia('(prefers-contrast: more), (forced-colors: active)'), calm = matchMedia('(prefers-reduced-motion: reduce)');
  const near = n => SIZES.reduce((a, b) => Math.abs(b - n) < Math.abs(a - n) ? b : a), q = s => document.querySelector(s), qa = (s, e = document) => [...e.querySelectorAll(s)];
  const GLASS = Object.getOwnPropertyDescriptor(window, 'devicePixelRatio'), dpr = () => GLASS.get.call(window); let z = 1, ready = false;
  // Windows' text size, unless this window grew with it by itself already
  const byWindows = () => { const t = saved.text || 100; if (t <= 100) return 100; const d = dpr() * 100; return (saved.screens || [100]).some(s => Math.abs(d - s * t / 100) < 4) ? 100 : near(t); };
  let size = SIZES.includes(saved.size) ? saved.size : byWindows(), strong = typeof saved.strong === 'boolean' ? saved.strong : null;
  const isStrong = () => strong === null ? more.matches : strong, dress = () => { H.classList.toggle('ks-strong', isStrong()); }; dress(); more.addEventListener('change', () => { dress(); show(); });
  const keep = async v => { const a = await fetch('/api/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ readable: v }), keepalive: true }); if (!a.ok) throw Error('not saved'); };

  // ---------- another size ----------
  const ROOM = /(width|height)/, UNIT = /(?<![\w.#-])(-?\d*\.?\d+)([dsl]?v(?:w|h|min|max))\b(?! ?\/ var\(--ks-z)/g, unit = s => s.replace(UNIT, 'calc($1$2 / var(--ks-z))'), limit = s => s.replace(/(\d*\.?\d+)px/g, (_, n) => +(n * z).toFixed(3) + 'px'), wide = new Map();
  function rules(list) { for (const r of list) { if (r.media && ROOM.test(r.media.mediaText) && !wide.has(r)) wide.set(r, r.media.mediaText); if (r.style && /\dv[whm]|\d[dsl]v[whm]/.test(r.style.cssText)) r.style.cssText = unit(r.style.cssText); if (r.cssRules) rules(r.cssRules); } }
  const sheet = s => { try { if (s && s.cssRules) rules(s.cssRules); } catch (e) { } }, limits = () => { for (const [r, m] of wide) { const to = limit(m); if (r.parentStyleSheet && r.media.mediaText !== to) r.media.mediaText = to; } };
  const inline = e => qa('[style*="vw"],[style*="vh"]', e).concat(e.matches && e.matches('[style*="vw"],[style*="vh"]') ? [e] : []).forEach(x => { const to = unit(x.style.cssText); if (to !== x.style.cssText) x.style.cssText = to; });
  // questions about the window's width ("is it narrow?") are answered for the enlarged page, also when the size changes later
  const ask0 = window.matchMedia.bind(window), asked = new Set(); window.matchMedia = text => { if (!ROOM.test(text)) return ask0(text); const one = new EventTarget(); let l = ask0(limit(String(text))), was = l.matches; const tell = () => { if (l.matches === was) return; was = l.matches; const e = new Event('change'); e.matches = was; e.media = text; one.dispatchEvent(e); if (one.onchange) one.onchange(e); };
    l.addEventListener('change', tell); Object.defineProperty(one, 'matches', { get: () => l.matches }); one.media = text; one.addListener = f => one.addEventListener('change', f); one.removeListener = f => one.removeEventListener('change', f); asked.add(() => { l.removeEventListener('change', tell); l = ask0(limit(String(text))); l.addEventListener('change', tell); tell(); }); return one; };
  function prepare() {      // once, and only when somebody really has another size
    ready = true; const less = (o, k, f = v => v / z) => { const d = Object.getOwnPropertyDescriptor(o, k); if (d && d.get) Object.defineProperty(o, k, { ...d, get() { return f(d.get.call(this)); } }); };
    ['innerWidth', 'innerHeight'].forEach(k => less(window, k)); less(window, 'devicePixelRatio', v => v * z); ['clientX', 'clientY', 'pageX', 'pageY', 'x', 'y', 'offsetX', 'offsetY', 'movementX', 'movementY', 'layerX', 'layerY'].forEach(k => less(MouseEvent.prototype, k)); if (window.Touch) ['clientX', 'clientY', 'pageX', 'pageY'].forEach(k => less(Touch.prototype, k));
    const small = a => new DOMRect(a.x / z, a.y / z, a.width / z, a.height / z); for (const P of [Element.prototype, Range.prototype]) { const one = P.getBoundingClientRect, all = P.getClientRects; P.getBoundingClientRect = function () { return small(one.call(this)); }; P.getClientRects = function () { return [...all.call(this)].map(small); }; }
    for (const k of ['elementFromPoint', 'elementsFromPoint', 'caretRangeFromPoint', 'caretPositionFromPoint']) { const f = Document.prototype[k]; if (f) Document.prototype[k] = function (x, y, ...a) { return f.call(this, x * z, y * z, ...a); }; }
    for (const k of ['clientWidth', 'clientHeight']) { const d = Object.getOwnPropertyDescriptor(Element.prototype, k); Object.defineProperty(H, k, { configurable: true, get() { return Math.round(d.get.call(H) / z); } }); }
    const look = () => { [...document.styleSheets].forEach(sheet); limits(); }; look(); inline(document); document.addEventListener('load', e => { if (e.target.tagName === 'LINK') look(); }, true); document.addEventListener('DOMContentLoaded', () => { look(); inline(document); });
    new MutationObserver(l => { let css = false; for (const m of l) { if (m.target.tagName === 'STYLE') css = true; for (const n of m.addedNodes) if (n.nodeType === 1) { if (n.tagName === 'STYLE' || n.querySelector('style')) css = true; inline(n); } } if (css) look(); }).observe(document, { childList: true, subtree: true });
  }
  function enlarge(n) { const to = n / 100; if (to === z) return; z = to; if (!ready) prepare(); H.style.setProperty('--ks-z', z); H.style.zoom = z === 1 ? '' : z; H.classList.toggle('ks-in', z !== 1); limits(); asked.forEach(f => f()); if (document.body) window.dispatchEvent(new Event('resize')); }
  enlarge(size);

  // ---------- changing it ----------
  // th-top: the simple screen hides everything beside itself, except what has this class
  const said = [], line = document.createElement('div'); line.className = 'ks-say th-top'; line.setAttribute('role', 'status'); line.setAttribute('aria-live', 'polite');
  let next = 0; const speak = t => { t = String(t || '').replace(/\s+/g, ' ').trim(); if (!t || said[said.length - 1] === t) return; said.push(t); if (next) return; const go = () => { line.textContent = ''; const x = said.shift(); if (!x) { next = 0; return; } setTimeout(() => { line.textContent = x; }, 60); next = setTimeout(go, Math.min(4000, 700 + x.length * 12)); }; go(); };
  const magic = () => document.body.classList.contains('magic'), tell = t => { if (magic() && window.KSMagic) KSMagic.say(t, 8000); else if (typeof toast === 'function') toast(t, 6000); };
  const st = () => typeof S !== 'undefined' ? S : null;
  // every change comes with "Undo" for some seconds. It waits while the mouse or the keyboard is on it
  let bar = null, before = null; const now = () => ({ ...(SIZES.includes(saved.size) ? { size: saved.size } : {}), ...(typeof saved.strong === 'boolean' ? { strong: saved.strong } : {}) });
  // It never lies on something to press or on the message box: Allow, Full control and Kill everything come first. It takes the free place nearest to the message box (from the top when a question or window is open); if none is free, a tip in the chat or a choice of tools may be covered for these seconds, but never what MUST names or an open window; else it is not shown until there is room
  const PRESS = 'button,a[href],input,select,textarea,summary,label,.mg-box,#composer,#top,.mg-foot';
  const MUST = '.approve *,#mg-later *,#ks-undo *,.mg-box,#composer,#top,.mg-foot,.mg-gear';
  function place(d) {
    if (d.matches(':hover') || d.contains(document.activeElement)) return; d.style.pointerEvents = 'none'; const W = innerWidth, Hh = innerHeight, me = d.getBoundingClientRect(), w = me.width, h = me.height, full = [];
    for (const e of qa(PRESS)) { if (d.contains(e) || !e.checkVisibility()) continue; const r = e.getBoundingClientRect(), l = Math.max(0, r.left), o = Math.max(0, r.top), x = Math.min(W, r.right), y = Math.min(Hh, r.bottom); if (x - l < 2 || y - o < 2) continue;
      if ([[.5, .5], [.5, .1], [.5, .9], [.1, .5], [.9, .5]].some(([a, b]) => { const g = document.elementFromPoint(l + (x - l) * a, o + (y - o) * b); return g && (e.contains(g) || g.contains(e) && g.matches('button,label')); })) full.push([l - 3, o - 3, x + 3, y + 3, e.matches(MUST) || !!e.closest(LAYERS + ',.modal,.next-pop')]); }
    d.style.pointerEvents = ''; const down = !!(layer() || q('.modal.ask') || qa('.approve button,#mg-later button').some(seen)), rows = []; for (let y = 6; y + h + 6 <= Hh; y += 2) rows.push(y); if (!down) rows.reverse();
    for (const all of [true, false]) for (const y of rows) for (const x of [(W - w) / 2, 16, W - w - 16]) if (x >= 0 && !full.some(f => (all || f[4]) && x < f[2] && x + w > f[0] && y < f[3] && y + h > f[1])) { d.style.cssText = 'transform:none;bottom:auto;left:' + x + 'px;top:' + y + 'px'; return; }
    d.style.cssText = 'visibility:hidden';
  }
  function undo(text, old) {
    if (!bar || !bar.isConnected) before = old; if (bar) bar.remove(); let left = 10; const d = bar = document.createElement('div'); d.id = 'ks-read-undo'; d.className = 'th-top'; d.innerHTML = '<span></span><button type="button">Undo</button>'; d.firstChild.textContent = text;
    const w = setInterval(() => { if (d.isConnected) place(d); else clearInterval(w); }, 300), t = setInterval(() => { if (!d.isConnected || !d.matches(':hover') && !d.contains(document.activeElement) && d.style.visibility !== 'hidden' && --left <= 0) { clearInterval(t); d.remove(); } }, 1000); d.lastChild.onclick = () => { clearInterval(t); d.remove(); const b = before; take(b); save(); speak('Undone.'); }; document.body.append(d); place(d); speak(text + ' You can undo it.');
  }
  let own = 0; const save = () => { own = Date.now(); return keep(now()).then(() => { own = Date.now(); }, () => tell('That could not be saved. It stays like this until you close KryoSuite.')); };
  function take(v) { saved.size = v.size; saved.strong = v.strong; size = SIZES.includes(v.size) ? v.size : byWindows(); strong = typeof v.strong === 'boolean' ? v.strong : null; enlarge(size); dress(); show(); }
  const sized = () => size === 100 ? 'The text has its normal size.' : 'Text size is ' + size + '%.', clear = () => isStrong() ? 'Stronger contrast is on.' : 'The usual contrast is on.';
  function setSize(n) { n = near(n); if (n === size && saved.size === n) return; const old = now(); take({ ...old, size: n }); undo(sized(), old); return save(); }
  function setStrong(on) { const old = now(); take({ ...old, strong: !!on }); undo(clear(), old); return save(); }
  // the AI changed it (its tool "kryosuite_text"), or another window of KryoSuite
  function follow() { const s = (st() || {}).lastStatus; if (!s || !('readable' in s) || !(s._asked > own + 1500)) return; const v = s.readable || {}, old = now(); if (v.size === old.size && v.strong === old.strong) return; const a = size, b = isStrong(); take(v); if (size !== a || isStrong() !== b) undo([size !== a && sized(), isStrong() !== b && clear()].filter(Boolean).join(' '), old); }
  const step = d => SIZES[Math.max(0, Math.min(SIZES.length - 1, SIZES.indexOf(size) + d))];

  // ---------- "make the text bigger", said in the chat. Only a sentence that is about nothing else ----------
  const T = '(?:(?:kryosuite\'s|the|your|my|all|this|all the)\\s+)?(?:text|texts|writing|letters|font|fonts|font size|text size|size of the text)', MUCH = '(?:(?:a (?:little |tiny )?bit|a little|a lot|much|even|slightly|way)\\s+)?', AT = '(?:\\s+(?:in|on|of)\\s+(?:kryosuite|the app|this app|the window|this window|the screen|my screen|the program|this program|the chat|this chat))?',
    BIG = '(?:bigger|larger|big|large)', SMALL = '(?:smaller|small)';
  const RULES = [[`make ${T}${AT} ${MUCH}${BIG}${AT}|${MUCH}${BIG} ${T}${AT}|(?:increase|raise) (?:the )?(?:font|text) size${AT}|${T}${AT} (?:is|are) (?:too|much too|way too|a bit too) (?:small|tiny)(?: for me| to read)*|zoom in${AT}`, 1],
    [`make ${T}${AT} ${MUCH}${SMALL}${AT}|${MUCH}smaller ${T}${AT}|(?:decrease|reduce) (?:the )?(?:font|text) size${AT}|${T}${AT} (?:is|are) (?:too|much too|way too|a bit too) (?:big|large)(?: for me)?|zoom out${AT}`, -1],
    [`(?:normal|usual) (?:text|text size|font size|size of the text)${AT}|(?:make|set|put|change) ${T}${AT} (?:back )?(?:to )?(?:normal|the usual size)(?: again)?|reset ${T}${AT}`, 0],
    [`(?:mach|mache|stell|stelle) (?:mir )?(?:die |den )?(?:schrift|text|buchstaben)(?: bitte)? (?:etwas |viel |ein bisschen |ein wenig )?größer|größere (?:schrift|buchstaben)|(?:die )?schrift (?:etwas )?größer|(?:die schrift|der text) ist (?:mir )?(?:viel )?zu klein`, 1], [`(?:mach|mache|stell|stelle) (?:mir )?(?:die |den )?(?:schrift|text|buchstaben)(?: bitte)? (?:etwas |viel |ein bisschen |ein wenig )?kleiner|kleinere (?:schrift|buchstaben)|(?:die schrift|der text) ist (?:mir )?(?:viel )?zu groß`, -1], ['(?:die )?(?:schrift )?(?:wieder )?normale (?:schrift|schriftgröße)|(?:mach|mache|stell|stelle) die schrift (?:wieder )?normal', 0],
    ['(?:haz|pon) (?:el texto|la letra|las letras) (?:un poco )?más grandes?|(?:texto|letra) más grande|agranda (?:el texto|la letra)|(?:el texto|la letra) es demasiado pequeñ[oa]', 1], ['(?:haz|pon) (?:el texto|la letra|las letras) (?:un poco )?más pequeñ[oa]s?|(?:texto|letra) más pequeñ[oa]', -1], ['(?:mets|rends|fais) (?:le texte|les lettres|la police) (?:un peu )?plus (?:grand|grande|grandes|gros|grosse)|(?:texte|police) plus (?:grand|grande|gros|grosse)|agrandis le texte|le texte est trop petit', 1], ['(?:mets|rends|fais) (?:le texte|les lettres|la police) (?:un peu )?plus petite?s?|(?:texte|police) plus petite?', -1],
    [`(?:make (?:the )?contrast |turn (?:the )?contrast )(?:stronger|higher|up)${AT}|(?:turn on |switch on |use |i need |i want )?(?:more|stronger|strong|higher|high|better) contrast(?: on)?${AT}|(?:mehr|stärkerer|starker|hoher) kontrast|(?:mach|mache) den kontrast stärker|más contraste|plus de contraste`, 'strong'], [`(?:turn off |switch off |no )(?:the )?(?:more |stronger |strong |higher |high )?contrast|(?:normal|usual|less|weaker) contrast${AT}|(?:normaler|weniger) kontrast|contraste normal|menos contraste|moins de contraste`, 'plain']].map(([r, d]) => [new RegExp('^(?:' + r + ')$', 'i'), d]);
  const EXACT = new RegExp(`^(?:make|set|put|change) ${T}${AT}(?: size)?(?: to| at)? (\\d{2,3}) ?(?:%|percent)?$|^(?:text|text size|font size) (\\d{2,3}) ?(?:%|percent)$`, 'i'), OURS = /\b(kryosuite|this window)\b/i;
  function meant(text) {      // -> {size} | {strong} | null
    let t = String(text || '').normalize('NFC').trim().replace(/\u2019/g, "'"); if (t.length > 90 || /\n/.test(t)) return null;
    t = t.replace(/[.!?\u2026]+$/, '').replace(/^(?:hey|hi|hello|ok|okay|please|bitte|por favor|s'il te pla[iî]t)[, ]+/gi, '').replace(/^(?:(?:can|could|would|will) you|(?:kannst|könntest) du|i want you to|i'd like you to)\s+(?:please\s+)?/i, '').replace(/[, ]+(?:please|bitte|por favor|thanks|thank you|danke)$/i, '').replace(/\s+/g, ' ').trim();
    const x = EXACT.exec(t); if (x) { const n = +(x[1] || x[2]); return n >= 50 && n <= 300 && t.replace(x[0], '').trim() === '' ? { size: near(n), ours: OURS.test(t) } : null; }
    const r = RULES.find(([re]) => re.test(t)); if (!r) return null; const d = r[1], ours = OURS.test(t);
    return d === 'strong' ? { strong: true, ours } : d === 'plain' ? { strong: false, ours } : { size: d ? step(d) : 100, ours };
  }
  // Only when the sentence says KryoSuite or "this window", or when nothing is there yet that it could mean. In every other case it goes to the AI like any sentence, without a question; the AI has a tool for it
  const nothing = () => { const s = st(); return !!s && !(s.attachments || []).length && !(s.chat || {}).project && !(magic() ? q('#messages .msg') || !(q('#mg-stage') || { hidden: true }).hidden : ((s.chat || {}).messages || []).some(m => m.role === 'user' || m.role === 'assistant')); };
  async function wish(text) {      // true = that was for me, nothing goes to the AI
    const m = meant(text), s = st(); if (!m || !s || (s.attachments || []).length || s.busy || !(m.ours || nothing())) return false;
    for (const e of qa('.mg-input,#input')) if (e.value.trim() === String(text).trim()) { e.value = ''; e.dispatchEvent(new Event('input', { bubbles: true })); }
    if ('strong' in m) { if (m.strong === isStrong()) tell(clear()); else setStrong(m.strong); return true; }
    if (m.size === size) tell(size === 200 ? 'This is the biggest size.' : size === 90 ? 'This is the smallest size.' : 'The text has this size already.'); else setSize(m.size); return true;
  }

  // ---------- the two choices in Settings ----------
  const rows = () => `<div class="row"><span>Text size<small>Everything gets bigger or smaller</small></span><span class="ks-steps" role="group" aria-label="Text size"><button type="button" data-rd="-1">Smaller</button><output aria-live="off"></output><button type="button" data-rd="1">Bigger</button></span></div><div class="row"><span>Stronger contrast<small>Plain backgrounds and clear edges, easier to read</small></span><button type="button" class="sw" data-rd="strong" role="switch" aria-label="Stronger contrast"></button></div>`;
  function show() {
    qa('.ks-read output').forEach(o => { o.textContent = size + '%'; }); qa('[data-rd="strong"]').forEach(b => b.setAttribute('aria-checked', String(isStrong())));
    qa('[data-rd="-1"],[data-rd="1"]').forEach(b => { const n = step(+b.dataset.rd); b.setAttribute('aria-disabled', String(n === size)); b.setAttribute('aria-label', (b.dataset.rd > 0 ? 'Bigger text' : 'Smaller text') + ', now ' + size + '%'); });
  }
  function settings() {
    const p = q('.th-set'); if (p) { let d = p.querySelector('.ks-read'); if (!d) { d = document.createElement('div'); d.className = 'ks-read'; d.innerHTML = '<h3>Easy to read</h3>' + rows(); p.append(d); show(); }
      const h = [...p.children].filter(e => e.tagName === 'H3'), at = h.find(e => e.textContent === 'Help') || h[0]; if (at && at.previousElementSibling !== d) at.before(d); }      // above Help, wherever that comes to stand
    if (q('#dialog-body #s-save') && !q('#ks-read')) { const d = document.createElement('section'); d.id = 'ks-read'; d.className = 'ks-set ks-read'; d.innerHTML = '<h4>Easy to read</h4>' + rows(); const f = q('#dialog-body .form'); f.before(d); show(); }
  }
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-rd]'); if (!b) return; if (b.dataset.rd === 'strong') { setStrong(!isStrong()); } else if (b.getAttribute('aria-disabled') !== 'true') { setSize(step(+b.dataset.rd)); } });

  // ---------- names: what a screen reader reads out for each thing ----------
  const WORD = /[\p{L}\p{N}]/u, first = t => String(t || '').split(/\n| \(|[.:;]\s/)[0].trim(), CTRL = 'button,select,input:not([type=hidden]),textarea,a[href],summary,[role=button]';
  const NAMES = { '#ini': 'All model settings', '#mcpj': 'Tool servers, as text', '#input': 'Message to KryoSuite', '#chat-title': 'Name of this chat', '#search': 'Search chats', '#new-project': 'New project', '#help-q': 'Search the help', '#st-q': 'Search projects', '#explain-topic': 'What should be explained', '#palette-input': 'Type a command or the name of a chat', '#side-btn': 'Show or hide the chat list', '#panel-close': 'Hide the side panel', '#theme-btn': 'Light or dark', '#settings-btn': 'Settings', '#attach-btn': 'Attach files or pictures', '#mu-ref': 'Add a reference song', '#file-input': 'Files' };
  // what can only be clicked: gets a place in the Tab order, and Enter and the space bar press it
  const CLICKS = '#gallery .gi>img,#gallery .gi>video,.mu-old,.st-chip,[data-rmatt],.tool img,#pv-list img,.bubble img,.flow img,#projects .x,#chats .x';
  const label = e => { const t = e.innerText || e.value; if (e.getAttribute('aria-label') && !e._rd) return; const by = Object.keys(NAMES).find(s => e.matches(s)); let n = by && NAMES[by];
    if (!n && !e.matches('input,select,textarea') && !WORD.test(t || '') && e.title) n = first(e.title);
    if (!n && e.matches('input:not([type=checkbox],[type=radio],[type=submit],[type=button]),select,textarea') && !(e.labels && e.labels.length) && !e.title) { const b = e.previousElementSibling; n = b && b.tagName === 'LABEL' && !b.control ? b.textContent.trim() : e.placeholder; }
    if (n && e.getAttribute('aria-label') !== n) { e.setAttribute('aria-label', n); e._rd = 1; } };
  const roles = [['#top', { 'aria-label': 'Header' }], ['#sidebar', { 'aria-label': 'Projects and chats' }], ['#center', { role: 'main', 'aria-label': 'Chat' }], ['#panel', { 'aria-label': 'Side panel' }], ['#messages', { role: 'region', 'aria-label': 'Messages' }], ['#tabs', { 'aria-label': 'Side panel' }], ['#toast', { role: 'status', 'aria-live': 'polite' }], ['.mg-status', { 'aria-live': 'off' }], ['.kc-jobs', { 'aria-live': 'off' }], ['#magic', { role: 'main', 'aria-label': 'KryoSuite' }],
    ['#dialog>.box', { role: 'dialog', 'aria-modal': 'true' }], ['#palette>.box', { role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Commands' }], ['#palette-input', { role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'palette-list', 'aria-autocomplete': 'list' }], ['#palette-list', { role: 'listbox', 'aria-label': 'Commands and chats' }], ['.mg-leave', { 'aria-modal': 'true' }]];
  const set = (e, k, v) => { if (e.getAttribute(k) !== v) e.setAttribute(k, v); };
  function names(root) {
    const all = s => [...(root.matches && root.matches(s) ? [root] : []), ...qa(s, root)];
    all(CTRL).forEach(label);
    all(CLICKS).forEach(e => { if (e.closest('a,button')) return; const row = e.matches('.x'); set(e, 'role', 'button'); if (!row && e.tabIndex < 0) e.tabIndex = 0; if (!e.hasAttribute('aria-label')) { const n = first(e.title) || e.alt || (e.matches('[data-rmatt]') ? 'Take this file out' : e.matches('img') ? 'Picture' : e.matches('video') ? 'Video' : ''); if (n) e.setAttribute('aria-label', n); } });
    all('img:not([alt])').forEach(e => { e.alt = e.title ? first(e.title) : 'Picture'; });
    all('.modal.ask').forEach(m => { const t = m.querySelector('.ask-q,h2,h3'); if (t && !m.hasAttribute('aria-labelledby')) set(m, 'aria-label', t.textContent.slice(0, 300)); });
    const b = q('#dialog-body'); if (b && (root === document || root.contains(b) || b.contains(root))) { const h = b.querySelector('h1,h2,h3'); set(b.parentNode, 'aria-label', h ? h.textContent : 'KryoSuite'); }
    if (root === document || root.closest && root.closest('#palette-list')) palette();
    all('#chats .item,#projects .item').forEach(i => { if (i.hasAttribute('aria-label') && !i._rd) return; const t = i.querySelector('.t'); set(i, 'aria-label', (t ? t.textContent : i.textContent).trim() + (i.classList.contains('ask') ? ', waits for your answer' : '')); i._rd = 1; });
  }
  const palette = () => { const i = q('#palette-input'); qa('#palette-list .item').forEach((x, n) => { x.id = 'pal-' + n; set(x, 'role', 'option'); set(x, 'aria-selected', String(x.classList.contains('sel'))); }); const s = q('#palette-list .sel'); if (i) s ? set(i, 'aria-activedescendant', s.id) : i.removeAttribute('aria-activedescendant'); };
  // which one of a row of choices is on: seen as a colour, so it has to be said as well
  const CHOICE = '#tabs [data-tab],#tab-more-menu [data-tab],.seg button,.modes button,.vp-presets button,.st-chip', choice = e => set(e, 'aria-pressed', String(e.classList.contains('on')));

  // ---------- the keyboard ----------
  const seen = e => e.checkVisibility({ visibilityProperty: true }) && !e.closest('[inert]'), stops = box => qa('a[href],button,input,select,textarea,summary,audio,video,iframe,[tabindex]', box).filter(e => !e.disabled && e.tabIndex >= 0 && seen(e) && e.type !== 'hidden');
  const LAYERS = '.modal:not(.hidden,.ask,#create-modal),.mg-leave:not([hidden]),#th-first,#mg-things,#health-modal,.next-pop,.sm-big,#rp-box';
  const layer = () => { const all = qa(LAYERS).filter(seen); return all[all.length - 1] || null; };
  window.addEventListener('keydown', e => {
    if (e.key === 'Tab' && !e.altKey && !e.ctrlKey) {
      H.classList.add('ks-key'); if (q('.modal.ask') || q('#ks-setup')) return; const box = layer(); if (!box || box.querySelector('.kc-tiles')) return;
      const all = [...stops(box), ...(bar && bar.isConnected && !box.contains(bar) ? stops(bar) : [])], at = all.indexOf(document.activeElement); if (!all.length) return void e.preventDefault();
      if (at < 0 && !box.contains(document.activeElement) || at >= 0 && all[at + (e.shiftKey ? -1 : 1)] && bar && bar.contains(all[at + (e.shiftKey ? -1 : 1)]) !== bar.contains(all[at]) || e.shiftKey && at <= 0 && (at === 0 || document.activeElement === q('#dialog-body') || !box.contains(document.activeElement)) || !e.shiftKey && at === all.length - 1) { e.preventDefault(); (at < 0 ? all[e.shiftKey ? all.length - 1 : 0] : all[(at + (e.shiftKey ? -1 : 1) + all.length) % all.length]).focus(); }
      return;
    }
    const x = e.target; if (!x.matches) return;
    if ((e.key === 'Enter' || e.key === ' ') && x.matches(CLICKS) && !x.matches('button,a')) { e.preventDefault(); e.stopImmediatePropagation(); x.click(); }
    if (e.key === 'Escape' && q('.mg-leave') && !q('.mg-leave').hidden) setTimeout(() => { const g = q('.mg-gear'); if (g && q('.mg-leave').hidden && (!document.activeElement || document.activeElement === document.body || q('.mg-leave').contains(document.activeElement))) g.focus(); }, 0);
  }, true);
  window.addEventListener('pointerdown', () => H.classList.remove('ks-key'), true);
  // the small buttons of a chat or project can be reached from its row
  document.addEventListener('focusin', e => { const i = e.target.closest && e.target.closest('#chats .item,#projects .item'); qa('#chats .x[tabindex="0"],#projects .x[tabindex="0"]').forEach(x => { if (!i || !i.contains(x)) x.tabIndex = -1; }); if (i) qa('.x', i).forEach(x => { x.tabIndex = 0; }); });

  // ---------- what is said by itself: the finished answer once, never word by word; the state in plain words, not more often than needed ----------
  const last = () => qa('#messages .msg.assistant').pop();
  function words(m, whole) {
    const f = m && m.querySelector('.flow'); if (!f) return ''; const c = f.cloneNode(true); qa('details,button,.trace,.steps,style,script,.ks-x,.who', c).forEach(x => x.remove());
    qa('pre', c).forEach(p => { const n = p.textContent.trim().split('\n').length; p.replaceWith(whole ? ' ' + p.textContent.slice(0, 400) + '. ' : ' Program text, ' + n + (n === 1 ? ' line. ' : ' lines. ')); }); qa('img', c).forEach(p => p.replaceWith(' ' + (p.alt || 'Picture') + '. ')); qa('p,li,h1,h2,h3,h4,tr,br,div', c).forEach(x => x.append(' '));
    const t = c.textContent.replace(/\s+/g, ' ').trim(); return t.length > 3000 ? t.slice(0, 3000).replace(/\s\S*$/, '') + ' \u2026 The rest is on the screen.' : t;
  }
  let chat = '', since = 0, note = '', card = null, jobs = null, end = 0;
  // called at the very moment an answer starts or ends, so that a short one isn't missed either
  function turn(b) {
    const s = st(), id = s.chat && s.chat.id; if (b) { if (end && id === chat) { clearTimeout(end); end = 0; return; } clearTimeout(end); end = 0; chat = id; since = Date.now(); speak('Working on it.'); return; }
    // the page draws the last words a moment after the end, on a busy PC much later, in a minimised window not at all: then the words come from the complete text, not from the page
    const say = () => { end = 0; const z = st(), m = last(); if (z.busy || !z.chat || z.chat.id !== chat) return; let from = m; if (m && m._full && typeof md === 'function' && [m, ...qa('.flow > *', m)].some(x => x._pend)) { from = document.createElement('div'); from.innerHTML = '<div class="flow"><div class="md">' + md(m._full) + '</div></div>'; } speak(words(from) || 'Finished.'); };
    clearTimeout(end); end = setTimeout(say, 600);
  }
  function watch() { const s = st(); let b = s.busy; Object.defineProperty(s, 'busy', { configurable: true, enumerable: true, get: () => b, set: v => { const w = b; b = v; if (!!w !== !!v) try { turn(!!v); } catch (e) { } } }); if (b) turn(true); }
  function listen() {
    follow(); const s = st(); if (!s || !s.chat) return; const b = !!s.busy, now = Date.now(); H.classList.toggle('ks-waits', !!((s.lastStatus || {}).waiting_approval || []).length);
    const c = qa('#messages .approve').filter(x => x.querySelector('button') && seen(x)).pop() || null; if (c && c !== card) speak('KryoSuite needs your answer. ' + words({ querySelector: () => c }, true)); card = c;
    if (b && now - since > 30000) { since = now; const t = magic() ? (q('.mg-status') || {}).textContent : String((s.doing || {}).text || ''); if (!c) speak('Still working. ' + (t || '').replace(/Still going.*$/, '')); }
    if (!b && magic()) { const t = (q('.mg-status') || {}).textContent || ''; if (t !== note) { note = t; speak(t); } } else note = '';
    const j = new Map(qa('.kc-job[data-id]').map(x => [x.dataset.id, [(x.querySelector('b') || {}).textContent || 'It', x.classList.contains('failed') ? 'failed' : x.classList.contains('running') ? 'running' : 'queued']]));
    if (jobs) { for (const [id, [t, w]] of j) if ((jobs.get(id) || [])[1] !== w) speak(t + (w === 'failed' ? ': that did not work.' : w === 'running' ? ': being made now.' : ': waits for its turn.')); for (const [id, [t]] of jobs) if (!j.has(id) && q('.kc-jobs')) speak(t + ': finished.'); } jobs = j;
  }

  // ---------- start ----------
  document.addEventListener('DOMContentLoaded', () => {
    document.body.append(line); const go = document.createElement('button'); go.id = 'ks-skip'; go.type = 'button'; go.textContent = 'Go to the message box'; go.onclick = () => q('#input').focus(); document.body.prepend(go);
    roles.forEach(([s, a]) => qa(s).forEach(e => Object.entries(a).forEach(([k, v]) => e.setAttribute(k, v)))); names(document); qa(CHOICE).forEach(choice); settings(); setTimeout(settings, 0);
    let todo = new Set(), due = 0; const run = () => { due = 0; const all = [...todo].filter(n => n.isConnected); todo = new Set(); all.filter(n => !all.some(o => o !== n && o.contains(n))).forEach(n => { names(n); qa(CHOICE, n).forEach(choice); if (n.matches(CHOICE)) choice(n); }); settings(); roles.slice(7, 10).forEach(([s, a]) => qa(s).forEach(e => Object.entries(a).forEach(([k, v]) => set(e, k, v)))); };
    new MutationObserver(l => { for (const m of l) { if (m.type === 'attributes') { if (m.target.matches(CHOICE)) choice(m.target); else if (m.target.matches('#palette-list .item')) palette(); } else for (const n of m.addedNodes) if (n.nodeType === 1 && !n.closest('.flow .md, .ks-say')) todo.add(n); } if (todo.size && !due) due = setTimeout(run, 120); }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
    setInterval(listen, 400); if (st()) watch();
  });
  window.KSRead = { get z() { return z; }, wish, meant, setSize, setStrong, usual: { get size() { return byWindows(); }, get strong() { return more.matches; }, back(k) { const old = now(), v = { ...old }; delete v[k]; take(v); undo(k === 'size' ? sized() : clear(), old); return save(); } }, speak, words, get size() { return size; }, get strong() { return isStrong(); }, get calm() { return calm.matches; } };
})();
