// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// readme.js - the readme inside KryoSuite and "Tell us". Shown by itself once after the first install (welcome) and once after an update (what's new since the own version); later under Settings and Help.
(() => {
  'use strict';
  const q = (s, e = document) => e.querySelector(s), el = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x !== undefined) n.textContent = x; return n; };
  const css = document.createElement('style'); css.textContent = `.rm{font-size:15px;line-height:1.55;overflow-wrap:anywhere}.rm h4{margin:16px 0 4px}.rm ul{margin:4px 0;padding-left:20px}.rm li{margin:5px 0}.rm details{border-bottom:1px solid var(--line)}.rm summary{cursor:pointer;padding:10px 2px;font-weight:600}.rm-b{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:16px}.rm-b .r{flex:1}.rm>.rm-b:last-child,.rm form>.rm-b:last-child{position:sticky;bottom:-12px;margin:16px -12px -12px;padding:12px;background:var(--bg2);border-top:1px solid var(--line)}.rm label{display:block;margin:12px 0 4px}.rm textarea,.rm input[type=text],.rm-q{box-sizing:border-box;width:100%;font:inherit;padding:10px;border:1px solid var(--line);border-radius:9px;background:var(--bg);color:var(--ink)}.rm pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:44vh;overflow:auto;border:1px solid var(--line);border-radius:9px;padding:12px;font:13px/1.5 Consolas,monospace}.rm-kinds{display:grid;grid-template-columns:repeat(auto-fit,minmax(9em,1fr));gap:10px;margin:12px 0}.rm-kinds button{font:inherit;font-size:1.05em;padding:16px 10px;border:2px solid var(--line);border-radius:12px;background:var(--bg);color:var(--ink);cursor:pointer}.rm-kinds button[aria-pressed=true]{border-color:var(--accent);font-weight:700}.rm-kinds button[aria-pressed=true]::before{content:'\\2713\\00a0'}.rm :is(button,summary,textarea,input):focus-visible{outline:3px solid var(--accent);outline-offset:2px}.rm form{margin:0;min-width:0}.rm input[type=file]{max-width:100%;box-sizing:border-box;font:inherit}.rm-kinds button{min-width:0;overflow-wrap:anywhere}.rm summary{min-height:1.5em}`; document.head.append(css);
  const rich = (n, t) => { for (const p of String(t).split(/(\*\*[^*]+\*\*|`[^`]+`)/)) if (p) n.append(/^\*\*/.test(p) ? el('b', '', p.slice(2, -2)) : /^`/.test(p) ? el('code', '', p.slice(1, -1)) : p); return n; };
  const list = (box, rows) => { let ul = null; for (const [k, t] of rows) { if (k === 'li') { if (!ul) box.append(ul = el('ul')); ul.append(rich(el('li'), t)); } else { ul = null; box.append(rich(el(k === 'p' ? 'p' : 'h4'), t)); } } return box; };
  const fold = (title, fill) => { const d = el('details'), s = el('summary', '', title); d.append(s); let done = false; const go = () => { if (!done) { done = true; fill(d); } }; d.addEventListener('toggle', () => d.open && go()); return d; };
  const version = v => box => { for (const [p, ls] of v.parts) { box.append(el('h4', '', p)); list(box, ls.map(x => ['li', x])); } };
  const button = (t, f, main) => { const b = el('button', main ? 'primary' : '', t); b.type = 'button'; b.onclick = f; return b; };
  const open = title => { dialog('<div class="rm" id="rm"></div>'); const b = q('#rm'); b.append(el('h3', '', title)); return b; };
  const known = d => (d.sections.find(s => s.id === 'known') || {}).rows || [];

  async function show(how) {
    let d; try { d = await api('/api/readme'); } catch (e) { return; }
    if (!d.sections.length) { if (!how) toast('The readme isn\u2019t there. Please run the setup again.', 6000); return; }
    const b = open(how === 'welcome' ? 'Welcome to KryoSuite' : how === 'update' ? 'KryoSuite is now ' + d.version : 'KryoSuite ' + d.version);
    const one = d.since.length === 1, news = () => d.since.forEach((v, i) => { if (i || how !== 'update') return b.append(fold('What\u2019s new in ' + v.n, version(v))); b.append(el('h3', '', 'What\u2019s new in ' + v.n)); version(v)(b); });
    const steps = plain => { if (!plain) return b.append(fold('First steps, downloads, undo and uninstall', x => list(x, d.welcome.slice(2)))); list(b, d.welcome.slice(2)); };          // what matters now stands there as text, not in a box
    if (how === 'welcome') { b.append(el('p', '', (d.welcome[1] || [])[1] || '')); steps(true); }
    else {
      b.append(el('p', '', how === 'update' ? (d.from ? 'You had ' + d.from + '. ' + (one ? 'This is new since then.' : 'Everything since then is below, newest first.') : 'You updated. The newest changes are below; older ones are further down.') + ' Your chats, settings, creations and models are as they were.' : 'This page lies on your PC and needs no internet.'));
      news(); if (how !== 'update') steps(false);
    }
    for (const s of d.sections) if (s.id !== 'steps') b.append(s.id === 'known' ? fold(s.title, x => {
      const i = el('input', 'rm-q'), out = el('div'); i.type = 'search'; i.placeholder = 'Search the known issues'; i.setAttribute('aria-label', i.placeholder); x.append(i, out);
      const draw = () => { const w = i.value.trim().toLowerCase(), rows = known(d); out.textContent = ''; const hit = w ? rows.filter(r => r[0] !== 'h2' && r[1].toLowerCase().includes(w)) : rows; list(out, hit); if (!hit.length) out.append(el('p', '', 'Nothing about that. Please tell us.')); }; i.oninput = draw; draw();
    }) : fold(s.title, x => list(x, s.rows)));
    if (how === 'welcome') news();
    const by = d.maker && el('p', 'rm-by', 'Made by ' + d.maker + '.');
    if (d.older.length) b.append(fold('Older versions', x => d.older.forEach(v => x.append(fold(v.n, version(v))))));
    if (by) b.append(by);
    const f = el('div', 'rm-b'); f.append(button('Tell us', () => tell()), el('span', 'r'), button(how === 'welcome' ? 'Start' : 'Close', () => closeModals(), true)); b.append(f);
    if (how) { const m = new MutationObserver(() => { if (q('#dialog').classList.contains('hidden') || !q('#rm') || !b.isConnected) { m.disconnect(); api('/api/readme', {}).catch(() => { }); } }); m.observe(q('#dialog'), { attributes: true, childList: true, subtree: true }); }
    q('#dialog .box').scrollTop = 0;
  }

  // ---------- Tell us: one box, plain words ----------
  const KINDS = [['bug', 'Something is broken', 'What did you do, and what happened?'], ['suggestion', 'I have an idea', 'What should KryoSuite be able to do?'], ['other', 'Something else', 'Tell us in your own words.']];
  let kept = { kind: 'bug', text: '', contact: '' }, picture = '';
  // a small yellow button beside every real problem. Not beside what the person can put right (a full drive, no internet, a wrong file), and not again once this problem was sent from this version.
  const NOT_OURS = /switched off: |too full|(?:drive|disk)\b.{0,20} is full|isn.t online|PC online\?|another drive|sign in|too long a name|isn.t a chat model|can.t see pictures|longer than the model|picture could not be read|you blocked|Close KryoSuite|somebody else put|already (?:a different|something)|being added right now|a link to another place|couldn.t reach its page|under that name|isn.t there any more|(?:drive|folder) isn.t there|^Type a name|on the list any more|only has a part|no model file KryoSuite can use|ends? in \.gguf|can fetch from/i;
  const TOLD = 'ks-told', told = () => { try { return JSON.parse(localStorage.getItem(TOLD)) || []; } catch (e) { return []; } };
  const same = (said, where) => where + '|' + String(said).toLowerCase().replace(/\u2019/g, "'").replace(/["\u201C][^"\u201D]*["\u201D]|[a-z]:[\\/]\S*|[\d.,]+/g, '#').slice(0, 160);
  const esc2 = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const report = (said, where) => !said || NOT_OURS.test(said) || told().includes(same(said, where)) ? '' : ` <button type="button" class="ks-rep" data-said="${esc2(said)}" data-where="${esc2(where)}" title="Opens a message to KryoSuite\u2019s maker with this problem already filled in. You see everything before it goes out.">Report this</button>`;
  // saved at the moment it is shown, also when nobody presses the button. What the server has written down itself (Add features, update) isn't saved a second time before a click
  const noted = new Map(), saved = (said, where) => { const k = same(said, where); if (!noted.has(k)) noted.set(k, window.KSProblems ? KSProblems.note(said, { code: where === 'update' ? 'update failed' : where !== 'chat' ? 'other' : /(?:did ?n.t|did not|could ?n.t|could not|failed to) (?:be )?load|not enough memory/i.test(said) ? 'model not loaded' : 'answer failed', part: where }) : Promise.resolve({})); return noted.get(k); };
  const problem = (box, said, where) => { if (!box || box.querySelector('.ks-rep')) return; if (said && window.KSProblems) { noted.delete(same(said, where)); saved(said, where); } const h = report(said, where); if (h) { const p = el('p', 'ks-rep-p'); p.innerHTML = h; box.append(p); } };
  let about = '';
  async function tellAbout(id, mark) { kept = { kind: 'bug', text: '', contact: kept.contact, problem: id }; about = mark || ''; await tell(true); }
  async function tellProblem(said, where) { const r = await saved(said, where); await tellAbout(r && r.id || '', same(said, where)); }
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('.ks-rep'); if (!b) return; e.preventDefault(); e.stopPropagation(); tellProblem(b.dataset.said, b.dataset.where); }, true);
  const rc = el('style'); rc.textContent = '.ks-rep{all:revert;cursor:pointer;font:600 12.5px/1.2 inherit;font-family:inherit;color:#1f1800!important;background:#f5c518!important;border:1px solid #a88400!important;border-radius:7px;padding:5px 10px;margin:4px 0;min-height:26px;box-shadow:none;text-shadow:none;white-space:nowrap}.ks-rep:hover{background:#ffd94a!important}.ks-rep:focus-visible{outline:2px solid currentColor;outline-offset:2px}.ks-rep-p{margin:6px 0 0}'; document.head.append(rc);
  const post = b => api('/api/tell', b).catch(e => ({ error: e && e.message && e.message.length < 200 ? e.message : 'That didn\u2019t work. Please try again.' }));
  async function tell(own) {
    if (!own) { about = ''; kept.problem = ''; }
    let st = { waiting: [], can: false, contact: '' }; try { st = await api('/api/tell'); } catch (e) { }
    const b = open('What would you like to tell us?'), form = el('form'), kinds = el('div', 'rm-kinds'), msg = el('p', 'rm-say'); b.append(form); msg.setAttribute('role', 'status'); const say = x => { msg.textContent = x; };
    kinds.setAttribute('role', 'group'); kinds.setAttribute('aria-label', 'What is it about?'); picture = '';
    const tl = el('label'), t = el('textarea'); t.rows = 6; t.maxLength = 6000; t.value = kept.text; t.id = 'rm-text'; tl.htmlFor = t.id; t.oninput = () => { kept.text = t.value; fresh(); };
    const pick = k => { kept.kind = k; tl.textContent = kept.problem ? 'The problem is filled in already. Want to add something? You can leave this empty.' : KINDS.find(x => x[0] === k)[2]; for (const x of kinds.children) x.setAttribute('aria-pressed', String(x.dataset.k === k)); fresh(); };
    for (const [k, name] of KINDS) { const x = button(name, () => { pick(k); t.focus(); }); x.dataset.k = k; kinds.append(x); }
    const cl = el('label', '', 'Want an answer? Tell us how to reach you. You can leave this empty.'), c = el('input'); c.type = 'text'; c.maxLength = 120; c.value = kept.contact; c.id = 'rm-contact'; cl.htmlFor = c.id; c.oninput = () => { kept.contact = c.value; fresh(); };
    // what goes out is always the text that this page can show: made new when a word changes
    let made = null; const make = async () => { const want = JSON.stringify(kept); if (!made || made.want !== want) { const r = await post({ do: 'show', ...kept }); if (r.error) { say(r.error); return null; } made = { ...r, want }; } return made; };
    const all = el('details'), sum = el('summary', '', 'See what gets sent'), pre = el('pre'); all.append(sum, pre); let timer = 0;
    const paint = async () => { if (!all.open) return; if (!kept.text.trim() && !kept.problem) { pre.textContent = 'Write something first, then you see it here.'; return; } const r = await make(); if (r) pre.textContent = r.text; };
    function fresh() { say(''); clearTimeout(timer); timer = setTimeout(paint, 400); } all.addEventListener('toggle', paint);
    const more = el('details'), pl = el('label', '', 'Add a picture. It is only kept in the saved file; Send takes words only.'), p = el('input'); p.type = 'file'; p.accept = 'image/png,image/jpeg,image/webp'; p.id = 'rm-pic'; pl.htmlFor = p.id;
    p.onchange = () => { picture = ''; const f = p.files[0]; if (!f) return; if (f.size > 8 << 20) { p.value = ''; return say('This picture is too big. Please take a smaller one.'); } const r = new FileReader(); r.onload = () => { picture = String(r.result); }; r.readAsDataURL(f); };
    const store = async () => { const r = await make(); if (!r) return t.focus(); const s = await post({ do: 'save', id: r.id, picture }); say(s.error || 'Saved. The folder with the file is open now. Give the file to the person you got KryoSuite from.'); };
    more.append(el('summary', '', 'More'), pl, p); if (st.can) { const w = el('div', 'rm-b'); w.append(button('Save as file', store)); more.append(w); }
    const go = el('button', 'primary', st.can ? 'Send' : 'Save as file'); go.type = 'submit';
    form.onsubmit = async e => {
      e.preventDefault(); if (go.disabled) return; if (!kept.text.trim() && !kept.problem) { say('Please write a few words first.'); return t.focus(); } if (!st.can) return store();
      go.disabled = true; say('One moment \u2026'); const r = await make(); if (!r) { go.disabled = false; return; }
      const s = await post({ do: 'send', id: r.id }); if (!s.sent) { made = null; go.disabled = false; return say(s.say || s.error || 'That didn\u2019t work. Please try again.'); }
      if (about) { try { localStorage.setItem(TOLD, JSON.stringify([...told(), about].slice(-60))); } catch (x) { } document.querySelectorAll('.ks-rep').forEach(x => { if (same(x.dataset.said, x.dataset.where) === about) x.remove(); }); about = ''; }
      kept = { kind: 'bug', text: '', contact: '' }; const d = open('Thank you, it\u2019s on its way.'), f = el('div', 'rm-b'), x = button('Close', () => closeModals(), true); f.append(el('span', 'r'), x); d.append(f); x.focus();
    };
    const f = el('div', 'rm-b'); f.append(button('Back', () => own ? closeModals() : show()), el('span', 'r'), go);
    if (kept.problem) { kinds.style.display = 'none'; t.rows = 3; all.open = true; setTimeout(paint, 0); }
    form.append(kinds, tl, t, el('p', 'rm-who', 'Don\u2019t write anything private here. This is sent as you type it.'), cl, c, all, more); if (st.contact) form.append(el('p', '', st.contact));
    if (st.waiting.length) { const w = el('details'); w.append(el('summary', '', 'Not sent yet (' + st.waiting.length + ')')); form.append(w); for (const x of st.waiting) { const r = el('div', 'rm-b'), note = el('p'); note.setAttribute('role', 'status');
      if (st.can) r.append(button('Send again', async e => { e.target.disabled = true; const s = await post({ do: 'send', id: x.id }); if (s.sent) { r.remove(); note.textContent = 'Thank you, it\u2019s on its way.'; } else { e.target.disabled = false; note.textContent = s.say || s.error || ''; } })); r.append(button('Save as file', async () => { const s = await post({ do: 'save', id: x.id }); note.textContent = s.error || 'Saved. The folder with the file is open now.'; }), button('Remove', async () => { if (await askUser('Remove this one? It hasn\u2019t been sent.', { yes: 'Remove', danger: true })) { await post({ do: 'drop', id: x.id }); tell(); } })); w.append(el('pre', '', x.text), r, note); } }
    form.append(msg, el('p', 'rm-who', st.can ? 'What you write goes to KryoSuite\u2019s maker, with a few facts about this PC. ' + (st.who || '') : 'This makes a file with your words and a few facts about this PC. You pass it on yourself.')); b.append(form); form.append(f); pick(kept.kind); if (kept.problem) { form.prepend(all); go.focus(); } else t.focus();
  }

  // ---------- where they are found ----------
  const pair = (box, r, small) => { for (const [id, t, f] of [['readme', 'Readme', () => show()], ['tell', 'Tell us', () => tell()], ['problems', 'Problems on this PC', () => window.KSProblems && KSProblems.list()]]) { const b = button(t, f); b.id = r + '-' + id; if (small) b.className = small; box.append(b); } };
  const put = () => {
    const h = q('#s-health'); if (h && !q('#s-readme')) { const w = el('div', 'rm-b'); pair(w, 's'); h.parentElement.after(w); }                                  // Settings
    const m = q('#magic .th-set'); if (m && !q('#mg-readme')) { const w = el('div', 'row'), t = el('span', '', 'Readme and what\u2019s new'); w.append(t); pair(w, 'mg', 'plain'); m.append(w); }      // Settings in Magic
    const p = q('#hp-page'); if (p && !q('#hp-readme')) { const w = el('div', 'rm-b'); pair(w, 'hp'); p.before(w); }                                             // Help in Magic
    const l = q('#help-list'); if (l && !q('#ht-readme')) { const w = el('div', 'rm-b'); pair(w, 'ht'); l.before(w); }                                            // Help in Developer
  };
  async function first() {
    put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
    document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true);
    let r; try { r = await api('/api/readme'); } catch (e) { return; } if (!r.show) return;
    for (let i = 0; i < 600; i++) { if (!q('.modal:not(.hidden)') && !document.hidden) return show(r.show); await new Promise(x => setTimeout(x, 1000)); }      // never on top of a question
  }
  window.KSReadme = { show, tell, report, problem, tellAbout, ours: said => NOT_OURS.test(said) };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', first); else first();
})();
