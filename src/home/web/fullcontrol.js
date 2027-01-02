// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// fullcontrol.js: the one button "Full control". On = this chat does everything by itself and never asks. The red edge around the window is the sign. The server keeps the truth; this is only the button.
(() => {
  'use strict';
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)], magic = () => document.body.classList.contains('magic');
  const CSS = `#nl-edge{position:fixed;inset:0;z-index:2147483647;pointer-events:none;border:5px solid #e0202c;box-shadow:inset 0 0 22px rgba(224,32,44,.55);display:none}
body.fullcontrol #nl-edge{display:block}
body.fullcontrol :is(.mg-calm,#mg-later,#messages [data-later="1"]),body.fullcontrol:not(.full-others) #later-btn{display:none!important}
button.full-ctl{display:inline-flex!important;align-items:center;justify-content:center;gap:9px;flex:none;min-height:36px;padding:5px 15px!important;border:2px solid #e0202c!important;border-radius:999px!important;background:#d81b28!important;color:#fff!important;font-weight:700!important;font-size:15px;line-height:1.2;white-space:nowrap;cursor:pointer;opacity:1;text-shadow:none}
button.full-ctl:hover{background:#ee2a37!important}button.full-ctl:disabled{opacity:.6;cursor:default}
button.full-ctl i{flex:none;width:28px;height:16px;border-radius:9px;border:1.5px solid #fff;position:relative;box-sizing:border-box}button.full-ctl i::after{content:"";position:absolute;left:1.5px;top:1.5px;width:10px;height:10px;border-radius:50%;background:#fff}
button.full-ctl[aria-pressed=true]{border-color:#fff!important;box-shadow:0 0 0 2px #e0202c,0 0 14px 2px rgba(224,32,44,.75)!important}button.full-ctl[aria-pressed=true] i{background:#fff}button.full-ctl[aria-pressed=true] i::after{left:auto;right:1.5px;background:#d81b28}
button.full-ctl.small{min-height:0;padding:4px 12px!important;font-size:13px}button.full-ctl.small i{display:none}
#magic button.full-ctl,.mg-leave button.full-ctl{min-height:46px;padding:8px 20px!important;font-size:18px}#mg-full[hidden]{display:none!important}
#messages .approve.mg-ask-card button.full-ctl,#mg-later button.full-ctl{font-size:18px;min-height:46px;padding:8px 20px!important}#mg-later button.full-ctl{margin:6px 0;vertical-align:middle}
#full-note{display:none;align-items:center;gap:12px;justify-content:center;flex-wrap:wrap;font-size:14px;padding:7px 14px;border-bottom:1px solid var(--line)}body.full-note:not(.magic) #full-note{display:flex}
#full-ask .box{width:min(500px,92vw);border:2px solid #e0202c!important;font-size:16px;line-height:1.5}#full-ask h3{margin:0 0 10px;font-size:21px}#full-ask p{margin:0 0 12px}#full-ask .ask-b{align-items:center;flex-wrap:wrap}#full-ask [data-no]{min-height:40px;padding:6px 20px;font-size:15px}
body:not(.magic) #chats .item.full .t::before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:#e0202c;border:1px solid #fff;margin-right:7px;vertical-align:1px}
@media print{#nl-edge{display:none!important}}`;
  const TIP = 'Full control: in this chat the AI does every step without asking.';
  const toast = (t, ms) => magic() && window.KSMagic && KSMagic.say ? KSMagic.say(t, ms) : window.ksToast(t, ms);
  let chats = new Set(), known = false, seen = null, changed = 0, busy = false;
  const id = () => S.chat && S.chat.id, on = () => !!id() && (known ? chats.has(id()) : !!S.chat.full), post = b => api('/api/full', b).catch(e => ({ ok: false, error: e.message }));
  const face = b => { const v = String(on()), t = b.dataset.full === 'card' ? 'Turn on Full control' : on() ? 'Full control: ON' : 'Full control'; if (b.dataset.v === v + t) return; b.dataset.v = v + t; b.innerHTML = '<i></i>' + t; b.setAttribute('aria-pressed', v); b.title = b.dataset.full === 'card' ? 'Does this step now, and everything after it, without asking.' : TIP + (on() ? ' It is on. Click to turn it off.' : ' Click to turn it on.'); };
  const make = kind => { const b = document.createElement('button'); b.type = 'button'; b.className = 'full-ctl' + (kind === 'card' ? ' small' : ''); b.dataset.full = kind; face(b); return b; };
  function set(c, v) { v ? chats.add(c) : chats.delete(c); changed = Date.now(); if (S.chat && S.chat.id === c) { S.chat.full = v; S.chat.full_note = false; } draw(); }

  const ASK = '<p>The AI does every step in this chat without asking: deleting files, installing programs, changing Windows. Folders you blocked are open to it in this chat, too. The commands it runs can use the internet, and what they send can contain words from this chat.</p><p>Best used in a sandbox: Windows Sandbox, a virtual machine, or a PC without anything important on it.</p><p>If you turn it on, what it does is your responsibility.</p><p>It counts for this chat, until you turn it off. This window comes only once.</p>';
  // for Help's picture: how the question and the button look. Only a drawing: nothing here turns anything on.
  const look = () => { const a = document.createElement('div'), b = document.createElement('button'); a.innerHTML = '<h3>Turn on Full control?</h3>' + ASK + '<div><button type="button" class="full-ctl" tabindex="-1">Turn on</button><button type="button" tabindex="-1">Cancel</button></div>'; b.type = 'button'; b.tabIndex = -1; b.className = 'full-ctl'; b.setAttribute('aria-pressed', 'true'); b.innerHTML = '<i></i>Full control: ON'; return { ask: a, on: b }; };

  // the one warning, only ever once on this PC
  const warn = () => new Promise(done => {
    const back = document.activeElement, m = document.createElement('div'); m.className = 'modal ask'; m.id = 'full-ask'; m.setAttribute('role', 'alertdialog'); m.setAttribute('aria-modal', 'true'); m.setAttribute('aria-labelledby', 'full-h');
    m.innerHTML = '<div class="box"><h3 id="full-h">Turn on Full control?</h3>' + ASK + '<div class="ask-b"><button type="button" class="full-ctl" data-yes>Turn on</button><button type="button" data-no>Cancel</button></div></div>';
    const no = m.querySelector('[data-no]'), end = v => { document.removeEventListener('keydown', key, true); m.remove(); if (back && back.isConnected) back.focus({ preventScroll: true }); done(v); };
    const key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); end(false); } else if (e.key === 'Tab') { e.preventDefault(); (document.activeElement === no ? m.querySelector('[data-yes]') : no).focus(); } };
    m.onclick = e => { e.stopPropagation(); if (e.target === m || e.target.closest('[data-no]')) end(false); else if (e.target.closest('[data-yes]')) end(true); };
    document.addEventListener('keydown', key, true); document.body.append(m); no.focus();
  });

  async function turn(v) {
    if (busy) return; if (S.moving) return toast('The chat is still opening. Press again in a moment.', 4000); if (!S.chat) return toast('Open a chat first.', 4000); busy = true; draw();
    try {
      let c = S.chat.id, r;
      if (v && !(S.chat.messages || []).length && !S.busy && !q('#messages .msg')) {      // on a slow PC an answer is on the screen before the chat has come back      // an empty chat isn't kept yet: it is made again, with Full control
        const title = q('#chat-title').value, was = S.chat; const made = await newChat(true, true); if (!made || S.chat.id !== made.id) return; c = made.id; if (title && title !== was.title) { q('#chat-title').value = title; saveChatMeta({ title }); }
        if (magic()) { localStorage.setItem('ks-magic-chat', c); }
        r = { ok: !!S.chat.full, warn: S.chat.warn, error: S.chat.error };
      } else r = await post({ chat: c, on: v });
      if (r.warn && v) { if (!await warn()) return; if (S.chat.id !== c) return toast('You went to another chat, so Full control stays off.', 6000); r = await post({ chat: c, on: true, seen: true }); }
      if (r.ok) { set(c, v); if (window.KSSays) KSSays.full(v); } else toast(r.error || 'KryoSuite didn\u2019t answer. Please try again.', 7000);
    } catch (e) { toast(e.message, 7000); } finally { busy = false; draw(); }
  }

  function draw() {
    if (S.chat !== seen) {      // another chat, or this one fresh from the server: what it says counts at once
      seen = S.chat; if (seen && typeof seen.full === 'boolean' && known && seen.full !== chats.has(seen.id)) { seen.full ? chats.add(seen.id) : chats.delete(seen.id); changed = Date.now(); }
    }
    document.body.classList.toggle('fullcontrol', on()); document.body.classList.toggle('full-others', ((S.lastStatus || {}).later_chats || []).some(c => c !== id()));      // steps of other chats still wait for a yes
    document.body.classList.toggle('full-note', !!(S.chat && S.chat.full_note) && !on());
    qa('[data-full]').forEach(b => { face(b); if (b.disabled !== busy) b.disabled = busy; });
    const m = q('#mg-full'); if (m && m.hidden === on()) m.hidden = !on();
    qa('#chats .item[data-chat]').forEach(i => { const n = chats.has(i.dataset.chat); if (i.classList.contains('full') === n) return; i.classList.toggle('full', n); if (n) i.setAttribute('aria-label', i.title + ', Full control is on'); else i.removeAttribute('aria-label'); });
  }
  function take(s) { if (!s || !s.full || (s._asked || s._at || 0) < changed) return; chats = new Set(s.full.chats || []); known = true; }      // a status asked for before the last click is old

  function init() {
    const s = document.createElement('style'); s.textContent = CSS; document.head.append(s);
    const edge = document.createElement('div'); edge.id = 'nl-edge'; edge.className = 'th-top'; edge.setAttribute('aria-hidden', 'true'); document.body.append(edge);
    const top = q('#full-btn'); if (top) { top.dataset.full = 'top'; top.className = 'full-ctl'; }
    const note = document.createElement('div'); note.id = 'full-note'; note.setAttribute('role', 'status'); note.innerHTML = '<span>Hands-off is now Full control.</span>'; const fine = document.createElement('button'); fine.type = 'button'; fine.textContent = 'OK';
    fine.onclick = () => { const c = S.chat; if (!c) return; c.full_note = false; draw(); post({ chat: c.id, note: true }); }; note.append(make('note'), fine); const head = q('#top'); if (head) head.after(note);
    const foot = q('#magic .mg-foot'); if (foot) { const b = make('foot'); b.id = 'mg-full'; b.hidden = true; foot.append(b); }
    const leave = q('#magic .mg-leave'); if (leave) { const row = document.createElement('div'); row.className = 'th-set'; row.innerHTML = '<div class="row" style="border:0"><span>Full control<small>In this chat the AI does every step without asking</small></span></div>'; row.firstChild.append(make('magic')); leave.prepend(row); }
    document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-full]'); if (!b) return; e.preventDefault(); e.stopPropagation(); turn(b.dataset.full === 'card' ? true : !on()); }, true);
    ksEvents().addEventListener('full', e => { try { const d = JSON.parse(e.data), x = d.data || d, c = x.chat || d.chat; if (c) set(c, !!x.on); } catch { } });
    let now = S.chat; Object.defineProperty(S, 'chat', { configurable: true, enumerable: true, get: () => now, set: c => { now = c; queueMicrotask(draw); } });      // another chat: edge and button change with it, before anything is painted
    let last = null; setInterval(() => { if (S.lastStatus && S.lastStatus !== last) { last = S.lastStatus; take(last); } draw(); }, 300); draw();
  }
  window.ksFull = { on, turn, warn, look, card: () => make('card') };
  if (typeof COMMANDS !== 'undefined') COMMANDS.push(['/full', 'Full control on or off for this chat', () => turn(!on())]);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
