// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// help.js: the Help inside the app, in both layouts. The texts are in help.json (one entry per function); this file searches them, shows them and points at the real button.
(() => {
  'use strict';
  const q = (s, e = document) => { try { return e.querySelector(s); } catch (x) { return null; } }, esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
  const magic = () => document.body.classList.contains('magic'), wait = ms => new Promise(r => setTimeout(r, ms));
  let list = null, asked = null;
  const get = () => asked || (asked = api('/api/help').then(r => list = r.entries || []).catch(e => { asked = null; throw e; }));
  const css = document.createElement('style'); css.textContent = `.hp{font-size:15px;line-height:1.5}.hp h4{margin:16px 0 6px;font-size:13px;color:var(--dim)}.hp details{border-bottom:1px solid var(--line);padding:7px 2px}.hp summary{cursor:pointer;font-weight:600}.hp details>div{padding:4px 0 6px 16px}.hp ol{margin:6px 0;padding-left:20px}
.hp button{font:inherit;font-size:14px;border:1px solid var(--accent);color:var(--accent);background:transparent;border-radius:9px;padding:6px 14px;cursor:pointer}.hp-q{box-sizing:border-box;width:100%;font:inherit;font-size:16px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--card2,transparent);color:var(--text)}.hp .dim{color:var(--dim);font-size:13.5px}
body>.hp-ring{position:fixed;z-index:2147483000;pointer-events:none;border:3px solid #5ad1ff;border-radius:12px;box-shadow:0 0 0 4px rgba(90,209,255,.35),0 0 26px rgba(90,209,255,.8)}
body .hp-show{display:flex!important;opacity:1!important;visibility:visible!important;width:auto!important;overflow:visible!important}
body>.hp-tag{position:fixed;z-index:2147483000;pointer-events:none;max-width:min(340px,calc(100vw - 24px));background:#0b2a3a;color:#fff;border:1px solid #5ad1ff;border-radius:10px;padding:8px 12px;font:15px/1.4 Segoe UI,sans-serif}`; document.head.append(css);
  css.textContent += `.hp-scene{position:relative;overflow:hidden;margin:8px 0;border:1px solid var(--line);border-radius:10px;background:var(--bg,transparent);pointer-events:none;user-select:none}.hp-scene>.in{position:absolute;left:0;top:0;transform-origin:0 0}.hp-scene .at{position:absolute;box-sizing:border-box;border:3px solid #5ad1ff;border-radius:12px;box-shadow:0 0 0 3px rgba(90,209,255,.3)}.hp-scene.l{-webkit-mask-image:linear-gradient(90deg,transparent,#000 28px)}.hp-scene.r{-webkit-mask-image:linear-gradient(270deg,transparent,#000 28px)}.hp-scene.l.r{-webkit-mask-image:linear-gradient(90deg,transparent,#000 28px,#000 calc(100% - 28px),transparent)}
.hp-opts{position:absolute;box-sizing:border-box;padding:4px;border:1px solid var(--line);border-radius:10px;background:var(--solid,var(--bg2,#151b26));color:var(--text,var(--ink));font-size:14px;line-height:1.4;white-space:nowrap;box-shadow:0 8px 24px rgba(0,0,0,.35)}.hp-opts>div{padding:5px 12px 5px 26px;border-radius:7px;position:relative}.hp-opts>.on{background:color-mix(in srgb,var(--accent) 28%,transparent)}.hp-opts>.on::before{content:'✓';position:absolute;left:8px}.hp-opts>.g{padding-left:10px;font-size:12.5px;color:var(--dim)}.hp-opts>.more{color:var(--dim)}.hp-models{padding:6px 8px}.hp-models>.m{padding:6px 8px}.hp-models>.m.on::before{content:none}.hp-models>.m>span{float:right;margin-left:18px;font-size:12px;color:var(--dim)}.hp-models p{display:flex;gap:6px;margin:4px 0 0}.hp-models i{font-style:normal;font-size:12px;padding:1px 9px;border:1px solid var(--line);border-radius:999px}.hp-models i.on{border-color:var(--accent);color:var(--accent)}.hp-opts{transition:opacity .15s}.hp-opts.shut{opacity:0}.hp-opts>.hov{outline:2px solid #5ad1ff;outline-offset:-2px}.hp-hand{position:absolute;left:0;top:0;width:22px;height:22px;opacity:0;transition:transform .35s ease-in-out,opacity .2s}.hp-hand.down{filter:drop-shadow(0 0 5px #5ad1ff)}
.hp-ask{position:absolute;box-sizing:border-box;transform-origin:0 0;padding:16px 18px;border:2px solid #e0202c;border-radius:14px;background:var(--solid,var(--bg2,#151b26));color:var(--text,var(--ink));font-size:15px;line-height:1.45;opacity:0;transition:opacity .15s}.hp-ask.open{opacity:1}.hp-ask h3{margin:0 0 8px;font-size:19px}.hp-ask p{margin:0 0 9px}.hp-ask>div{display:flex;gap:10px;align-items:center}.hp-ask .hov{outline:3px solid #5ad1ff;outline-offset:2px}
.hp-scene button.hp-on{position:absolute;margin:0;visibility:hidden}.hp-scene.fc button.hp-on{visibility:visible}.hp-scene.fc::after{content:'';position:absolute;inset:0;border:4px solid #e0202c;border-radius:9px;box-shadow:inset 0 0 16px rgba(224,32,44,.55)}`;

  // ---------- one picture per entry: the row the control is in (the whole header, for example), the place marked, a list with its options open ----------
  // Drawn from the real window at that moment: it fits every theme and is never out of date. No stored pictures.
  const PROPS = 'display flex-direction flex-wrap align-items align-self justify-content gap color background-color background-image background-position background-size background-repeat border-top border-right border-bottom border-left border-radius font-family font-size font-weight font-style line-height letter-spacing text-transform text-align text-overflow padding margin box-shadow white-space overflow opacity visibility appearance position left top fill stroke stroke-width'.split(' ');
  const ROWS = ['#top', '#chat-head', '#tabs', '#composer', '.side-head'], LEAST = .8;      // below this size the words in the picture can't be read
  const shown = u => { const el = u && best(u); if (!el || el.closest('.hp')) return null; const l = el.matches('input') ? el.closest('label') || el : el; return seen(l) ? l : null; };
  const right = (e, el) => { try { const f = here(e).s[0]; return el.matches(f) || !!el.querySelector(f); } catch (x) { return false; } };      // only the control itself, never a stand-in ("Stop" is not there while "Send" is)
  // the look only: no ids, no names, no clicks, nothing typed. Every part and every word is put where it really stands, so the copy can't wrap or shift.
  const OK = /^(viewBox|d|points|x|y|x1|x2|y1|y2|cx|cy|r|rx|ry|width|height|src|type|checked|fill|stroke|stroke-width|transform)$/;
  function look(b, s) { for (const p of PROPS) b.style.setProperty(p, s.getPropertyValue(p)); Object.assign(b.style, { boxSizing: 'border-box', margin: '0', animation: 'none', transition: 'none' }); }
  function spot(b, r, P) { Object.assign(b.style, { position: 'absolute', left: r.x - P.x + 'px', top: r.y - P.y + 'px', right: 'auto', bottom: 'auto', width: r.width + 'px', height: r.height + 'px' }); }
  let want = null, got = null;      // the copy of the control itself
  function copy(a, P) {
    const s = getComputedStyle(a), r = a.getBoundingClientRect(), loose = s.display === 'contents'; if (/^(SCRIPT|STYLE)$/.test(a.tagName) || s.display === 'none' || !loose && (!r.width || !r.height)) return null;
    const form = /^(SELECT|INPUT|TEXTAREA)$/.test(a.tagName), svg = a.tagName.toLowerCase() === 'svg', b = a.cloneNode(form || svg), all = [b, ...b.querySelectorAll('*')]; if (a === want) got = b;
    for (const x of all) for (const n of [...x.attributes].map(y => y.name)) if (!OK.test(n)) x.removeAttribute(n);
    if (loose) { b.style.display = 'contents'; } else { look(b, s); spot(b, r, P); if (!form) { b.style.display = 'block'; b.style.padding = '0'; } }
    if (svg) { [...a.querySelectorAll('*')].forEach((x, i) => { const t = getComputedStyle(x); for (const p of ['fill', 'stroke', 'stroke-width', 'opacity']) all[i + 1].style.setProperty(p, t.getPropertyValue(p)); }); return b; }
    if (form) { if (a.tagName === 'SELECT') b.selectedIndex = a.selectedIndex; else if (!/^(checkbox|radio)$/.test(a.type)) { b.value = ''; b.textContent = ''; } return b; }
    const Q = loose ? P : { x: r.x + a.clientLeft, y: r.y + a.clientTop };
    for (const e of ['::before', '::after']) { const t = getComputedStyle(a, e); if (t.content === 'none' || t.content === 'normal' || t.position !== 'absolute') continue; const x = document.createElement('span'); look(x, t); Object.assign(x.style, { position: 'absolute', left: t.left, top: t.top, width: t.width, height: t.height }); b.append(x); }
    for (const n of a.childNodes) {
      if (n.nodeType === 1) { const c = copy(n, Q); if (c) b.append(c); }
      else if (n.nodeType === 3 && n.data.trim()) { const g = document.createRange(); g.selectNodeContents(n); const t = g.getBoundingClientRect(); if (!t.width) continue; const x = document.createElement('span'), one = g.getClientRects().length < 2; x.textContent = n.data.trim(); spot(x, t, Q); x.style.display = 'block'; x.style.lineHeight = one ? t.height + 'px' : s.lineHeight; x.style.whiteSpace = one ? 'nowrap' : 'normal'; if (one) x.style.width = 'max-content'; if (s.textOverflow === 'ellipsis' && one) { x.style.width = Math.min(t.width, Q.x + a.clientWidth - t.x) + 'px'; x.style.overflow = 'hidden'; x.style.textOverflow = 'ellipsis'; } b.append(x); }
    }
    return b;
  }
  function choices(el) {      // a list is shown with its options open, so everybody sees that there is a choice: the real ones, in their real order
    if (el.id === 'model' && window.ksModels && ksModels.look) { const w = ksModels.look(); w.classList.add('hp-opts'); return w; }      // this list is our own and says why
    const all = [...el.options].filter(o => !o.hidden), MAX = 8, on = Math.max(0, all.indexOf(el.selectedOptions[0])), from = Math.max(0, Math.min(on - 2, all.length - MAX)), some = all.slice(from, from + MAX), w = document.createElement('div'); w.className = 'hp-opts';
    w.innerHTML = some.map((o, i) => { const g = o.parentNode.label || '', was = i ? some[i - 1].parentNode.label || '' : ''; return (g && g !== was ? `<div class="g">${esc(g)}</div>` : '') + `<div${o.selected ? ' class="on"' : ''}>${esc(o.textContent.trim())}</div>`; }).join('') + (all.length > some.length ? `<div class="more">and ${all.length - some.length} more</div>` : ''); return w;
  }
  function scene(el, name, wide) {
    const row = el.closest(ROWS.join(',')); if (!row || row === el) return null; const R = row.getBoundingClientRect(), r = el.getBoundingClientRect(), box = document.createElement('div'), inn = document.createElement('div'), at = document.createElement('div');
    box.className = 'hp-scene'; box._of = el; box.setAttribute('role', 'img'); inn.className = 'in'; inn.inert = true; inn.style.width = R.width + 'px'; inn.style.height = R.height + 'px'; want = el; got = null; inn.append(copy(row, R)); want = null; at.className = 'at'; const x = Math.max(0, r.x - R.x - 5), y = Math.max(0, r.y - R.y - 5); Object.assign(at.style, { left: x + 'px', top: y + 'px', width: Math.min(R.width - x, r.width + 10) + 'px', height: Math.min(R.height - y, r.height + 10) + 'px' }); inn.append(at); box.append(inn);
    const list = el.matches('select') && el.options.length > 1 ? choices(el) : null; if (list) { list.style.left = x + 'px'; list.style.top = y + r.height + 14 + 'px'; list.style.minWidth = r.width + 'px'; inn.append(list); }
    box.setAttribute('aria-label', 'Where it is: ' + name + (list ? '. The choices: ' + [...el.options].map(o => o.textContent.trim()).join(', ') : ''));
    const k = Math.min(1, Math.max(LEAST, wide / R.width)), part = wide / k, from = Math.max(0, Math.min(R.width - part, x + r.width / 2 - part / 2)); inn.style.transform = `scale(${k}) translateX(${-from}px)`; box.classList.toggle('l', from > 1); box.classList.toggle('r', from + part < R.width - 1);
    const fc = el.id === 'full-btn' && got && window.ksFull && ksFull.look ? full(el, box, inn, at, got, k, from, wide) : null;
    box._fit = () => { box.style.height = Math.ceil(Math.max(k * R.height, list ? k * (list.offsetTop + list.offsetHeight + 8) : 0, fc ? fc() : 0)) + 'px'; }; return box;
  }
  const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Full control: click, the question, "Turn on", then the button says ON and the edge is red. A drawing: the real button is never pressed.
  function full(el, box, inn, at, mine, k, from, wide) {
    if (el.getAttribute('aria-pressed') === 'true') { box.classList.add('fc'); return null; }
    const { ask, on } = ksFull.look(), s = getComputedStyle(el), left = parseFloat(at.style.left) + 5, top = parseFloat(at.style.top) + 5; on.classList.add('hp-on'); on.style.cssText = `left:${left}px;top:${top}px;height:${el.offsetHeight}px;font-family:${s.fontFamily};font-size:${s.fontSize}`; inn.insertBefore(on, at);
    const after = [...mine.parentNode.children].filter(x => x !== mine && parseFloat(x.style.left) > parseFloat(mine.style.left)), was = after.map(x => parseFloat(x.style.left)), w = parseFloat(at.style.width);
    const turn = v => { const more = v ? Math.max(0, on.offsetWidth - el.offsetWidth) : 0; box.classList.toggle('fc', v); mine.style.visibility = v ? 'hidden' : s.visibility; after.forEach((x, i) => { x.style.left = was[i] + more + 'px'; }); at.style.width = w + more + 'px'; };
    box.setAttribute('aria-label', box.getAttribute('aria-label') + '. A click asks if you are sure. When it is on, the button says ON and the window has a red edge.');
    if (calm()) { box._still = () => turn(true); return null; }
    const z = .8, yes = ask.querySelector('.full-ctl'), y = k * (top + el.offsetHeight + 12); ask.className = 'hp-ask'; ask.inert = true; ask.style.cssText = `left:8px;top:${y}px;width:${(wide - 16) / z}px;transform:scale(${z})`; box.append(ask);
    const spot = () => [(8 + z * (yes.offsetLeft + yes.offsetWidth * .6)) / k + from, (y + z * (yes.offsetTop + yes.offsetHeight * .6)) / k], shut = () => { ask.classList.remove('open'); yes.classList.remove('hov'); };
    box._reset = () => { shut(); turn(false); };
    box._acts = (hand, to, cx, cy) => [() => { box._reset(); to(cx + 60, cy + 40); hand.style.opacity = 1; return 900; }, () => { to(cx, cy); return 650; }, () => { hand.classList.add('down'); ask.classList.add('open'); return 600; }, () => { hand.classList.remove('down'); return 2600; }, () => { to(...spot()); yes.classList.add('hov'); return 900; }, () => { hand.classList.add('down'); return 350; }, () => { hand.classList.remove('down'); shut(); turn(true); return 900; }, () => { hand.style.opacity = 0; return 2800; }];
    return () => y + z * ask.offsetHeight + 8;
  }
  // a list shows how it is used: the pointer clicks, the list opens, the pointer goes over each choice, and again. Short moves with rests between them, nothing runs while nobody can see it.
  function play(d, box) {
    const l = q('.hp-opts', box), at = q('.at', box), inn = q('.in', box); if (box._still) box._still(); if (!l && !box._acts || calm()) return;
    const hand = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); hand.setAttribute('viewBox', '0 0 22 22'); hand.setAttribute('class', 'hp-hand'); hand.innerHTML = '<path d="M4 2v15l4-4 2.6 6 2.8-1.2L10.8 12H17z" fill="#fff" stroke="#0b2a3a" stroke-width="1.4"/>'; if (box._acts) { const o = document.createElement('div'); o.className = 'in'; o.inert = true; o.style.transform = inn.style.transform; o.append(hand); box.append(o); } else inn.append(hand);
    const opts = !l ? [] : [...l.children].filter(x => !x.matches('.g,.more')), to = (x, y) => { hand.style.transform = `translate(${x}px,${y}px)`; }, cx = at.offsetLeft + at.offsetWidth * .7, cy = at.offsetTop + at.offsetHeight * .55; let timer = 0, n = 0, sees = false;
    const over = i => opts.forEach((o, j) => o.classList.toggle('hov', i === j)), still = () => { clearTimeout(timer); timer = 0; n = 0; hand.style.opacity = 0; hand.classList.remove('down'); if (l) l.classList.remove('shut'); if (box._reset) box._reset(); over(-1); box.dataset.play = '0'; };
    const acts = box._acts ? box._acts(hand, to, cx, cy) : [() => { l.classList.add('shut'); over(-1); to(cx + 60, cy + 40); hand.style.opacity = 1; return 500; }, () => { to(cx, cy); return 550; }, () => { hand.classList.add('down'); l.classList.remove('shut'); return 450; }, ...opts.map((o, i) => () => { hand.classList.remove('down'); to(l.offsetLeft + Math.min(l.offsetWidth - 26, 90), l.offsetTop + o.offsetTop + o.offsetHeight * .5); over(i); return 800; }), () => { over(-1); hand.style.opacity = 0; return 2200; }];
    const go = () => { if (!box.isConnected) { eye.disconnect(); document.removeEventListener('visibilitychange', look); return still(); } timer = setTimeout(go, acts[n++ % acts.length]()); };
    const look = () => { const on = sees && d.open && !document.hidden && box.isConnected; if (on && !timer) { box.dataset.play = '1'; go(); } else if (!on) still(); };
    const eye = new IntersectionObserver(x => { sees = x[x.length - 1].isIntersecting; look(); }); eye.observe(box); d.addEventListener('toggle', look); document.addEventListener('visibilitychange', look);
  }
  function dress(box) {      // drawn when an entry is opened, so the long list opens at once
    box.querySelectorAll('details[data-id]').forEach(d => { const put = () => { if (!d.open || d.querySelector('.hp-scene')) return; const e = list.find(x => x.id === d.dataset.id), el = e && shown(here(e)); if (!el || !right(e, el)) return; const words = d.querySelector('summary + div > div'); try { const p = scene(el, e.name, words.clientWidth - 2); if (p) { words.before(p); p._fit(); play(d, p); } } catch (x) { } }; d.addEventListener('toggle', put); put(); });
  }

  // ---------- searching: whole words, beginnings of words, and small typing mistakes ----------
  const SKIP = new Set('a an the i my me to do does did can could how what where is are it its of for in on with and or you your this that want need get please there be when why which into from'.split(' '));
  const words = t => String(t).toLowerCase().replace(/[\u2018\u2019]/g, "'").split(/[^a-z0-9\u00c0-\uffff'+]+/).filter(Boolean), stem = w => w.length > 4 ? w.replace(/(ing|ies|es|ed|s)$/, '') : w;
  const near = (a, b) => {      // one letter wrong, missing, too many, or two swapped
    if (a.length < 4 || Math.abs(a.length - b.length) > 1) return false; let i = 0; while (i < a.length && a[i] === b[i]) i++;
    return a.slice(i + 1) === b.slice(i + 1) || a.slice(i + 1) === b.slice(i) || a.slice(i) === b.slice(i + 1) || a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2);
  };
  const fit = (w, hay) => { let best = 0; const s = stem(w); for (const h of hay) { if (h === w) return 3; if (stem(h) === s || w.length > 2 && h.startsWith(w)) best = Math.max(best, 2); else if (near(w, h)) best = Math.max(best, 1); } return best; };
  function find(all, text) {
    const raw = words(text), ws = raw.filter(w => !SKIP.has(w)), use = ws.length ? ws : raw; if (!use.length) return all;
    const phrase = raw.join(' '), rows = all.map(e => { const name = words(e.name), say = words(e.say.join(' ')), what = words(e.what + ' ' + e.how.join(' ') + ' ' + (e.mhow || []).join(' ')); return { e, name, s: use.map(w => Math.max(fit(w, name) * 4, fit(w, say) * 3, fit(w, what))) }; });
    const rare = use.map((w, i) => Math.log(1 + all.length / (1 + rows.reduce((a, r) => a + (r.s[i] > 2 ? 1 : 0), 0))));      // a word that is everywhere ("change") says little
    return rows.map(({ e, name, s }) => {
      let n = 0, hit = 0; s.forEach((x, i) => { if (x) hit++; n += x * rare[i]; });
      if (e.say.some(x => x === phrase || words(x).filter(w => !SKIP.has(w)).join(' ') === use.join(' '))) n += 30; if (name.join(' ') === phrase) n += 36;
      return [hit / use.length, n, e];
    }).filter(x => x[0] >= .5 && x[1] > 1).sort((a, b) => b[0] - a[0] || b[1] - a[1]).slice(0, 12).map(x => x[2]);
  }

  // ---------- one entry ----------
  const here = e => magic() ? e.mui : e.ui;      // null = this function lives in the other layout
  function item(e, open) {
    const m = magic(), u = here(e), how = m && e.mui ? e.mhow || e.how : e.how, far = m && !u;
    return `<details data-id="${esc(e.id)}" ${open ? 'open' : ''}><summary>${esc(e.name)}</summary><div><div>${esc(e.what)}</div>${far ? '<div class="dim">This is in Developer, the screen with all buttons.</div>' : ''}<ol>${how.map(x => `<li>${esc(x)}</li>`).join('')}</ol>${(u || e.ui).s ? `<button type="button" data-hp="${esc(e.id)}">${far ? 'Show me in Developer' : 'Show me where'}</button>` : ''}</div></details>`;
  }
  function draw(box, text) {
    const t = text.trim(), hits = find(list, t); let g = '';
    box.innerHTML = !hits.length ? '<p>Nothing found. Try one simple word, like \u201Csave\u201D, or ask in the chat.</p>' : t ? hits.map((e, i) => item(e, i === 0)).join('') : hits.map(e => (e.g !== g ? `<h4>${esc(g = e.g)}</h4>` : '') + item(e)).join(''); dress(box);
  }
  async function fill(input, box) {
    box.classList.add('hp'); if (!list) box.innerHTML = '<p>One moment\u2026</p>';
    try { await get(); } catch (e) { box.innerHTML = '<p>Help can\u2019t be read right now. Try again in a moment.</p>'; return; }
    input.oninput = () => draw(box, input.value); draw(box, input.value); if (!q('#dialog:not(.hidden)') || input.closest('#dialog')) input.focus();      // the list came late: never away from a window opened meanwhile
  }

  // ---------- "Show me": opens what has to be open, then points at the real thing ----------
  let off = null, turn = 0;
  const seen = el => { if (!el || !el.isConnected || !el.getClientRects().length) return false; const s = getComputedStyle(el), r = el.getBoundingClientRect(); return s.visibility !== 'hidden' && +s.opacity > .05 && r.width > 3 && r.height > 3; };
  const free = el => { const r = el.getBoundingClientRect(), x = Math.min(innerWidth - 2, Math.max(1, r.x + r.width / 2)), y = Math.min(innerHeight - 2, Math.max(1, r.y + r.height / 2)), t = document.elementFromPoint(x, y); return !!t && (el.contains(t) || t.contains(el)); };
  const best = u => { for (const s of u.s || []) { let a = []; try { a = [...document.querySelectorAll(s)]; } catch (e) { } const x = a.reverse().find(seen); if (x) return x; } return null; };
  // some buttons only show under the mouse: they stay visible while they are pointed at
  let held = null; const hold = s => { let x = null; try { x = [...document.querySelectorAll(s)].pop(); } catch (e) { } const h = x && x.closest('#messages .acts, #chats .x'); if (!h) return; h.classList.add('hp-show'); held = h; };
  const drop = () => { if (held) held.classList.remove('hp-show'); held = null; };
  function point(el, e) {
    const keep = held; held = null; if (off) off(); held = keep; const ring = document.createElement('div'), tag = document.createElement('div'); ring.className = 'hp-ring th-top'; tag.className = 'hp-tag th-top'; ring.dataset.id = e.id; tag.setAttribute('role', 'status'); tag.textContent = 'Here: ' + e.name; document.body.append(ring, tag);
    const put = () => { if (!seen(el)) return off && off(); const r = el.getBoundingClientRect(), p = 6, x = Math.max(3, r.x - p), y = Math.max(3, r.y - p), w = Math.min(innerWidth - 3, r.right + p) - x, h = Math.min(innerHeight - 3, r.bottom + p) - y; Object.assign(ring.style, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px' });
      const b = tag.getBoundingClientRect(), under = y + h + 10 + b.height < innerHeight; Object.assign(tag.style, { left: Math.max(8, Math.min(innerWidth - b.width - 8, x)) + 'px', top: (under ? y + h + 8 : Math.max(8, y - b.height - 10)) + 'px' }); };
    const tick = setInterval(put, 100), stop = setTimeout(() => off && off(), 7000); const gone = () => off && off(); setTimeout(() => { if (ring.isConnected) for (const k of ['pointerdown', 'input']) document.addEventListener(k, gone, true); }, 300);          // typing too: the tag lay on the answer
    off = () => { clearInterval(tick); clearTimeout(stop); for (const k of ['pointerdown', 'input']) document.removeEventListener(k, gone, true); ring.remove(); tag.remove(); drop(); off = null; }; put();
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches && ring.animate) ring.animate([{ opacity: 1 }, { opacity: .35 }, { opacity: 1 }], { duration: 900, iterations: 4 });
  }
  async function show(id) {
    const me = ++turn; if (off) off(); await get(); const e = list.find(x => x.id === id); if (!e) return false;
    if (typeof closeModals === 'function') closeModals(); { const v = q('#view-pop'); if (v && seen(v)) q('#adv-btn').click(); }      // an open menu would lie on top of the button
    if (magic() && !e.mui) { await KSMagic.exit(); await wait(250); }
    const u = here(e); if (!u || !u.s) return false;
    try {
      if (u.gear) { const l = q('.mg-leave'); if (l && l.hidden) q('.mg-gear').click(); }
      if (u.tab) { document.body.classList.remove('nopanel'); openTab(u.tab); }
      if (u.dialog) await ({ settingsDialog, skillsDialog, mcpDialog, modelsDialog, health: healthDialog }[u.dialog])();
      if (u.call === 'openPalette') openPalette(); if (u.call === 'names' && window.KSLabels) await KSLabels.page(); if (u.call === 'view') { const v = q('#view-pop'); if (!v || !seen(v)) q('#adv-btn').click(); }
    } catch (x) { }
    let el = null; drop(); if (u.s[0]) hold(u.s[0]);
    for (let i = 0; i < 20 && me === turn; i++) {
      await wait(150); el = best(u); if (el && el.matches(u.s[0])) break; if (i > 7 && el) break;
      if (i === 3 && !el) for (const m of ['#more-btn', '#tab-more']) { const b = q(m), hidden = (u.s || []).map(s => q(s)).find(Boolean); const p = q(m === '#more-btn' ? '#more-pop' : '#tab-more-menu'); if (b && seen(b) && hidden && p && p.contains(hidden)) { b.click(); break; } }
    }
    if (me !== turn) return false;
    if (!el) { const t = 'It isn\u2019t shown right now. ' + (magic() && e.mhow || e.how)[0]; if (magic()) KSMagic.say(t, 7000); else toast(t, 7000); return false; }
    el.scrollIntoView({ block: 'nearest', inline: 'nearest' }); await wait(60); if (!free(el)) { el.scrollIntoView({ block: 'center' }); await wait(60); }
    point(el, e); return true;
  }
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-hp]'); if (b) { e.preventDefault(); show(b.dataset.hp); } });

  // ---------- where Help is opened ----------
  function page() { dialog('<h3>Help</h3><input class="hp-q" type="search" placeholder="What do you want to do? For example: save, dark, slow" aria-label="Search the help" autocomplete="off"><div id="hp-page"></div>'); return fill(q('.hp-q'), q('#hp-page')); }
  function open() { if (magic()) return page(); document.body.classList.remove('nopanel'); if (typeof closeModals === 'function') closeModals(); openTab('help'); }
  window.loadHelp = () => { const i = q('#help-q'); i.placeholder = 'What do you want to do? For example: save, dark, slow'; return fill(i, q('#help-list')); };      // the Help tab of Developer calls this
  document.addEventListener('keydown', e => { if (e.key === 'F1') { e.preventDefault(); open(); } });
  const put = () => {      // Settings in Magic
    const m = q('#magic .th-set'); if (!m || q('#mg-help')) return; const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), b = document.createElement('button');
    t.textContent = 'Help'; r.className = 'row'; w.innerHTML = 'How everything works<small>Or press F1</small>'; b.type = 'button'; b.id = 'mg-help'; b.className = 'plain'; b.textContent = 'Open'; b.onclick = page; r.append(w, b); m.append(t, r);
  };
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true); put();
  window.KSHelp = { show, open, choices, find: t => get().then(l => find(l, t)), list: get };
})();
