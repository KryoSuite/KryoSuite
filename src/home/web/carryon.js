// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// carryon.js - "Add it and carry on": something is wished for that KryoSuite can't make yet. One card, one yes; then it is added and the same wish is done in the same chat.
// The server keeps the wishes (carryon.py), so they survive closing. It goes around app.js' own send(): Magic and the developer page both use that.
(() => {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), q = (s, e = document) => e.querySelector(s);
  const WORD = { pictures: 'make pictures', video: 'make videos', music: 'make songs', sound: 'make sounds', voice: 'read aloud', '3d': 'make 3D models', search: 'search the web', 'picture-change': 'change pictures', 'picture-bigger': 'make pictures bigger', 'picture-cutout': 'cut out pictures' };
  // a small stand-in the chat model can make by itself; always called a simple version
  const SIMPLE = { '3d': ['a simple 3D scene in a page', 'Make a simple version of this as one web page with a 3D scene I can turn with the mouse. Everything in one file.'], pictures: ['a simple drawing in a page', 'Make a simple version of this as one web page with a drawing in SVG. Everything in one file.'] };
  const post = b => api('/api/carryon', b), button = (t, x, p) => `<button type="button" data-x="${x}"${p ? ' class="p"' : ''}>${t}</button>`;
  const cards = new Map(), told = new Set(), offers = new Map(); let timer = 0;      // offers: one question at most for each chat

  // Where a card stands: at the end of the chat; in Magic, when that isn't in sight, above the line to type in. It moves only when nobody is using it.
  function place(box) {
    const m = q('#messages'); if (!m || box.contains(document.activeElement)) return;
    const f = q('#magic .mg-box');
    if (magic() && f && f.offsetHeight && !m.offsetHeight) { if (box.nextElementSibling !== f && !(box.nextElementSibling || {}).matches?.('.kf-ask')) f.before(box); return; }
    if (!box.isConnected || !m.contains(box) || !S.busy && box.nextElementSibling && !box.nextElementSibling.matches('.kf-ask')) { m.append(box); if (offers.get(box._chat) === box) box.scrollIntoView({ block: 'nearest' }); }
  }
  function make(words) {
    KSMore.style(); const box = document.createElement('div'), n = document.createElement('p'), body = document.createElement('div');
    box.className = 'msg kf kf-ask'; box.setAttribute('role', 'status'); n.className = 'dim'; n.textContent = '\u201C' + words.slice(0, 200) + '\u201D'; box.append(n, body);
    box._say = (h, b) => { const t = `<p>${h}</p>${b ? `<p>${b}</p>` : ''}`; if (t !== body._t) { const had = body.contains(document.activeElement) && document.activeElement.dataset.x; body._t = t; body.innerHTML = t; const k = had && q(`[data-x=${had}]`, body); if (k) k.focus(); } };
    return box;
  }
  const away = id => { const b = offers.get(id); offers.delete(id); if (b) b.remove(); };
  const leaving = () => !!(S.moving && !S.moving.same), here = id => !!(S.chat && S.chat.id === id) && !leaving();      // leaving: another chat was chosen and isn't there yet
  const magic = () => !!(window.KSMagic && KSMagic.on), line = () => magic() && q('#magic .mg-input') || q('#input');
  const tell = (t, ms) => magic() && KSMagic.say ? KSMagic.say(t, ms) : typeof toast === 'function' && toast(t, ms);      // Magic doesn't show the small messages of the developer page
  // Not sent: the words wait in the box of their own chat (app.js, keepDraft), and nothing of them stays in the one that is open now
  function back(id, words) {
    const f = q('#input'); if (f && f.value.trim() === words) { f.value = ''; if (typeof autosize === 'function') autosize(); }
    keepDraft(id, words); tell('You went to another chat, so this was not sent: \u201C' + words.slice(0, 200) + '\u201D It is in the box when you open that chat again.', 15000);
  }

  async function find(words, attached, pics) {      // {} = nothing to offer
    const kind = KSMore.want(words, attached), ask = !kind && KSMore.unclear(words, attached, pics); if (!kind && !ask) return {};
    try { return await post({ do: 'look', text: words, chat: S.chat.id, kind, ask, pics, model: S.chat.model }); } catch (e) { return {}; }
  }
  const facts = f => [f.size ? `Download: ${f.size}` : '', f.time ? `It takes ${f.time}, then a short test` : ''].filter(Boolean).join('. ');

  // Was another chat chosen since? One that is still opening is waited for, also for the moment right after it is there: the page itself often sends then
  async function gone(id, nth) { while (leaving()) await new Promise(f => setTimeout(f, 5)); return S.opening !== nth || !here(id); }
  // A slow look is not waited for once another chat is chosen: else the words stand in the box of that one meanwhile
  async function chosen(nth, done) { while (S.opening === nth && !done()) await new Promise(f => setTimeout(f, 50)); return {}; }
  function watch() {
    const own = window.send; if (typeof own !== 'function' || own.kf) return;
    const mine = async function (text, opts = {}) {
      const on = ((typeof text === 'string' ? text : (q('#input') || {}).value) || '').trim(), from = S.chat && S.chat.id;
      if (text === undefined && on && hold(() => window.send())) return;      // app.js: the chat that was chosen isn't there yet
      if (from) away(from); const nth = S.opening;
      if (S.asking) { if (S.asking === on) return; while (S.asking) await new Promise(f => setTimeout(f, 100)); if (from && await gone(from, nth)) return back(from, on); }      // a second click; or something else typed while the first is looked at
      if (opts.resend || opts.again || opts.uid || S.busy || !S.chat || !on || on.startsWith('/')) return own(text, opts);
      const pics = S.attachments.length ? S.attachments.every(a => a.kind === 'image') : /\.(png|jpe?g|webp)$/i.test(S.about || ''); if (S.attachments.length && !pics) return own(text, opts);
      const id = S.chat.id, field = q('#input'); S.asking = on; let r, done = false; try { r = await Promise.race([find(on, S.attachments.length > 0, pics), chosen(nth, () => done)]); } finally { S.asking = ''; done = true; }
      if (await gone(id, nth)) return back(id, on);
      if (!r.kind || S.busy) return own(on, opts);
      const kind = r.kind, f = r.offer, box = make(on); box._chat = id; offers.set(id, box);
      if (field && field.value.trim() === on) { field.value = ''; if (typeof autosize === 'function') autosize(); }
      const no = () => post({ do: 'no', chat: id, kind, text: on }).catch(() => { });
      const m = SIMPLE[kind];
      if (f) box._say(`KryoSuite can\u2019t ${WORD[kind]} yet, but you can add it: <b>${esc(f.name)}</b>. ${esc(f.why)}${facts(f) ? ' ' + esc(facts(f)) + '.' : ''}${f.terms && f.terms.length ? KSMore.note(f.terms) : ''}${f.short ? ` <span class="kf-n bad">The drive is too full: ${esc(f.short)} more are needed.</span>` : ''}<br><span class="dim">Then your wish is done here by itself. You can go on chatting meanwhile.</span>`, button(f.terms && f.terms.length ? 'Download it and carry on' : 'Add it and carry on', 'add', 1) + ' ' + button('Not now', 'no'));
      else box._say(`KryoSuite can\u2019t ${WORD[kind]} yet, and there is nothing to add for it on this PC so far.${m ? ` It can make a simple version: ${m[0]}.` : ''}`, m ? button('Make the simple version', 'simple', 1) + ' ' + button('Not now', 'no') : button('Answer in words instead', 'no'));
      if (magic()) KSMagic.say(''); place(box); setTimeout(() => box.isConnected && place(box), 150);
      box.addEventListener('click', async e => {
        const b = e.target.closest('[data-x]'), x = b && b.dataset.x; if (!x || box._busy || leaving()) return; if (!here(id)) return box.remove(); box._busy = true;
        if (x === 'no') { no(); away(id); return own(on, opts); }
        if (x === 'simple') { no(); away(id); return own(on + '\n\n' + m[1], { ...opts, raw: true }); }
        b.disabled = true; const r = await post({ do: 'yes', chat: id, chat_new: S.chat, text: on, kind, feature: f.id, agree: !!(f.terms && f.terms.length), attachments: S.attachments, about: S.about || '' }).catch(() => ({ ok: false, error: 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' }));
        box._busy = false;
        if (!r.ok) { b.disabled = false; let n = q('.kf-n[role=alert]', box); if (!n) { n = document.createElement('p'); n.className = 'kf-n bad'; n.setAttribute('role', 'alert'); box.append(n); } n.textContent = r.error; return; }
        if (here(id)) { S.attachments = []; renderAttachments(); } away(id); loop();
      });
    };
    mine.kf = true; window.send = mine;
  }

  // ---------- the wishes that wait ----------
  function show(w) {
    let box = cards.get(w.id);
    if (!box) {
      cards.set(w.id, box = make(w.text)); box.dataset.wish = w.id; box._chat = w.chat;
      box.addEventListener('click', async e => {
        const b = e.target.closest('[data-x]'), x = b && b.dataset.x; if (!x) return;
        if (x === 'drop' && !b.dataset.sure) { b.dataset.sure = 1; b.textContent = box._began ? 'Really forget it? What was downloaded goes, too' : 'Really forget it?'; return; }
        b.disabled = true; const r = await post({ do: x, id: w.id, agree: !!(x === 'go' && box._terms) }).catch(() => ({ ok: false, error: 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' })); box._terms = r.terms || null; if (!r.ok && !r.terms) tell(r.error, 6000); if (b.isConnected) { b.disabled = false; b.blur(); }
        if (x === 'drop' && r.ok) keepDraft(w.chat, w.text); loop();
      });
    }
    box._began = w.began; const bar = w.total && w.state === 'adding' ? `<div class="kf-b"><i style="width:${Math.min(100, 100 * w.done / w.total)}%"></i></div>` : '', sure = q('[data-sure]', box);
    if (sure && w.state !== 'doing') return place(box);      // the question on the button stays until it is answered
    if (w.state === 'adding') box._say(`Adding \u201C${esc(w.name)}\u201D. ${esc(w.say)}${bar}<span class="dim">Your wish is done here right after that. You can go on chatting, and close KryoSuite too: it goes on when you open it again.</span>`, (w.pause ? button('Pause', 'pause') + ' ' : '') + button('Forget it', 'drop'));
    else if (box._terms && ['failed', 'paused'].includes(w.state)) box._say(KSMore.note(box._terms) + 'Your wish is kept.', button('Download it and carry on', 'go', 1) + ' ' + button('Forget it', 'drop'));
    else if (w.state === 'paused') box._say(`\u201C${esc(w.name)}\u201D is paused. Your wish is kept.`, button('Go on', 'go', 1) + ' ' + button('Forget it', 'drop'));
    else if (w.state === 'failed') box._say(`<span class="kf-n bad">${esc(w.say)}</span><br>Your wish is kept.`, button('Try again', 'go', 1) + ' ' + button('Forget it', 'drop'));
    else if (w.state === 'ready') box._say('It is here. Your wish is next.', '');
    place(box);
  }
  async function loop() {
    clearTimeout(timer); let ws = null; try { ws = (await post({ do: 'view' })).wishes; } catch (e) { }
    if (ws) {
      const now = S.chat && S.chat.id, live = new Set();
      for (const w of ws) {
        if ((w.state === 'doing' || w.state === 'done') && !told.has(w.id + w.state)) {
          told.add(w.id + w.state); if (w.state === 'doing' || !told.has(w.id + 'doing')) KSMore.fresh();
          if (w.chat === now && !S.busy) openChat(now, 'same').catch(() => { }); else if (w.chat !== now && w.state === 'done') tell(w.private ? 'Your wish is done, in a private chat.' : 'Your wish is done, in its own chat: \u201C' + w.text.slice(0, 60) + '\u201D', 8000);
          if (typeof refreshChats === 'function') refreshChats();
        }
        if (w.chat === now && !['doing', 'done'].includes(w.state)) { live.add(w.id); show(w); }
      }
      for (const [i, b] of cards) if (!live.has(i)) { b._chat = b._chat === now ? '' : b._chat; b.remove(); if (!ws.some(w => w.id === i)) cards.delete(i); }
    }
    timer = setTimeout(loop, !ws ? 5000 : ws.some(w => ['adding', 'ready', 'doing'].includes(w.state)) ? 1200 : ws.length ? 4000 : 30000);
  }
  // the chat was drawn anew: the cards that belong to it stay in sight
  function go() {
    watch(); loop(); const m = q('#messages'); if (!m) return;
    new MutationObserver(() => { const now = S.chat && S.chat.id; for (const b of [...cards.values(), ...offers.values()]) if (b._chat !== now) { if (b.isConnected) b.remove(); } else if (!b.isConnected) place(b); }).observe(m, { childList: true });
  }
  window.KSCarry = { go, loop };
})();
