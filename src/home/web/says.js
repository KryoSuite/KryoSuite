// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// says.js - says what a choice does. An empty chat: the intro card for the method that is picked (Chat, Workflow, Plan), gone with the first message.
// Every other switch, and the method in a chat that has begun: one short line above the box, with when it counts. It goes with the next message, with another chat or with its x.
(() => {
  'use strict';
  const q = s => document.querySelector(s), CARD = {
    chat: ['Method: Chat', 'You write, and the AI answers or does the job right away.', 'Best for questions and small jobs.', ['It asks only when something important is missing.', 'A step that could change or delete something of yours still asks for your OK first.', 'You can change the method at any time, also in the middle of a chat.']],
    workflow: ['Method: Workflow', 'The AI also follows working rules for careful work: say what will be made, do one step at a time, check each step.', 'Best for bigger jobs that should go the same careful way every time.', ['It takes longer than Chat, because it looks before it changes something and checks afterwards.', 'The rules are instructions for the AI. A weaker model can still miss one.', 'Your own \u201CRules for every chat\u201D (Settings) count in all three methods.']],
    plan: ['Method: Plan', 'The AI writes a plan first. Nothing is changed until you say yes.', 'Best when you want to see and correct the way before it starts.', ['Reading files and looking things up is free. Changing, making or starting something is held back by KryoSuite itself, not only by asking the AI.', 'Is something in the plan wrong? Just say what. You get a new plan.', 'A yes counts for that plan. The next wish gets a plan of its own.']] };
  const css = document.createElement('style'); css.textContent = `
    #ks-intro{max-width:560px;margin:0 auto 18px;padding:14px 18px;text-align:left;border:1px solid var(--line);border-left:3px solid var(--acc);border-radius:12px;background:var(--bg3);color:var(--fg);font-size:15px;line-height:1.5} #ks-intro b{display:block;font-size:17px;margin-bottom:4px} #ks-intro p{margin:0 0 6px} #ks-intro .best{color:var(--fg);opacity:.85} #ks-intro summary{cursor:pointer;font-size:14px;min-height:24px} #ks-intro ul{margin:6px 0 0;padding-left:20px;font-size:14px}
    #ks-says{margin:0 12px 6px;font-size:14px;line-height:1.45;color:var(--fg)} #ks-says:empty{display:none} #ks-says div{display:flex;gap:10px;align-items:flex-start;padding:6px 6px 6px 12px;margin-top:4px;border:1px solid var(--line);border-left:3px solid var(--acc);border-radius:8px;background:var(--bg3);transition:opacity .4s} #ks-says span{flex:1} #ks-says button{min-width:28px;min-height:28px;padding:0;border:0;background:none;color:inherit;cursor:pointer;font-size:16px} body.magic #ks-says{display:none}`; document.head.appendChild(css);
  const begun = () => !!S.chat && (!!(S.chat.messages || []).length || S.busy || !!q('#messages .msg')), own = () => ((S.chat || {}).harness || 'direct') === 'direct';
  // when it counts: after = 'step' (before the next step), 'msg' (with the next message)
  const when = after => !S.busy ? '' : after === 'step' ? ' It counts from the next step on.' : ' The answer that is being written goes on as before; it counts from your next message.';
  let open = ''; const top = () => { const m = q('#messages'); if (m && !begun()) { m.scrollTop = 0; requestAnimationFrame(() => { if (!begun()) m.scrollTop = 0; }); } };      // an empty chat is read from its beginning
  function put() {
    const e = q('#messages .empty'); let c = q('#ks-intro'); if (!e || !S.chat || document.body.classList.contains('magic')) return c && c.remove();
    const k = CARD[S.chat.kind] ? S.chat.kind : 'chat', x = CARD[k]; if (c && c.dataset.k === k && e.contains(c)) return; if (c) c.remove();
    c = document.createElement('div'); c.id = 'ks-intro'; c.dataset.k = k; c.setAttribute('role', 'status'); c.innerHTML = `<b>${esc(x[0])}</b><p>${esc(x[1])}</p><p class="best">${esc(x[2])}</p><details${open === S.chat.id + k ? ' open' : ''}><summary>How it works</summary><ul>${x[3].map(t => `<li>${esc(t)}</li>`).join('')}</ul></details>`;
    c.querySelector('details').ontoggle = ev => { open = ev.target.open ? S.chat.id + k : ''; top(); }; e.prepend(c); top();
  }
  let of = null;
  const box = () => { let b = q('#ks-says'); if (!b) { b = document.createElement('div'); b.id = 'ks-says'; b.setAttribute('role', 'status'); const c = q('#composer'); if (!c) return null; c.before(b); } return b; };
  function clear() { const b = q('#ks-says'); if (b) b.replaceChildren(); }
  // at most two lines: the newest stays until the next message, the one before it goes by itself after a few seconds, but never under the mouse
  const fade = d => { if (!d.isConnected || d === d.parentNode.lastChild) return void (d.isConnected && (d._old = 0)); if (d.parentNode.matches(':hover, :focus-within')) return void setTimeout(() => fade(d), 1500); d.style.opacity = 0; setTimeout(() => d.remove(), 450); };
  const shows = () => begun() && !document.body.classList.contains('magic');
  function say(key, text) {
    const b = box(); if (!b || !text) return; const was = b.querySelector(`[data-k="${key}"]`); if (was) was.remove(); of = S.chat && S.chat.id;
    const d = document.createElement('div'), t = document.createElement('span'), x = document.createElement('button'); d.dataset.k = key; t.textContent = text; x.type = 'button'; x.textContent = '\u00D7'; x.title = 'Hide this line'; x.setAttribute('aria-label', x.title); x.onclick = () => d.remove(); d.append(t, x); b.append(d); while (b.children.length > 2) b.firstChild.remove(); if (b.children.length > 1 && !b.firstChild._old) { const o = b.firstChild; o._old = 1; setTimeout(() => fade(o), 7000); }
  }
  function method(k) {
    if (!begun()) { put(); return; }
    say('kind', { chat: 'Method: Chat. The AI answers or does the job right away.' + when('step'), workflow: 'Method: Workflow. The AI also follows the working rules for careful, step by step work from here on.' + when(own() ? 'step' : 'msg'), plan: 'Method: Plan. The AI writes a plan and changes nothing until you say yes.' + when('step') }[k]);
  }
  const name = s => { const o = s.selectedOptions && s.selectedOptions[0]; return o ? o.textContent.replace(/^\W+/, '').trim() : s.value; };
  const TOOL = { studio: ['Studio', 'The AI can make pictures, videos, songs, voices and 3D models here.', 'No pictures, videos, songs or 3D models here, unless a job needs it: then KryoSuite switches it on and tells you.'], files: ['Files', 'The AI can read and write files and build programs here.', 'The AI leaves your files alone here, unless a job needs it: then KryoSuite switches it on and tells you.'],
    desk: ['Desktop', 'The AI can see your screen and use your mouse and keyboard.', 'The AI no longer sees your screen or moves your mouse.'], pc: ['PC control', 'The AI can open your programs and work in their windows.', 'The AI no longer opens or operates your programs.'], browser: ['Browser', 'The AI can open web pages in a browser of its own and click there.', 'The AI no longer opens web pages in a browser. Plain web searches need Studio only.'] };
  function told(e) {
    if (!begun()) return;
    if (e.id === 'model') say('model', 'Model: ' + name(e) + ' answers in this chat now.' + (S.busy ? when('msg') : ' It is loaded when you send, so the first answer can take longer.'));
    else if (e.id === 'harness') say('harness', 'Harness: ' + name(e) + ' does the work in this chat now. It decides how the AI uses its tools.' + when('msg'));
    else if (e.id === 'thinking') say('thinking', (/off|none/i.test(e.value) ? 'Thinking is off: quicker answers, more mistakes on hard questions.' : 'Thinking: ' + name(e).replace(/^Think: /, '') + '. More thinking takes longer and helps with hard questions.') + when(own() ? 'step' : 'msg'));
    else if (e.id === 'private') say('private', e.checked ? 'Private is on: this chat is saved only on this PC, and the AI looks nothing up online. A command you allow could still go online.' + when('step') : 'Private is off: web search is possible in this chat again.' + when('msg'));
    else if (e.dataset.group && TOOL[e.dataset.group]) { const t = TOOL[e.dataset.group]; say('g-' + e.dataset.group, t[0] + (e.checked ? ' is on. ' + t[1] : ' is off. ' + t[2]) + when(e.checked ? 'msg' : 'step')); }
  }
  document.addEventListener('change', ev => { const e = ev.target; if (!e || !e.matches || !e.matches('#model,#harness,#thinking,#private,[data-group]')) return; setTimeout(() => told(e), 0); });
  // the words Method and Priority in the header: gone where they would push it into one more row (wide letters of a look, a narrow window)
  let fitting = 0; const fit = () => { fitting = 0; const t = q('#top'); if (!t || document.body.classList.contains('magic')) return; t.classList.add('hd-no'); const h = t.offsetHeight; t.classList.remove('hd-no', 'hd-less'); if (t.offsetHeight > h) t.classList.add('hd-less'); if (t.offsetHeight > h) t.classList.add('hd-no'); }, soon = () => { if (!fitting) fitting = setTimeout(fit, 120); };
  addEventListener('resize', soon); new MutationObserver(soon).observe(document.body, { attributes: true, attributeFilter: ['class', 'data-theme', 'style'] }); if (document.fonts) { document.fonts.ready.then(soon); document.fonts.addEventListener('loadingdone', soon); } const g = q('#mode-now'); if (g) new MutationObserver(soon).observe(g, { childList: true, characterData: true, subtree: true }); new MutationObserver(soon).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-theme', 'style'] }); if (q('#top')) new ResizeObserver(soon).observe(q('#top')); setTimeout(soon, 1500);
  window.KSSays = { put, say, shows, clear, method, full: on => { if (begun()) say('full', on ? 'Full control is on: nothing asks you any more in this chat, waiting steps go ahead.' : 'Full control is off: steps that can change something ask you again.'); }, priority: m => { const own = ((((window.S || (typeof S !== 'undefined' ? S : 0)) || {}).lastStatus || {}).modes || {}).say, t = own && own[m] ? 'Priority: ' + ({ work: 'AI', desk: 'Shared', game: 'Sidekick' }[m] || m) + '. ' + own[m] : { work: 'Priority: AI. The AI may use as much of the graphics card and memory as it can make good use of. Your other programs keep running, but heavy ones can get slow.', desk: 'Priority: Shared. The AI makes more room for your other programs. Answers can be slower.', game: 'Priority: Sidekick. Only a small, light model is loaded. It is there when you ask it something.' }[m]; if (t && begun()) say('priority', t + ' Loading it takes a moment.'); } };
  setInterval(() => { if (typeof S === 'undefined') return; if (of && (!S.chat || S.chat.id !== of)) { clear(); of = null; } put(); }, 400);
  put();
})();
