// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// inuse.js ( part 1) - the context bar below the chat opens the settings of the model in use: context size, KV cache quality, temperature. All numbers come from the server, worked out for this PC.
(() => {
  'use strict';
  const q = s => document.querySelector(s), e = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), mb = n => KSSize.saidMb(n);
  let pop = null, v = null, pick = null, ask = null, timer = 0, slide = 0, from = null;
  const css = document.createElement('style');
  css.textContent = `.meter .iu-open{cursor:pointer}.meter .iu-open:hover{color:var(--text)}.meter .iu-open:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:6px}
#inuse{position:fixed;z-index:70;box-sizing:border-box;width:min(560px,calc(100vw - 16px));overflow:auto;padding:16px 18px;border:1px solid var(--line);border-radius:16px;background:var(--solid,var(--card));color:var(--text);box-shadow:0 18px 50px #0008;font-size:14px;line-height:1.45}
#inuse h4{margin:0;font-size:15px}#inuse section+section{margin-top:16px;padding-top:14px;border-top:1px solid var(--line)}#inuse p{margin:4px 0 8px;color:var(--dim)}#inuse .iu-h{display:flex;align-items:baseline;justify-content:space-between;gap:10px;flex-wrap:wrap}
#inuse button{font:inherit;font-size:13px;padding:5px 12px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--text);cursor:pointer}#inuse button:disabled{opacity:.55;cursor:default}#inuse button:focus-visible,#inuse input:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
#inuse .iu-go{border:2px solid var(--accent);font-weight:600}#inuse .iu-def{color:var(--dim)}
#inuse .iu-r{display:grid;grid-template-columns:58px 92px 1fr auto;gap:2px 10px;align-items:baseline;width:100%;box-sizing:border-box;text-align:left;border-radius:10px;border-color:transparent;padding:7px 10px;font-size:14px}#inuse .iu-r:hover{background:var(--card2)}#inuse .iu-r.on{border-color:var(--accent);background:var(--card2)}
#inuse .iu-r b{font-variant-numeric:tabular-nums}#inuse .iu-r small{color:var(--dim);font-size:12.5px}#inuse .iu-r .iu-t{font-variant-numeric:tabular-nums;color:var(--dim);font-size:12.5px;white-space:nowrap}#inuse .iu-more{padding:2px 10px 10px}#inuse .iu-more p{color:var(--text)}
#inuse .iu-seg{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}#inuse .iu-seg button.on{border-color:var(--accent);background:var(--card2);font-weight:600}#inuse input[type=range]{width:100%;accent-color:var(--accent)}#inuse input[type=number]{font:inherit;width:110px;padding:4px 8px;border:1px solid var(--line);border-radius:8px;background:transparent;color:var(--text)}
#inuse .iu-warn{color:var(--warn)}@media (max-width:560px){#inuse .iu-r{grid-template-columns:52px 84px 1fr}#inuse .iu-r .iu-t{grid-column:3}}`;
  document.head.appendChild(css);
  const FIT = { fits: 'Fits', slower: 'Part in RAM', no: 'Doesn\u2019t fit', '': 'Not known' };
  const TEMP = { Precise: 'Keeps to the most likely words. Good for facts, numbers and code.', Balanced: 'A mix. Good for everyday chats.', Creative: 'Dares unusual words. Good for stories and ideas, more mistakes with facts.' };
  const model = () => (S.chat && S.chat.model) || (q('#model') || {}).value || '', chat = () => S.chat && S.chat.id && S.chat.id !== 'new' ? S.chat.id : '';
  const word = n => n % 1048576 === 0 ? n / 1048576 + 'M' : n % 1024 === 0 ? n / 1024 + 'K' : n.toLocaleString('en');
  const back = (what, now, d, say) => d == null ? '' : now === d ? '<small class="iu-def">This is the default</small>' : `<button type="button" class="iu-def" data-do="def" data-w="${what}">Back to default: ${e(say || d)}</button>`;
  const row = r => `<button type="button" class="iu-r${r.n === pick ? ' on' : ''}" data-n="${r.n}" aria-expanded="${r.n === pick}"><b>${e(r.word)}</b><span>${r.now ? 'In use' : FIT[r.fit]}</span><small>${e(r.good)}</small><span class="iu-t">${r.speed ? (r.real ? r.speed : 'about ' + (r.speed < 10 ? r.speed : Math.round(r.speed))) + ' tok/s' : ''}</span></button>` +
    (r.n === pick ? `<div class="iu-more"><p${r.fit === 'no' || r.beyond ? ' class="iu-warn"' : ''}>${e(r.say)}${r.memory != null ? ` The KV cache takes ${mb(r.memory)}. All together: ${r.card ? mb(r.card) + ' of graphics memory, ' : ''}${mb(r.ram)} of normal memory.` : ''}${r.speed ? r.real ? ' The speed was measured here.' : ' The speed is an estimate.' : ''}</p>${!r.now && v.used > r.n ? `<p class="iu-warn">This chat is longer than ${e(r.word)}. With your next message KryoSuite sums up its older part for the model. You still see the whole chat, but the model then knows the older part only as a summary.</p>` : ''}${r.now ? '' : `<button type="button" class="iu-go" data-do="size"${v.doing ? ' disabled' : ''}>Use ${e(r.word)}${r.fit === 'no' ? ' anyway' : ''}</button>${r.fit === 'no' ? ' <small>If it doesn\u2019t load, the size before comes back by itself.</small>' : ''}`}</div>` : '');
  function html() {
    if (!v) return '<p role="status">Looking at this PC\u2026</p>'; return inner() + (window.KSUsage ? '<section><button type="button" data-do="usage">View my usage</button></section>' : '');
  }
  function inner() {
    if (v.error) return `<p role="alert">${e(v.error)}</p>`;
    if (!v.can) return `<p>${e(v.why)}</p>`;
    const k = (v.kvs || []).find(x => x.now), t = v.temp, busy = v.doing ? `<p role="status"><b>Loading ${e(v.label)} with ${v.doing.ctx ? e(word(v.doing.ctx)) : e(v.doing.kv || 'the new settings')}\u2026</b> Your chat stays as it is.</p>` : v.last && !v.last.ok ? `<p role="alert" class="iu-warn">${e(v.last.say)}</p>` : '';
    return `${busy}${ask ? `<div role="alert" style="margin-bottom:12px"><p class="iu-warn">${e(ask.say)}</p><button type="button" class="iu-go" data-do="sure">Use ${e(word(ask.b.ctx))}</button> <button type="button" data-do="no">Keep ${e(word(v.ctx))}</button></div>` : ''}<section><div class="iu-h"><h4>Context size</h4>${back('ctx', v.ctx, v.default, v.default && word(v.default))}</div><p>How much of this chat ${e(v.label)} keeps in mind. ${e(v.more)}</p>${v.sizes.map(row).join('')}
      <div style="margin-top:8px"><label>Another size, in tokens: <input type="number" min="1024" step="1024" data-own></label> <button type="button" data-do="own"${v.doing ? ' disabled' : ''}>Use this size</button></div></section>
      <section><div class="iu-h"><h4>KV cache quality</h4>${back('kv', v.kv, v.kv_default)}</div><p>The KV cache is the memory that holds the context. Smaller leaves room for a bigger context.</p><div class="iu-seg">${(v.kvs || []).map(x => `<button type="button" data-kv="${x.v}" class="${x.now ? 'on' : ''}" aria-pressed="${!!x.now}"${v.doing ? ' disabled' : ''} title="${e(x.say)}">${x.v}${x.memory != null ? ', ' + mb(x.memory) : ''}</button>`).join('')}</div><p>${e(k ? k.v + ': ' + k.say : 'The two halves are set differently in the model list.')}</p></section>
      ${t ? `<section><div class="iu-h"><h4>Temperature</h4><span data-tback>${back('temp', t.now, t.default)}</span></div><p>For this chat, from the next message on.</p><input type="range" min="0" max="2" step="0.1" value="${t.now}" data-temp aria-label="Temperature"${chat() ? '' : ' disabled'}><div><b data-tn>${t.now}, ${e(t.word)}</b> <span data-ts>${e(TEMP[t.word])}</span></div>${chat() ? '' : '<p>Write the first message, then it can be set for this chat.</p>'}</section>` : ''}`;
  }
  function draw() { if (!pop) return; const y = pop.scrollTop, a = document.activeElement, at = a && pop.contains(a) ? a.dataset.n ? `[data-n="${a.dataset.n}"]` : a.dataset.kv ? `[data-kv="${a.dataset.kv}"]` : '' : null, own = (pop.querySelector('[data-own]') || {}).value; pop.innerHTML = html(); pop.scrollTop = y; if (own) pop.querySelector('[data-own]').value = own; if (at != null) { const f = at && pop.querySelector(at); (f || pop).focus({ preventScroll: true }); } place(); }
  function place() { const r = q('#ctx-bar').getBoundingClientRect(); pop.style.left = Math.max(8, Math.min(r.left, innerWidth - pop.offsetWidth - 8)) + 'px'; pop.style.bottom = (innerHeight - r.top + 10) + 'px'; pop.style.maxHeight = Math.max(160, r.top - 24) + 'px'; }
  async function load() {
    clearTimeout(timer); const was = pop, x = await api('/api/inuse?model=' + encodeURIComponent(model()) + (chat() ? '&chat=' + chat() : '')).catch(x => ({ error: x.message })); if (!pop || pop !== was) return;
    const busy = v && v.doing; v = x; if (pick == null || busy && !v.doing) pick = v.ctx; if (busy && !v.doing) { api('/api/state').then(s => { modelsChanged(s); if (S.chat && v && v.can) updateCtx(v.used || S.chat.last_prompt_tokens, v.ctx); }).catch(() => { }); } draw(); if (v.doing) timer = setTimeout(load, 900);
  }
  async function set(b) { const r = await api('/api/inuse', { model: model(), used: v && v.used || 0, ...b }).catch(x => ({ error: x.message })); if (r.error) return toast(r.error, 6000); if (r.longer) { ask = { b, say: r.say }; return draw(); } ask = null; load(); }
  async function heat(t) { if (!chat()) return; await api('/api/chats/' + chat(), { temp: t }).catch(x => toast(x.message, 6000)); if (S.chat) { if (t == null) delete S.chat.temp; else S.chat.temp = t; } load(); }
  function close(focus) { if (!pop) return; clearTimeout(timer); pop.remove(); pop = null; v = null; pick = null; ask = null; const b = q('#ctx-text'); if (b) { b.setAttribute('aria-expanded', 'false'); if (focus) b.focus(); } }
  function open() {
    if (pop) return close(true); pop = document.createElement('div'); pop.id = 'inuse'; pop.tabIndex = -1; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Context size, KV cache quality and temperature'); document.body.appendChild(pop); q('#ctx-text').setAttribute('aria-expanded', 'true'); draw(); pop.focus(); load();
    pop.addEventListener('click', ev => {
      const b = ev.target.closest('button'); if (!b) return;
      if (b.dataset.do === 'usage') { const c = chat(); close(); return KSUsage.page(c); }
      if (b.dataset.n) { pick = +b.dataset.n === pick ? 0 : +b.dataset.n; return draw(); }
      if (b.dataset.kv) return b.classList.contains('on') ? null : set({ kv: b.dataset.kv });
      if (b.dataset.do === 'size') return set({ ctx: pick, sure: true });          // the warning stands right above this button
      if (b.dataset.do === 'sure') return set({ ...ask.b, sure: true }); if (b.dataset.do === 'no') { ask = null; return draw(); }
      if (b.dataset.do === 'own') { const n = Math.round(+pop.querySelector('[data-own]').value); return n ? set({ ctx: n }) : pop.querySelector('[data-own]').focus(); }
      if (b.dataset.do === 'def') return b.dataset.w === 'temp' ? heat(null) : set(b.dataset.w === 'kv' ? { kv: v.kv_default } : { ctx: v.default });
    });
    pop.addEventListener('input', ev => { if (ev.target.dataset.temp == null) return; const t = +ev.target.value, w = t < 0.5 ? 'Precise' : t <= 1.1 ? 'Balanced' : 'Creative'; pop.querySelector('[data-tn]').textContent = t + ', ' + w; pop.querySelector('[data-ts]').textContent = TEMP[w]; clearTimeout(slide); slide = setTimeout(() => heat(t), 350); });
  }
  function init() {
    const t = q('#ctx-text'), b = q('#ctx-bar'); if (!t || !b) return; const SAY = 'Context: how much of this chat the model keeps in mind. Click to change the context size, the KV cache quality and the temperature.';
    for (const x of [t, b]) { x.classList.add('iu-open'); x.title = SAY; x.addEventListener('click', open); }
    t.tabIndex = 0; t.setAttribute('role', 'button'); t.setAttribute('aria-haspopup', 'dialog'); t.setAttribute('aria-expanded', 'false'); t.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); open(); } });
    document.addEventListener('keydown', ev => { if (pop && ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); close(true); } }, true);          // wherever the keyboard is: a button that was just drawn anew has lost it
    document.addEventListener('mousedown', ev => { if (pop && !pop.contains(ev.target) && ev.target !== t && ev.target !== b) close(); }, true); addEventListener('resize', () => pop && place()); if (typeof tabLeaves === 'function') tabLeaves('#inuse', '#ctx-text', () => close());
  }
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', init) : init();
})();
