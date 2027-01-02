// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// compare.js: Compare gets a second page: the same question to every chat engine (KryoSuite, Claude Code, OpenCode),
// one after another, word for word, answers side by side. Each one uses its own private chat that is thrown away afterwards.
(() => {
  'use strict';
  const css = document.createElement('style');
  css.textContent = `.modal .box.wide:has(.ce){width:min(1240px,94vw)}.cmp-tabs{margin-bottom:10px}.cmp.ce>div{min-width:0;overflow-wrap:anywhere}.ce h4{margin:0 0 6px}.ce .dim{font-weight:400}@media (max-width:900px){.cmp.ce{flex-direction:column}}`;
  document.head.appendChild(css);
  const two = window.compareDialog; if (typeof two !== 'function') return;
  const body = () => document.querySelector('#dialog-body');
  const tabs = on => {
    const d = document.createElement('div'); d.className = 'seg cmp-tabs';
    d.innerHTML = `<button type="button" title="Ask two AI models the same question">Two models</button><button type="button" title="Ask the same model through each harness: KryoSuite, Claude Code and OpenCode">Harnesses</button>`;
    d.children[on].classList.add('on'); d.children[0].onclick = () => open(0); d.children[1].onclick = () => open(1);
    body().querySelector('h3').after(d);
  };
  let run = null;
  function open(page) {
    if (run) run.stop();
    if (page === 0) { two(); tabs(0); const g = document.querySelector('#cmp-go'); if (g) g.title = 'Ask both models, one after the other'; ['#cmp-a', '#cmp-b'].forEach(s => { document.querySelector(s).title = 'Pick a model'; }); return; }
    const list = S.harnesses && S.harnesses.length ? S.harnesses : [{ id: 'direct' }, { id: 'claude', label: 'Claude Code' }, { id: 'opencode', label: 'OpenCode' }].filter(h => !(window.KS_OFF || []).includes(h.id));
    const name = h => h.id === 'direct' ? 'KryoSuite' : h.label || h.id;
    dialog(`<h3>Compare side by side</h3><div class="form"><textarea id="ce-q" rows="3" placeholder="Type your question..." title="Sent exactly as you type it"></textarea>
      <div style="display:flex;gap:8px;align-items:center"><select id="ce-m" title="The AI model all of them use">${S.state.models.map(m => `<option value="${esc(m.id)}">${m.uncensored ? '\uD83D\uDD13 ' : ''}${esc(m.label || m.id)}</option>`).join('')}</select><button class="primary" id="ce-go" type="button" title="Ask each harness, one after another">Ask all ${list.length}</button><button id="ce-stop" type="button" class="danger hidden" title="Stop asking. Answers already here stay.">Stop</button></div>
      <div class="dim" id="ce-note">They answer one after another, with the tools this chat has switched on. These test chats are not kept.</div>
      <div class="cmp ce">${list.map(h => `<div data-ce="${esc(h.id)}"><h4>${esc(name(h))} <span class="dim">waiting</span></h4><div class="flow"></div></div>`).join('')}</div></div>`);
    tabs(1);
    const sel = document.querySelector('#ce-m'); if (S.chat && [...sel.options].some(o => o.value === S.chat.model)) sel.value = S.chat.model;
    document.querySelector('#ce-go').onclick = () => go(list, name).catch(e => { console.warn('[compare]', e); toast('That did not work. Please try again.', 5000); });
    document.querySelector('#ce-stop').onclick = () => run && run.stop();
  }
  function sameModel(id, list) {  // Claude Code and OpenCode need the long-memory version: use it for all, so the test is fair
    const m = S.state.models.find(x => x.id === id) || {}, need = Math.max(0, ...list.map(h => h.min_ctx || 0)), big = S.state.models.find(x => x.id === String(id).replace(/-32k$/, ''));
    return (m.ctx || 0) < need && big && big.id !== id ? big.id : id;
  }
  async function go(list, name) {
    const text = document.querySelector('#ce-q').value; if (!text.trim()) { toast('Type a question first.'); return; }
    if (S.busy) { toast('Wait until the answer in your chat is finished, then try again.', 5000); return; }
    const root = body().querySelector('.ce'), sel = document.querySelector('#ce-m'), goB = document.querySelector('#ce-go'), stopB = document.querySelector('#ce-stop');
    const model = sameModel(sel.value, list); sel.value = model;
    const me = run = { stopped: false, chat: null, stop() { me.stopped = true; if (me.chat) api('/api/stop', { chat_id: me.chat }).catch(() => { }); } };
    const gone = () => !document.contains(root) || document.querySelector('#dialog').classList.contains('hidden');
    const watch = setInterval(() => { if (gone() && !me.stopped) me.stop(); }, 500);  // closing the window ends the test
    goB.disabled = true; stopB.classList.remove('hidden');
    root.querySelectorAll('[data-ce]').forEach(c => { c.querySelector('.flow').innerHTML = ''; c.querySelector('.dim').textContent = 'waiting'; });
    try { for (const h of list) { const col = root.querySelector(`[data-ce="${CSS.escape(h.id)}"]`); if (me.stopped) { col.querySelector('.dim').textContent = 'not asked'; continue; } await ask(h, col, text, model, me, name(h)); } }
    finally { clearInterval(watch); goB.disabled = false; stopB.classList.add('hidden'); if (run === me) run = null; }
  }
  async function ask(h, col, text, model, me, label) {
    const info = col.querySelector('.dim'), t0 = Date.now(), secs = () => ((Date.now() - t0) / 1000).toFixed(1) + ' s'; let fail = '', words = 0;
    const tick = setInterval(() => { info.textContent = (words ? 'writing ' : 'thinking ') + secs(); }, 500);
    let chat = null;
    try {
      chat = await api('/api/chats', { model, harness: h.id, kind: 'chat', thinking: (S.chat && S.chat.thinking) || undefined, groups: (S.chat && S.chat.groups) || undefined, project: (S.chat && S.chat.project) || null, private: true, handsoff: false });
      if (me.stopped) return;
      me.chat = chat.id;
      const r = await fetch('/api/send', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chat_id: chat.id, chat, text }) });
      if (!r.ok) throw new Error('no answer');
      const rd = r.body.getReader(), dec = new TextDecoder(); let buf = '', end = false;
      while (!end) {
        const { value, done } = await rd.read(); if (done) break; buf += dec.decode(value, { stream: true }); let i;
        while ((i = buf.indexOf('\n\n')) >= 0) {
          const raw = buf.slice(0, i); buf = buf.slice(i + 2); const ev = (raw.match(/^event: (.*)$/m) || [])[1]; let d = (raw.match(/^data: (.*)$/m) || [])[1]; try { d = JSON.parse(d); } catch (e) { }
          if (ev === 'delta') { words++; appendText(col, d); } else if (ev === 'approval') approvalCard(col, d); else if (ev === 'error') fail = String(d); else if (ev === 'done') end = true;
          else if (ev === 'tool_start') toolCard(col, d.id, d.tool, d.args); else if (ev === 'tool_end') finishTool([...col.querySelectorAll('.tool')].find(x => x.dataset.id === String(d.id)), { text: d.text });
        }
      }
    } catch (e) { fail = fail || e.message; }
    finally { clearInterval(tick); me.chat = null; if (chat) api('/api/chats/' + chat.id + '?own=1', undefined, 'DELETE').catch(() => { }); if (me.stopped) info.textContent = 'stopped'; }
    info.textContent = me.stopped ? 'stopped' : fail ? 'no full answer' : secs();
    if (!me.stopped && (fail || !words)) {
      const n = document.createElement('div'); n.className = 'dim'; n.textContent = label + ' could not finish this one. The others are not affected.'; col.querySelector('.flow').appendChild(n);
      if (fail) { console.warn('[compare]', h.id, fail); const x = document.createElement('details'); x.innerHTML = '<summary title="The technical message, for fixing it">Details</summary><pre style="white-space:pre-wrap"></pre>'; x.querySelector('pre').textContent = fail.slice(0, 800); n.after(x); }
    }
  }
  const start = () => { const b = document.querySelector('#compare-btn'); if (b) { b.onclick = () => open(0); b.title = 'Ask the same question twice: two models, or each harness, side by side'; } };
  window.compareDialog = () => open(0);
  if (typeof COMMANDS !== 'undefined') { const c = COMMANDS.find(x => x[0] === '/compare'); if (c) { c[1] = 'Compare models or harnesses side by side'; c[2] = () => open(0); } }
  start();
})();
