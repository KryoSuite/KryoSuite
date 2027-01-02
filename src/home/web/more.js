// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// more.js - "Add features": the page (in Settings, in Magic's settings and in the setup), and the offer in a chat when something is asked for that isn't there yet.
(() => {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), q = (s, e = document) => e.querySelector(s);
  const CSS = `.kf{font-size:15px;line-height:1.5}.kf h4{margin:18px 0 8px;font-size:16px}.kf p{margin:4px 0}.kf .dim{color:var(--dim);font-size:13.5px}.kf-c{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:0 0 10px;background:var(--card2,transparent)}
.kf-r{display:flex;gap:14px;align-items:flex-start;flex-wrap:wrap}.kf-r>.g{flex:1 1 260px;min-width:0;overflow-wrap:anywhere}.kf-r b{font-size:15.5px}.kf-t{display:inline-block;font-size:12px;border:1px solid currentColor;border-radius:99px;padding:0 9px;margin-left:8px;color:var(--dim)}.kf-t.ok{color:var(--ok)}.kf-x{border:1px solid var(--line);border-radius:12px;margin:0 0 10px;padding:0 14px}.kf-x[open]{padding-bottom:8px}.kf-x>summary{padding:12px 0;font-size:16px;color:var(--text)}.kf-x>summary .dim{margin-left:8px}.kf-x>summary .bad{color:var(--bad)}.kf-f{margin:10px 0 16px}.kf-f>summary{cursor:pointer;font-size:16px;padding:6px 0}.kf-s{border:1px solid var(--line);border-radius:10px;padding:4px 10px 8px;margin:10px 0;max-height:min(420px,52vh);overflow:auto}.kf-s legend{padding:0 6px;font-weight:600}.kf-s label{display:flex;gap:10px;align-items:flex-start;padding:7px 2px;border-top:1px solid var(--line);cursor:pointer;overflow-wrap:anywhere}.kf-s label:first-of-type{border-top:0}.kf-s input{margin-top:5px;flex:none}.kf-s i{flex:none;width:11px;height:11px;border-radius:50%;margin-top:6px;background:var(--line)}.kf-s i.green{background:#2ea043}.kf-s i.yellow{background:#d9a400}.kf-s i.red{background:#e5484d}.kf-s small{display:block;color:var(--dim);font-size:13px}.kf-z{border-top:1px solid var(--line);margin:12px 0 6px;padding-top:10px}.kf-z .kf-r{padding:9px 0;border-bottom:1px solid var(--line);align-items:center}.kf-z .kf-r p{margin:3px 0 0}
.kf button{font:inherit;font-size:14px;border:1px solid var(--line);border-radius:9px;padding:7px 14px;background:transparent;color:var(--text);cursor:pointer}.kf button:hover{border-color:var(--accent)}.kf button.p{border-color:var(--accent);color:var(--accent);font-weight:600}.kf button:disabled{opacity:.5;cursor:default}
.kf-b{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin:8px 0 2px}.kf-b i{display:block;height:100%;background:var(--accent)}.kf-n{border-left:3px solid var(--accent);padding-left:10px}.kf-n.bad{border-color:var(--bad)}
.kf input,.kf select{font:inherit;font-size:14px;color:var(--text);background:var(--card2,transparent);border:1px solid var(--line);border-radius:9px;padding:7px 10px;min-width:0;max-width:100%}.kf form{display:flex;gap:8px;margin:8px 0}.kf form input{flex:1}.kf summary{cursor:pointer;color:var(--dim);font-size:13.5px}.kf select option{color:#111;background:#fff}
.kf-ask{border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:12px 0;background:var(--card2,transparent);color:var(--text);text-align:left}`;
  const style = () => { if (!q('#kf-css')) { const s = document.createElement('style'); s.id = 'kf-css'; s.textContent = CSS; document.head.append(s); } };
  const RUN = { well: 'Works well on this PC.', slower: 'Works on this PC, a little slower.', big: 'Made for a PC with more memory. You can still add it and see.', '': '' };

  // ---------- a model with a special licence, or without a clear one: said once, before its download ----------
  const site = (u, t) => /^https:/.test(u || '') ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${t}</a>` : '';
  const note = ts => `<div class="kf-n kf-l" role="note">${ts.map(t => `<p><b>${esc(t.name)}</b>${t.maker ? ', from ' + esc(t.maker) : ''}. ${t.license ? 'Licence: <b>' + esc(t.license) + '</b>' : '<b>No clear license</b>'}. Download: ${esc(t.size)}.<br>${esc(t.plain)}<br>${[t.license ? site(t.link, 'Read the license') : '', site(t.source, 'Where it comes from')].filter(Boolean).join(' \u00B7 ')}</p>`).join('')}<p>${ts.length > 1 ? 'These models are' : 'This model is'} not part of KryoSuite. You\u2019re responsible for following the license.</p></div>`;

  // ---------- 0.2.25 (E1): kinds of work. Which one of a kind is best was worked out for this PC already: the list comes in that order. ----------
  const WORK = [['talk', 'Write and talk', r => r.group === 'Chat and coding' && !r.narrow], ['code', 'Write programs', r => r.group === 'Chat and coding'], ['pic', 'Pictures', r => r.gives.some(g => /^pictures$|^picture-|^style$/.test(g))], ['vid', 'Videos', r => r.gives.some(g => g.startsWith('video'))],
    ['music', 'Music and sounds', r => r.gives.some(g => /^(music|split|mix|sound)$/.test(g))], ['voice', 'Voice', r => r.gives.some(g => /^(voice|listen)$/.test(g))], ['3d', '3D', r => r.gives.some(g => /^(3d|parts|materials)$/.test(g))], ['web', 'The web', r => r.gives.some(g => /^(search|browser)$/.test(g))]];
  const kind = k => WORK.find(w => w[0] === k), HAVE = r => r.state === 'on' || r.state === 'here', gb = KSSize.said;
  function best(rows, k) {
    const all = rows.filter(kind(k)[2]), main = k === 'talk' || k === 'code' ? all.filter(r => r.uncensored || HAVE(r)) : all.filter(r => !r.gives.includes('style')), g = main[0] && main[0].gives[0], score = r => (r.runs === 'big' ? 0 : r.runs === 'slower' ? 1 : 2) + (r.tested ? 1 : 0) + (r.short ? -4 : 0);
    if (k === 'talk' || k === 'code') return { one: main.find(r => r.runs !== 'big') || main[0], more: [] };
    const first = main.filter(r => r.gives[0] === g).sort((a, b) => score(b) - score(a))[0]; return { one: first, more: all.filter(r => r !== first && r.runs !== 'big' && (r.gives.includes('style') || !r.gives.some(x => first.gives.includes(x)))).filter((r, i, l) => r.gives.includes('style') || l.findIndex(o => o.gives[0] === r.gives[0]) === i) };
  }
  function answer(rows, k) {
    if (!k) return ''; const { one, more } = best(rows, k); if (!one) return '<p class="kf-n">There is nothing for that on this PC yet.</p>'; const left = more.filter(r => !HAVE(r)), sum = [one, ...left].reduce((n, r) => n + (HAVE(r) ? 0 : r.bytes), 0);
    return `<p><b>${HAVE(one) ? 'You have the best one for this PC already.' : 'Best for this PC:'}</b></p>${card(one)}${left.length ? `<p><button type="button" data-all="${esc(k)}">${HAVE(one) ? 'Add the rest for ' + esc(kind(k)[1].toLowerCase()) : 'Everything for ' + esc(kind(k)[1].toLowerCase())} (${gb(sum)})</button> <span class="dim">Also: ${esc(left.map(r => r.name.replace(/^Style: /, '')).slice(0, 9).join(', '))}.</span></p>` : ''}`;
  }
  const speed = r => { const m = /about ([\d,.]+) words a second/i.exec((r.say || '') + ' ' + (r.ran || '')), n = m ? m[1] + ', measured' : r.words ? 'about ' + r.words : ''; return n || '\u2013'; };
  const table = ms => `<details data-k="cmp"><summary>Compare the models</summary><p class="dim">The one that suits this PC best stands first. Speeds without \u201cmeasured\u201d are worked out, not tried.</p><div style="overflow-x:auto"><table style="border-collapse:collapse;font-size:13.5px;margin:8px 0;width:100%">${[['Model', 'On this PC', 'Words a second', 'Download', 'Refuses topics']].concat(ms.map(r => [r.name, HAVE(r) ? 'ready' : { well: 'works well', slower: 'slower', big: 'too big' }[r.runs] || '', speed(r), HAVE(r) ? '' : r.size || '', r.uncensored ? 'no' : 'can happen'])).map((l, i) => `<tr>${l.map((c, n) => `<${i && n ? 'td' : 'th'} scope="${i ? 'row' : 'col'}" style="text-align:left;padding:5px 12px 5px 0;border-bottom:1px solid var(--line);font-weight:${i ? 400 : 600}">${esc(c)}</${i && n ? 'td' : 'th'}>`).join('')}</tr>`).join('')}</table></div></details>`;

  // ---------- the whole kit by itself: engine, model and settings, put together and tried for this PC ----------
  let kitNote = null, kitWay = '';
  function wayLine(w) {          // Developer sees which way of working is taken and why, and can name another. Magic has it done
    if (!w || document.body.classList.contains('magic')) return '';
    const all = w.all || []; if (all.length < 2) return `<p class="dim">Harness: ${esc(w.name)}. ${esc(w.say)}</p>`;
    const other = all.filter(x => x.id !== w.id && x.why);
    return `<p><label>Harness <select data-kit-way><option value="">${esc(w.name)} (suggested)</option>${all.filter(x => x.id !== w.id).map(x => `<option value="${esc(x.id)}"${x.id === kitWay ? ' selected' : ''}>${esc(x.name)}</option>`).join('')}</select></label></p><p class="dim">${esc(w.say)} Another one does a short job first, and only stays if it works.${other.length ? ' ' + other.map(x => esc(x.name + ': ' + x.why + '.')).join(' ') : ''}</p>`;
  }
  function kitCard(k) {
    const o = k && k.offer, j = k && k.job; if (j) return `<div class="kf-c"><b>Setting everything up</b><p role="status">${esc(j.text)}</p>${j.total ? `<div class="kf-b"><i style="width:${Math.min(100, Math.round(100 * j.done / j.total))}%"></i></div>` : ''}<p><button type="button" data-kit="pause">Stop</button></p><p class="dim">Your chats stay as they are. If something doesn\u2019t work here, KryoSuite tries the next best one, and everything goes back as it was.</p></div>`;
    if (!o) return k && k.said ? `<p class="kf-n bad">${esc(k.said)}${window.KSReadme ? KSReadme.report(k.said, 'add') : ''}</p>` : '';
    const last = o.last, facts = [o.size ? 'Download: ' + o.size : 'Nothing to download', o.size && o.time ? 'takes ' + o.time : '', o.licenses.length ? 'licence: ' + o.licenses.join(', ') : ''].filter(Boolean).join(', ');
    const done = last && last.state === 'good' && last.back;
    return box('x-kit', done ? 'Set up for this PC' : 'Set it all up for me', done ? esc(last.name) : esc(k.said ? 'didn\u2019t work, see inside' : o.short ? 'the drive is too full' : o.size ? 'one click, ' + o.size + ' to download' : 'one click, nothing to download'), `${done ? `<p><b>${esc(last.name)}</b></p>` : ''}${done ? `<p class="dim">${esc(last.said)}</p>${last.undo === false ? '' : '<p><button type="button" data-kit="kit_back">Use what I had before</button></p>'}`
      : `<p>${esc(o.name)}${o.with.length ? ', with ' + esc(o.with.join(', ')) : ''}. ${esc(facts)}.</p>${wayLine(o.way)}${k.said ? `<p class="kf-n bad">${esc(k.said)}${window.KSReadme ? KSReadme.report(k.said, 'add') : ''}</p>` : ''}${o.short ? `<p class="kf-n bad">The drive is too full: ${esc(o.short)} more are needed.</p>` : kitNote ? note(kitNote) + '<button type="button" class="p" data-kit="kit" data-agree="1">Download</button> <button type="button" data-kit="leave">Cancel</button>' : `<p><button type="button" class="p" data-kit="kit">${last && last.state === 'bad' ? 'Try again' : 'Set it up'}</button></p>`}`}`, !!kitNote);
  }

  // ---------- one feature ----------
  const spot = id => window.KSLoads ? KSLoads.spot(id) : '';          // where Add was clicked, the button is the bar now
  function card(r) {
    const b = (t, act, p) => `<button type="button" data-a="${act}" data-id="${esc(r.id)}" ${p ? 'class="p"' : ''}>${t}</button>`, st = r.state;
    const ready = st === 'on' || st === 'here', chat_ = ready && r.fam, btn = { off: b('Add', 'add', 1), paused: b('Go on', 'add', 1) + ' ' + b('Remove', 'remove'), failed: b('Try again', 'add', 1) + ' ' + b('Remove', 'remove'), on: b('Remove', 'remove'), loading: spot(r.id) || (r.pause ? b('Pause', 'pause') : ''), waiting: b('Not now', 'pause') }[st] || '';
    const facts = st === 'on' || st === 'here' ? '' : [r.size ? 'Download: ' + r.size : '', r.room ? 'Room needed: ' + r.room : '', r.time ? 'Takes ' + r.time : ''].filter(Boolean).join('. ');
    return `<div class="kf-c" data-row="${esc(r.id)}"><div class="kf-r"><div class="g"><b${r.fam ? ` data-nm="${esc(r.name)}"` : ''}>${esc(r.name)}</b>${st === 'on' || st === 'here' ? '<span class="kf-t ok">Ready</span>' : ''}<span class="kf-t">${r.tested ? 'tested with KryoSuite' : esc(r.tag || 'not tested')}</span><p>${esc(r.what)}</p>
      ${st === 'on' || st === 'here' ? '' : `<p class="dim">${esc(r.new ? r.why : RUN[r.runs] || '')} ${r.ran ? esc(r.ran) + ' ' : ''}${esc(facts)}${facts ? '.' : ''}</p>`}${r.short ? `<p class="kf-n bad">The drive is too full: ${esc(r.short)} more are needed. Make some room or choose another drive.</p>` : ''}
      ${r.say && !(st === 'loading' && spot(r.id)) ? `<p class="kf-n ${st === 'failed' ? 'bad' : ''}" role="status">${esc(r.say)}${st === 'failed' && window.KSReadme ? KSReadme.report(r.say, 'add') : ''}</p>` : ''}${st === 'loading' && r.total && !spot(r.id) ? `<div class="kf-b"><i style="width:${Math.min(100, 100 * r.done / r.total)}%"></i></div>` : ''}
      ${chat_ ? `<p>${r.model && window.KSUseModel ? `<button type="button" class="p" data-use="${esc(r.model)}">Use it now</button> ` : ''}${r.repo ? `<button type="button" data-sizes="${esc(r.id)}">Other sizes</button>` : ''}${window.KSLabels ? ' ' + KSLabels.button(r.name, r.id) : ''}</p>${r.sizes_ || ''}` : ''}
      <details data-k="${esc(r.id)}"><summary>Details</summary><p class="dim">${esc(r.why)}</p>${r.details ? `<p class="dim">${esc(r.details)}</p>` : ''}${r.uncensored ? '<p class="dim">Uncensored: it doesn\u2019t refuse topics. For adults.</p>' : ''}${r.parts.map(p => `<p class="dim">${esc(p.name)}. Licence: ${esc(p.license)}${/^https:/.test(p.source) ? `. <a href="${esc(p.source)}" target="_blank" rel="noopener noreferrer">Maker\u2019s page</a>` : ''}</p>`).join('')}</details></div><div>${r.note ? '' : btn}</div></div>${r.note ? note(r.note) + `<p><button type="button" data-a="add" data-agree="1" data-id="${esc(r.id)}" class="p">Download</button> <button type="button" data-a="leave" data-id="${esc(r.id)}">Cancel</button></p>` : ''}</div>`;
  }

  // ---------- families, "Your models", the other sizes of a model ----------
  const LOOSE = { key: 'other', title: 'Other models', say: 'Their files don\u2019t say which family they come from.' };
  const famOf = r => r.fam && r.fam.key ? r.fam : LOOSE;
  function families(rows, draw_, open, tag) {          // best first stays: a family stands where its best model stood, "Other models" last
    const g = new Map(); rows.forEach(r => { const f = famOf(r); if (!g.has(f.key)) g.set(f.key, { f, l: [] }); g.get(f.key).l.push(r); });
    const all = [...g.values()].sort((a, b) => (a.f.key === 'other') - (b.f.key === 'other'));
    return all.map(({ f, l }, n) => `<details class="kf-f" data-k="${tag}-${esc(f.key)}"${open(f, n, all.length) ? ' open' : ''}><summary><b>${esc(f.title)}</b> <span class="dim">${l.length === 1 ? '1 model' : l.length + ' models'}</span></summary><p class="dim">${esc(f.say)}</p>${draw_(l)}</details>`).join('');
  }
  // the boxes: closed each time the page is opened (rule 265), each with one line about what is in it. Only the person, or what the person searches for, opens one
  const inside = l => { const n = f => l.filter(f).length, have = n(HAVE), run = n(r => r.state === 'loading' || r.state === 'waiting'), bad = n(r => r.state === 'failed'), stop = n(r => r.state === 'paused'), off = l.length - have - run - bad - stop; return [run && `${run} being added`, bad && `<span class="bad">${bad} didn\u2019t work</span>`, stop && `${stop} paused`, have && `${have} on this PC`, off > 0 && `${off} ${have ? 'more ' : ''}to add`].filter(Boolean).join(', '); };
  const box = (k, title, line, html, open) => `<details class="kf-x" data-k="${k}"${open ? ' open' : ''}><summary><b>${title}</b> <span class="dim">${line}</span></summary>${html}</details>`;
  const reach = (n, el) => { for (let d = n && n.closest('details'); d && el.contains(d); d = d.parentElement.closest('details')) d.open = true; };
  const near = mb => KSSize.saidMb(mb);
  function sizesBox(p) {          // every size of one model with what it takes and brings here; the numbers are worked out
    const best = p.sizes.find(s => s.key === p.best), was = p.sizes.find(s => s.this), rank = s => p.sizes.indexOf(s);
    const line = s => { if (s.runs === 'big') return 'Too big for this PC.'; if (!was || s === was) return s === was ? 'This is the one you have.' : ''; const more = s.bytes > was.bytes, d = s.pace && was.pace ? Math.round(100 * (s.pace / was.pace - 1)) : 0; return (more ? 'Answers a little better than yours' : 'Answers a little worse than yours') + (Math.abs(d) < 5 ? ', about as quick.' : d > 0 ? `, about ${d} % quicker.` : `, about ${-d} % slower.`); };
    return `<div class="kf-z">${p.old ? '<p class="dim">This PC is offline or the page doesn\u2019t answer: this is the list from last time.</p>' : ''}${best && p.best_why ? `<p><b>Best for this PC: ${esc(best.quant || best.size)}.</b> ${esc(p.best_why)}</p>` : ''}
      ${p.sizes.slice().sort((a, b) => b.bytes - a.bytes || rank(a) - rank(b)).map(s => `<div class="kf-r" data-size="${esc(s.key)}"><div class="g"><b>${esc(s.quant || s.key)}</b> ${s.key === p.best ? '<span class="kf-t ok">best for this PC</span>' : ''}<p class="dim">${esc(s.size)}${s.runs === 'big' ? '' : `, takes about ${s.card_mb ? near(s.card_mb) + ' of graphics memory and ' : ''}${near(s.ram_mb)} of normal memory${s.pace ? `, writes about ${Math.round(s.pace)} tokens per second (estimate)` : ''}`}. ${line(s)}</p></div>${s.again === 'here' ? '<span class="kf-t ok">On this PC</span>' : s.again ? '<span class="kf-t">being added</span>' : s.room ? `<button type="button" data-size-add="${esc(s.key)}" data-repo="${esc(p.repo)}">Add</button>` : '<span class="dim">The drive is too full</span>'}</div>`).join('')}
      <p class="dim">Adding a size never removes or replaces the one you have.${p.pictures ? ' The part that looks at pictures is counted in.' : ''}</p></div>`;
  }

  // ---------- the page ----------
  function mount(el, call, news) {
    style(); el.classList.add('kf');
    el.innerHTML = `<h4 class="kf-q">What would you like KryoSuite to do?</h4><p class="dim">Everything here is optional. Nothing is downloaded before you click, and it runs on this PC only.</p><div data-p="loads"></div><div data-p="kit"></div><p data-p="where"></p><div data-p="store" style="margin-bottom:14px"></div><p class="kf-n bad" data-p="err" role="alert" hidden></p><div data-p="work" role="group" aria-label="What do you want to do?">${WORK.map(w => `<button type="button" data-w="${w[0]}" aria-pressed="false" style="margin:0 6px 8px 0">${w[1]}</button>`).join('')}</div><p class="dim" data-p="hint">Click what you want to do: KryoSuite picks the best one for this PC.</p><div data-p="best"></div><p><input type="search" data-p="find" aria-label="Find in this list" placeholder="Find in this list" style="width:min(340px,100%)"></p><div data-p="list"><p>Looking at this PC\u2026</p></div>
      <details class="kf-x" data-k="x-own"><summary><b>Add your own chat model</b> <span class="dim">by name, by link, or a file on this PC</span></summary>${window.KSLabels ? KSLabels.link() : ''}<p class="dim">Any chat model works, also ones nobody tested with KryoSuite. The words you search for go to huggingface.co, nothing else. That page shows slightly larger numbers for the same file, because it counts 1 GB as 1,000 MB. KryoSuite counts like Windows.</p>
      <form data-f="search"><input aria-label="Search for a model" placeholder="Name of a model, or a link from huggingface.co" maxlength="300" autocomplete="off"><button>Search</button></form><p><button type="button" data-a="file">A file on this PC\u2026</button></p><div data-p="own"></div>
      <details data-k="more"><summary>My files are in another folder</summary><form data-f="look"><input aria-label="Folder" placeholder="For example E:\\Models" autocomplete="off"><button>Look there</button></form><p class="dim">What is there already isn\u2019t downloaded again. It stays where it is.</p></details></details><p data-p="tune"></p>`;
    if (window.KSStore) KSStore.put(q('[data-p=store]', el)); if (window.KSTune) { const t = q('[data-p=tune]', el); t.innerHTML = '<button type="button">Fastest settings for this PC</button>'; t.firstChild.onclick = ev => { ev.stopPropagation(); KSTune.show(); }; }
    const at = n => q(`[data-p=${n}]`, el), err = t => { at('err').hidden = !t; at('err').textContent = t || ''; };
    let mineAt = null, kitShown = null, words_ = '', work = '', given = null, last = null, shown = '', placed = '', had = null, pick = null, timer = 0; const notes = {}, sizesOf = {};
    const ask = async b => { let r; try { r = await call(b); } catch (e) { r = { ok: false, error: 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' }; } err(r.ok === false && !r.terms ? r.error : ''); return r; };
    function draw(v) {
      if (!v || !v.rows) return; last = v; if (v.loads && window.KSLoads) KSLoads.draw(v.loads); v.rows.forEach(r => { r.gives = r.gives || []; });
      const kc = kitCard(v.kit); if (kc !== kitShown) at('kit').innerHTML = kitShown = kc;
      v.rows.forEach(r => { if (notes[r.id] && ['off', 'paused', 'failed'].includes(r.state)) r.note = notes[r.id]; });
      const now = v.rows.filter(r => r.state === 'on').map(r => r.id).join(); if (news && had !== null && had !== now) news(); had = now;
      const mine = v.rows.filter(r => r.group === 'Your own models'), chat = r => r.group === 'Chat and coding' || r.group === 'Your own models', live = r => r.state !== 'off', wish = v.rows.filter(r => !chat(r)), words = q('[data-p=find]', el).value.toLowerCase().split(/\s+/).filter(Boolean), hit = r => words.every(w => (r.name + ' ' + r.what + ' ' + r.gives.join(' ') + (WORK.find(k => k[2](r)) || [])[1]).toLowerCase().includes(w)), models = v.rows.filter(r => chat(r) && !mine.includes(r) && hit(r)), yours = mine.concat(models.filter(HAVE)).filter(r => hit(r) || !HAVE(r)), top = models.filter(r => !HAVE(r)).filter(r => live(r) || r.runs === 'well' && r.uncensored), rest = models.filter(r => !top.includes(r) && !HAVE(r)); yours.forEach(r => { r.sizes_ = sizesOf[r.id] || ''; });
      const html = (v.looking ? '<p>Looking at this PC\u2026</p>' : '') + (() => { const busy = wish.filter(r => ['loading', 'waiting', 'paused', 'failed', 'other'].includes(r.state)), rest_ = wish.filter(r => !busy.includes(r) && hit(r)), used = new Set(), part = (t, l, k) => l.length ? box('x-' + k, t, inside(l), l.map(card).join(''), words.length > 0) : ''; return busy.map(card).join('') + WORK.slice(2).map(w => part(w[1], rest_.filter(r => !used.has(r) && w[2](r) && used.add(r)), w[0])).join('') + part('KryoSuite itself', rest_.filter(r => !used.has(r)), 'self'); })() + (yours.length ? box('x-yours', 'Your models', inside(yours), '<p class="dim">Every chat model KryoSuite has put on this PC or found here.</p>' + families(yours, l => l.map(card).join(''), () => words.length > 0, 'fy'), words.length > 0) : '') + (top.length || rest.length ? box('x-models', 'Models', inside(models.filter(r => !HAVE(r))), '<p class="dim">A model writes the answers. Another one can be quicker or know more. The one that suits this PC best comes first.</p>' + table(models) + MODELS(), words.length > 0) : wish.some(hit) ? '' : '<p>Nothing in this list has that name. Further down you can look for a model by its name.</p>');
      function MODELS() { return families(top, l => l.map(card).join(''), () => words.length > 0, 'ft') + (rest.length ? `<details data-k="rest"${words.length ? ' open' : ''}><summary>More models: slower on this PC, or the makers\u2019 originals</summary><br>${families(rest, l => l.map(card).join(''), () => words.length > 0, 'fr')}</details>` : ''); }
      follow(v.rows); const b_ = answer(v.rows, work); if (b_ !== given) { const o = q('[data-p=best] details', el), was = o && o.open; at('best').innerHTML = given = b_; const n = q('[data-p=best] details', el); if (n) n.open = !!was; } at('hint').hidden = !!work;
      const said = words.join(' '), same = said === words_; words_ = said;
      if (html !== shown) {
        const open = [...el.querySelectorAll('[data-p=list] details[open]')].map(d => d.dataset.k), before = [...el.querySelectorAll('[data-p=list] details')].map(d => d.dataset.k), f = document.activeElement, k = f && f.dataset && at('list').contains(f) ? [f.dataset.a, f.dataset.id] : null;
        at('list').innerHTML = shown = html; el.querySelectorAll('[data-p=list] details').forEach(d => { if (same && before.includes(d.dataset.k)) d.open = open.includes(d.dataset.k); });          // what the person opened or closed stays; a family that is new comes as it was drawn
        if (k) { const b = [...at('list').querySelectorAll('button')].find(b => b.dataset.id === k[1]); if (b) b.focus(); }
      }
      const w = v.places.length > 1 ? `<label>Save new things to <select data-s="where">${v.places.map(p => `<option value="${esc(p.where)}" ${p.where === v.place ? 'selected' : ''}>${esc(p.text)}</option>`).join('')}</select></label>` : '';
      if (w !== placed && document.activeElement !== q('[data-s=where]', el)) at('where').innerHTML = placed = w;
    }
    // what was added by link or as a file is followed right where it was clicked, to the end
    function follow(rows) {
      const box = q('[data-p=follow]', el), r = mineAt && rows.find(r => r.id === mineAt.id); if (!box || !r) return;
      const again = mineAt.again === 'here' ? 'Already on this PC. ' : mineAt.again ? 'Already being added. ' : '', b = (t, a) => ` <button type="button" data-a="${a}" data-id="${esc(r.id)}">${t}</button>`, t = HAVE(r)
        ? `<p class="kf-n" role="status"><b>${esc(r.name)}</b>: ${again || 'Ready. '}${r.model && window.KSUseModel ? `<button type="button" class="p" data-use="${esc(r.model)}">Use it now</button>` : 'You find it in the model list.'}</p>`
        : r.state === 'loading' && spot(r.id) ? `<p class="kf-n"><b>${esc(r.name)}</b></p>${spot(r.id)}` : `<p class="kf-n ${r.state === 'failed' ? 'bad' : ''}" role="status"><b>${esc(r.name)}</b>: ${again}${esc(r.say || 'Waiting for its turn.')}${r.state === 'failed' ? b('Try again', 'add') : r.state === 'paused' ? b('Go on', 'add') : r.state === 'loading' && r.pause ? b('Pause', 'pause') : ''}</p>${r.state === 'loading' && r.total ? `<div class="kf-b"><i style="width:${Math.min(100, 100 * r.done / r.total)}%"></i></div>` : ''}`;
      if (box._t !== t) box.innerHTML = box._t = t;
    }
    document.addEventListener('ks-loads', function f() { if (!el.isConnected) return document.removeEventListener('ks-loads', f); const b = q('[data-p=follow]', el), h = b && mineAt && spot(mineAt.id); const t = h && `<p class="kf-n"><b>${esc((KSLoads.list.find(r => r.id === mineAt.id) || {}).name || '')}</b></p>${h}`; if (t && b._t !== t) b.innerHTML = b._t = t; });          // on a slow PC the long list takes a while: the bar doesn't wait for it
    async function loop() {
      clearTimeout(timer); if (!el.isConnected) return;
      let v = null; try { v = await call({ do: 'view' }); draw(v); } catch (e) { }
      timer = setTimeout(loop, v && (v.looking || v.kit && v.kit.job || v.rows && v.rows.some(r => ['loading', 'waiting', 'other'].includes(r.state))) ? 1000 : 4000);
    }
    const hit1 = r => `<div class="kf-c"><div class="kf-r"><div class="g"><b data-nm="${esc(r.name)}" data-nmfull="${esc(r.id)}">${esc(r.name)}</b><span class="kf-t">not tested</span>${r.uncensored ? '<span class="kf-t">uncensored</span>' : ''}${r.asked ? '<span class="kf-t">has the size you asked for</span>' : ''}${r.sign ? '<span class="kf-t">needs a sign-in on its page</span>' : ''}<p class="dim">by ${esc(r.by)}. Licence: ${esc(r.license || 'not stated')}. Fetched ${esc(Number(r.downloads).toLocaleString('en'))} times.</p>${(r.words || []).map(w => `<p class="dim"><b>${esc(w.word)}</b>: ${esc(w.say)}</p>`).join('')}${(r.mine || []).map(m => `<p class="kf-n">${m.again === 'here' ? 'Already on this PC' : 'Being added right now'}${m.size ? ': size ' + esc(m.size) : ''}</p>`).join('')}</div><button type="button" data-pick="${esc(r.id)}" data-size="${esc(r.asked || '')}">Look at it</button></div>${r.cannot ? `<p class="dim">${esc(r.cannot)}</p>` : ''}</div>`;
    // an answer to a click stands at the click, not at the top of a long page
    const near = (b, t) => { el.querySelectorAll('.kf-near').forEach(x => x.remove()); err(''); if (!t) return; const p = document.createElement('p'); p.className = 'kf-n bad kf-near'; p.setAttribute('role', 'alert'); p.textContent = t; const c = b.closest('.kf-c'); if (c) c.append(p); else (b.closest('form') || b).after(p); p.scrollIntoView({ block: 'nearest' }); };
    let found = '';
    const hits = rs => { const no = rs.filter(r => r.cannot), yes = rs.filter(r => !r.cannot); return !no.length ? list(rs) : (yes.length ? list(yes) : '<p>Nothing here runs in KryoSuite. You can still look at it:</p>') + `<details data-k="cannot" ${yes.length ? '' : 'open'}><summary>Won\u2019t run in KryoSuite (${no.length})</summary>${no.map(hit1).join('')}</details>`; };
    const list = rs => rs.length ? families(rs, l => {          // near-identical packings of one model stand under one entry: what is here first, then the more careful i1, then the one fetched most
      const g = new Map(); l.forEach(r => { const k = (r.root || r.id).toLowerCase(); if (!g.has(k)) g.set(k, []); g.get(k).push(r); });
      return [...g.values()].map(v => { v.sort((a, b) => ((b.mine || []).length > 0) - ((a.mine || []).length > 0) || !!b.i1 - !!a.i1 || (b.asked ? 1 : 0) - (a.asked ? 1 : 0) || b.downloads - a.downloads); return hit1(v[0]) + (v.length > 1 ? `<details data-k="same-${esc(v[0].id)}"><summary>The same model, packed by others (${v.length - 1})</summary>${v.slice(1).map(hit1).join('')}</details>` : ''); }).join('');
    }, () => true, 'fs') : '<p>Nothing found. Try a shorter name.</p>';
    function size(key) {
      const s = pick.sizes.find(s => s.key === key) || pick.sizes[0], b = q('[data-own]', el);
      q('[data-p=sz]', el).innerHTML = `${esc(RUN[s.runs])} Download: ${esc(s.size)}.${s.room ? '' : ' <span class="kf-n bad">The drive is too full for it. Choose another drive above.</span>'}`; q('[data-p=szw]', el).textContent = s.why; b.dataset.own = s.key; b.disabled = !s.room;
    }
    const insight = () => { const c = q('[data-p=own] .kf-c', el), r = c.getBoundingClientRect(); if (r.top < 0 || r.bottom > innerHeight) c.scrollIntoView({ block: 'center' }); };
    function picked(p) {
      if (p.others) { at('own').innerHTML = '<p>That page has no file KryoSuite can use, but these are the same model in the right form:</p>' + hits(p.others); return; }
      if (p.cannot) { at('own').innerHTML = (found ? '<p><button type="button" data-back="1">Back to the results</button></p>' : '') + `<div class="kf-c"><b>${esc(p.name)}</b>${p.uncensored ? '<span class="kf-t">uncensored</span>' : ''}<p class="kf-n" role="status">${esc(p.cannot)}</p><p class="dim">Licence: ${esc(p.license)}. <a href="${esc(p.source)}" target="_blank" rel="noopener noreferrer">Maker\u2019s page</a></p>${p.files.length ? `<p><b>Files on this page</b></p><div style="max-height:260px;overflow:auto">${p.files.map(f => `<p class="dim" style="margin:2px 0;overflow-wrap:anywhere">${esc(f.file)}${f.size ? ' \u00b7 ' + esc(f.size) : ''}</p>`).join('')}${p.more ? `<p class="dim">and ${p.more} more</p>` : ''}</div>` : ''}</div>`; return insight(); }
      pick = p; const on = p.want || p.best;
      at('own').innerHTML = (found ? '<p><button type="button" data-back="1">Back to the results</button></p>' : '') + `<div class="kf-c"><b>${esc(p.name)}</b><span class="kf-t">not tested</span>${p.uncensored ? '<span class="kf-t">uncensored</span>' : ''}<p class="dim">Licence: ${esc(p.license)}. <a href="${esc(p.source)}" target="_blank" rel="noopener noreferrer">Maker\u2019s page</a>${p.pictures ? '. It can look at pictures' : ''}</p>
        ${p.unsure ? `<p class="kf-n" role="status">${esc(p.unsure)}</p>` : ''}<fieldset class="kf-s"><legend>${p.sizes.length === 1 ? 'The one size on this page' : 'All ' + p.sizes.length + ' sizes on this page'}</legend>${p.sizes.slice().sort((a, b) => b.bytes - a.bytes || 0).map(s => `<label><input type="radio" name="kf-size" data-s="size" value="${esc(s.key)}" ${s.key === on ? 'checked' : ''}><i class="${esc(s.fit || '')}"></i><span><b>${esc(s.quant || s.key)}</b> ${esc(s.size)}${s.key === p.best ? '<span class="kf-t ok">suits this PC best</span>' : ''}${s.again === 'here' ? '<span class="kf-t ok">already on this PC</span>' : s.again ? '<span class="kf-t">being added</span>' : ''}${s.fit_why ? `<small>${esc(s.fit_why)}</small>` : ''}</span></label>`).join('')}</fieldset>${p.best_why ? `<p class="dim" data-p="szb"><b>Suits this PC best: ${esc((p.sizes.find(s => s.key === p.best) || {}).quant || p.name)}.</b> ${esc(p.best_why)}</p>` : ''}<p data-p="sz"></p>
        <details><summary>Details</summary><p class="dim" data-p="szw"></p><p class="dim">${p.measured ? 'Worked out from the model\u2019s own numbers and this PC.' : 'Guessed from its size. It is worked out exactly after the download.'}</p></details><p><button type="button" class="p" data-own="">Add</button></p></div>`; size(on); insight(); { const b = q('.kf-s', el), c = b && q('input:checked', b); if (c) { const l = c.closest('label'); b.scrollTop += l.getBoundingClientRect().top - b.getBoundingClientRect().top - b.clientHeight / 2 + l.offsetHeight / 2; } }
    }
    const busy = async (b, t, f) => { const was = b.textContent; b.disabled = true; b.textContent = t; try { return await f(); } finally { b.disabled = false; b.textContent = was; } };
    el.addEventListener('click', async e => {
      const b = e.target.closest('button'); if (!b || b.type === 'submit') return; const d = b.dataset;
      if (d.pick) return busy(b, 'Looking\u2026', async () => { const r = await ask({ do: 'pick', link: d.pick, size: d.size || '' }); if (r.pick) { near(b); picked(r.pick); } else near(b, r.error || 'Nothing came back. Try again in a moment.'); });
      if (d.back) { at('own').innerHTML = found; at('own').scrollIntoView({ block: 'nearest' }); return; }
      if ('own' in d) { b.disabled = true; const r = await ask({ do: 'own', repo: pick.repo, key: d.own, agree: !!d.agree }); if (r.terms) { b.disabled = false; const p = b.parentElement; p.innerHTML = note(r.terms) + `<button type="button" class="p" data-own="${esc(d.own)}" data-agree="1">Download</button> <button type="button" data-drop="1">Cancel</button>`; const s = q('.kf-s', el); if (s) s.disabled = true; return; } if (r.ok) { mineAt = { id: r.id, again: r.again }; at('own').innerHTML = '<div data-p="follow"><p class="kf-n" role="status">' + (r.again === 'here' ? 'Already on this PC.' : r.again ? 'Already being added.' : 'One moment, then it starts.') + '</p></div>'; } else { b.disabled = false; near(b, r.error); } if (window.KSLoads) KSLoads.fresh(); return loop(); }
      if (d.use) { KSUseModel(d.use); return; }
      if (d.sizes) { if (sizesOf[d.sizes]) { delete sizesOf[d.sizes]; return draw(last); } return busy(b, 'Looking\u2026', async () => { const r = await ask({ do: 'sizes', id: d.sizes }); if (r.sizes) { sizesOf[d.sizes] = sizesBox(r.sizes); draw(last); } }); }
      if (d.sizeAdd) { b.disabled = true; b.textContent = 'One moment, then it starts'; const r = await ask({ do: 'own', repo: d.repo, key: d.sizeAdd, agree: !!d.agree }); if (r.terms) { const p = b.parentElement; p.innerHTML = `<div class="g">${note(r.terms)}</div><button type="button" class="p" data-size-add="${esc(d.sizeAdd)}" data-repo="${esc(d.repo)}" data-agree="1">Download</button>`; return; } Object.keys(sizesOf).forEach(k => delete sizesOf[k]); if (window.KSLoads) KSLoads.fresh(); return loop(); }
      if (d.drop) { at('own').innerHTML = ''; return; }
      if (d.w) { work = work === d.w ? '' : d.w; el.querySelectorAll('[data-w]').forEach(x => { const on = x.dataset.w === work; x.setAttribute('aria-pressed', on); x.classList.toggle('p', on); }); given = null; return draw(last); }
      if (d.all) return busy(b, 'One moment, then it starts', async () => { const { one, more } = best(last.rows, d.all); for (const r of [one, ...more].filter(r => r.state === 'off' || r.state === 'paused')) { const a = await ask({ do: 'add', id: r.id }); if (a.terms) notes[r.id] = a.terms; } shown = ''; given = null; await loop(); });
      if (d.kit) { if (d.kit === 'leave') { kitNote = null; return draw(last); } b.disabled = true; const r = await ask(d.kit === 'pause' ? { do: 'pause', id: 'kit' } : { do: d.kit, agree: !!d.agree, ...(d.kit === 'kit' && kitWay ? { harness: kitWay } : {}), again: b.textContent === 'Try again' }); kitNote = r.terms || null; kitShown = null; return loop(); }
      if (d.a === 'leave') { delete notes[d.id]; shown = ''; given = null; return loop(); }
      if (d.a === 'file') return busy(b, 'Choose the file in the window that opens\u2026', async () => { const r = await ask({ do: 'file' }); if (r.id) { mineAt = { id: r.id }; at('own').innerHTML = '<div data-p="follow"></div>'; } loop(); });
      if (d.a) {
        if (d.a === 'remove' && !b.dataset.sure) { b.dataset.sure = 1; b.textContent = 'Really remove?'; setTimeout(() => { if (b.isConnected) { delete b.dataset.sure; b.textContent = 'Remove'; } }, 5000); return; }
        b.disabled = true; if (d.a === 'add') b.textContent = 'One moment, then it starts'; const r = await ask({ do: d.a, id: d.id, agree: !!d.agree }); if (window.KSLoads) KSLoads.fresh(); if (r.terms) notes[d.id] = r.terms; else delete notes[d.id]; shown = ''; given = null; await loop(); if (r.terms) { const n = q(`[data-row="${String(d.id).replace(/["\\]/g, "")}"] .kf-l`, el); if (n) n.scrollIntoView({ block: 'nearest' }); }
      }
    });
    el.addEventListener('submit', async e => {
      e.preventDefault(); const f = e.target, t = q('input', f).value.trim(), b = q('button', f); if (!t) return;
      if (f.dataset.f === 'look') return busy(b, 'Looking\u2026', async () => { await ask({ do: 'look_in', path: t }); loop(); });
      const url = /huggingface\.co\/|hf\.co\/|^https?:/i.test(t);
      await busy(b, 'Looking\u2026', async () => { at('own').innerHTML = ''; found = ''; const r = await ask(url ? { do: 'pick', link: t } : { do: 'search', words: t }); near(b, r.pick || r.found ? '' : r.error || 'Nothing came back. Try again in a moment.'); if (r.pick) picked(r.pick); else if (r.found) at('own').innerHTML = found = (r.said ? `<p role="status">${esc(r.said)}</p>` : '') + hits(r.found); });
    });
    q('[data-p=find]', el).addEventListener('input', () => draw(last));
    el.addEventListener('change', async e => { if (e.target.matches('[data-kit-way]')) { kitWay = e.target.value; return; } const s = e.target.dataset.s; if (s === 'where') { await ask({ do: 'where', where: e.target.value }); placed = ''; loop(); } if (s === 'size') size(e.target.value); });
    loop();
  }

  // ---------- in a chat: is something asked for that needs a maker? Plain rules, no question to a model ----------
  const HEAD = "^(?:(?:hey|hi|hello|ok|okay|so|now|please|then|and)[\\s,!.]+)*(?:(?:can|could|would|will) you (?:please |maybe |kindly )?|i(?:'d| would) like (?:you to )?|i (?:want|need) (?:you to )?|i wanna |let'?s |please )?";
  const NOT = "(?!(?:that|which|to|for|with|of|about|from|on|in|using|app|apps|program|game|website|site|page|script|tool|code|story|list|folder|function|table|plan|text|prompt|description|this|these|my|your)\\b)";
  const GET = "(?:(?:make|create|generate|render|design|produce|compose|write and sing|give|show|get|do)\\s+(?:me\\s+|us\\s+)?|(?=(?:a|an|some|another)\\s))", MID = `(?:${NOT}[\\w'-]+[,]?\\s+){0,5}?`;
  const AFTER = "(?!\\s*(?:-|(?:book|viewer|editor|gallery|frame|app|program|website|site|page|album|tool|converter|sorter|resizer|player|game|games|size|format|file|files|url|link|links|tag|tags|path|element|description|prompt|caption|slider|carousel|script|function|library|format|button|search|class|quiz|store|shop|list|title|name|titles|names|lyrics|recorder|board)\\b))";
  const thing = (n, v = GET) => new RegExp(HEAD + v + MID + `(?:${n})\\b` + AFTER, 'i');
  const CODE = /\b(html|css|svg|canvas|python|java|javascript|c#|ascii|turtle|matplotlib|code|program|script|app|application|website|web ?page|function|emoji|in words|with words|text)\b/i;
  const RULES = [
    ['voice', new RegExp(HEAD + "(?:read|say|speak)\\s+(?:.{0,60}\\s)?(?:aloud|out loud|to me)\\b", 'i')],
    ['search', new RegExp(HEAD + "(?:search|look|check|browse|find|google)\\b(?:.{0,80}\\s)?(?:the web|the internet|the net|online|on google)\\b", 'i')], ['search', new RegExp(HEAD + 'google\\s+\\w', 'i')],
    ['3d', thing('3-?d[ -](?:model|print|figure|object|sculpture)s?|stl|figurine')],
    ['video', thing('videos?|video clip|movie|short film')],
    ['music', thing('songs?|music|melody|tune|jingle|instrumental|beat')], ['music', new RegExp(HEAD + "sing\\s+(?:me |us )?(?:a|an|the|some|about|something|happy)\\b", 'i')],
    ['sound', thing('sound effects?|sound of|noise of')],
    ['pictures', thing('pictures?|pics?|images?|photos?|photographs?|drawings?|paintings?|illustrations?|portraits?|wallpapers?|posters?|artwork')],
    ['pictures', new RegExp(HEAD + "(?:draw|paint|sketch|illustrate)\\s+(?!(?:up|on|out|from|attention|conclusions?|lots|near|back|the line)\\b)(?!(?:me |us )?(?:a |an |the |some )?(?:\\w+ ){0,2}(?:conclusions?|parallels?|comparisons?|graph|chart|diagram|flowchart|table|card|cards|line between|distinction|map of the code|wireframe)\\b)\\w", 'i')]];
  // "turn this photo into a 3D print" / "convert it to a video"
  const turn = n => new RegExp(HEAD + "(?:(?:turn|transform|change|make)\\s.{1,80}?\\sinto|convert\\s.{1,80}?\\s(?:in)?to)\\s+" + MID + "(?:" + n + ")\\b(?!\\s+(?:call|conference))" + AFTER, 'i');
  RULES.push(['3d', turn('3-?d[ -](?:model|print|figure|object|sculpture)s?|stl|figurine')], ['video', turn('videos?|video clip|movie|short film')]);

  // the same wishes in German
  const DL = '[\\w\\u00e4\\u00f6\\u00fc\\u00df-]', DE = "^(?:(?:hey|hi|hallo|ok|okay|so|jetzt|bitte|dann|und)[\\s,!.]+)*(?:(?:kannst|k\u00f6nntest|w\u00fcrdest|magst) du |ich (?:m\u00f6chte|will|brauche|h\u00e4tte gern[e]?|w\u00fcnsche mir) |lass uns )?(?:(?:bitte|mal|mir|uns|gern[e]?) ){0,3}";
  const DGO = "(?:(?:mache?|erstelle?|erzeuge?|generiere?|gib|zeige?|komponiere?)\\s+(?:(?:mir|uns|bitte|mal|doch)\\s+){0,3})", BARE = "(?=(?:ein|eine|einen|noch ein|noch eine)\\s)", THEN = "(?=\\s*(?:$|[.!?,]|(?:von|vom|mit|\u00fcber|f\u00fcr|aus|zum|zur|im|in|am|auf|wie|machen|erstellen|erzeugen|haben|h\u00f6ren|sehen)(?!" + "[a-z]" + ")))";
  const DNO = "(?!(?:der|die|das|den|dem|von|vom|mit|f\u00fcr|\u00fcber|aus|in|im|auf|an|am|zu|zum|zur|wie|um|mein|meine|meinen|dieses|diese|diesen|liste|tabelle|plan|programm|skript|seite|webseite|spiel|ordner|idee|ideen|geschichte|beschreibung)(?!" + DL + "))", DEND = "(?!" + DL + ")(?!\\s+(?:an|aus(?!\\s+(?:de|di|ei|me))|ab|lauter|leiser|app|programm|webseite|seite|galerie|datei|format|beschreibung|name|namen|titel|liste|idee|ideen)(?!" + DL + "))";
  const DMID = "(?:" + DNO + DL + "+[,]?\\s+){0,4}?", ding = n => new RegExp(DE + "(?:" + DGO + DMID + "(?:" + n + ")" + DEND + "|" + BARE + DMID + "(?:" + n + ")" + DEND + THEN + ")", 'i'), D3 = "3-?d[ -]?(?:modelle?|drucke?|figur(?:en)?|objekte?)|stl";
  const ASKS = '(?!(?:wie|was|warum|wann|wer|wo|welche[rsn]?|ist|sind|hat|kann|soll)\\s)', LAUT = new RegExp(DE + "(?:(?:lies|lese?)\\s(?:(?:(?!und\\s)[^,]){1,80}\\s)?(?:laut|vor)|(?:sprich|sage?)\\s(?:(?:(?!und\\s)[^,]){1,60}\\s)?laut|(?:laut )?vorlesen)[.!?]*$|^(?:(?:hey|hi|hallo|ok|bitte)[\\s,!.]+)*(?:kannst|k\u00f6nntest|w\u00fcrdest|magst) du\\s(?:[^,]{1,80}\\s)?vorlesen[.!?]*$", 'i');
  const RDE = [
    ['3d', ding(D3)], ['3d', new RegExp(DE + ASKS + "(?:(?:mache?|verwandle|wandle|erstelle?)\\s)?(?:.{1,80}?\\s)?(?:in|zu|als|aus .{1,60}?)\\s+(?:ein|eine|einen|einem|einer)\\s+(?:" + D3 + ")" + DEND, 'i')],
    ['video', ding("(?:" + DL + "{1,30})?videos?|(?:video|film)?clips?|kurzfilme?")], ['video', new RegExp(DE + "(?:mache?|verwandle|wandle|erstelle?)\\s.{1,80}?\\s(?:ein|in ein|zu einem)\\s+(?:kurzes\\s+)?video" + DEND, 'i')],
    ['music', ding("(?:" + DL + "{1,30})?(?:lied|lieder|songs?|musik|melodien?|jingles?)")], ['music', new RegExp(DE + "sing[e]?\\s+(?:(?:mir|uns|bitte|mal)\\s+){0,3}(?:ein|eine|etwas|was|\u00fcber|das|zum)" + DEND, 'i')], ['music', new RegExp(DE + "(?:ein|eine|etwas|was)\\s.{0,60}?\\s?(?:vor)?singen" + DEND, 'i')],
    ['sound', ding("(?:" + DL + "{1,30})?(?:ger\u00e4usche?|soundeffekte?)")], ['sound', new RegExp(DE + DGO + "(?:den |einen )?(?:klang|ton) (?:von|vom|einer|eines|der|des)" + DEND, 'i')],
    ['pictures', ding("(?!(?:vor|welt|leit|krankheits|berufs)bild)(?:" + DL + "{1,30})?(?:bild|bilder|fotos?|zeichnung(?:en)?|gem\u00e4lde|illustration(?:en)?|portr[\u00e4a]i?ts?|poster)")],
    ['pictures', new RegExp(DE + "(?:mal(?:e)?\\s+(?:mir|uns)|male|zeichne?|zeichne\\s+(?:mir|uns))\\s+(?:(?:bitte|mal|doch)\\s+)?(?:ein|eine|einen|die|den|das)\\s+(?!(?:" + DL + "{1,30}\\s+){0,2}(?:" + DL + "{0,30})(?:diagramm|graph|graphen|tabelle|schaubild|frage|moment|fazit|vergleich)(?!" + DL + "))" + DL, 'i')]];
  const DCODE = /(?:^|\s)(?:programm|skript|webseite|website|funktion|tabelle|spiel)(?:$|[\s,.!?])/i;
  const AWAY = /\sl\u00f6schen[.!?]*$/i;        // "... ein Foto l\u00f6schen": nothing to make
  // 0.2.19: sentences about such things that are no wish for one, and "read this text aloud"
  const OTHER = /\b(?:video ?-?(?:call|chat|conference|konferenz|anruf)s?|(?:movie|film|song|music|video|picture|photo) (?:night|review|recommendations?|ideas?|quiz|trivia|festival|contest)s?)\b/i, ALOUD = new RegExp(HEAD + "(?:read|say|speak)\\s(?:(?!code\\b)[^,.;]){0,80}\\s?(?:aloud|out loud)\\s*(?:please|for me|to me)?[.!?]*$", 'i');
  const GAP = /\skopieren[.!?]*$|\b(?:videos?|bild(?:er)?|fotos?|lied(?:er)?)\s*,?\s+(?:wie|warum|wo|ob)\s|\bbild (?:von|\u00fcber) der (?:lage|situation)\b/i;
  // with a picture attached: what is to happen to it. Questions about it are left to the chat
  const ON = HEAD.slice(0, -2) + "|(?:kannst|k\\u00f6nntest|w\\u00fcrdest) du |bitte )?(?:(?:bitte|mal) )?", MADE = "(?!.{0,60}\\b(?:list|table|story|poem|text|description|caption|code|page|website|summary|title|names?|numbers?|paragraph|sentence|word|words|language|letter|recipe|python|excel|json|csv|shorter|longer|english|german|\\d+|tabelle|geschichte|beschreibung|liste)\\b)";
  const CHANGE = [
    ['picture-bigger', new RegExp(ON + "(?:upscale|enlarge|sharpen|enhance|vergr\\u00f6(?:\\u00df|ss)er[en]?|sch\\u00e4rfe?)\\b|" + ON + "(?:make|mach[e]?)\\s(?:it|this|that|the (?:picture|photo|image)|es|das|(?:das|dieses) (?:bild|foto))\\s(?:much |a lot |viel )?(?:bigger|larger|sharper|gr\\u00f6(?:\\u00df|ss)er|sch\\u00e4rfer)", 'i')],
    ['picture-cutout', new RegExp(ON + "(?:cut out|(?:remove|delete|erase|take away|entferne|l\\u00f6sche)\\s(?:the|den|its) (?:background|hintergrund)|(?:schneide|stelle)\\s.{1,60}\\s(?:aus|frei)[.!?]*$)", 'i')],
    ['picture-change', new RegExp(ON + "(?:" + "(?:change|replace|remove|erase|swap|recolou?r|colou?ri[sz]e|add|put|turn|\\u00e4ndere?|ersetze?|entferne?|tausche?|f\\u00e4rbe?|f\\u00fcge?|setze?)\\s" + MADE + "|(?:make|mach[e]?|give|gib)\\s(?:me |mir )?(?:the|her|his|its|it|them|this|den|die|das|dem|der|ihr|ihm|es|ihn|sie)\\s" + MADE + ")", 'i')]];
  // Not clear by the rules, but it may be a wish, in whatever language: then the model that is loaded is asked one short question (carryon.py). Everything else goes out at once.
  const MAYBE = /im[a\u00e1]g|pi[ck]tu|phot|foto|dess[ie]n|dibuj|diseg|teken|rysu|v[i\u00ed]deo|film|m[u\u00fa]s[iy][ckqu]|song|canci|chans|canz|lied|sound|sonido|klang|cant[aeo]|chant|voz|voix|\bvoce\b|3.?d\b|draw|paint|zeichn|\bmal[et]?\b/i, FAR = /[^\u0000-\u024f\u1e00-\u20ff\s]/;
  const FARLETTER = /\p{L}/u;
  function unclear(t, attached, shown) {      // shown: a picture is on show in Magic, not attached. "Make it blue" may mean it, so the model is asked
    t = String(t || '').trim(); if (!t || t.length > 300 || /```|https?:|[\\/]\w+[\\/]/.test(t) || OTHER.test(t)) return false;
    return !!attached || !!shown && CHANGE.some(([, x]) => x.test(t)) || MAYBE.test(t) && !CODE.test(t) || [...t].some(c => FAR.test(c) && FARLETTER.test(c));
  }
  function want(t, attached) {
    const k = plain(t, attached); return attached ? k === 'pictures' ? 'picture-change' : /^(?:3d|video|picture-)/.test(k) ? k : '' : k;
  }
  function plain(t, attached) {
    t = String(t || '').trim().replace(/[\u2018\u2019]/g, "'"); if (!t || t.length > 1500) return '';
    const first = t.split(/[.!?\n]\s/)[0]; if (!DCODE.test(first) && LAUT.test(first) || ALOUD.test(first)) return 'voice'; if (OTHER.test(first)) return ''; if (attached && !/3-?d\b|\bstl\b|video|\bfilm\b|\bclip\b/i.test(first)) { const c = CHANGE.find(([, x]) => x.test(first)); if (c) return c[0]; } if (CODE.test(first) && !/^\W*(?:please )?(?:search|google|read|look)\b/i.test(first)) return '';
    const r = RULES.find(([, x]) => x.test(first)) || !DCODE.test(first) && !AWAY.test(first) && !GAP.test(first) && RDE.find(([, x]) => x.test(first)); return r ? r[0] : '';
  }
  // what was hidden because it wasn't there: the page's own list is read again
  async function fresh() {
    try {
      const t = await (await fetch(location.pathname)).text(), m = t.match(/<style>([^<]*)\{display:none!important\}<\/style><script>window\.KS_OFF=(\[[^\]]*\])/), old = [...document.querySelectorAll('style')].find(s => /\{display:none!important\}$/.test(s.textContent) && s.nextElementSibling && /KS_OFF=/.test(s.nextElementSibling.textContent));
      if (old) { old.textContent = m ? m[1] + '{display:none!important}' : ''; window.KS_OFF = m ? JSON.parse(m[2]) : []; }
      if (typeof modelsChanged === 'function') modelsChanged(await api('/api/state'));
    } catch (e) { }
  }

  // ---------- the buttons in Settings ----------
  // link: an address to look for; name: one model of this list. The page goes there as soon as the list is drawn, and stays with it while the parts above still grow.
  function page(link, name) {
    const m = q('#more-pop'); if (m) m.classList.add('hidden'); dialog('<h3>Add features</h3><div id="kf-page"></div>'); const el = q('#kf-page'); mount(el, b => api('/api/more', b), fresh);
    const look = () => { const f = q('[data-f=search]', el); if (f && link) { reach(f, el); q('input', f).value = link; f.requestSubmit(); f.scrollIntoView({ block: 'start' }); } }; if (!name) return typeof link === 'string' ? look() : undefined;
    let n = 0, hand = false; ['wheel', 'pointerdown', 'keydown'].forEach(e => el.addEventListener(e, () => { hand = true; }, { once: true, passive: true }));      // whoever moves by hand is left alone
    const t = setInterval(() => { if (!el.isConnected || hand || ++n > 40) return clearInterval(t); const r = [...el.querySelectorAll('[data-row]')].find(r => [name, name.replace(/\s*\([^)]*\)$/, '')].includes(q('b', r).textContent)); if (r) { reach(r, el); r.style.outline = '2px solid var(--accent)'; r.scrollIntoView({ block: 'center' }); if (n < 32) n = 32; } else if (n === 30) { clearInterval(t); look(); } }, 250);
  }
  function app() {
    const c = document.createElement('style'); c.textContent = '#side-more{width:100%;border-radius:var(--r,10px);padding:9px 10px;flex:none}#mg-add{position:fixed;left:50%;bottom:12px;transform:translateX(-50%);z-index:2}body.magic:not(.mg-empty) #mg-add{display:none}'; document.head.append(c);
    const button = id => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.textContent = 'Add features'; b.title = 'More things KryoSuite can do, and more models'; b.onclick = page; return b; };
    const put = () => {
      const n = q('#new-chat'); if (n && !q('#side-more')) n.after(button('side-more'));
      const f = q('#magic'); if (f && !q('#mg-add')) { const b = button('mg-add'); b.className = 'mg-new'; f.append(b); }      // at the lower edge, outside the looks' own arrangement: nothing in them moves
      const h = q('#s-health'); if (h && !q('#s-more')) h.before(button('s-more'), document.createTextNode(' '));
      const m = q('#magic .th-set'); if (m && !q('#mg-more')) { const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), b = button('mg-more'); t.textContent = 'Add features'; r.className = 'row'; w.textContent = 'More models and more things to make'; b.className = 'plain'; b.textContent = 'Open'; r.append(w, b); m.append(t, r); }
    };
    put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
    document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true); if (window.KSCarry) KSCarry.go();
  }
  window.KSMore = { note, mount, want, unclear, page, style, fresh };
  if (typeof module !== 'undefined') module.exports = { want, unclear };
  else if (typeof api === 'function') api('/api/more', { do: 'there' }).then(r => { if (r.there) app(); }).catch(() => { });
})();
