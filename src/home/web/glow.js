// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// glow.js (0.2.17): a soft light around the whole window while the AI works, in the colours of the look. Another colour, standing still, while it waits for you. Nothing when it rests.
// It costs next to nothing: four thin strips, drawn once, that only fade up and down in five small steps a second. While a game runs there is none. With less motion wished (Windows setting), or on a PC that draws without a real graphics card, it simply stays lit; without a card as a plain line, because there even a soft edge is mixed again into every picture the page draws.
// The red edge of Full control stays on top and outside; the glow then sits just inside it.
(() => {
  'use strict';
  const B = document.body, q = s => document.querySelector(s), calm = matchMedia('(prefers-reduced-motion: reduce)');
  const COLOURS = {      // [working, waiting for you]
    glass: ['#c9ecff', '#ffd24a'], bubble: ['#1593cf', '#e07a00'], cube: ['#cdc3ff', '#ffd96a'], core: ['#a8f03c', '#ffcf4d'], ripple: ['#ffe2a8', '#7fe6ff'], silk: ['#9fd4ff', '#ffd98a'],
    acyber: ['#4fd0ff', '#f5e61a'], aglass: ['#8fd4ff', '#ffcf80'], abubble: ['#27d3ea', '#ffc81a'], acube: ['#9d95ff', '#ff8a3c'], acore: ['#8dff2e', '#ffd057'], aripple: ['#6fe9ee', '#ff8d99'], asilk: ['#86aaff', '#ffd9a0']
  };
  const css = document.createElement('style'); css.textContent = `
#ks-glow{position:fixed;inset:0;z-index:2147482000;pointer-events:none;visibility:hidden;--g:var(--acc,#2f6fdf);--w:#ffb02e;--c:var(--g);--line:3px;--deep:30px}
body.light #ks-glow{--w:#d97a00}
#ks-glow.work,#ks-glow.wait{visibility:visible}#ks-glow.wait{--c:var(--w);--line:5px;--deep:36px}
#ks-glow i{position:absolute;contain:strict;pointer-events:none;opacity:.8;background:linear-gradient(var(--to),var(--c) var(--line),color-mix(in srgb,var(--c) 48%,transparent) var(--line),color-mix(in srgb,var(--c) 17%,transparent) 48%,transparent)}
#ks-glow.work:not(.still) i{will-change:opacity}#ks-glow.wait i{opacity:1}
#ks-glow i:nth-child(1){--to:to bottom;top:0;left:0;right:0;height:var(--deep)}#ks-glow i:nth-child(2){--to:to top;bottom:0;left:0;right:0;height:var(--deep)}
#ks-glow i:nth-child(3){--to:to right;top:0;bottom:0;left:0;width:var(--deep)}#ks-glow i:nth-child(4){--to:to left;top:0;bottom:0;right:0;width:var(--deep)}
#ks-glow.still{--deep:4px}#ks-glow.still.wait{--deep:6px}#ks-glow.still i{background:var(--c);opacity:1}
body.fullcontrol #ks-glow{inset:5px}
${Object.entries(COLOURS).map(([k, [g, w]]) => `body[data-th="${k}"] #ks-glow{--g:${g};--w:${w}}`).join('\n')}
@media print{#ks-glow{display:none!important}}`;
  const el = document.createElement('div'); el.id = 'ks-glow'; el.className = 'th-top'; el.setAttribute('aria-hidden', 'true'); el.innerHTML = '<i></i><i></i><i></i><i></i>'; const strips = [...el.children];
  const app = () => (typeof S !== 'undefined' && S) || {}, themes = () => window.KSThemes, kept = k => { const t = themes(); return !t || !t.parts.on || t.parts.on(k); };
  let state = '', was = false, ended = 0, timer = 0, t0 = 0, beat = 0;
  let still = null, asked = 0, slow = 0, since = 0, steps = 0, halted = 0, where = '';      // still: this PC draws too slowly for a breathing light. Only kept until the app closes, so the next start looks again
  const CARD = '#messages .approve button,#mg-later button';
  const spot = () => (app().chat && app().chat.id) + '|' + (app().sent || 0);      // anything sent anew is new work
  function now() {
    const s = app(), l = s.lastStatus || {}, over = performance.now() - halted < 4000 && where === spot(), here = !over && !!(s.busy || q('#magic .kc-entry.busy'));      // over: just stopped; the page may look busy once more until the server is done
    if (was && !here) ended = Date.now();      // that answer just ended: a status asked for before, or right then, still tells the old story
    was = here; const old = (l._asked || l._at || 0) < ended + 1500;
    if (q(CARD) || (l.waiting_approval || []).length && !old) return 'wait';
    return here || !old && !over && (l.reply_streaming || l.generating || (l.jobs || []).some(j => j.state === 'running' && !j.hidden)) ? 'work' : '';
  }
  const gaming = () => { const l = app().lastStatus || {}; return /game/i.test(l.mode || '') || !!(l.playing || l.modes && l.modes.game); }, fade = v => strips.forEach(x => { x.style.opacity = v; });
  function noCard() {      // Windows Sandbox, virtual machines, a missing driver: the processor draws every step of the whole window
    try {
      const c = document.createElement('canvas'); c.width = c.height = 1; const gl = c.getContext('webgl'); if (!gl) return true;
      const i = gl.getExtension('WEBGL_debug_renderer_info'), who = String(gl.getParameter(i ? i.UNMASKED_RENDERER_WEBGL : gl.RENDERER)), end = gl.getExtension('WEBGL_lose_context'); if (end) end.loseContext();
      return /swiftshader|llvmpipe|softpipe|basic render|software|\bwarp\b/i.test(who);
    } catch (e) { return true; }
  }
  function rest() { still = true; el.classList.add('still'); move(); }
  function timed() {      // how long until the page gets to draw this step? Looked at for five seconds each time work begins. Three or more slow ones in a row, over two seconds: no more steps
    if (asked || ++steps > 25) return; const t = asked = performance.now();
    requestAnimationFrame(() => {
      if (asked !== t) return; asked = 0; if (performance.now() - t < 100) { slow = 0; return; }
      if (!slow++) since = t; if (slow > 2 && performance.now() - since >= 2000) rest();
    });
  }
  function pulse() {      // one slow breath in 4.8 seconds; between the steps the page has nothing to do
    if (document.hidden || window.KSUnseen) return; timed(); fade((.74 - .25 * Math.cos((performance.now() - t0) / 4800 * 2 * Math.PI)).toFixed(3));
  }
  function look() {
    const n = kept('glow') && !gaming() && !(themes() && themes().state.playing) ? now() : (now(), ''); if (n === state) return;
    state = n; el.classList.toggle('work', n === 'work'); el.classList.toggle('wait', n === 'wait'); move();
  }
  function move() {      // only while it works and somebody can see it
    clearInterval(timer); timer = 0; asked = slow = steps = 0; fade(''); if (state !== 'work' || document.hidden || window.KSUnseen || calm.matches) return;
    if (still === null && (still = noCard())) el.classList.add('still'); if (still) return;
    t0 = performance.now() - 1200; pulse(); timer = setInterval(pulse, 200);
  }
  // KryoSuite's own look has sounds too: in Developer nobody else tells themes.js that something begins or ends
  function tell() { const t = themes(); if (t && t.parts.plain && t.parts.plain() && !B.classList.contains('magic')) t.status(/^Waiting on/.test(app().turnWhat || '') ? app().turnWhat : ''); }
  document.addEventListener('click', e => { if (themes() && e.target.closest && e.target.closest('#stop-btn,.mg-send.stopping')) themes().parts.stopped(); if (e.target.closest && e.target.closest('#stop-btn,.mg-send.stopping')) { halted = performance.now(); where = spot(); } }, true);
  // the other Developer looks ask only every 0.4 seconds: an answer that fails at once would go unheard
  function turned() { look(); const t = themes(); if (t && t.parts.plain && !B.classList.contains('magic')) t.status(''); }
  function start() {
    document.head.append(css); B.append(el); document.addEventListener('visibilitychange', move); document.addEventListener('ks-seen', move); calm.addEventListener('change', move); beat = setInterval(() => { look(); tell(); }, 250); look();
    const b = q('#stop-btn'); if (b) new MutationObserver(turned).observe(b, { attributes: true, attributeFilter: ['class'] });      // at once, also when it stops
    const m = q('#messages'); if (m) new MutationObserver(l => { if (l.some(x => x.addedNodes.length || x.removedNodes.length)) look(); }).observe(m, { childList: true });
    const d = q('#dialog'); if (d) new MutationObserver(() => { const t = themes(), shut = d.classList.contains('hidden'); if (d._shut !== shut) { d._shut = shut; if (t && t.parts.plain && t.parts.plain()) t.parts.ui(shut ? 'close' : 'open'); } }).observe(d, { attributes: true, attributeFilter: ['class'] });
    if (d) d._shut = d.classList.contains('hidden');
  }
  window.KSGlow = { look, get state() { return state; }, get still() { return !!still; }, COLOURS };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
