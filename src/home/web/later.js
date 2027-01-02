// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// later.js: "waiting for your OK". steps that were set aside; this list shows them, in both looks of the full screen.
// The newest first, the same step once. Settled ones (done, or the file is gone) are folded away. Nothing here is ever approved by itself.
(() => {
  const q = s => document.querySelector(s), day = t => { const d = new Date(t * 1000), h = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }); return d.toDateString() === new Date().toDateString() ? 'today ' + h : d.toLocaleDateString([], { day: 'numeric', month: 'short' }) + ' ' + h; };
  let b = null; const count = async () => { try { show((await api('/api/later')).filter(x => !x.settled).length); } catch (e) { } };
  const show = n => { if (b) { b.classList.toggle('hidden', !n); b.textContent = n + ' waiting for you'; } else if (window.ksLaterBadge) ksLaterBadge(n); };
  const head = x => `<b>${esc(x.title)}</b> \u00B7 ${esc(String(x.tool).split('__').pop().replace(/_/g, ' '))} <span class="dim">${day(x.time)}${x.ids.length > 1 ? ` \u00B7 asked in ${x.ids.length} chats` : ''}</span>`;
  const what = x => (x.show || []).map(([n, t]) => (n ? `<div class="later-why">${esc(n)}</div>` : '') + `<pre class="later-what">${esc(t)}</pre>`).join('');      // everything the step brings along, in every list and card
  async function list(again) {
    let items; try { items = await api('/api/later'); } catch (e) { return toast(e.message, 5000); }
    const open = items.filter(x => !x.settled), old = items.filter(x => x.settled), was = q('.later-old details'), wasOpen = !!(was && was.open), at = again && q('#dialog .box') ? q('#dialog .box').scrollTop : 0; show(open.length);
    if (again && (q('#dialog').classList.contains('hidden') || !q('#dialog .later-it'))) return;        // closed meanwhile, or something else is open there now: it stays away
    if (!items.length) { if (again) closeModals(); return toast('Nothing is waiting for you.', 2500); }
    dialog('<h3>Waiting for your OK</h3>' + (open.length ? '<div class="dim">The AI keeps working without these steps. Say yes and it does them, also while it is still busy.</div>' : '<div class="dim">Nothing is waiting for you.</div>') + open.map(x =>
      `<div class="later-it">${head(x)}<div class="later-why">${esc(String(x.why || '').replace(/^Hands-off option C[^:]*:\s*/, '').replace(/^./, c => c.toUpperCase()))}</div>${what(x)}
      <button class="primary" data-later="${esc(x.id)}" data-yes="1">Yes, do it</button> <button data-later="${esc(x.id)}" title="Take it off the list. Nothing is done.">Dismiss</button></div>`).join('') +
      (old.length ? `<div class="later-old"><details${wasOpen ? ' open' : ''}><summary>Settled (${old.length})</summary>${old.map(x => `<div class="later-it">${head(x)}<div class="later-why">${esc(x.settled)}</div>${what(x)}<button class="tiny" data-later="${esc(x.id)}">Dismiss</button></div>`).join('')}</details>
      <button id="later-clear" title="Takes these off the list. Nothing is done and no file is touched.">Dismiss all settled</button></div>` : ''));
    q('#dialog .box').scrollTop = at;
    if (old.length) q('#later-clear').onclick = () => api('/api/later', { settled: old.flatMap(x => x.ids) }).then(() => list(true), e => toast(e.message, 5000));
    document.querySelectorAll('[data-later]').forEach(k => k.onclick = async () => {
      const yes = !!k.dataset.yes;
      k.disabled = true;
      try {
        const r = await api('/api/later', { id: k.dataset.later, ok: yes }); if (r.ok === false) toast(r.error, 4000); else if (yes) toast('OK. It is done in that chat now.', 3000); list(true);
      } catch (e) { k.disabled = false; toast(e.message, 5000); }
    });
  }
  window.ksLater = () => list();
  // ---------- the waiting steps stand in the chat itself, in both looks. A yes counts at once; nothing has to be stopped for it ----------
  let card = null, of = '', drawn = '', nth = 0, used = 0, rang = 0; const magic = () => document.body.classList.contains('magic'), nap = ms => new Promise(r => setTimeout(r, ms));
  const DO = [[/already there/, 'change a file of yours'], [/not an ordinary install/, 'install something into this project'], [/too long to look through/, 'start a long script'], [/only you can give|only you decide/, 'change KryoSuite itself'], [/sends data/, 'send something out of this computer'], [/shuts down/i, 'shut down or restart this computer'], [/Hands-off option C: this touches KryoSuite|changes something in KryoSuite|chats and keys/, 'change KryoSuite itself, or look into its chats'],
    [/service or scheduled|starts with Windows/, 'change what runs on this computer by itself'], [/security|permissions or accounts/, 'change a safety setting of this computer'], [/disks|disk space|system folder/, 'change a part of Windows'], [/download/i, 'download something'], [/install/i, 'install something'], [/github|pickle/i, 'use something nobody has checked'], [/outside/, 'change something outside its own folder']];
  const name = x => /^(write|edit)_file$/.test(x.tool) || /^\S+$/.test(x.what) ? String(x.what).split(/[\\/]/).pop() : '';
  const ACT = [[/\bdeletes something/, 'delete something'], [/\bends a program/, 'end a program'], [/\bmoves or renames/, 'move or rename something'], [/\bwrites something/, 'write something']];      // what the step really does, as KryoSuite read it (piles.does)
  const plain = x => { const w = x.why || '', a = ACT.filter(([r]) => r.test(w)).map(k => k[1]), d = a.length ? ['', a.join(' and ') + (/outside the/.test(w) ? ' outside its own folder' : '')] : DO.find(([r]) => r.test(w)), n = name(x); return (d ? d[1] : x.tool === 'run_command' ? 'run a command on this computer' : 'do a step that changes this computer') + (n ? ' (' + n + ')' : ''); };
  const up = t => t.replace(/^./, c => c.toUpperCase()), reason = x => up(String(x.why || '').replace(/^Hands-off option C[^:]*:\s*/, ''));
  const more = x => `<details data-of="${esc(x.id)}" style="margin:8px 0;font-size:16px"><summary style="cursor:pointer">Show details</summary><div class="later-why">${esc(reason(x))}</div>${what(x)}</details>`;
  function look(r) {
    const xs = r.open, one = xs.length === 1, c = document.createElement('div'), yes = r.yes ? `<div class="later-why">\u2713 ${r.yes === 1 ? 'Your yes is' : r.yes + ' times yes is'} noted. It is done right after the current step.</div>` : ''; c.dataset.later = '1';
    if (magic()) {
      c.id = 'mg-later'; c.className = 'mg-oops';
      c.innerHTML = !xs.length ? '<div class="mg-oops-q" style="margin:0">Thank you, I\u2019m on it.</div>' : one ? `<div class="mg-oops-q">I would like to ${esc(plain(xs[0]))}. Is that OK?</div>${more(xs[0])}<button type="button" class="y" data-all="1">Yes, please</button> <button type="button" class="n" data-all="0">No, leave it</button>`
        : `<div class="mg-oops-q">I need your OK for ${xs.length} things. I would like to:</div>${xs.map(x => `<div class="lc-row" style="display:flex;gap:10px;align-items:center;margin:8px 0;font-size:19px"><span style="flex:1;overflow-wrap:anywhere">${esc(plain(x))}</span><button type="button" class="y" data-one="${esc(x.id)}" data-yes="1" style="font-size:17px;padding:6px 18px">Yes</button><button type="button" class="n" data-one="${esc(x.id)}" style="font-size:17px;padding:6px 18px">No</button></div>${more(x)}`).join('')}<div style="margin-top:6px;padding:8px 0;position:sticky;bottom:0;background:var(--bg2)"><button type="button" class="y" data-all="1">Yes to all ${xs.length}</button> <button type="button" class="n" data-all="0">No, leave them</button></div>`;
    } else {
      c.className = 'approve';
      c.innerHTML = (xs.length ? `<b>${one ? 'One step waits' : xs.length + ' steps wait'} for your OK.</b> <span class="dim">${S.busy ? 'The job goes on with everything else. Your answer counts at once.' : 'The job goes on by itself as soon as you answer.'}</span>` : '') + yes + xs.map(x =>
        `<div class="later-it"><b>${esc(up(plain(x)))}</b><div class="later-why">${esc(reason(x))}</div>${what(x)}<div class="btns"><button class="primary" type="button" data-one="${esc(x.id)}" data-yes="1">Yes, do it</button><button type="button" data-one="${esc(x.id)}">No</button></div></div>`).join('') +
        (xs.length > 1 ? `<div class="later-it btns" style="position:sticky;bottom:0;background:var(--solid,var(--bg2))"><button class="primary" type="button" data-all="1">Approve all ${xs.length}</button><button type="button" data-all="0">No to all</button></div>` : '');
    }
    if (magic() && xs.length && window.ksFull && !ksFull.on()) { const b = ksFull.card(), box = c.lastElementChild.tagName === 'DIV' && !one ? c.lastElementChild : c; box.append(' ', b); }      // the same red button as on the cards of the other looks
    c.querySelectorAll('[data-one]').forEach(k => k.onclick = () => say([k.dataset.one], !!k.dataset.yes, c)); c.querySelectorAll('[data-all]').forEach(k => k.onclick = () => say(xs.map(x => x.id), k.dataset.all === '1', c));
    return c;
  }
  async function say(ids, ok, c) {
    const id = of; c.querySelectorAll('button').forEach(k => k.disabled = true);
    try { const r = await api('/api/later', { ids, ok, chat: id }); if (r.error) toast(r.error, 5000); } catch (e) { toast(e.message, 5000); }
    used = nth; drawn = ''; await here(); count();
    for (let i = 0; i < 20 && !S.busy && S.chat && S.chat.id === id && typeof rejoin === 'function'; i++) { await rejoin(id); if (!S.busy) await nap(400); }      // nothing was running: the job starts again now, show it
  }
  async function here() {
    const id = S.chat && S.chat.id, me = ++nth; if (id !== of) { if (card) card.remove(); card = null; drawn = ''; of = id; } if (!id) return;
    let r; try { r = await api('/api/later?chat=' + encodeURIComponent(id)); } catch (e) { return; } if (me <= used || !S.chat || S.chat.id !== id || !r.open) return; used = me;
    const key = JSON.stringify([r, magic(), !!S.busy]); if (key === drawn && card && card.isConnected) return; drawn = key;
    const seen = card ? [...card.querySelectorAll('details[open]')].map(d => d.dataset.of) : [];      // what was unfolded stays unfolded
    if (card) card.remove(); card = r.open.length || r.yes ? look(r) : null; if (card) card.querySelectorAll('details').forEach(d => { d.open = seen.includes(d.dataset.of); }); put();
  }
  function put() { const box = q('#messages'); if (!card || !box || !S.chat || S.chat.id !== of || box.lastElementChild === card) return; box.append(card); if (typeof followEnd === 'function') followEnd(); }      // always the last thing in the chat
  function ring(chat) {        // one quiet sound, also for seven steps at once. A look with its own sounds plays its own
    const t = window.KSThemes && KSThemes.state, own = t ? t.saved : ((S.state || {}).settings || {}).looks || {}; if (own.quiet || Date.now() - rang < 20000) return; rang = Date.now(); if (t && own.sound) { if (!S.chat || S.chat.id !== chat) KSThemes.parts.ui('ask'); return; }
    try { const a = new AudioContext(), g = a.createGain(); g.connect(a.destination); g.gain.value = 0; [[0, 587], [.16, 784]].forEach(([s, f]) => { const o = a.createOscillator(), at = a.currentTime + .03 + s; o.frequency.value = f; o.connect(g); g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(.05, at + .02); g.gain.linearRampToValueAtTime(0, at + .15); o.start(at); o.stop(at + .16); }); setTimeout(() => a.close(), 900); } catch (e) { }
  }
  if (typeof ksEvents === 'function') {
    ksEvents().addEventListener('later', e => {
      let v = {}; try { v = JSON.parse(e.data); } catch (x) { } count(); if (S.chat && v.chat === S.chat.id) here(); if (!v.data || !v.data.id) return; ring(v.chat);
      if (S.chat && v.chat !== S.chat.id) { const c = (S.chats || []).find(x => x.id === v.chat); toast((c && c.title && !c.private ? '\u201C' + c.title + '\u201D' : 'Another chat') + ' needs your OK. Click here to see it.', 12000); const t = q('#toast'); if (t) { t.style.pointerEvents = 'auto'; t.onclick = () => { t.style.pointerEvents = 'none'; t.onclick = null; openChat(v.chat); }; } }
    });
    for (const k of ['chat', 'done']) ksEvents().addEventListener(k, () => setTimeout(here, 300));
  }
  if (q('#messages')) new MutationObserver(() => { if ((S.chat && S.chat.id) !== of) here(); else put(); }).observe(q('#messages'), { childList: true });
  window.ksLaterHere = here; setInterval(() => { if (!document.hidden) here(); }, 10000); setTimeout(() => { if (!used) here(); }, 800);
  if (q('script[src*="next.js"]')) return;      // the new look has its own button and command
  const bar = q('#full-btn'); if (!bar) return;
  b = document.createElement('button'); b.id = 'later-btn'; b.type = 'button'; b.className = 'pill hidden';
  b.style.cssText = 'background:#8a5a00;color:#fff;border-color:#c88400'; b.title = 'Steps the AI left for you to decide'; bar.after(b);
  b.onclick = () => list();
  if (typeof COMMANDS !== 'undefined') COMMANDS.push(['/waiting', 'Steps waiting for your OK', () => list()]);
  if (typeof ksEvents === 'function') ksEvents().addEventListener('later', count);
  setInterval(() => { const n = S.lastStatus && S.lastStatus.later; if (n !== undefined) show(n); }, 15000);
  count();
})();
