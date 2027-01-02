// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// everyday.js - "every Monday at 9 look up ...": one card with what, when and the next time, one yes. Then KryoSuite does it by itself, in a chat of its own (everyday.py).
// It goes around app.js' own send(), like carryon.js; Magic and the developer page both use that. The small list is only there when there is something in it.
(() => {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), q = (s, e = document) => e.querySelector(s);
  const h12 = (() => { try { return !!new Intl.DateTimeFormat([], { hour: 'numeric' }).resolvedOptions().hour12; } catch (e) { return false; } })();
  const post = b => api('/api/everyday', { ...b, h12 }), button = (t, x, p, d = '') => `<button type="button" data-x="${x}"${d}${p ? ' class="p"' : ''}>${t}</button>`;
  const magic = () => !!(window.KSMagic && KSMagic.on), tell = (t, ms) => magic() && KSMagic.say ? KSMagic.say(t, ms) : typeof toast === 'function' && toast(t, ms);
  const quote = t => '\u201C' + t + '\u201D', AWAY = 'KryoSuite was closed or the PC was off';
  // only a first sieve, so that ordinary words go out without a detour; what is meant is read by when.py
  const MAYBE = /\b(?:every|each|daily|weekly|monthly|hourly|weekdays?|workdays|weekends|remind|reminders?|alarm|month|(?:mon|tues|wednes|thurs|fri|satur|sun)days|jede[nrsm]?|alle|werktags|wochentags|monats?|erinner\w*|erinnerung(?:en)?|(?:mon|diens|donners|frei|sams|sonn)tags|mittwochs|cada|chaque|ogni|elke|iedere|hver|varje)\b|\bon the \d|\bam \d+\.|\bon the (?:first|last)|\b(?:todos|todas|tous|toutes|tutti)\s|t\u00e4glich|w\u00f6chentlich|monatlich|st\u00fcndlich|ka\u017cd|\u043a\u0430\u0436\u0434/i;
  const HANDLE = /^\W*(?:please\s+|bitte\s+|(?:can|could|would) you (?:please )?)*(?:stop|cancel|delete|remove|forget|end|drop|turn|switch|pause|suspend|resume|continue|unpause|restart|start|go on|change|move|make|set|shift|reschedule|put|l\u00f6sch|beend|streich|entfern|vergiss|pausier|weiter|setz|\u00e4nder|verschieb|mach|leg|stell)/i;
  const offers = new Map(); let plans = [], due = null, shown = false, timer = 0;      // offers: one card at most for each chat

  function style() {
    if (window.KSMore && KSMore.style) KSMore.style(); if (q('#ev-css')) return;
    const s = document.createElement('style'); s.id = 'ev-css'; s.textContent = '.ev-t{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:8px 0}.ev-t b{font-weight:600}.ev-t span{overflow-wrap:anywhere}.ev-row{padding:12px 0;border-top:1px solid var(--line)}.ev-row .dim{display:block;margin:2px 0 8px}.ev-dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--acc);margin-left:7px;vertical-align:middle}.ev-ask p:has(>.full-ctl){display:flex;flex-wrap:wrap;gap:10px;align-items:center}#ev-btn[hidden]{display:none}'; document.head.append(s);
  }
  function make(words) {
    style(); const box = document.createElement('div'), n = document.createElement('p'), body = document.createElement('div');
    box.className = 'msg kf kf-ask ev-ask'; box.setAttribute('role', 'status'); n.className = 'dim'; n.textContent = words ? quote(words.slice(0, 200)) : ''; if (words) box.append(n); box.append(body);
    box._say = (h, b) => { body.innerHTML = `<div>${h}</div>${b ? `<p>${b}</p>` : ''}`; }; return box;
  }
  // at the end of the chat; in Magic, when that isn't in sight, above the line to type in
  function place(box) {
    const m = q('#messages'), f = q('#magic .mg-box'); if (!m || box.contains(document.activeElement)) return;
    if (magic() && f && f.offsetHeight && !m.offsetHeight) { if (box.nextElementSibling !== f && !(box.nextElementSibling || {}).matches?.('.kf-ask')) f.before(box); return; }
    if (!m.contains(box) || !S.busy && box.nextElementSibling && !box.nextElementSibling.matches('.kf-ask')) { m.append(box); box.scrollIntoView({ block: 'nearest' }); }
  }
  const away = id => { const b = offers.get(id); offers.delete(id); if (b) b.remove(); };
  const leaving = () => !!(S.moving && !S.moving.same), here = id => !!(S.chat && S.chat.id === id) && !leaving();
  // Not sent: the words wait in the box of their own chat (app.js, keepDraft), and nothing of them stays in the one that is open now
  function back(id, words) {
    const f = q('#input'); if (f && f.value.trim() === words) { f.value = ''; if (typeof autosize === 'function') autosize(); }
    keepDraft(id, words); tell('You went to another chat, so this was not sent: ' + quote(words.slice(0, 200)) + ' It is in the box when you open that chat again.', 15000);
  }
  async function gone(id, nth) { while (leaving()) await new Promise(f => setTimeout(f, 5)); return S.opening !== nth || !here(id); }
  async function chosen(nth, done) { while (S.opening === nth && !done()) await new Promise(f => setTimeout(f, 50)); return {}; }

  const table = rows => `<div class="ev-t">${rows.filter(r => r[1]).map(([a, b]) => `<b>${a}</b><span>${esc(b)}</span>`).join('')}</div>`;
  const ASK = { drop: ['Stop this for good?', 'Yes, stop it'], pause: ['Pause this?', 'Yes, pause it'], on: ['Go on with this?', 'Yes, go on'], move: ['Change this?', 'Yes, change it'] };
  function draw(box, c) {
    if (c.do === 'date') return box._say('Nothing is set yet.<br>' + esc(c.say), button('Change my words', 'words', 1) + ' ' + button('Just send it', 'no'));
    if (c.do === 'new') return box._say((c.kind === 'remind' ? 'Shall I remind you of this?' : 'Shall I do this by myself, each time?') + table([[c.kind === 'remind' ? 'You are reminded' : 'I do', c.what], ['When', c.say], ['Next time', c.next]]) + `<span class="dim">${c.kind === 'remind' ? 'You only get a note then, in a chat of its own. Nothing else is done.' : 'Each result goes into a chat of its own. If the PC is off then, you are asked once when it is on again.'}</span>`, button('Yes, do that', 'yes', 1) + ' ' + button('No, just send it', 'no') + (c.kind === 'remind' ? '' : ' <button type="button" class="full-ctl" data-x="full" aria-pressed="false" title="Off: a step that could do harm waits for your OK. On: it does everything by itself, without asking."><i></i><span>Full control</span></button>'));
    const [t, yes] = ASK[c.do], one = c.rows.length === 1;
    box._say((one ? t : 'Which one do you mean?') + c.rows.map((r, i) => table([['What', r.name], ['When', r.say], ['New', r.new], ['Next time', r.next]]) + (one ? '' : button(yes, 'do', 0, ` data-i="${i}"`))).join(''),
      (one ? button(yes, 'do', 1, ' data-i="0"') + ' ' + (c.do === 'drop' ? button('Only pause it', 'pause', 0, ' data-i="0"') + ' ' : '') : '') + button('No, send it as a message', 'no'));
  }
  const alert = (box, t) => { let n = q('[role=alert]', box); if (!n) { n = document.createElement('p'); n.className = 'kf-n bad'; n.setAttribute('role', 'alert'); box.append(n); } n.textContent = t; if (t && window.KSReadme) KSReadme.problem(n, t, 'chat'); };
  const SILENT = { ok: false, error: 'KryoSuite doesn\u2019t answer right now. Try again in a moment.' }, SAID = { drop: 'Stopped. Its chat stays.', pause: 'Paused. It waits until you say so.', on: 'It goes on.', move: 'Changed.' };

  function watch() {
    const own = window.send; if (typeof own !== 'function' || own.ev) return;
    const mine = async function (text, opts = {}) {
      const on = ((typeof text === 'string' ? text : (q('#input') || {}).value) || '').trim(), from = S.chat && S.chat.id;
      if (text === undefined && on && hold(() => window.send())) return;      // app.js: the chat that was chosen isn't there yet
      if (from) away(from);
      if (opts.resend || opts.again || opts.uid || !S.chat || !on || on.startsWith('/') || S.attachments.length || !(MAYBE.test(on) || plans.length && HANDLE.test(on) && on.length < 200)) return own(text, opts);
      const nth = S.opening; if (S.asking) { if (S.asking === on) return; while (S.asking) await new Promise(f => setTimeout(f, 100)); if (from && await gone(from, nth)) return back(from, on); }
      const id = S.chat.id, field = q('#input'); S.asking = on; let r, done = false; try { r = await Promise.race([post({ do: 'look', text: on, chat: id, model: S.chat.model }).catch(() => ({})), chosen(nth, () => done)]); } finally { S.asking = ''; done = true; }
      if (await gone(id, nth)) return back(id, on);
      if (!r || !r.card) return own(on, opts);
      const c = r.card, box = make(on); box._chat = id; offers.set(id, box);
      if (field && field.value.trim() === on) { field.value = ''; if (typeof autosize === 'function') autosize(); }
      draw(box, c); if (magic()) KSMagic.say(''); place(box); setTimeout(() => box.isConnected && place(box), 150);
      box.addEventListener('click', async e => {
        const b = e.target.closest('[data-x]'), x = b && b.dataset.x; if (!x || box._busy || leaving()) return; if (!here(id)) return box.remove();
        if (x === 'list') return list(); if (x === 'close') return away(id);
        if (x === 'no') { away(id); return own(on, opts); }
        if (x === 'words') { away(id); const f = q('#input'); if (f && !f.value.trim()) { f.value = on; if (typeof autosize === 'function') autosize(); } if (f) f.focus(); return; }
        if (x === 'full') {      // only marked here; it is switched on with the yes, by the same door as everywhere
          const v = b.getAttribute('aria-pressed') !== 'true', f = (S.lastStatus || {}).full; if (v && !(f && f.warned) && !box._seen) { box._busy = true; const y = await ksFull.warn(); box._busy = false; if (!y) return; box._seen = true; }
          b.setAttribute('aria-pressed', v); b.lastChild.textContent = v ? 'Full control: ON' : 'Full control'; return;
        }
        const full = x === 'yes' && !!q('.full-ctl[aria-pressed=true]', box); box._busy = true; b.disabled = true; const row = c.rows && c.rows[+b.dataset.i || 0], what = x === 'pause' ? 'pause' : c.do;
        const a = await post(x === 'yes' ? { do: 'yes', id: c.id, chat: id, chat_new: { ...S.chat, messages: [] } } : { do: what, id: what === 'move' ? row.card : row.id }).catch(() => SILENT); let fc = null;
        if (a.ok && full) { const turn = seen => api('/api/full', { chat: a.chat, on: true, seen }).catch(e => ({ error: e.message })); fc = await turn(box._seen === true); if (fc.warn && await ksFull.warn()) fc = await turn(true); }
        box._busy = false; if (!a.ok) { b.disabled = false; return alert(box, a.error); }
        const f = document.activeElement; if (box.contains(f)) f.blur();
        box._say(x === 'yes' ? `<b>That is set.</b> ${esc(c.say)}: ${esc(c.what)}<br><span class="dim">The next time is ${esc(a.next)}. To change it, just write it here, or open the list.</span>${!full ? '' : fc.ok ? '<br>Full control is on for it.' : '<br>Full control stays off for it. ' + esc(fc.warn ? '' : fc.error || '')}` : `<b>${SAID[what]}</b>${a.running ? ' <span class="dim">The one that is being done right now still goes on to its end.</span>' : ''}${a.next ? ` <span class="dim">The next time is ${esc(a.next)}.</span>` : ''}`, button('Show the list', 'list') + ' ' + button('Close', 'close')); look();
      });
    };
    mine.kf = mine.ev = true; window.send = mine;
  }

  // ---------- the small list ----------
  const WAITS = [[/answer/, 'an answer is being written'], [/ame/, 'you are playing'], [/locked/, 'another program uses the AI'], [/made/, 'something is being made']];
  const state = p => p.offer ? `This was due on ${esc(p.offer)}, but ${AWAY}.` : p.running ? 'It is being done right now.' : p.over ? 'Done.' : !p.on ? 'Paused.' : p.waits ? `It is due and begins by itself. It waits because ${(WAITS.find(([r]) => r.test(p.waits)) || [0, p.waits === 'it is next' ? 'another one is at work' : esc(p.waits)])[1]}.` : `Next time: ${esc(p.next)}.`;
  const goTo = async p => { if (typeof closeModals === 'function') closeModals(); if (await openChat(p.chat) === false) return; if (magic()) localStorage.setItem('ks-magic-chat', p.chat); };
  function rows() {
    return `<h3>By itself</h3><div class="dim">${plans.length ? 'To change one, just write it in a chat, like \u201Cmake the plant reminder 9\u201D.' : 'There is nothing here any more.'}</div>` + plans.map((p, i) => `<div class="ev-row" data-i="${i}"><b>${esc(p.name)}</b>${p.new || p.offer ? '<i class="ev-dot" role="img" aria-label="new"></i>' : ''}<span class="dim">${esc(p.say)}. ${state(p)}${p.wrong && !p.running ? ' It didn\u2019t work last time.' : ''}${p.steps ? ` <b>${p.steps === 1 ? 'A step waits' : p.steps + ' steps wait'} for your OK in its chat.</b>` : ''}${p.full ? ' Full control is on.' : ''}</span>` +
      (p.offer ? button('Do it now', 'now', 1) + ' ' + button('Leave it', 'skip') + ' ' : '') + (p.chat ? button('Open its chat', 'open') + ' ' : '') + (p.over ? '' : p.on ? button('Pause', 'pause') + ' ' : button('Go on', 'on') + ' ') + button('Delete', 'drop') + '</div>').join('');
  }
  async function list() {
    await look(); style(); dialog(rows()); shown = true; const b = q('#dialog-body');
    b.onclick = async e => {
      const k = e.target.closest('.ev-row [data-x]'); if (!k || k.disabled) return; const p = plans[+k.closest('.ev-row').dataset.i], x = k.dataset.x; if (!p) return;
      if (x === 'open') return goTo(p);
      if (x === 'drop' && !k.dataset.sure) { k.dataset.sure = '1'; k.textContent = 'Really delete it'; return; }
      k.disabled = true; const r = await post({ do: x, id: p.id }).catch(() => SILENT); if (!r.ok) { k.disabled = false; return alert(k.closest('.ev-row'), r.error); }
      await look(); if (open()) b.innerHTML = rows();
    };
  }
  const open = () => { const d = q('#dialog'), is = shown && d && !d.classList.contains('hidden') && q('#dialog-body h3') && q('#dialog-body h3').textContent === 'By itself'; if (!is && shown) { shown = false; const b = q('#dialog-body'); if (b) b.onclick = null; } return is; };
  function badge() {
    let b = q('#ev-btn'); const foot = q('#magic .mg-foot'), bar = q('#later-btn') || q('#full-btn'), at = magic() ? foot : bar && bar.parentElement;
    if (!plans.length) { if (b) b.remove(); return; } if (!at) return;
    if (!b) { style(); b = document.createElement('button'); b.id = 'ev-btn'; b.type = 'button'; b.title = 'What KryoSuite does by itself'; b.onclick = list; }
    b.className = magic() ? 'mg-new' : 'pill'; if (b.parentElement !== at) magic() ? at.insertBefore(b, q('.mg-moved', at)) : bar.after(b);
    const n = plans.some(p => p.new || p.offer || p.steps), t = `By itself (${plans.length})`; if (b._t !== t + n) { b._t = t + n; b.innerHTML = esc(t) + (n ? '<i class="ev-dot" role="img" aria-label="something new"></i>' : ''); }
  }
  // missed while the PC was off: asked once, in its own chat
  function offer() {
    const p = S.chat && plans.find(p => p.offer && p.chat === S.chat.id); if (!p) { if (due) due.remove(); due = null; return; }
    const k = p.id + p.offer; if (!due || due._k !== k) {
      if (due) due.remove(); const box = due = make(''); box._k = k; box._chat = p.chat; box._say(`<b>${esc(p.name)}</b><br>This was due on ${esc(p.offer)}, but ${AWAY}. Shall I do it now?`, button('Do it now', 'now', 1) + ' ' + button('Leave it', 'skip'));
      box.addEventListener('click', async e => { const b = e.target.closest('[data-x]'); if (!b || b.disabled) return; b.disabled = true; const r = await post({ do: b.dataset.x, id: p.id }).catch(() => SILENT); if (!r.ok) { b.disabled = false; return alert(box, r.error); } if (document.activeElement === b) b.blur(); look(); });
    }
    place(due);
  }
  async function look() {
    clearTimeout(timer); try { const r = await post({ do: 'view' }); if (r.ok) plans = r.plans; } catch (e) { }
    const p = S.chat && !document.hidden && !leaving() && plans.find(p => p.new && !p.offer && p.chat === S.chat.id); if (p) { p.new = false; post({ do: 'seen', id: p.id }).catch(() => { }); }      // its chat is open: seen
    badge(); offer(); timer = setTimeout(look, plans.length ? 20000 : 60000);
  }
  function note(d, chat) {
    const n = d.name ? quote(d.name) : d.kind === 'remind' ? 'a reminder in a private chat' : 'something in a private chat', at = S.chat && S.chat.id === chat;
    const t = d.kind === 'remind' ? (d.name ? 'Reminder: ' + d.name : 'You have ' + n) + (d.late ? ' (due on ' + d.late + ')' : '') : d.kind === 'offer' ? `${n} was due on ${d.late}, but ${AWAY}. Open \u201CBy itself\u201D to do it now.` : d.wrong ? `${n} didn\u2019t work this time. It is in its own chat.` : d.steps ? `${n}: ${d.steps === 1 ? 'a step waits' : d.steps + ' steps wait'} for your OK, in its own chat.` : `${n} is done, in its own chat.`, s = t.charAt(0).toUpperCase() + t.slice(1);
    if (!at || d.kind === 'remind') tell(s, d.kind === 'done' ? 8000 : 20000);
    if (typeof winNote === 'function') winNote(s, 'ev-' + d.id, chat); else if (document.hidden && window.Notification && Notification.permission === 'granted') new Notification('KryoSuite', { body: s, tag: 'ev-' + d.id });
    setTimeout(look, 300);
  }
  function go() {
    let n = 0; const wait = setInterval(() => { if (window.send && send.kf || ++n > 40) { clearInterval(wait); watch(); } }, 100);      // outside of carryon.js, so a time is read before a wish
    if (typeof ksEvents === 'function') ksEvents().addEventListener('everyday', e => { try { const v = JSON.parse(e.data); note(v.data || {}, v.chat); } catch (x) { } });
    const m = q('#messages'); if (m) new MutationObserver(() => {
      const now = S.chat && S.chat.id; for (const b of offers.values()) if (b._chat !== now) { if (b.isConnected) b.remove(); } else if (!b.isConnected) place(b);
      if (due && due._chat !== now) due.remove(); else if (due && !due.isConnected) place(due); if (plans.some(p => p.chat === now && (p.new || p.offer)) && !(due && due._chat === now)) { clearTimeout(timer); timer = setTimeout(look, 300); }
    }).observe(m, { childList: true });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) look(); }); new MutationObserver(() => plans.length && badge()).observe(document.body, { attributes: true, attributeFilter: ['class'] });
    look();
  }
  window.KSEveryday = { list, look, plans: () => plans };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(go, 0)); else setTimeout(go, 0);
})();
