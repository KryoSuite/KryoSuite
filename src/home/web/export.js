// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// export.js: a saved chat tells everything that stood on the screen: each step in its order with the same words, whether it worked and how long it took,
// what KryoSuite said in between, and one line of numbers under each answer. What a step found stays out unless it is asked for: it can be long or private.
(() => {
  'use strict';
  const time = s => s == null ? '' : s < 9.95 ? Math.round(s * 10) / 10 + ' s' : s < 59.5 ? Math.round(s) + ' s' : s < 3600 ? Math.floor(Math.round(s) / 60) + ' min ' + Math.round(s) % 60 + ' s' : Math.floor(s / 3600) + ' h ' + Math.floor(s % 3600 / 60) + ' min';
  const n_ = n => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, ','), words = c => typeof c === 'string' ? c : (c || []).filter(p => p.type === 'text').map(p => p.text).join('\n');
  const last = t => String(t || '').split('__').pop(), one = t => String(t || '').replace(/\s+/g, ' ').trim();
  const how = t => t == null ? 'no result came back' : /^Set aside/.test(t) ? 'set aside for your OK' : /^Not (?:done|run|made|split)\b/.test(t) ? 'not done' : /^Error|declined|Blocked/.test(t) ? 'did not work' : 'worked';
  const ENDS = { L: 'stopped at the step limit', S: 'stopped by you', P: 'paused by KryoSuite', E: 'ended with an error', X: 'cut off' };
  function numbers(r) {
    if (!r) return ''; const l = r.l || [], o = l.reduce((n, s) => n + (s.o || 0), 0), i = l.reduce((n, s) => n + (s.i || 0), 0), k = r.k || {}, w = (k.wr || 0) + (k.th || 0);
    return [r.n ? r.n + (r.n === 1 ? ' step' : ' steps') : '', r.hn ? r.hn + ' steps by helpers' : '', r.s ? time(r.s) : '', i ? 'read ' + n_(i) + ' tokens' : '', o ? 'wrote ' + n_(o) + ' tokens' : '', o && w > .2 ? 'about ' + (o / w).toFixed(1) + ' tokens per second' : '', ENDS[r.w] || ''].filter(Boolean).join(', ');
  }
  // say = the words of a step as on the screen, who = the heading of an answer
  function text(chat, { say, who, found = false } = {}) {
    const ms = chat.messages || [], out = ['# ' + (chat.title || 'Chat')], res = {}; ms.forEach(m => { if (m.role === 'tool') res[m.tool_call_id] = m; });
    const real = m => m.role === 'user' && !m.auto && !m.mid;
    for (let a = 0; a < ms.length;) {
      let b = a; if (real(ms[a])) { out.push('## You\n\n' + words(ms[a].content)); b = a + 1; }
      let e = b; while (e < ms.length && !real(ms[e])) e++;
      const part = ms.slice(b, e), body = []; a = Math.max(e, a + 1);
      const rec = (part.filter(m => m.stp).pop() || {}).stp, tools = [...((rec || {}).l || []).flatMap(s => s.t || []), ...((rec || {}).lt || [])], notes = ((rec || {}).y || []).slice(); let at = 0, round = 0, no = 0;
      const note = t => { const x = '> KryoSuite: ' + one(t); if (one(t) && body[body.length - 1] !== x) body.push(x); };
      part.forEach(m => {
        if (m.role === 'notice') { const i = notes.findIndex(y => one(y[1]) === one(m.content)); if (i >= 0) notes.splice(i, 1); return note(m.content); }
        if (m.role === 'user' && m.mid) return body.push('**You, while it worked:** ' + words(m.said || m.content));
        if (m.role !== 'assistant' || m.draft) return;
        round++; while (notes.length && notes[0][0] < round) note(notes.shift()[1]);
        if (words(m.content).trim()) body.push(words(m.content).trim());
        (m.tool_calls || []).forEach(c => {
          let args = {}; try { args = JSON.parse(c.function.arguments || '{}'); } catch (x) { } const r = res[c.id], name = c.function.name, t = r && words(r.content), h = how(r ? t : null);
          let k = at; while (k < tools.length && last(tools[k].t) !== last(name)) k++; const rec1 = tools[k]; if (rec1) at = k + 1;
          body.push(`${++no}. ${say(name, args)} (${[h, rec1 && rec1.s != null ? time(rec1.s) : ''].filter(Boolean).join(', ')})` + (h === 'did not work' || h === 'not done' ? ': ' + one(t).replace(/^(Error|Blocked|Not done|Not run): */, '').slice(0, 200) : ''));
          if (found && r && t.trim()) { const f = '`'.repeat(Math.max(3, ...(t.match(/`+/g) || []).map(x => x.length + 1))); body.push(f + 'text\n' + t.trim() + '\n' + f); }
        });
      });
      notes.forEach(y => note(y[1])); const num = numbers(rec); if (num) body.push('*' + num + '*');
      if (body.length) out.push('## ' + who(part.find(m => m.role === 'assistant') || {}) + '\n\n' + body.join('\n\n'));
    }
    return out.join('\n\n') + '\n';
  }
  function save(found) {
    const c = S.chat, H = { claude: 'Claude Code', opencode: 'OpenCode' }, who = m => { const h = m.harness || c.harness; return (h && h !== 'direct' ? 'KryoSuite with ' + (((S.harnesses || []).find(x => x.id === h) || {}).label || H[h] || h) : 'KryoSuite') + (c.model ? ', ' + modelName(c.model) : ''); };
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text(c, { say: stepWords, who, found })], { type: 'text/markdown' })); a.download = ((c.title || 'chat').replace(/[^\w -]/g, '').trim() || 'chat') + '.md'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  function ask() {
    if (!S.chat || !(S.chat.messages || []).length) return toast('This chat is still empty.', 4000);
    if (!S.chat.messages.some(m => m.role === 'tool')) return save(false);          // no steps, nothing to choose
    dialog('<h3>Save this chat</h3><div class="form"><p>A text file with every message and every step: what it did, whether it worked and how long it took.</p><label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="ex-found" style="width:auto"> Include what each step found</label><p style="color:var(--dim)">That can be long, and it can hold text from your own files.</p><div><button type="button" class="primary" id="ex-go">Save</button></div></div>');
    document.querySelector('#ex-go').onclick = () => { const f = document.querySelector('#ex-found').checked; closeModals(); save(f); };
  }
  if (typeof window !== 'undefined') window.KSExport = { text, save, ask }; if (typeof module !== 'undefined') module.exports = { text };
})();
