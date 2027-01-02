// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// tune.js - "Fastest settings": KryoSuite tries on this PC with which settings each chat model is finished soonest. One line for each model, "Tune now", a way back, an off switch. Both looks.
(() => {
  'use strict';
  const e = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), ask = b => api('/api/tune', b).catch(x => ({ error: x.message }));
  const WHAT = { guessing: 'guessing words ahead', copying: 'copying from the chat', choosing: 'picking words on the card', reading: 'reading in pieces', sharing: 'sharing between two cards', 'the last check': 'the last check' };
  const magic = () => document.body.classList.contains('magic');
  const but = (t, d, m = '', p) => `<button type="button" class="${p && !magic() ? 'primary' : 'tiny'}"${p && magic() ? ' style="border:2px solid var(--accent);color:var(--text);font-weight:600"' : ''} data-tu="${d}" data-m="${e(m)}">${t}</button>`;
  const KINDS = { short: 'short questions', code: 'writing code', long: 'long texts with a short answer' };
  const how = r => r.mix ? `<details data-d="${e(r.id)}" style="margin:0 0 8px;color:var(--dim)"><summary>What it was judged by</summary><p style="margin:4px 0">${r.known ? `Your own mix, from ${r.seen} finished answers: ` : `KryoSuite doesn\u2019t know your usual mix yet (${r.seen || 0} finished answers), so it assumed: `}${Object.keys(KINDS).map(k => Math.round(100 * (r.mix[k] || 0)) + '% ' + KINDS[k]).join(', ')}.</p></details>` : '';
  // the drafters on this PC that fit the model. What a drafter is stands here in one sentence, because nobody has to know it
  const same = (a, b) => String(a || '').replace(/\//g, '\\').toLowerCase() === String(b || '').replace(/\//g, '\\').toLowerCase(), size = mb => KSSize.saidMb(mb);
  const drafts = (r, first) => (r.drafts || []).length ? `<div data-drafts style="margin:0 0 8px"><b style="font-weight:600">Drafters on this PC that fit</b><ul style="margin:4px 0;padding-left:20px">${r.drafts.map(x => `<li title="${e(x.path)}">${e(x.word)}, ${size(x.mb)}${same(x.path, r.now) ? ', in use' : ''}${x.ours && !same(x.path, r.now) ? ` <button type="button" class="tiny" data-tu="net_remove" data-m="${e(r.id)}" data-id="${e(x.path)}" aria-label="Remove this drafter">Remove</button>` : ''}${x.sure ? '' : `<span style="color:var(--dim)">, not certain: ${e(x.why)}</span>`}</li>`).join('')}</ul><p style="margin:0;color:var(--dim)">A drafter is a small second model. It writes the next words ahead, and the model only checks them: the same answers, sooner. Calibrating tries each one here and keeps the best only if it wins.</p></div>` : first ? '<p data-drafts style="margin:0 0 8px;color:var(--dim)">No drafter for this model is on this PC. A drafter is a small second model that writes the next words ahead. Calibrating still tries everything else.</p>' : '';
  // drafters online. One click searches, one click fetches, and what KryoSuite fetched can be taken away again
  const net = r => { const n = r.net; if (!n) return ''; const j = n.job, b = (t, d, id, o = '') => `<button type="button" class="tiny" data-tu="${d}" data-m="${e(r.id)}" data-id="${e(id || '')}"${o}>${t}</button>`;
    return `<div data-net style="margin:0 0 10px">${n.state === 'looking' ? `<p role="status" style="margin:0;color:var(--dim)">${e(n.say)}\u2026</p>` : `${b(n.state ? 'Search again' : 'Look for drafters online', 'net_look')}${n.state ? '' : ' <small style="color:var(--dim)">Only the model\u2019s name leaves this PC.</small>'}`}${n.say && n.state === 'done' ? `<p style="margin:6px 0 0;color:var(--dim)">${e(n.say)}</p>` : ''}
      ${j && j.state !== 'done' || j && j.say ? `<p role="status" style="margin:6px 0 0">${j.state === 'running' ? `Loading ${e(j.name)}: ${size(Math.round(j.done / 1048576))} of ${size(Math.round(j.bytes / 1048576))}${j.say ? '. ' + e(j.say) : ''} ${b('Stop', 'net_stop')}` : e(j.say)}</p>` : ''}
      ${n.rows.length ? `<ul style="margin:8px 0 0;padding:0;list-style:none">${n.rows.map(x => `<li style="border-top:1px solid var(--line);padding:8px 0"><b style="font-weight:600">${e(x.word)}, ${size(x.mb)}</b> <span style="color:var(--dim)">${x.room === true ? 'fits on the graphics card beside the model' : x.room === false ? 'doesn\u2019t fit on the graphics card beside the model' : ''}</span><div style="color:var(--dim);overflow-wrap:anywhere">${e(x.file)}, by <a href="${e(x.page)}" target="_blank" rel="noopener noreferrer">${e(x.repo)}</a>. ${x.sure ? 'Made for this model or the one it comes from.' : 'Not certain: ' + e(x.why) + '.'}${x.license ? ' Licence: ' + e(x.license) + '.' : ''}${x.note ? ' ' + e(x.note) : ''}</div>${x.have ? '<span>On this PC</span>' : b('Download, ' + size(x.mb), 'net_get', x.id, j && j.state === 'running' ? ' disabled' : '')}</li>`).join('')}</ul>` : ''}</div>`; };
  const row = (r, busy, first) => `<div data-row="${e(r.id)}" style="border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:8px 0"><b>${e(r.label)}</b><p style="margin:4px 0 8px;color:var(--dim)">${e(r.text)}</p>${drafts(r, first)}${net(r)}${how(r)}${busy ? '' : r.use ? but('Use the faster settings', 'use', r.id, 1) + ' ' : ''}${busy || !r.back ? '' : but('Go back to the old settings', 'back', r.id) + ' '}${busy ? '' : but('Calibrate now' + (r.mins ? ', ' + (r.mins === 1 ? 'about 1 minute' : `about ${r.mins} minutes`) : ''), 'now', r.id)}</div>`;
  const html = (v, focus) => !v.there ? '<p style="color:var(--dim)">This KryoSuite has no part for that.</p>' : `<p style="margin:0 0 8px">KryoSuite tries different settings and keeps the ones with which an answer is finished soonest, if it is just as right.</p>
    <p style="margin:0 0 10px;color:var(--dim);font-size:12px">It does that by itself when nobody uses this PC, and stops as soon as you, a game or an answer needs it. Nothing leaves this PC while it measures.</p>
    ${v.running ? `<div role="status" style="margin:8px 0"><b>Measuring ${e((v.models.find(m => m.id === v.running.model) || {}).label || '')}</b>${v.running.of ? `: ${e(WHAT[v.running.what] || v.running.what)}, ${v.running.n} of ${v.running.of}` : '\u2026'} ${but('Stop', 'stop')}</div>` : v.wait ? `<p role="status" style="color:var(--dim)">${e(v.wait)}.</p>` : ''}
    ${v.models.map(r => row(r, !!v.running, r.id === focus)).join('') || '<p style="color:var(--dim)">No model to measure yet. Use one for a while first.</p>'}
    <label style="display:block;margin-top:10px"><input type="checkbox" data-on ${v.on ? 'checked' : ''}> Do this by itself when nobody uses this PC</label>`;
  async function put(el, focus = '') {
    let timer = 0, last = '';
    const draw = v => { clearTimeout(timer); if (!el.isConnected) return; if (v.error) { toast(v.error, 6000); return again(); } const h = html(v, focus); if (h !== last) { const open = [...el.querySelectorAll('details[open]')].map(d => d.dataset.d); last = h; el.innerHTML = h; if (window.KSBack) KSBack.on(el.querySelector('[data-on]'), true); el.querySelectorAll('details').forEach(d => { d.open = open.includes(d.dataset.d); }); } timer = setTimeout(again, v.running || v.models.some(r => r.net && (r.net.state === 'looking' || (r.net.job || {}).state === 'running')) ? 1200 : 5000); };
    const again = async () => { if (el.isConnected) { const v = await api('/api/tune' + (focus ? '?model=' + encodeURIComponent(focus) : '')).catch(() => null); if (v) draw(v); else timer = setTimeout(again, 5000); } };
    el.onclick = async ev => { const b = ev.target.closest('[data-tu]'); if (!b) return; b.disabled = true; last = ''; draw(await ask({ do: b.dataset.tu, model: b.dataset.m, id: b.dataset.id, focus })); if (b.dataset.tu === 'now') setTimeout(again, 400); };
    el.onchange = async ev => { if ('on' in ev.target.dataset) { try { S.state.settings = await api('/api/settings', { self_tune: ev.target.checked, tune_asked: true }); } catch (x) { toast(x.message, 5000); } last = ''; again(); } };
    return again();
  }
  const show = focus => { focus = typeof focus === 'string' ? focus : ''; dialog(`<h3>${focus ? 'Make it faster' : 'Fastest settings'}</h3><div id="tu-all"></div>`); return put(document.querySelector('#tu-all'), focus); };
  // Where Windows can't tell whether somebody is there: a note for a minute, here and, when this window isn't in front, one from Windows. Nothing starts when neither can be seen.
  let note = null;
  const shut = () => { const o = document.querySelector('#tu-soon'); if (o) o.remove(); if (note) { note.close(); note = null; } };
  function soon(d) {
    shut(); if (!d.secs) return;
    const o = document.createElement('div'), no = () => { shut(); ask({ do: 'not_now' }); }, front = !document.hidden && document.hasFocus(); o.id = 'tu-soon'; o.setAttribute('role', 'status');
    o.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:9999;box-sizing:border-box;width:min(460px,92vw);padding:14px 16px;border-radius:14px;border:1px solid var(--accent);background:var(--bg2);color:var(--text);box-shadow:0 8px 30px #0006;display:flex;gap:12px;align-items:center';
    o.innerHTML = `<span style="flex:1">${e(d.text)}</span><button type="button" class="tiny" style="border:2px solid var(--accent);color:var(--text);font-weight:600;white-space:nowrap">Not now</button>`; o.querySelector('button').onclick = no; document.body.appendChild(o);
    const x = o.getBoundingClientRect(), top = document.elementFromPoint(x.left + 30, x.top + x.height / 2);
    if (front && o.contains(top)) return ask({ do: 'shown' });          // really to be seen, not only there
    if ((S.state.settings || {}).notes === false || !('Notification' in window) || Notification.permission !== 'granted') return;
    try { note = new Notification('KryoSuite', { body: d.text + ' Click here for: not now.', tag: 'ks-tune', requireInteraction: true }); note.onshow = () => ask({ do: 'shown' }); note.onclick = no; } catch (x) { console.warn('[tune]', x); }
  }
  window.KSTune = { put, show, soon };
  document.addEventListener('click', x => { if (x.target.closest && x.target.closest('[data-open-tune]')) { x.preventDefault(); show(); } });          // the link in an answer
  // asked once, up front: start at once with what fits this PC, or let it measure first. Never in the middle of work.
  let up = null, later = true;
  const mins = n => n === 1 ? 'about 1 minute' : `about ${n} minutes`, plain = () => magic();
  async function answer(how) {
    const s = await api('/api/settings', { tune_asked: true, self_tune: later }).catch(x => { toast(x.message, 6000); return null; }); if (!s) return; S.state.settings = s;
    if (how !== 'measure') return shutUp();
    const r = await ask({ do: 'now', model: '' }); if (r.error) { toast(r.error, 7000); return shutUp(); } measuring();
  }
  const shutUp = () => { if (up) up.remove(); up = null; const i = document.querySelector(magic() ? '#magic .mg-input' : '#input'); if (i) i.focus({ preventScroll: true }); };
  // Exit is always in reach: while the question lies over the page, the same button stands above it at its usual place. The one behind it does the work.
  const LOOK = ['font', 'color', 'background', 'border', 'borderRadius', 'padding', 'boxSizing', 'cursor'];
  function exitToo() {
    if (!up) return; const real = [...document.querySelectorAll('.mg-exit, #exit-btn')].find(b => b.offsetWidth), old = up.querySelector('.tu-exit'); if (old) old.remove(); if (!real) return;
    const r = real.getBoundingClientRect(), c = getComputedStyle(real), b = document.createElement('button'); b.type = 'button'; b.className = 'tu-exit'; b.textContent = real.textContent.trim(); b.title = real.title; LOOK.forEach(k => { b.style[k] = c[k]; });
    Object.assign(b.style, { position: 'fixed', margin: 0, left: r.x + 'px', top: r.y + 'px', width: r.width + 'px', height: r.height + 'px' }); b.onclick = () => real.click(); up.append(b);
  }
  window.addEventListener('resize', exitToo);
  function box(h) {
    if (!up) { up = document.createElement('div'); up.className = 'modal ask'; up.id = 'tu-start'; up.setAttribute('role', 'dialog'); up.setAttribute('aria-modal', 'true'); up.setAttribute('aria-labelledby', 'tu-q'); document.body.append(up); }
    up.innerHTML = `<div class="box">${h}</div>`; exitToo(); const b = up.querySelector('.primary'); if (b) b.focus({ preventScroll: true });
  }
  function question(v) {
    const can = v.cards && v.mins > 0, no = !v.cards ? 'This PC has no graphics card KryoSuite could try settings on.' : !v.asked_for ? 'Your AI isn\u2019t downloaded yet. You find this later in Settings, under Fastest settings.' : '';
    box(`<h3 id="tu-q" style="margin:0 0 8px">How do you want to start?</h3><p style="margin:0 0 14px">${plain() ? 'KryoSuite is already set up for this PC, so you can begin right away.' : 'KryoSuite has already chosen settings that fit your graphics card and memory. You can use them right away.'}</p>
      <div style="display:flex;flex-direction:column;gap:8px"><button type="button" class="primary" data-go="now" style="padding:12px 14px">Start now</button>${can ? `<button type="button" data-go="measure" style="padding:12px 14px">${plain() ? 'Find the fastest settings first' : 'Calibrate first'}, ${mins(v.mins)}</button>` : ''}</div>
      ${can ? `<p style="margin:10px 0 0;color:var(--dim);font-size:13px">${plain() ? 'That' : 'Calibrating'} tries different settings and can make answers come sooner. You can stop it at any time.</p>` : no ? `<details style="margin-top:10px;color:var(--dim);font-size:13px"><summary>Why is there only one choice?</summary><p style="margin:6px 0 0">${no}</p></details>` : ''}
      ${v.cards ? `<label style="display:flex;gap:8px;align-items:flex-start;margin-top:14px"><input type="checkbox" data-later ${later ? 'checked' : ''} style="margin-top:3px"> <span>Fine-tune later while I\u2019m away from the PC</span></label>` : ''}${window.KSThemes && KSThemes.redo && KSThemes.state.saved.mode && !document.querySelector('.msg') ? '<p style="margin:12px 0 0"><button type="button" class="ghost" data-go="back">Back to the looks</button></p>' : ''}`);   //
  }
  function measuring() {
    box(`<h3 id="tu-q" style="margin:0 0 8px">${plain() ? 'Finding the fastest settings' : 'Calibrating'}</h3><p role="status" data-left style="margin:0 0 6px">Getting ready\u2026</p><p style="margin:0 0 14px;color:var(--dim);font-size:13px">What brings the most is tried first. If you skip, what was found so far stays in use.</p><div class="ask-b"><button type="button" class="primary" data-go="skip">Skip and start now</button></div>`);
    let seen = false, waits = 0; const look = async () => {
      if (!up) return; const v = await api('/api/tune').catch(() => null), l = up && up.querySelector('[data-left]'); if (!l) return;
      if (v && v.running) { seen = true; l.textContent = `${v.left === 1 ? 'About 1 minute' : `About ${v.left} minutes`} left${v.running.of ? `. Trying ${WHAT[v.running.what] || v.running.what}, ${v.running.n} of ${v.running.of}` : ''}.`; }
      else if (v && (seen || ++waits > 8)) { const r = (v.models || [])[0]; shutUp(); return toast(v.wait ? v.wait + '.' : r ? r.text : 'Finished.', 9000); }
      setTimeout(look, 1500);
    }; look();
  }
  document.addEventListener('click', async ev => { const b = up && ev.target.closest('#tu-start [data-go]'); if (!b) return; b.disabled = true; const g = b.dataset.go; if (g === 'back') { shutUp(); if (KSThemes.redo()) { tries = 0; first = setInterval(ask1, 1500); } return; } if (g === 'skip') { const v = await ask({ do: 'skip' }), r = (v.models || [])[0]; shutUp(); return toast(r && r.state === 'on' ? r.text : 'Everything is ready. KryoSuite uses the settings that fit this PC.', 7000); } await answer(g); });
  document.addEventListener('change', ev => { if (ev.target.matches && ev.target.matches('#tu-start [data-later]')) later = ev.target.checked; });
  document.addEventListener('keydown', ev => { if (!up) return; if (ev.key === 'Tab') { const a = [...up.querySelectorAll('button,input,summary')], i = a.indexOf(document.activeElement) + (ev.shiftKey ? -1 : 1); ev.preventDefault(); a[(i + a.length) % a.length].focus(); } }, true);
  const free = () => typeof S !== 'undefined' && S.chat && !S.busy && !S.tidy && document.hasFocus() && !document.body.classList.contains('th-first') && !document.querySelector('.modal:not(.hidden)') && !document.querySelector('.approve') && !(document.querySelector('#input') || {}).value && !(document.querySelector('#magic .mg-input') || {}).value;
  let tries = 0; const ask1 = async () => {
    if (up || !free() || !S.state || !S.state.settings) return; if (S.state.settings.tune_asked === true || ++tries > 40) return clearInterval(first);
    const v = await api('/api/tune').catch(() => null); if (!v || !v.there) { if (v) clearInterval(first); return; } if (!v.ask) return clearInterval(first); if (!free()) return;
    if (v.cards && !v.asked_for) return;          // no model yet: the question comes when there is one
    later = v.later; clearInterval(first); question(v);
  }; let first = setInterval(ask1, 1500);
  // a quiet mark beside the model that was never tuned on this PC. No pop-up, no sound: one line opens on a click, and it is the person who starts it.
  let mv = null, pop = null; const hid = m => ((S.state.settings || {}).tune_hidden || {})[m];
  const need = () => { const id = S.chat && S.chat.model || (document.querySelector('#model') || {}).value, r = mv && mv.there && mv.cards && !mv.running && (mv.models || []).find(m => m.id === id); return r && ['new', 'no', 'old', 'runs'].includes(r.state) && r.mins > 0 && hid(id) !== mv.pc ? r : null; };
  const gone = () => { if (pop) pop.remove(); pop = null; const b = document.querySelector('#tu-mark'); if (b) b.setAttribute('aria-expanded', 'false'); };
  function mark() {
    const s = document.querySelector('#model'), r = !magic() && s && need(); let b = document.querySelector('#tu-mark'); if (!r) { if (b) b.remove(); return gone(); }
    if (b && b.dataset.m === r.id) return; if (b) b.remove(); gone();
    b = document.createElement('button'); b.type = 'button'; b.id = 'tu-mark'; b.dataset.m = r.id; b.textContent = '\u25D4'; b.title = 'Not tuned for this PC yet. It works; tuned it might be quicker. Click for more.'; b.setAttribute('aria-label', b.title); b.setAttribute('aria-expanded', 'false');
    b.style.cssText = 'min-width:28px;min-height:28px;padding:0;border:0;background:none;color:var(--dim);font-size:17px;cursor:pointer'; s.after(b);
    b.onclick = ev => { ev.stopPropagation(); if (pop) return gone(); const x = b.getBoundingClientRect(); pop = document.createElement('div'); pop.id = 'tu-tell'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Tuning');
      pop.style.cssText = `position:fixed;z-index:70;top:${x.bottom + 8}px;left:${Math.max(8, Math.min(innerWidth - 368, x.left - 40))}px;width:min(360px,calc(100vw - 16px));box-sizing:border-box;padding:14px 16px;border-radius:12px;border:1px solid var(--line);background:var(--bg3);color:var(--fg);font-size:15px;line-height:1.45;box-shadow:0 8px 28px #0006`;
      pop.innerHTML = `<b>${e(r.label)}</b><p style="margin:4px 0 12px">It works with settings that fit most PCs. KryoSuite can try out what is quickest on yours: ${mins(r.mins)}. The AI is busy while it tries.</p><div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="primary" data-tm="now">Tune it now</button><button type="button" data-tm="away">When I\u2019m away</button><button type="button" data-tm="hide">Hide</button></div>`;
      document.body.append(pop); b.setAttribute('aria-expanded', 'true'); pop.querySelector('button').focus();
      pop.onclick = async v => { v.stopPropagation(); const k = (v.target.dataset || {}).tm; if (!k) return; gone();
        if (k === 'now') { const a = await ask({ do: 'now', model: r.id }); toast(a.error || 'Tuning has started. You can stop it in Settings, under Fastest settings. A message from you stops it, too.', 9000); return look1(); }
        const set = { tune_hidden: { ...((S.state.settings || {}).tune_hidden || {}), [r.id]: mv.pc } }; if (k === 'away') Object.assign(set, { self_tune: true, tune_asked: true });
        try { S.state.settings = await api('/api/settings', set); toast(k === 'away' ? 'KryoSuite does it by itself when nobody uses this PC.' : 'Hidden. You find it in Settings, under Fastest settings.', 6000); } catch (x) { toast(x.message, 6000); } mark(); }; };
  }
  document.addEventListener('click', gone); document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && pop) { ev.stopPropagation(); gone(); const b = document.querySelector('#tu-mark'); if (b) b.focus(); } }, true);
  const look1 = async () => { if (typeof S === 'undefined' || !S.state || document.hidden || magic()) return; mv = await api('/api/tune').catch(() => mv); mark(); };
  setTimeout(look1, 4000); setInterval(look1, 60000); setInterval(() => { if (typeof S !== 'undefined' && S.state) mark(); }, 1000);
  if (typeof COMMANDS !== 'undefined') COMMANDS.push(['/tune', 'Fastest settings for each model on this PC', show]);
})();
