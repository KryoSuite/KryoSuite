// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// gamemode.js (on every PC) - the button "Free up my PC", in the header and in Magic's settings. The switch itself is gamemode.py.
(() => {
  'use strict';
  // Unloads the model and frees the PC, in the header and in Magic's settings
  const css = document.createElement('style'); css.textContent = ' #gm-btn{white-space:nowrap;font-weight:600} #mg-gm{position:fixed;top:10px;right:142px;z-index:49;height:44px;display:flex;gap:10px;align-items:center;padding:0 4px 0 16px;border-radius:22px;font-size:16px;white-space:nowrap;color:var(--ink,var(--fg));background:var(--pane,var(--bg3));border:1px solid var(--line)} body.magic.next[data-th] #mg-gm{top:20px;right:178px;height:52px;border-radius:26px} #mg-gm[hidden]{display:none} #mg-gm button{min-height:36px;padding:0 12px;border-radius:18px;font-size:15px;cursor:pointer} html.ks-game #gm-btn{background:#1f9d55;color:#fff;border-color:#1f9d55}';
  document.head.appendChild(css);
  const GTIP = 'Unloads the AI model and gives the graphics card and memory back, so games and other programs run at full speed. KryoSuite and your chats stay. A message or this button brings the AI back.';
  let gOn = false, gBusy = false;
  const gLabel = () => gBusy ? (gOn ? 'Starting the AI\u2026' : 'Freeing your PC\u2026') : gOn ? 'PC freed up: load the AI again' : 'Free up my PC';
  const gShow = () => { document.documentElement.classList.toggle('ks-game', gOn); for (const b of document.querySelectorAll('.gm-go')) { const w = b.id.startsWith('mg-game') && !gBusy ? (gOn ? 'Load the AI again' : 'Free up my PC') : gLabel(); if (b.textContent !== w) b.textContent = w; b.disabled = gBusy; b.title = GTIP; b.setAttribute('aria-pressed', gOn); } };
  const gGo = async () => {
    if (gBusy) return; const want = !gOn;
    if (want && !await askUser('Free up my PC?\n\nUnloads the AI model and stops the AI in the background, so games and other programs get the whole graphics card.\nKryoSuite stays open and your chats stay. A message or the same button brings the AI back.', { yes: 'Free up my PC', no: 'Not now' })) return;
    gBusy = true; gShow();
    try {
      let r = await api('/api/gamemode', { on: want });
      if (r.busy) { if (!await askUser(r.busy + (r.running === false ? '\n\nFree up the PC anyway?' : '\n\nStop it now?'), r.running === false ? { yes: 'Free up my PC', no: 'Not now' } : { yes: 'Stop it and free my PC', no: 'Let it finish', danger: true })) return; r = await api('/api/gamemode', { on: true, now: true }); }
      if (r.on !== undefined) gOn = r.on; toast(r.text, 12000);
    } catch (x) { toast('That did not work: ' + x.message, 9000); } finally { gBusy = false; gShow(); }
  };
  const gButton = id => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.className = 'gm-go'; b.onclick = gGo; return b; };
  window.ksGame = on => { if (!gBusy) gOn = on; const now = document.querySelector('#mode-now'); if (gOn && now) { now.textContent = 'PC freed up'; now.title = 'The AI is unloaded. A message brings it back.'; } gPut(); };
  const gPut = () => {
    const h = document.querySelector('#top .modes, .modes'); if (h && !document.querySelector('#gm-btn')) h.append(gButton('gm-btn'));
    const m = document.querySelector('#magic .th-set'); if (m && !document.querySelector('#mg-game')) { const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'); t.textContent = 'Play a game'; r.className = 'row'; w.textContent = 'Makes room for games. The AI rests until you write to it again.'; r.append(w, gButton('mg-game')); const h2 = m.querySelector('h2'); h2 ? h2.after(t, r) : m.prepend(t, r); }
    const root = document.querySelector('#magic'); let bar = document.querySelector('#mg-gm');
    if (root && root.firstChild && gOn && !bar) { bar = document.createElement('div'); bar.id = 'mg-gm'; bar.setAttribute('role', 'status'); const w = document.createElement('span'); w.textContent = 'PC freed up'; const b = gButton('mg-game-on'); bar.append(w, b); root.append(bar); }
    if (bar) bar.hidden = !gOn;
    gShow();
  };
  // "game mode" can mean two things here, so it asks. Nothing is loaded or unloaded before the choice.
  const NOW = /^\W*(?:(?:hey|ok(?:ay)?|please|now|can you|could you|let'?s|i(?:'m| am) going to|i(?:'d| would) like to|i (?:want|wanna|need)(?: to)?)\W+)*(?:(?:turn|switch|put|go|start|set|enter|activate|enable|use|change)\W+(?:on|to|into|in|it to|it on|my pc (?:to|in|into)|the pc (?:to|in|into))?\W*)?(?:the\W+|a\W+)?(?:(?:game|gaming)[ -]?mode(?:\W+on)?|play(?:ing)?(?:\W+(?:a|some|my))?(?:\W+(?:video)?\W*games?)?|gaming)(?:\W+(?:now|please|on|for me|thanks|thank you))*\W*$/i;
  const side = () => { const o = window.KS_OFF || []; if (o.includes('game') || o.includes('modes')) return false; if (!window.ksModes) return true; const d = (((typeof S !== 'undefined' && S.lastStatus) || {}).modes || {}).side || {}; return !!(d.ready || d.offer); };      // is there a Sidekick on this PC?
  const free = () => gOn ? toast('Your PC is freed up already. A message or the button brings the AI back.', 7000) : gGo();
  const take = c => c === 'sidekick' ? mode('game') : free();
  const keep = async c => { S.state.settings = await api('/api/settings', { play_choice: c }); };
  let asking = false;
  async function ask() {
    if (asking) return; if (!side()) return free();
    const known = (S.state.settings || {}).play_choice; if (known === 'free' || known === 'sidekick') return take(known);
    asking = true; const back = document.activeElement, m = document.createElement('div'); m.className = 'modal ask'; m.id = 'play-ask'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'play-q');
    m.innerHTML = '<div class="box"><div class="ask-q" id="play-q">How should I make room for your game?</div><div class="play-two"><button type="button" data-c="free"><b>Free up my PC</b><small>No AI. Your game gets everything.</small></button><button type="button" data-c="sidekick"><b>Sidekick</b><small>A small, light model stays there and answers when you ask.</small></button></div><label class="play-keep"><input type="checkbox"> Remember my choice (you can change it in Settings)</label><div class="ask-b"><button type="button" data-no>Not now</button></div></div>';
    const end = async c => { document.removeEventListener('keydown', key, true); const r = m.querySelector('input').checked; m.remove(); asking = false; if (back && back.isConnected) back.focus({ preventScroll: true }); if (!c) return; if (r) try { await keep(c); } catch (e) { toast('The choice could not be saved: ' + e.message, 6000); } take(c); };
    const key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); end(''); } else if (e.key === 'Tab') { const all = [...m.querySelectorAll('button,input')], i = all.indexOf(document.activeElement) + (e.shiftKey ? -1 : 1); e.preventDefault(); all[(i + all.length) % all.length].focus(); } };
    m.onclick = e => { e.stopPropagation(); const b = e.target.closest('[data-c]'); if (b) end(b.dataset.c); else if (e.target === m || e.target.closest('[data-no]')) end(''); };
    document.addEventListener('keydown', key, true); document.body.appendChild(m); m.querySelector('[data-c]').focus();
  }
  const wish = text => { const t = String(text || '').trim(); if (t.length > 80 || !NOW.test(t) || typeof S === 'undefined' || (S.attachments || []).length || S.busy) return false; ask(); return true; };
  // no small model on this PC yet, or only a weak one: say so, with name and size, and let the person decide. Nothing is fetched here. -> true = go on with the one that is there
  let offering = false;
  async function offer(d) {
    const o = d.offer, weak = d.ready && d.weak; if (offering) return false; if (!o) { if (!weak) toast('Sidekick needs a small, light model, and there is none on this PC yet. Add features has some.', 9000); return !!weak; }
    offering = true; const back = document.activeElement, m = document.createElement('div'); m.className = 'modal ask'; m.id = 'side-ask'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'side-q'); m.innerHTML = '<div class="box"><div class="ask-q" id="side-q"></div><p></p><p></p><div class="ask-b"><button type="button" data-c="get" class="primary">Show me the better model</button><button type="button" data-c="use">Use the simple one</button><button type="button" data-c="">Not now</button></div></div>';
    m.querySelector('#side-q').textContent = weak ? 'The small model on this PC is weak' : 'Sidekick needs a small, light model'; const p = m.querySelectorAll('p'), size = KSSize.said(o.bytes);
    p[0].textContent = weak ? d.weak + ' answers, but it knows little and makes mistakes easily.' : 'There is none on this PC yet.'; p[1].textContent = (weak ? 'Better: ' : 'This one suits it: ') + o.name + ', ' + size + ' to download' + (o.license ? ', license ' + o.license : '') + '. Nothing is downloaded before you click Add on the next page.';
    if (!weak) { m.querySelector('[data-c=use]').remove(); m.querySelector('[data-c=get]').textContent = 'Show me the model'; }
    document.body.appendChild(m); m.querySelector('button').focus();
    const c = await new Promise(done => { const key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); end(''); } else if (e.key === 'Tab') { const all = [...m.querySelectorAll('button')], i = all.indexOf(document.activeElement) + (e.shiftKey ? -1 : 1); e.preventDefault(); all[(i + all.length) % all.length].focus(); } }, end = x => { document.removeEventListener('keydown', key, true); m.remove(); done(x); }; document.addEventListener('keydown', key, true); m.onclick = e => { e.stopPropagation(); const b = e.target.closest('[data-c]'); if (b) end(b.dataset.c); else if (e.target === m) end(''); }; });
    offering = false; if (back && back.isConnected) back.focus({ preventScroll: true }); if (c === 'get' && window.KSMore) KSMore.page(o.source, o.name); return c === 'use';
  }
  window.KSPlay = { offer, ask, free, wish, side, keep };
  { const c = document.createElement('style'); c.textContent = '#play-ask .play-two{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0} #play-ask .play-two button{display:flex;flex-direction:column;gap:4px;align-items:flex-start;text-align:left;padding:14px;height:auto;white-space:normal} #play-ask .play-two small{font-size:13px;line-height:1.4;font-weight:400;opacity:.85} #play-ask .play-keep{display:flex;gap:8px;align-items:center;font-size:14px;margin:0 0 12px} @media(max-width:560px){#play-ask .play-two{grid-template-columns:1fr}}'; document.head.appendChild(c); }
  gPut(); { const gd = document.querySelector('#dialog'); if (gd) new MutationObserver(gPut).observe(gd, { childList: true, subtree: true }); }
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) setTimeout(gPut, 50); }, true);
})();
