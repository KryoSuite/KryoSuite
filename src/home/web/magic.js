// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoSuite "Magic" look. One big text box with a mic and a send arrow; everything else hidden.
// Reuses app.js (send, newChat, openChat, renderChat, S, #messages rendering) - nothing is reimplemented or removed, only hidden by CSS.
// Voice is fully local: MediaRecorder -> POST /api/listen (Whisper on this PC). Never the browser's built-in speech services.
// Fix pass friendly errors, approval-aware status, plain approvals, private chat kept, dev shortcuts inert, mic auto-stop.
(() => {
  'use strict';
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  const root = q('#magic'); if (!root) return;
  const LOOK = 'ks-look', MCHAT = 'ks-magic-chat';
  const isOn = () => document.body.classList.contains('magic');
  const app = () => (typeof S !== 'undefined' ? S : null);  // app.js state (global let)
  const ready = () => { const s = app(); return !!(s && s.state && s.chat); };
  const whenReady = () => new Promise(res => { const t = () => ready() ? res() : setTimeout(t, 120); t(); });
  const whenIdle = () => new Promise(res => { const t = () => { const s = app(); (!s || !s.busy) ? res() : setTimeout(t, 300); }; t(); });
  const MIC = '<path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.9V21h2v-2.1A7 7 0 0 0 19 12h-2Z"/>';
  const SQUARE = '<rect x="6" y="6" width="12" height="12" rx="2"/>';

  root.innerHTML = `
    <button class="mg-gear" type="button" title="Settings and help" aria-label="Settings and help">&#9881;</button>
    <div class="mg-leave" hidden><div class="mg-way"><span>Developer<small>The screen with all buttons</small></span><button type="button" class="mg-go">Open Developer</button></div><button type="button" class="mg-stay">Close</button></div>
    <div class="mg-hello">What should we make today?</div>
    <button class="mg-try" type="button"></button>
    <div class="mg-status" aria-live="polite"></div><button type="button" class="mg-now" hidden title="Ends the thinking. The answer comes now, with what it has so far.">Answer now</button>
    <form class="mg-box" autocomplete="off">
      <textarea class="mg-input" rows="1" placeholder="What should we make today?" aria-label="Type what you want to make"></textarea>
      <button class="mg-lock" type="button" aria-pressed="false"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="11" width="14" height="9.5" rx="2.5"/><path/></svg></button>
      <button class="mg-clip" type="button" title="Add a picture or a file" aria-label="Add a picture or a file"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11.5l-8.2 8.2a5.2 5.2 0 0 1-7.4-7.4l8.6-8.6a3.5 3.5 0 0 1 5 5l-8.6 8.6a1.8 1.8 0 0 1-2.5-2.5l7.9-7.9"/></svg></button>
      <button class="mg-mic" type="button" title="Talk: press once to start, again to stop" aria-label="Talk"><svg viewBox="0 0 24 24" aria-hidden="true">${MIC}</svg></button>
      <button class="mg-send" type="submit" title="Go" aria-label="Go">
        <svg class="mg-arrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h13.2l-5.6-5.6L13 5l8 7-8 7-1.4-1.4 5.6-5.6H4z"/></svg>
        <svg class="mg-stop" viewBox="0 0 24 24" aria-hidden="true">${SQUARE}</svg><span class="mg-stop">Stop</span>
      </button>
    </form>
    <div class="mg-foot"><button class="mg-new" type="button">Make something new</button><button class="mg-new mg-things" type="button" hidden>Earlier</button><button class="mg-new mg-wait" type="button" hidden></button><span class="mg-moved" style="flex-basis:100%;text-align:center" hidden><button class="mg-new" type="button" title="This went into another chat. Press to go back to the one before."><span></span> Back to the last one</button></span></div>`;
  const box = root.querySelector('.mg-input'), status = root.querySelector('.mg-status'), sendBtn = root.querySelector('.mg-send'), micBtn = root.querySelector('.mg-mic');
  const tryBtn = root.querySelector('.mg-try'), newBtn = root.querySelector('.mg-new'), thingsBtn = root.querySelector('.mg-things'), leave = root.querySelector('.mg-leave');
  // "Add features" keeps its place at the lower edge, but never on top of something else: then it stands below everything
  const place = () => { const b = root.querySelector('#mg-add'); if (!b) return; b.classList.remove('under'); const x = b.getBoundingClientRect(), m = 6, off = root.scrollTop; if (!x.width) return;
    const taken = [...root.querySelectorAll('.mg-foot > *, .mg-thing, .th-ideas > *, .kc-entry, .mg-calm')].some(e => { const y = e.getBoundingClientRect(); return y.width && y.bottom + off + m > x.top && y.right + m > x.left && y.left - m < x.right; });
    const had = b._under; b._under = taken; b.classList.toggle('under', taken); if (had !== taken) document.dispatchEvent(new Event('ks-moved')); };
  { const see = new ResizeObserver(place), foot = root.querySelector('.mg-foot'); see.observe(root); if (foot) see.observe(foot); addEventListener('resize', place); new MutationObserver(l => { if (l.some(m => [...m.addedNodes].some(n => n.id === 'mg-add'))) place(); }).observe(root, { childList: true }); new MutationObserver(place).observe(document.body, { attributes: true, attributeFilter: ['class'] }); }
  const waitBtn = root.querySelector('.mg-wait'), movedLine = root.querySelector('.mg-moved');
  const lockBtn = root.querySelector('.mg-lock');
  root.querySelector('.mg-clip').onclick = () => { const f = q('#file-input'); if (f) f.click(); };
  let dev = null, note = '', noteUntil = 0, lastText = '';
  const say = (t, ms) => { if (ms && window.KSProblems && KSProblems.toast(window.ksPlain ? ksPlain(t || '') : t)) return; note = window.ksPlain ? ksPlain(t || '') : t || ''; noteUntil = ms ? Date.now() + ms : 0; paint(); };
  const grow = () => { box.style.height = 'auto'; box.style.height = Math.min(window.innerHeight * 0.4, box.scrollHeight) + 'px'; };

  // ---------- ideas: one faint rotating line under the greeting (only when empty) ----------
  const IDEAS = ['Draw a friendly dragon', 'Make a 3D model of a little owl', 'Sing a silly song about socks', 'Make a game where we catch stars', 'Paint a castle made of candy', 'Make a short video of a rocket going to the moon', 'Tell a story about a brave little tractor'];
  (window.KS_OFF || []).forEach(x => { const no = { pictures: /^(draw|paint)|picture/i, '3d': /3D model/i, music: /song/i, video: /video/i }[x]; if (no) for (let i = IDEAS.length; i--;) if (no.test(IDEAS[i])) IDEAS.splice(i, 1); });
  let idea = Math.floor(Math.random() * IDEAS.length);
  const showIdea = () => { tryBtn.textContent = 'Try saying: \u201C' + IDEAS[idea] + '\u201D'; };
  showIdea(); setInterval(() => { if (isOn() && document.body.classList.contains('mg-empty')) { idea = (idea + 1) % IDEAS.length; showIdea(); } }, 5000);
  tryBtn.addEventListener('click', () => { box.value = IDEAS[idea]; grow(); box.focus(); paint(); });

  // ---------- plain-words progress (from app.js S.busy / S.turnWhat, fed by the /api/send stream) ----------
  const verb = w => {
    const t = String(w || '').toLowerCase();
    if (/make 3d|make part/.test(t)) return 'Making your 3D model\u2026';
    if (/make app/.test(t)) return 'Making your program\u2026';
    if (/look at page/.test(t)) return 'Taking a look at it\u2026';
    if (/video|film|movie|animat|clip|wan\b|ltx/.test(t)) return 'Filming your video\u2026';
    if (/music|song|sing|voice|speech|speak|tts|audio|sound|narrat/.test(t)) return 'Making the sound\u2026';
    if (/image|picture|paint|draw|photo|img|art|upscale|inpaint|flux|portrait/.test(t)) return 'Painting your picture\u2026';
    if (/read|list|search|look|find|fetch|open|get|check|glob|grep|browse|view/.test(t)) return 'Looking that up\u2026';
    if (/web|html|page|site|code|game|python|script|file|write|build|app/.test(t)) return 'Building it\u2026';
    return 'Working on it\u2026';
  };
  const waitingCard = () => qa('#messages .approve').find(c => c.querySelector('button'));
  function progressText() {
    const c = waitingCard();
    if (c) return c.querySelector('[data-ok]') ? 'I\u2019m waiting for you: press Yes or No above' : 'I\u2019m waiting for you: press \u201CKeep going\u201D above';
    const s = app(); if (!s || !s.busy) return '';
    const w = String(s.turnWhat || ''); let t;
    if (s.doing && s.doing.at > (s.turnLast || 0) && Date.now() - s.doing.at < 20000 && !/^Waiting on/i.test(w)) return s.doing.text + '.';
    if (/^Waiting on/i.test(w)) { const l = window.ksLeft && ksLeft(s.lastStatus, s.chat && s.chat.id); t = verb(w.replace(/^Waiting on:\s*/i, '')) + (l ? ' ' + l + '.' : ''); }
    else if (/^Writing reply/i.test(w)) t = 'Writing back to you\u2026';
    else if (/^Writing /i.test(w)) t = verb(w.replace(/\(\d[\d,]* characters\)/, ''));
    else if (/^Reading the result/i.test(w)) t = 'Taking a look at it\u2026';
    else t = (!s.turnChars && window.ksLoading && ksLoading(s.lastStatus) ? 'Getting ready\u2026 ' + (/about .* left|almost there|first time.*|longer than usual/.exec(ksLoading(s.lastStatus)) || [''])[0] : s.answering ? 'The answer comes now\u2026' : 'Thinking\u2026' + (s.thinkMost ? ' At most ' + (s.thinkMost < 90 ? 'a minute.' : Math.round(s.thinkMost / 60) + ' minutes.') : ''));
    if (((s.lastStatus || {}).engine_gone || 0) > 5 && !s.turnChars && !/^Waiting on/i.test(w)) return 'The AI isn\u2019t awake yet. I\u2019m starting it, that can take a minute or two.';
    if (Date.now() - (s.turnT0 || Date.now()) > 45000) t += ' Still going, this is normal. No need to press anything.';
    return t;
  }
  function paint() {
    if (noteUntil && Date.now() > noteUntil) { note = ''; noteUntil = 0; }
    const s = app(), busy = !!(s && s.busy);
    const t = note || progressText();
    if (status.textContent !== t) status.textContent = t;
    const now = root.querySelector('.mg-now'), on = !!(busy && s.thinkT0 && Date.now() - s.thinkT0 > 8000 && !s.answering && s.turnWhat === 'Thinking'); if (now.hidden === on) now.hidden = !on; now.onclick = now.onclick || (() => window.KSAnswerNow && KSAnswerNow());          //
    status.classList.toggle('on', !!t); if (window.KSThemes) KSThemes.status(t);
    root.classList.toggle('busy', busy);
    sendBtn.classList.toggle('stopping', busy && !box.value.trim());
    sendBtn.title = sendBtn.classList.contains('stopping') ? 'Stop' : 'Go';
    const empty = !q('#messages .msg') && stage.hidden, was = document.body.classList.contains('mg-empty'); document.body.classList.toggle('mg-empty', empty);
    if (was && !empty && typeof jumpEnd === 'function') jumpEnd();  // the conversation was hidden while it was drawn, so it could not be scrolled to its end yet
    newBtn.hidden = empty || busy || !!waitingCard();
    const ph = empty ? ((window.KS_OFF || []).includes('listen') ? ['Type here', 'Type'] : ['Type here, or press the microphone and talk', 'Type here, or talk', 'Type or talk', 'Type']) : busy ? ['I\u2019m working on it. You can already type what comes next', 'I\u2019m working on it. What comes next?', 'What comes next?', 'What\u2019s next?', 'Next?'] : stage.hidden ? ['What should we do next?', 'What next?', 'Next?'] : ['Want to change something? Just say it, like \u201Cmake it blue\u201D', 'Want to change something?', 'Change it?'];
    thingsBtn.hidden = busy || !!waitingCard() || !earlier(); lockLook(); copies(busy); waitLine(empty); movedLine.hidden = !(moved && s && s.chat && s.chat.id === moved.to); if (moved) movedLine.querySelector('span').textContent = moved.older ? 'This is an older chat.' : 'This is a new chat.';
    ksHint(box, [...ph, ''], 1);      // one line is all there is: the longest that fits
  }
  setInterval(() => { if (isOn()) paint(); }, 400); new ResizeObserver(() => { if (isOn()) paint(); }).observe(box);      // another width: the fitting hint at once

  // ---------- what we made has its own place beside the chat ----------
  // It is never redrawn by the chat. A newer version waits behind a button while the person is looking at or playing with the current one.
  const MEDIA = /[A-Za-z]:\\+(?:[^\s"'<>|*?:\\]+(?: [^\s"'<>|*?:\\]+)*\\+)*[^\s"'<>|*?:\\]+?\.(?:png|jpe?g|webp|gif|svg|mp4|webm|wav|mp3|glb|html?|exe)\b/gi;
  const MADE = /^(write_file|edit_file|make_|edit_|enlarge_|cut_out_|split_|speak|design_voice|blender_|sing|lip|quick_)/;   // only tools that make something; not files it merely read or listed
  const stage = document.createElement('section'); stage.id = 'mg-stage'; stage.hidden = true; stage.setAttribute('aria-label', 'What we made');
  stage.innerHTML = '<div class="mg-view"></div><button type="button" class="mg-newer" hidden>New version ready. Show it</button><div class="mg-bar"><button type="button" class="mg-big">Bigger</button><button type="button" data-file="open">Open</button><button type="button" data-file="folder">Show in folder</button><button type="button" data-file="copy">Save a copy</button><button type="button" data-file="back" title="Go back to the version before, with the entries from then" hidden>Version before</button><button type="button" class="mg-shut">Close</button></div>';
  q('#main').appendChild(stage);
  const view = stage.querySelector('.mg-view'), newer = stage.querySelector('.mg-newer');
  const st8 = { path: '', rev: 0, next: null, touched: false, chat: null, shut: false };
  const low = p => String(p || '').toLowerCase(), kindOf = p => { const e = low(p).split('.').pop(); return /^(png|jpe?g|webp|gif|svg)$/.test(e) ? 'pic' : /^(mp4|webm)$/.test(e) ? 'film' : /^(wav|mp3)$/.test(e) ? 'sound' : e === 'glb' ? '3d' : e === 'exe' ? 'app' : 'page'; };
  const urlOf = (p, v) => '/api/file?path=' + encodeURIComponent(p) + '&v=' + v;
  const NAME = { pic: 'Your picture', film: 'Your video', sound: 'Your sound', '3d': 'Your 3D model', page: 'Your page', app: 'Your program' };
  const shot = p => String(p).replace(/[^\\]*$/, 'source\\picture.png');      // a program is shown by the picture taken while it was tried out
  const nice = p => {  // "171926_make-me-a-3d-owl.glb" -> "3d owl"
    const t = window.KSTitle && KSTitle(p); if (t) return t;
    let n = String(p).split('\\').pop().replace(/\.[^.]+$/, '').replace(/^\d{6}_/, '').replace(/[-_]+/g, ' ').trim();
    n = n.replace(/^(please )?(make|draw|create|build|paint|write|design)( me| us)?( an?| the| some)? /i, '').replace(/^(picture|photo|image|painting|drawing) of (an? |the |some )?/i, '').replace(/ (extra( d(e(t(a(i(l.*)?)?)?)?)?)?|how the real.*)$/i, ''); n = (n.length > 44 ? n.slice(0, 45).replace(/ \S*$/, '') : n).trim();
    return /[a-z]{3}/i.test(n) && !/^[0-9a-f ]{12,}$/i.test(n) && !/^(index|picture|image|output|page|game|model|sound|song|part)$/i.test(n) ? n[0].toUpperCase() + n.slice(1) : NAME[kindOf(p)];
  };
  // everything made, easy to find again
  const KEEP = 'ks-magic-things', things = () => { try { return JSON.parse(localStorage.getItem(KEEP)) || []; } catch (e) { return []; } };
  const FROM = 'ks-magic-from', from = () => { try { return JSON.parse(localStorage.getItem(FROM)) || []; } catch (e) { return []; } };  // which conversation made it: [[file, chat], ...]
  const chatOf = p => (from().find(x => x[0] === low(p)) || [])[1] || '';
  function remember2(p) { const s = app(); if (!s || !s.chat || s.chat.private) return; if (!chatOf(p)) localStorage.setItem(FROM, JSON.stringify([[low(p), s.chat.id], ...from()].slice(0, 200))); if (things().some(x => low(x) === low(p))) return; localStorage.setItem(KEEP, JSON.stringify([p, ...things()].slice(0, 60))); }
  // ---------- Earlier: what waits for an OK, old chats and made things in one place ----------
  const s8 = (id, k) => { const x = (app() || {})[k]; return !!x && x.has(id); };
  const magicChats = () => ((app() || {}).chats || []).filter(c => (c.plain || mine(c.id)) && !(app().chat && c.id === app().chat.id));
  const earlier = () => things().length || magicChats().length || waits.n || goneHere().length;
  const goneHere = () => ((app() || {}).goneList || []).filter(c => c.plain || mine(c.id));
  const chatName = c => c.private ? 'Private chat' : String(c.title || 'Chat').replace(/\s+/g, ' ').slice(0, 90), when = t => { const d = new Date(t * (t > 1e12 ? 1 : 1000)), now = new Date(); return d.toDateString() === now.toDateString() ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString([], { day: 'numeric', month: 'short', ...(d.getFullYear() === now.getFullYear() ? {} : { year: 'numeric' }) }); };
  async function toChat(id, o) {
    if (early1()) return;
    try { if (await goTo(id) === false) return; moved = stayIn = null; clearStage(); hydrate(); if (o) o.remove(); box.focus(); } catch (e) { console.warn('[magic] earlier', e); say('That chat isn\u2019t there any more.', 5000); if (o) o.remove(); }
  }
  function openEarlier() {
    const old = q('#mg-things'); if (old) old.remove();
    const o = document.createElement('div'); o.id = 'mg-things'; o.setAttribute('role', 'dialog'); o.setAttribute('aria-label', 'Earlier');
    o.innerHTML = '<div class="mg-things-t">Earlier</div><input class="mg-find" type="search" placeholder="Search" aria-label="Search" autocomplete="off"><div class="mg-ear"></div><button type="button" class="mg-new">Close</button>';
    const find = o.children[1], ear = o.children[2]; let nth = 0, all = 12, timer = 0, wait = [], gone = false;
    const head = t => { const h = document.createElement('div'); h.className = 'mg-ear-h'; h.textContent = t; ear.append(h); };
    const row = (t, side, go) => { const b = document.createElement('button'); b.type = 'button'; b.className = 'mg-thing mg-old'; b.innerHTML = '<span></span><small></small>'; b.firstChild.textContent = t; b.lastChild.textContent = side; b.onclick = go; ear.append(b); return b; };
    async function drawGone(me, has) {
      const list = (await countGone(), goneHere()); if (me !== nth) return; ear.replaceChildren(); head('Deleted chats. Press one to bring it back.');
      list.map(c => [c, chatName(c)]).filter(([, t]) => has(t)).forEach(([c, t]) => { const b = row(t, when(c.deleted), async () => { b.disabled = true; const to = await bringBack({ file: c.file }); if (to) toChat(to, o); else b.disabled = false; }); }); row('Back to Earlier', '', () => { gone = false; draw(); }).classList.add('mg-more');
    }
    document.addEventListener('ks-back', function again() { if (!o.isConnected) document.removeEventListener('ks-back', again); else if (!gone) draw(); });
    async function draw() {
      if (gone) { const v = find.value.trim().toLowerCase(); return drawGone(++nth, t => !v || t.toLowerCase().includes(v)); }
      const me = ++nth, w = find.value.trim().toLowerCase(), has = t => !w || String(t).toLowerCase().includes(w); let cs = magicChats();
      if (w) { try { const hit = new Set((await api('/api/chats?q=' + encodeURIComponent(w))).map(c => c.id)); cs = cs.filter(c => c.private ? has('private chat') : hit.has(c.id)); } catch (e) { cs = cs.filter(c => has(chatName(c))); } if (me !== nth) return; }
      const ws = wait.filter(x => has(x.t)), ps = things().filter(p => has(nice(p)) || has(p.split('\\').pop())); ear.replaceChildren();
      if (ws.length) { head('Waiting for your OK'); ws.forEach(x => row(x.t, '', () => toChat(x.chat, o))); }
      if (cs.length) { head('Chats'); cs.slice(0, all).forEach(c => {
        const b = row(chatName(c), s8(c.id, 'writing') ? 'Writing\u2026' : s8(c.id, 'unread') ? 'New answer' : when(c.updated), () => toChat(c.id, o)), l = document.createElement('div'), x = document.createElement('button'); b.dataset.old = c.id; l.className = 'mg-line'; x.type = 'button'; x.className = 'mg-x'; x.textContent = '\u2715'; x.title = 'Delete this chat'; x.setAttribute('aria-label', 'Delete this chat');
        b.replaceWith(l); l.append(b, x); x.onclick = async () => { x.disabled = true; x.textContent = '\u2026'; if (await deleteChat(c.id, o)) { waitKey = ''; draw(); } else { x.disabled = false; x.textContent = '\u2715'; } };
      }); if (cs.length > all) { const m = row('Show more', '', () => { all += 40; draw(); }); m.classList.add('mg-more'); } }
      if (ps.length) { head('Things you made'); const g = document.createElement('div'); g.className = 'mg-things-g'; ear.append(g); drawThings(g, ps, o); }
      if (!w && goneHere().length) row('Deleted chats', '', () => { gone = true; draw(); }).classList.add('mg-more', 'mg-bin');
      if (!ear.children.length) { const n = document.createElement('div'); n.className = 'mg-none'; n.textContent = w ? 'Nothing found.' : 'What you make and ask appears here.'; ear.append(n); }
    }
    find.oninput = () => { clearTimeout(timer); timer = setTimeout(draw, 200); }; o.lastChild.onclick = () => { o.remove(); box.focus(); }; document.body.append(o); draw(); if (matchMedia('(hover: hover)').matches) find.focus();
    refreshChats().then(draw).catch(() => { });
    api('/api/later').then(xs => { wait = xs.filter(x => !x.settled && (x.chats || []).some(mine)).map(x => ({ chat: x.chats.find(mine), t: x.title === 'A private chat' ? 'Private chat' : String(x.title || 'Chat') })); if (wait.length) draw(); }).catch(() => { });
  }
  function drawThings(g, list, o) {
    list.forEach(p => {
      const b = document.createElement('button'), k = kindOf(p); b.type = 'button'; b.className = 'mg-thing'; b.dataset.path = p; b.innerHTML = '<span class="mg-pic"></span><span></span>'; b.lastChild.textContent = nice(p);
      if (k === 'pic') { const i = new Image(); i.loading = 'lazy'; i.onerror = () => { b.remove(); }; i.src = urlOf(p, 1); b.firstChild.appendChild(i); } else b.firstChild.textContent = { film: '\u25B6', sound: '\u266B', '3d': '3D', page: '\u25A3', app: '\u25A3' }[k];
      b.onclick = () => { o.remove(); open1(p, 0); st8.picked = p; }; g.appendChild(b);
    });
  }
  thingsBtn.onclick = openEarlier;
  document.addEventListener('keydown', e => { if (e.key !== 'Escape' || !isOn()) return; const o = q('#mg-things'); if (o) o.remove(); else if (document.body.classList.contains('mg-full')) stage.querySelector('.mg-big').click(); });
  function zoomable(img) {  // wheel = zoom, drag = move, double click = back to normal
    let z = 1, x = 0, y = 0, from = null; const put = () => { img.style.transform = `translate(${x}px,${y}px) scale(${z})`; };
    view.onwheel = e => { e.preventDefault(); z = Math.min(8, Math.max(1, z * (e.deltaY < 0 ? 1.15 : 1 / 1.15))); if (z === 1) x = y = 0; put(); };
    img.draggable = false; img.onpointerdown = e => { from = [e.clientX - x, e.clientY - y]; img.setPointerCapture(e.pointerId); };
    img.onpointermove = e => { if (from && z > 1) { x = e.clientX - from[0]; y = e.clientY - from[1]; put(); } };
    img.onpointerup = () => { from = null; }; img.ondblclick = () => { z = 1; x = y = 0; put(); };
  }
  // nothing is offered before the job is over and exactly this file has been opened without faults (/api/ready opens it in secret)
  const checked = {}, isReady = (p, rev) => checked[low(p) + '|' + rev] || (checked[low(p) + '|' + rev] = fetch('/api/ready?path=' + encodeURIComponent(p)).then(r => r.json()).catch(() => ({ ok: null })));
  const needsCheck = p => /^(3d|page)$/.test(kindOf(p)) || !/\.(png|jpe?g|webp|gif|mp4|webm|wav|mp3)$/i.test(p);
  const cover = t => { const d = document.createElement('div'); d.className = 'mg-gone mg-cover'; d.textContent = t; view.appendChild(d); return d; };
  window.addEventListener('message', e => { const f = view.querySelector('iframe'), c = view.querySelector('.mg-cover'); if (!f || e.source !== f.contentWindow || !e.data) return; if (e.data.kryo === 'alive' && c) c.remove(); if (e.data.kryo === 'bad' && st8.unsure) retryHere(st8.path, 'This one didn\u2019t work out yet. Nothing is broken.'); });
  function retryHere(p, t) { const g = document.createElement('div'), b = document.createElement('button'); g.className = 'mg-gone'; g.textContent = t; b.type = 'button'; b.className = 'mg-new'; b.textContent = 'Try again'; b.onclick = () => { for (const k in checked) delete checked[k]; open1(p, st8.rev); }; g.append(document.createElement('br'), b); view.replaceChildren(g); }
  async function open1(p, rev) {  // opened by hand (a button in the chat, My things): an older thing with a small fault still opens, an empty screen never does
    if (!needsCheck(p)) return show(p, rev);
    stage.hidden = false; document.body.classList.add('mg-staged'); stage.dataset.path = p; Object.assign(st8, { path: p, rev, next: null, early: false }); newer.hidden = true; view.replaceChildren(); cover('One moment\u2026'); paint();
    const r = await isReady(p, rev); if (stage.dataset.path !== p || stage.hidden) return;
    if (r.ok === false && r.blank) retryHere(p, r.say); else { show(p, rev); st8.unsure = r.ok === null; if (st8.unsure && r.say) say(r.say, 12000); }
  }
  function show(p, rev) {
    const k = kindOf(p); let el; view.onwheel = null;
    if (k === 'pic' || k === 'app') { el = document.createElement('img'); el.alt = NAME[k]; zoomable(el); }
    else if (k === 'film') { el = document.createElement('video'); el.controls = true; el.playsInline = true; }
    else if (k === 'sound') { el = document.createElement('audio'); el.controls = true; }
    else if (k === '3d') { needViewer(); el = document.createElement('model-viewer'); el.setAttribute('camera-controls', ''); el.setAttribute('auto-rotate', ''); el.setAttribute('shadow-intensity', '1'); el.setAttribute('interaction-prompt', 'none'); }
    else { el = document.createElement('iframe'); el.setAttribute('sandbox', 'allow-scripts'); el.title = NAME.page; }
    let tries = 0; el.onerror = () => { if (++tries <= 6 && el.isConnected) setTimeout(() => { el.src = urlOf(p, Date.now()); }, 1500 * tries); };  // the file may still be finishing
    if (k === 'app') el.onerror = () => { const g = document.createElement('div'); g.className = 'mg-gone'; g.textContent = nice(p) + ' is ready. Press Open to start it.'; if (el.isConnected) view.replaceChildren(g); };      // no picture of it
    el.src = urlOf(k === 'app' ? shot(p) : p, Date.now()); view.dataset.kind = k === 'app' ? 'pic' : k; stage.dataset.path = p; view.replaceChildren(el); backToo(p, stage.querySelector('[data-file="back"]'));
    if (k === 'page') { const c = cover('One moment\u2026'); setTimeout(() => { if (c.isConnected) retryHere(p, 'This takes longer than usual.'); }, 15000); }
    if (k === '3d') el.addEventListener('error', e => { if (!e.detail || e.detail.type !== 'webglcontextlost') return; const c = cover('One moment, the 3D picture is coming back.'); setTimeout(() => { c.remove(); if (el.isConnected) show(p, rev); }, 5000); });
    Object.assign(st8, { path: p, rev, next: null, touched: false, shut: false, early: false, unsure: false }); newer.hidden = true; stage.hidden = false; document.body.classList.add('mg-staged'); paint();
    const there = n => fetch(urlOf(p, 0) + '&there=1').then(r => r.json()).then(j => {      // it may still be being saved
      if (j.ok || stage.dataset.path !== p || !el.isConnected) return;
      if (n) return setTimeout(there, 1500, n - 1);
      const g = document.createElement('div'); g.className = 'mg-gone'; g.textContent = 'This file isn\u2019t here any more. It was moved or deleted.'; view.replaceChildren(g);
    }).catch(() => { });
    there(2);
  }
  async function offer(p, rev) {  // something new or changed was made
    if (low(p) === low(st8.path) && rev === st8.rev) return;
    if (needsCheck(p)) {
      const s = app(), id = s && s.chat && s.chat.id; if (s && s.busy) return;      // still being worked on: looked at when the job is over
      st8.want = low(p) + '|' + rev; const r = await isReady(p, rev), n = app();
      if (st8.want !== low(p) + '|' + rev || !n.chat || n.chat.id !== id || n.busy) return;
      if (r.ok === false) { if (st8.early) clearStage(); notYet(r.say); return; }
      if (low(p) === low(st8.path) && rev === st8.rev) return;
      if (st8.early || stage.hidden && st8.shut !== low(p) + '|' + rev) { show(p, rev); st8.unsure = r.ok === null; if (st8.unsure && r.say) say(r.say, 12000); return; }
    } else if (st8.early) return show(p, rev);
    if (stage.hidden) { if (st8.shut !== low(p) + '|' + rev) show(p, rev); return; }  // closed: only something newer comes back
    st8.next = [p, rev]; newer.textContent = (low(p) === low(st8.path) ? 'New version ready.' : NAME[kindOf(p)] + ' is ready.') + ' Show it'; newer.hidden = stage.hidden;
  }
  function settle() { if (st8.next && !st8.touched && !stage.matches(':hover') && !stage.hidden) show(...st8.next); }  // finished and nobody is using the old one
  function clearStage() { view.replaceChildren(); stage.hidden = true; document.body.classList.remove('mg-staged', 'mg-full'); newer.hidden = true; Object.assign(st8, { path: '', rev: 0, next: null, touched: false, shut: false, early: false }); }
  function early(p, rev) {  // a first picture during the work: it says honestly that it isn't finished
    if (kindOf(p) !== 'pic' || !stage.hidden && !st8.early) return;
    show(p, rev); st8.early = true; cover('A first look. I\u2019m still working on it.').classList.add('mg-first');
  }
  function notYet(t) {  // one plain sentence and one button under the last answer
    const m = qa('#messages .msg.assistant').pop(); if (!m || m.querySelector('.mg-oops')) return;
    oops(m, 'x'); const d = m.querySelector('.mg-oops'), said = (m.querySelector('.flow') || m).textContent; if (!d) return;
    if (said.replace(d.textContent, '').includes(t)) d.firstChild.remove(); else d.firstChild.textContent = t;
    qa('#messages .mg-chip').forEach(c => { if (m.contains(c) && needsCheck(c.dataset.path)) c.hidden = c.bad = true; }); followEnd();
  }
  stage.addEventListener('pointerenter', () => { st8.touched = true; }); stage.addEventListener('focusin', () => { st8.touched = true; });
  window.addEventListener('blur', () => { if (stage.contains(document.activeElement)) st8.touched = true; });  // a click inside a page we made
  newer.onclick = () => { if (st8.next) show(...st8.next); };
  stage.querySelector('.mg-big').onclick = e => { const on = document.body.classList.toggle('mg-full'); e.target.textContent = on ? 'Smaller' : 'Bigger'; };
  stage.querySelector('.mg-shut').onclick = () => { const last = st8.next || [st8.path, st8.rev]; clearStage(); st8.shut = low(last[0]) + '|' + last[1]; };
  // in the chat itself: one small button per made thing
  function addMedia(msg, p, rev) {
    if (!msg || !p) return; p = p.replace(/\\\\/g, '\\'); let f = msg.querySelector('.mg-chips'); if (!f) { f = document.createElement('div'); f.className = 'mg-chips'; const fl = msg.querySelector('.flow'); if (fl) fl.after(f); else msg.appendChild(f); }  // outside the text, or the sentence being written is cut in two
    let c = [...msg.querySelectorAll('.mg-chip')].find(x => low(x.dataset.path) === low(p)); const k = kindOf(p);
    if (!c) {
      c = document.createElement('button'); c.type = 'button'; c.className = 'mg-chip'; c.dataset.path = p;
      c.innerHTML = (k === 'pic' ? '<img alt="" loading="lazy">' : '') + '<span></span>'; c.querySelector('span').textContent = nice(p) + '. Show it'; remember2(p);
      if (k === 'pic') c.querySelector('img').src = urlOf(p, 1);
      c.onclick = () => open1(p, +c.dataset.rev || 0); f.appendChild(c); followEnd();
    }
    c.dataset.rev = rev || 0; return c;
  }
  // errors: plain words + "Try again"; the raw detail goes to the console only
  async function again() {
    const s = app(), said = (qa('#messages .msg.user').pop() || {})._text || lastText, u = ((s.chat && s.chat.messages) || []).filter(m => m.role === 'user' && !m.auto).pop(), t = u && (typeof u.content === 'string' ? u.content : (u.content[0] || {}).text);
    if (u && (u.said || t) === said || (qa('#messages .msg.user').pop() || {})._uid) return retry();      // the same question once more, not a second one under it
    if (said) go(said);
  }
  function oops(msg, why) {
    const f = msg && (msg.querySelector('.flow') || msg); if (!f || f.querySelector('.mg-oops')) return;
    const d = document.createElement('div'); d.className = 'mg-oops';
    d.innerHTML = '<div class="mg-oops-q">Oh dear, that one didn\u2019t work. Nothing is broken.</div><button type="button">Try again</button>';
    if (/^The AI /.test(why || '')) d.firstChild.textContent = why;      // already in plain words
    d.querySelector('button').onclick = () => { d.remove(); again(); };
    f.appendChild(d);
  }
  function cleanErrors(m) {
    m.querySelectorAll('.md').forEach(p => {
      const raw = p._raw || ''; const i = raw.indexOf('**Error:**'); if (i < 0) return;
      console.warn('[magic] answer error:', raw.slice(i));
      p._raw = raw.slice(0, i).trimEnd(); p.innerHTML = typeof md === 'function' ? md(p._raw) : ''; oops(m, raw.slice(i + 10).trim());
    });
  }
  function hydrate() {  // live answers and re-opened chats alike: made files in the results of tools that make something
    const s = app(), id = s && s.chat && s.chat.id, first = id !== st8.chat;
    if (first) { if (!st8.keep) clearStage(); st8.keep = false; st8.chat = id; }
    let last = null; const users = qa('#messages .msg.user').pop(), now = p => s && s.busy && needsCheck(p);
    qa('#messages .msg.assistant').forEach(m => {
      const running = !users || users.compareDocumentPosition(m) & 4;
      cleanErrors(m); const seen = {};
      m.querySelectorAll('.tool').forEach(tl => {
        const name = tl.dataset.step || '', left = (tl.textContent || '').includes('Files this step made:'); if (!MADE.test(name) && !left) return;
        const t = (tl.querySelector('.body') || {}).textContent || '', i = t.indexOf('\n\n'); if (i < 0) return;
        const out = t.slice(i + 2).replace(/\\\\/g, '\\'); if (/^(Error|Not done|Set aside|Blocked)/.test(out)) return;
        const files = (left ? out.split('Files this step made:').pop() : out).match(MEDIA) || [], main = files.some(p => kindOf(p) === '3d') ? files.filter(p => kindOf(p) === '3d').slice(0, 1) : files;
        main.forEach(p => { seen[low(p)] = (seen[low(p)] || 0) + 1; const n = qa('#messages .msg.assistant').indexOf(m) * 1000 + seen[low(p)]; if (running && now(p)) return; addMedia(m, p, n); last = [p, n]; });
      });
      m.querySelectorAll('.made-here [data-path]').forEach(a => { const p = a.dataset.path; if ((p.match(MEDIA) || [])[0] === p && !seen[low(p)] && !(running && now(p))) { seen[low(p)] = 1; const n = qa('#messages .msg.assistant').indexOf(m) * 1000 + 1; addMedia(m, p, n); last = [p, n]; } });
      m.querySelectorAll('a.path[data-path]').forEach(a => { const p = a.dataset.path; if ((p.match(MEDIA) || [])[0] === p && !seen[low(p)] && !(running && now(p))) addMedia(m, p, 1); });
    });
    const newest = {}; qa('#messages .msg').forEach(m => {  // one button per thing and request, however many steps it took
      if (m.classList.contains('user')) { for (const k in newest) delete newest[k]; return; }
      m.querySelectorAll('.mg-chip').forEach(c => { const k = low(c.dataset.path), o = newest[k]; if (o && o !== c && !o.hidden) o.hidden = true; if (c.hidden && !c.bad) c.hidden = false; newest[k] = c; });
    });
    if (first) setTimeout(laterCard, 600);
    const end = s && !s.busy && s.chat && (s.chat.messages || []).filter(m => m.role === 'assistant').pop(); if (end && end.again) notYet(end.content);      // the repairs did not work out
    if (last) { if (!stage.hidden && st8.fresh !== id && !(s && s.busy)) { st8.fresh = id; offer(...last); settle(); } else offer(...last); }
    qa('#messages .msg.user .bubble').forEach(b => { if (/^Yes, go ahead with the step you set aside/.test(b.textContent)) b.textContent = 'Yes, please do that.'; });
  }
  // ---------- risky steps were set aside, not asked one by one: one card when the job is done ----------
  const laterCard = () => { if (isOn() && window.ksLaterHere) ksLaterHere(); };      // later.js draws it, for both looks
  let wasBusy = false; setInterval(() => { if (!isOn()) return; const b = !!(app() && app().busy); if (wasBusy && !b) { hydrate(); settle(); laterCard(); setTimeout(hydrate, 900); } wasBusy = b; }, 400);
  let hyT = 0; const hydrateSoon = () => { if (!isOn() || hyT) return; hyT = setTimeout(() => { hyT = 0; hydrate(); plainApprovals(); paint(); }, 150); };
  const msgs = q('#messages'); if (msgs) new MutationObserver(hydrateSoon).observe(msgs, { childList: true, subtree: true, characterData: true });
  // ---------- approvals: plain, unscary words, big Yes / No ----------
  function plainAsk(tool) {
    const t = String(tool || '').toLowerCase();
    if (/delete|remove|trash|\brm\b/.test(t)) return ['May I throw away a file?', 'If you\u2019re not sure, press No. Nothing will break.'];
    if (/video|film|animat|clip/.test(t)) return ['May I make your video now?', 'This is safe. Press Yes to go ahead.'];
    if (/music|song|sing|voice|speech|tts|audio|sound/.test(t)) return ['May I make the sound now?', 'This is safe. Press Yes to go ahead.'];
    if (/image|picture|paint|draw|photo|img|upscale|inpaint|flux/.test(t)) return ['May I make your picture now?', 'This is safe. Press Yes to go ahead.'];
    if (/write|save|edit|file|html|game|page/.test(t)) return ['May I save what we made on this computer?', 'This is safe. Press Yes to go ahead.'];
    return ['May I do the next step?', 'If you\u2019re not sure, press No. Nothing will break.'];
  }
  function plainApprovals() {
    qa('#messages .approve').forEach(c => {
      const txt = c.textContent.trim();
      if (c.dataset.mg && !c.querySelector('button')) {  // app.js wrote its result text after a click
        if (/^\u2713/.test(txt)) c.textContent = 'Thank you, carrying on\u2026'; else if (/^\u2715/.test(txt)) c.textContent = 'OK, I won\u2019t do that.';
        c.classList.add('mg-done'); return;
      }
      if (c.dataset.mg) return;
      c.dataset.mg = '1'; c.classList.add('mg-ask-card');
      const ok = c.querySelector('[data-ok]'), no = c.querySelector('[data-no]');
      const p = document.createElement('div'); p.className = 'mg-ask'; p.innerHTML = '<div class="mg-ask-q"></div><div class="mg-ask-s"></div>';
      if (!ok || !no) {  // the step-limit card: one "Continue" button
        const btns = c.querySelector('.btns'); if (!btns) return;
        console.info('[magic] paused:', txt);
        const at = txt.match(/The folder is as it was before step \d+\.|Your project waits at step \d+ of \d+\./); p.firstChild.textContent = at ? at[0] + ' Shall I go on?' : /isn.t finished yet/.test(txt) ? 'This isn\u2019t finished yet. Shall I go on?' : 'That was a big job. Shall I keep going?'; p.lastChild.textContent = 'Nothing is lost.';
        const b = btns.querySelector('button'); if (b) b.textContent = 'Keep going';
        c.replaceChildren(p, btns); return;
      }
      const tool = c.dataset.step || ((c.querySelector('b') || {}).textContent || '').replace(/^Allow\s+|\?$/g, '');
      const [a, b] = plainAsk(tool); p.firstChild.textContent = a; p.lastChild.textContent = b; c.prepend(p);
      ok.textContent = 'Yes, go ahead'; no.textContent = 'No, don\u2019t';
    });
  }

  // ---------- a chat with the Magic defaults, set through app.js's own controls ----------
  function setDefaults() {
    const s = app(), st = (s && s.state && s.state.settings) || {};
    const set = (sel, v) => { const e = q(sel); if (e && v != null && [...e.options].some(o => o.value === v)) e.value = v; };
    set('#model', st.default_model); set('#harness', 'direct'); set('#kind', 'chat');
    qa('[data-group]').forEach(x => { x.checked = x.dataset.group === 'studio' || x.dataset.group === 'files'; });
    const pr = q('#private'); if (pr) pr.checked = false;  //: safe steps just happen, risky ones are set aside
  }
  async function noQuestions() {  // chats from before this fix, and any card that still waits in one
    const c = app() && app().chat; if (c && c.id && c.id === localStorage.getItem(MCHAT) && (!c.handsoff || !c.plain)) await saveChatMeta({ handsoff: true, plain: true });
  }
  async function freshChat() {
    setDefaults(); const w = app(), keep = w.filterProject; w.filterProject = null; let c; try { c = newChat(true, false, true); } finally { w.filterProject = keep; } c = await c;        // not into the project that is open in the Developer view
    if (c) localStorage.setItem(MCHAT, c.id); return c;
  }
  let using = null;
  function useMagicChat() { return using = using || useMagicChat2().finally(() => { using = null; }); }
  async function useMagicChat2() {
    await whenReady(); const s = app(), id = localStorage.getItem(MCHAT);
    if (id && s.chat && s.chat.id === id) return;
    if (id) { try { await openChat(id, 'quiet'); return; } catch (e) { console.warn('[magic] old Magic chat gone, starting a new one', e); } }
    await freshChat();
  }
  // the developer's chat (private ones too: never saved on the server) is kept in memory and put back as it was
  const PICK = ['#model', '#harness', '#kind', '#thinking'];
  function snapshot() {
    const s = app(); if (!s || !s.chat) return null;
    return { chat: s.chat, picks: PICK.map(k => (q(k) || {}).value), groups: qa('[data-group]').map(x => x.checked), priv: !!(q('#private') || {}).checked };
  }
  function restore(d) {
    const s = app(); if (!d || !s) return;
    s.chat = d.chat; localStorage.setItem('lastChat', d.chat.id);
    PICK.forEach((k, i) => { const e = q(k); if (e && d.picks[i] != null) e.value = d.picks[i]; });
    qa('[data-group]').forEach((x, i) => { if (i in d.groups) x.checked = d.groups[i]; });
    if (q('#private')) q('#private').checked = d.priv;
    try { renderChat(); renderChats(); } catch (e) { console.warn('[magic] restore', e); }
    if (d.chat.id) openChat(d.chat.id).catch(e => console.warn('[magic] restore', e));      // the copy may be old: a running answer, an open Allow question
  }

  // keep each Magic conversation on one topic, invisibly. What stays and what starts fresh: see wish and routeJob.
  const FOLLOW = /\b(it|its|it's|that|this|those|them|him|her|he|she|they|again|more|less|bigger|smaller|change|changes|redo|instead|same|also|another|add|remove|keep|make (it|him|her|them)|now (make|add|give)|but|too|the (one|picture|song|game|story|castle|dragon))\b/i;
  // ---------- job router - small one-offs vs bigger projects, and finding earlier work again ----------
  // Small jobs (a picture, a song, a joke): quick-memory model, short chats, cleared often.
  // Bigger jobs (design a part to 3D print, build a game, fix something): their own project, the long-memory model,
  // more tools, never cleared by a break - KryoSuite's compaction (auto-tidy at 75%) keeps them going.
  // Earlier work: every Magic chat is indexed by its key words, so "the castle from before" reopens that chat.
  // a few words while something is on show are about that thing: "undo", "blue please", "taller"
  const NEWWISH = /^(an?|some|what|who|where|when|why|how|hi|hello|hey|thanks?|good)\b|\b(make|draw|paint|create|build|write|tell|sing|design|explain|play|give)\b/i;
  const small = t => t.split(/\s+/).length <= 4 && !NEWWISH.test(t);
  const BIG = /\b(3d[- ]?print\w*|printer|print (it|this|one)|stl|3mf|cad|housing|bracket|mount|enclosure|replacement|spare part|part (for|on)|knob|clip|hinge|gear|adapter|holder|case for|measure\w*|dimensions?|\d+\s?(mm|cm|inch(es)?|in)\b|blueprint|design (a|an|me)|build (a|an|me) (game|website|app|program|tool)|make (a|an|me) (game|website|app|program)|video game|website|program|business plan|plan (for|my)|step[- ]by[- ]step|repair|fix (my|the|a))\b/i;
  const REF = /(?<![\p{L}\p{N}])(?:from before|from last time|last time|from earlier|from yesterday|from the other day|von vorhin|von gestern|von fr\u00FCher|vom letzten mal|letztes mal|de antes|de ayer|de la \u00FAltima vez|la \u00FAltima vez|d['\u2019]avant|d['\u2019]hier|de la derni\u00E8re fois|la derni\u00E8re fois)(?![\p{L}\p{N}])/iu;
  const STOP = new Set('the a an and or but with for from that this make made makes paint draw write give show please could would can you me my our of to in on at it is be some about like into just little big really very now then what when where how him her his them they there here have has had want wanted need needs one'.split(' '));
  const words = t => [...new Set(String(t).toLowerCase().match(/\p{L}{4,}/gu) || [])].filter(w => !STOP.has(w));
  const IDX = 'ks-magic-index';
  const index = () => { try { return JSON.parse(localStorage.getItem(IDX) || '[]'); } catch (e) { return []; } };
  // a private or deleted chat leaves no words behind here; what a private one made goes out of the lists as well (the files stay where they are)
  function forget(id, priv) {
    const all = index(); if (all.some(e => e.chat === id && (e.first || (e.words || []).length))) localStorage.setItem(IDX, JSON.stringify(all.map(e => e.chat === id ? { ...e, first: '', words: [] } : e)));
    const own = priv ? from().filter(x => x[1] === id).map(x => x[0]) : []; if (!own.length) return;
    localStorage.setItem(KEEP, JSON.stringify(things().filter(p => !own.includes(low(p))))); localStorage.setItem(FROM, JSON.stringify(from().filter(x => x[1] !== id)));
    try { localStorage.setItem('ks-titles', JSON.stringify((JSON.parse(localStorage.getItem('ks-titles')) || []).filter(x => !own.includes(x[0])))); } catch (e) { }
  }
  async function forgetAll() {        // at every start, and when Private is ticked anywhere: also chats that were made private or deleted earlier
    const before = Date.now(); let all; try { all = await api('/api/chats'); } catch (e) { return; }
    const there = new Set(all.map(c => c.id)); all.filter(c => c.private).forEach(c => forget(c.id, true)); index().filter(e => !there.has(e.chat) && (e.time || 0) < before - 5000).forEach(e => forget(e.chat));
  }
  whenReady().then(forgetAll); document.addEventListener('ks-gone', e => forget(e.detail)); document.addEventListener('ks-private', forgetAll);
  function remember(text) {
    const s = app(); if (!s || !s.chat) return; if (s.chat.private) { forget(s.chat.id, true); text = ''; }
    const all = index().filter(e => e.chat !== s.chat.id), cur = index().find(e => e.chat === s.chat.id) || { chat: s.chat.id, first: text.slice(0, 120), words: [], big: false };
    cur.words = [...new Set([...cur.words, ...words(text)])].slice(0, 40); cur.time = Date.now(); cur.big = cur.big || !!s.chat.project;
    all.unshift(cur); localStorage.setItem(IDX, JSON.stringify(all.slice(0, 40)));
  }
  function findEarlier(text, notChat) {
    const w = words(text.replace(REF, ' ')); if (!w.length) return null;
    let best = null, bestN = 0;
    index().forEach(e => { if (e.chat === notChat) return; const n = w.filter(x => e.words.includes(x)).length; if (n > bestN) { best = e; bestN = n; } });
    return best && { ...best, n: bestN };
  }
  function bigModel() {  // model-agnostic: the same model with a bigger memory window, else the largest window in its group
    const s = app(), ms = (s && s.state && s.state.models) || [], cur = (q('#model') || {}).value || (s.state.settings || {}).default_model;
    const base = String(cur).replace(/-32k$/, ''); const same = ms.find(m => m.id === base && (m.ctx || 0) >= 65536);
    if (same) return same.id;
    const g = (ms.find(m => m.id === cur) || {}).group; const pool = ms.filter(m => m.group === g && !/deep|max/.test(m.id)).sort((a, b) => (b.ctx || 0) - (a.ctx || 0));
    return (pool[0] || {}).id || cur;
  }
  async function bigChat(text) {
    const s = app(); const name = 'Magic: ' + text.replace(/\s+/g, ' ').trim().slice(0, 40);
    const slug = name.replace(/[^A-Za-z0-9 _-]/g, '').trim().replace(/\s+/g, '-').slice(0, 50) || 'project';
    try {
      s.state.projects = await api('/api/projects', { name, folder: 'magic-projects\\' + slug, knowledge: '',
        instructions: 'This is a bigger job for a non-technical person who just wants it to work. Plan it properly in steps and do the work yourself. ' +
          'If you need something only they can give (a measurement, a photo), ask ONE simple question at a time and explain exactly how (e.g. how to measure with a ruler). ' +
          'Make finished, ready-to-use files (for 3D printing: STL or 3MF, sized in millimetres, with a sensible print orientation and wall thickness). ' +
          'Save files in the project folder. Explain the next physical step in plain, friendly words. Never show code or jargon unless asked.' });
    } catch (e) { console.warn('[magic] project not created, using a normal chat', e); }
    setDefaults(); const m = bigModel(), sel = q('#model'); if (sel && [...sel.options].some(o => o.value === m)) sel.value = m;
    qa('[data-group]').forEach(x => { x.checked = /^(studio|files)$/.test(x.dataset.group); });
    const keep = s.filterProject; s.filterProject = name; let c; try { c = newChat(true, false, true); } finally { s.filterProject = keep; } c = await c;
    if (!c) return; localStorage.setItem(MCHAT, c.id);
    say('This is a bigger job, so I\u2019ll take my time and do it properly.', 9000);
  }
  // when in doubt, stay. Leaving wrongly costs the person their context, staying wrongly costs one press on "Make something new".
  // Magic opens a new chat by itself only for "make/draw/write/sing me a <picture, song, story ...> of/about <something this chat never spoke of>". Every other text, in any language, stays.
  // A long chat is condensed by KryoSuite itself (compact), so a full memory is no reason to leave.
  const POLITE = /^(?:[\s,.!\u00A1\u00BF]+|(?:please|now|ok|okay|hey|hi|hello|bitte|jetzt|por favor|ahora|s['\u2019]il (?:te|vous) pla\u00EEt|maintenant)(?![\p{L}\p{N}]))+/iu;
  const ASKME = "(?:(?:make|draw|paint|create|write|sing|tell|film|mache?|male?|zeichne|erstelle?|schreibe?|singe?|erz\u00E4hle?|haz|dibuja|pinta|crea|escribe|canta|cuenta|fais|dessine|peins|cr\u00E9e|\u00E9cris|chante|raconte)[\\s-]+(?:me|us|mir|uns|moi|nous)|hazme|dib[u\u00FA]jame|p[i\u00ED]ntame|cr[e\u00E9]ame|escr[i\u00ED]beme|c[a\u00E1]ntame|cu[e\u00E9]ntame)";
  const RESULT = 'pictures?|photos?|images?|paintings?|drawings?|songs?|videos?|films?|movies?|story|stories|jokes?|poems?|bild|foto|zeichnung|lied|geschichte|witz|gedicht|imagen|foto|dibujo|canci\u00F3n|v\u00EDdeo|historia|cuento|chiste|poema|dessin|chanson|vid\u00E9o|histoire|blague|po\u00E8me';      // clearly another kind of result, also inside a project
  const BUILT = '|games?|3d[- ]models?|websites?|apps?|programs?|spiel|3d-modell|webseite|programm|juego|modelo 3d|programa|jeu|mod\u00E8le 3d|programme';
  const wishFor = kinds => new RegExp('^' + ASKME + "[\\s,]+(?:(?:please|bitte)\\s+)?(?:an?|ein|eine|einen|un|una|une)\\s+(?:\\S+\\s+)?(?:" + kinds + ")\\s+(?:(?:of|about|with|where|von|\u00FCber|mit|wo|de|sobre|con|donde|sur|avec|o\u00F9)\\s+|d['\u2019])(?!(?:the|my|our|your|his|her|its|their|this|that|these|those|it|him|them|us|me|you|both|ihm|ihnen|sie|beiden|\u00E9l|ella|ell[oa]s|ambos|lui|elles?|eux|toi|moi|der|dem|den|die|das|mein\\p{L}*|unser\\p{L}*|dein\\p{L}*|sein\\p{L}*|ihr\\p{L}*|dies\\p{L}*|uns|mir|el|la|los|las|mi|mis|nuestr\\p{L}*|tu|su|sus|est[ea]\\p{L}*|le|les|l['\u2019]|mon|ma|mes|notre|nos|ton|son|sa|ses|cet?|cette|ces)(?![\\p{L}\\p{N}])|l['\u2019])(.+)", 'isu');
  const WISH = wishFor(RESULT + BUILT), WISH2 = wishFor(RESULT), COMMON = new Set('and with for from the und mit von der die das den dem ein eine einen einem einer con para por los las del una uno avec pour dans les des une'.split(' '));
  function wish(text, chat) {
    const m = (chat.project ? WISH2 : WISH).exec(text.replace(POLITE, '')); if (!m) return false;
    const all = (chat.messages || []).filter(x => (x.role === 'user' || x.role === 'assistant') && typeof x.content === 'string').map(x => x.content).join('\n').toLowerCase() + ' ' + String(chat.project || '').toLowerCase();
    const ws = (m[1].toLowerCase().match(/[\p{L}\p{N}]{3,}/gu) || []).filter(w => !STOP.has(w) && !COMMON.has(w)); return ws.length > 0 && !ws.some(w => all.includes(w.length > 4 ? w.slice(0, Math.max(4, w.length - 2)) : w));      // "dragons" is about the dragon
  }
  const asked = chat => { const a = (chat.messages || []).filter(x => x.role === 'assistant' && typeof x.content === 'string' && x.content.trim()).pop(); return !!a && /[?\uFF1F\u061F][\s"'\u201C\u201D\u2019\u00BB)\]*_.\p{Extended_Pictographic}\uFE0F]*$/u.test(a.content); };      // the AI's last words are a question
  let moved = null, stayIn = null;      // Magic went to another chat by itself: the way back; and after going back the next message stays
  async function goTo(id) { if (await openChat(id, 'quiet') === false) return false; localStorage.setItem(MCHAT, id); }
  async function routeJob(text) {
    const s = app(); if (!s || !s.chat) return;
    if (window.ksFull && ksFull.on()) return;                                   // Full control counts for this chat: stay in it
    if (s.chat.private) return;                                                 // what is private stays in the private chat, whatever it is about
    const back = stayIn === s.chat.id; stayIn = null; if (back) return;          // "Back to the last one" was pressed: this is where it belongs
    const turns = (s.chat.messages || []).filter(m => m.role === 'user' && !m.auto).length, isBig = !!s.chat.project;
    if (turns && asked(s.chat)) return;                                         // the answer to a question belongs to the question
    if (REF.test(text)) {                                                       // only when the person says so: "the castle from before"
      const e = findEarlier(text, s.chat.id), mine = index().find(x => x.chat === s.chat.id), here = mine ? words(text.replace(REF, ' ')).filter(w => mine.words.includes(w)).length : 0;
      if (e && e.n >= (turns ? 2 : 1) && e.n > here) { try { await goTo(e.chat); console.info('[magic] picked up earlier work'); return; } catch (x) { console.warn('[magic] earlier chat gone', x); } }
    }
    const onShow = stage.hidden ? '' : st8.path;
    if (onShow && onShow === st8.picked && (FOLLOW.test(text) || small(text))) {      // the person opened it from "My things": go on where it was made
      const c = chatOf(onShow); if (c && c !== s.chat.id) { try { await goTo(c); return; } catch (x) { console.warn('[magic] its conversation is gone', x); } }
    }
    const wantsBig = BIG.test(text) || text.split(/\s+/).length > 40;
    if (!turns) { if (wantsBig) return bigChat(text); if (isBig) await freshChat(); return; }      // empty chat: just use it (small)
    if (!wish(text, s.chat)) return;
    console.info('[magic] something new: a chat of its own'); if (wantsBig && !isBig) return bigChat(text); await freshChat();
  }
  let going = false;
  async function go(text) {
    text = String(text ?? box.value).trim(); if (/^\/waiting$/i.test(text) && isOn()) { box.value = ''; grow(); return showWaiting(); }
    if (!text || !isOn() || going) return;   // a second Enter while the first is on its way: nothing is sent twice
    if (hold(() => go())) { box.value = text; grow(); return; }      // app.js: the chat that was chosen isn't there yet
    going = true; if (box.value.trim() === text) { box.value = ''; grow(); }
    try { if (window.KSRead && KSRead.wish && await KSRead.wish(text)) return; if (window.KSPlay && KSPlay.wish(text)) return; await go2(text); } finally { going = false; }
  }
  async function go2(text) {
    await whenReady(); const s = app(), over = /^(start over|start again|new one|clear|clear it|new)$/i.test(text);
    if (s.busy && s.chat && s.chat.id === localStorage.getItem(MCHAT)) {              // a wish during a job joins the conversation that is running
      if (over) { say('I\u2019m still working on the last one. Press Stop first.', 5000); return; }
      lastText = text; remember(text);
      try { await send(text, { raw: true }); } catch (e) { console.warn('[magic] send failed', e); box.value = box.value || text; grow(); return; }
      say(s.queue ? 'I\u2019ll do that right after this.' : 'Got it, I\u2019ll add that.', 4000); return;
    }
    if (s.busy) { say('One moment, another answer is just finishing.'); await whenIdle(); say(''); if (!isOn()) { box.value = box.value || text; return; } }
    if (over) { startNew(); return; }
    try { if (!s.chat || s.chat.id !== localStorage.getItem(MCHAT)) await useMagicChat(); moved = null; const was = s.chat, talked = (was.messages || []).some(m => m.role === 'user' && !m.auto); if (!(window.KSResults && KSResults.waiting)) await routeJob(text); if (talked && s.chat.id !== was.id) moved = { from: was.id, to: s.chat.id, text, older: (s.chat.messages || []).length > 0 }; }
    catch (e) { console.warn('[magic] could not open a chat', e); box.value = box.value || text; grow(); say('Oh dear, that one didn\u2019t work. Nothing is broken. Please try again.', 8000); return; }
    await noQuestions(); if (!isOn() || app().chat.id !== localStorage.getItem(MCHAT)) { box.value = box.value || text; grow(); say(''); return; }      // left or gone elsewhere meanwhile: the wish waits in the box
    if (app().chat.id !== st8.chat) st8.keep = true;  // what is on show stays until the new thing is ready
    say(''); lastText = text; s.about = stage.hidden || !(FOLLOW.test(text) || small(text)) ? '' : st8.path;
    remember(text);
    Promise.resolve().then(() => send(text, { raw: true })).catch(e => {  // app.js: streams, renders into #messages, shows approvals
      console.warn('[magic] send failed', e);
      try { setBusy(false); } catch (_) { }
      oops(qa('#messages .msg.assistant').pop()); paint();
    });
    setTimeout(paint, 50);
  }
  async function startNew() {
    const s = app(); if (s && s.busy) return; moved = stayIn = null;
    try { if (await freshChat()) { clearStage(); say('Fresh start. What should we make?', 4000); } } catch (e) { console.warn('[magic] new chat', e); say('That didn\u2019t work. This is still the last one, and your words are still here.', 8000); }
    box.focus();
  }
  const early1 = () => going && (say('One moment, your last wish is just starting.', 4000), true);
  newBtn.addEventListener('click', () => { if (!early1()) startNew(); });
  // ---------- a private chat: the lock at the box ----------
  let locking = false;
  function lockLook() {
    const s = app(), on = !!(s && s.chat && s.chat.private); if (lockBtn.dataset.on === String(on)) return; lockBtn.dataset.on = String(on); lockBtn.setAttribute('aria-pressed', String(on));
    lockBtn.title = on ? 'Private is on: this chat stays on this PC, and the AI looks nothing up online. A command you allow could still go online. Press to turn it off.' : 'Make this chat private: it stays on this PC, and the AI looks nothing up online. A command you allow could still go online.'; lockBtn.setAttribute('aria-label', on ? 'Private is on' : 'Make this chat private');
    lockBtn.querySelector('path').setAttribute('d', on ? 'M8 11V8a4 4 0 0 1 8 0v3' : 'M8 11V7.5a4 4 0 0 1 7.7-1.5');
  }
  lockBtn.addEventListener('click', async () => {
    const s = app(); if (locking || !s || !s.state || early1()) return; locking = true; const want = !(s.chat && s.chat.private);
    try {
      if (!moving() && (!s.chat || s.chat.id !== localStorage.getItem(MCHAT))) { if (s.busy) return say('One moment, another answer is just being finished.', 5000); await useMagicChat(); }
      const wait = s.moving && !s.moving.same, c = s.chat; await saveChatMeta({ private: want }); for (let i = 0; moving() && i < 300; i++) await new Promise(r => setTimeout(r, 50));      // it counts for the chat that was chosen
      if (!s.chat || !wait && s.chat.id !== c.id) return;
      if (!!s.chat.private === want) { const pr = q('#private'); if (pr) pr.checked = want; if (want) forget(s.chat.id, true); say(want ? 'Private: this chat stays on this PC, and the AI looks nothing up online. A command you allow could still go online.' : 'Private is off for this chat.', 6000); } else if (!want && !wait) say('That didn\u2019t work. Please try again.', 5000);      // a failed "private" is said by app.js
    } finally { locking = false; lockLook(); box.focus(); }
  });
  // ---------- Copy at every finished answer ----------
  function copies(busy) {
    const all = qa('#messages .msg.assistant'); all.forEach((m, i) => {
      const has = m.querySelector(':scope > .mg-copy'), text = (m._full || m._text || '').trim(), want = text && !(busy && i === all.length - 1); if (has) { has.hidden = !want; return; } if (!want) return;
      const b = document.createElement('button'); b.type = 'button'; b.className = 'mg-copy'; b.textContent = 'Copy'; b.title = 'Copy this answer';
      b.onclick = async e => { e.stopPropagation(); let ok = true; try { await navigator.clipboard.writeText(noPath(m._full || m._text || '').trim()); } catch (x) { console.warn('[magic] copy', x); ok = false; } b.textContent = ok ? 'Copied' : 'Not copied'; clearTimeout(b._t); b._t = setTimeout(() => { b.textContent = 'Copy'; }, 1800); };
      m.append(b);
    });
  }
  movedLine.firstChild.addEventListener('click', async () => {
    const m = moved; if (!m || early1()) return; moved = null;
    try { await goTo(m.from); stayIn = m.from; if (!box.value.trim()) { box.value = m.text; grow(); } say('Here is the last one again. Press Go to say it here.', 8000); box.focus(); }
    catch (e) { console.warn('[magic] back', e); say('The last one isn\u2019t there any more.', 5000); }
  });
  // ---------- steps that wait for an OK in any Magic chat, seen from the start page ----------
  let waitKey = '', waitFails = 0, waits = { n: 0, chats: [] };
  const mine = id => id === localStorage.getItem(MCHAT) || index().some(e => e.chat === id);
  function waitLine(empty) {
    const l = (app() || {}).lastStatus || {}, cards = (l.waiting_approval || []).filter(mine), key = JSON.stringify([l.later, l.later_chats, cards]);
    if (empty && key !== waitKey) { waitKey = key; api('/api/later').then(all => { waitFails = 0; const xs = all.filter(x => !x.settled && (x.chats || []).some(mine)); waits = { n: xs.length + cards.length, chats: [...new Set([...cards, ...xs.map(x => x.chats.find(mine))])] }; }).catch(() => { setTimeout(() => { waitKey = ''; }, Math.min(300, 5 * 2 ** waitFails++) * 1000); }); }
    waitBtn.hidden = !empty || !waits.n || !!(window.ksFull && ksFull.on());
    const t = waits.n === 1 ? '1 thing waits for your OK' : waits.n + ' things wait for your OK'; if (waitBtn.textContent !== t) waitBtn.textContent = t;
  }
  waitBtn.addEventListener('click', async () => {
    if (early1()) return;
    if (waits.chats.length > 1 && window.ksLater) return ksLater();      // in several chats: all of them in one list
    try { await goTo(waits.chats[0]); } catch (e) { console.warn('[magic] waiting', e); if (window.ksLater) ksLater(); }
  });
  async function showWaiting() {
    let n = 1; try { n = (await api('/api/later')).filter(x => !x.settled).length; } catch (e) { }
    if (n && window.ksLater) ksLater(); else say('Nothing is waiting for you.', 4000);
  }
  root.querySelector('.mg-box').addEventListener('submit', e => {
    e.preventDefault(); const s = app();
    if (sendBtn.classList.contains('stopping') && s && s.busy) { const st = q('#stop-btn'); if (st) st.click(); say('Stopped. Tell me what to make next.', 5000); return; }
    go();
  });
  box.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); go(); } });
  box.addEventListener('input', () => { grow(); paint(); });

  // ---------- talking (local Whisper via /api/listen); stops by itself after a short silence ----------
  let rec = null, chunks = [], stream = null, actx = null, vad = 0;
  const micIcon = sq => { micBtn.querySelector('svg').innerHTML = sq ? SQUARE : MIC; };
  async function micStart() {
    if (!navigator.mediaDevices || !window.MediaRecorder) { say('This screen can\u2019t use the microphone. Just type instead.', 6000); return; }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } }); }
    catch (e) { console.warn('[magic] microphone', e); say('I can\u2019t hear you yet. If a box asks about the microphone, press Allow. Or just type.', 9000); return; }
    const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus'].find(m => MediaRecorder.isTypeSupported(m)) || '';
    chunks = []; rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
    rec.onstop = transcribe; rec.start();
    micBtn.classList.add('rec'); micIcon(true); micBtn.title = 'Stop listening';
    say('I\u2019m listening\u2026 press the red button when you\u2019ve finished.');
    try {  // simple local loudness check: stop ~3 s after he stops talking (or after 12 s of nothing, max 60 s)
      actx = new AudioContext(); const an = actx.createAnalyser(); an.fftSize = 1024; actx.createMediaStreamSource(stream).connect(an);
      const buf = new Float32Array(an.fftSize), t0 = Date.now(); let heard = false, quietSince = Date.now();
      vad = setInterval(() => {
        an.getFloatTimeDomainData(buf); let sum = 0; for (const v of buf) sum += v * v; const rms = Math.sqrt(sum / buf.length);
        if (rms > 0.02) { heard = true; quietSince = Date.now(); }
        const now = Date.now();
        if ((heard && now - quietSince > 3000) || (!heard && now - t0 > 12000) || now - t0 > 60000) micStop();
      }, 100);
    } catch (e) { console.warn('[magic] silence check off', e); }
  }
  function micStop() {
    clearInterval(vad); vad = 0; if (actx) { actx.close().catch(() => { }); actx = null; }
    if (rec && rec.state !== 'inactive') rec.stop(); if (stream) stream.getTracks().forEach(t => t.stop()); stream = null;
    micBtn.classList.remove('rec'); micIcon(false); micBtn.title = 'Talk: press once to start, again to stop';
  }
  async function transcribe() {
    const blob = new Blob(chunks, { type: (rec && rec.mimeType) || 'audio/webm' }); rec = null; chunks = [];
    if (!isOn()) return;
    if (blob.size < 800) { say('I missed that. Press the microphone to try again, or type it.', 6000); return; }
    say('Writing down what you said\u2026'); micBtn.disabled = true; const s0 = app(), n0 = s0 && s0.opening, c0 = s0 && s0.chat && s0.chat.id;
    try {
      const r = await fetch('/api/listen', { method: 'POST', headers: { 'Content-Type': blob.type || 'audio/webm' }, body: blob });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error || r.statusText);
      const t = (j.text || '').trim();
      if (!t) { say('I missed that. Press the microphone to try again, or type it.', 6000); return; }
      if (s0 && s0.opening !== n0 && s0.chat && s0.chat.id !== c0) { box.value = t; grow(); say('I heard you. Press Go to say it here.', 8000); return; }
      box.value = t; grow(); say('I heard you! Getting started\u2026', 2500); go(t);
    } catch (e) { console.warn('[magic] /api/listen', e); say('I missed that. Press the microphone to try again, or type it.', 7000); }
    finally { micBtn.disabled = false; }
  }
  micBtn.addEventListener('click', () => { if (rec && rec.state === 'recording') micStop(); else micStart(); });

  // ---------- enter / exit ----------
  async function enter() {
    localStorage.setItem(LOOK, 'magic');
    if (isOn()) return;
    document.body.classList.add('magic'); root.hidden = false; paint();
    setTimeout(() => box.focus(), 30);
    await whenReady(); await whenIdle(); if (!isOn()) return;  // never switch chats under a running answer
    if (!dev) dev = snapshot();
    const back = dev; try { await useMagicChat(); if (isOn()) await noQuestions(); } catch (e) { console.warn('[magic] enter', e); }
    if (!isOn()) { const s = app(); if (back && s && s.chat && s.chat.id !== back.chat.id && s.chat.id === localStorage.getItem(MCHAT)) restore(back); return; }
    hydrate(); plainApprovals(); paint(); if (isOn()) box.focus();
  }
  async function exit() {
    localStorage.setItem(LOOK, 'dev'); leave.hidden = true;
    if (!isOn()) return;
    const st = app(); if (st) st.about = '';      // the thing on the Magic screen is not what the next developer message is about
    if (rec && rec.state === 'recording') micStop();
    document.body.classList.remove('magic', 'mg-empty', 'mg-full'); root.hidden = true;
    const i = q('#input'); if (i) i.focus();
    const d = dev; if (!d) return;
    await whenIdle(); if (isOn()) return;  // a Magic answer still running finishes first, then the developer chat comes back
    const s = app(); dev = null;
    if (s && s.chat && s.chat.id !== d.chat.id && s.chat.id === localStorage.getItem(MCHAT)) restore(d);
  }
  // the gear asks first, so one stray click can't drop him into the developer screen
  root.querySelector('.mg-gear').addEventListener('click', () => { leave.hidden = !leave.hidden; if (!leave.hidden) { const w = leave.querySelector('.mg-way'); if (leave.firstChild !== w) leave.prepend(w); leave.querySelector('.mg-stay').focus(); } });
  leave.querySelector('.mg-stay').addEventListener('click', () => { leave.hidden = true; box.focus(); });
  leave.querySelector('.mg-go').addEventListener('click', exit);
  document.addEventListener('mousedown', e => { if (!leave.hidden && !leave.contains(e.target) && !e.target.closest('.mg-gear,.modal,dialog,.toast,#rp-box,#toast')) leave.hidden = true; }, true);          // Tab stays inside on purpose: it is a window, not a list

  // keys: in Magic only typing, editing keys and the two exit keys work; developer shortcuts are swallowed before app.js sees them
  window.addEventListener('keydown', e => {
    if (!isOn()) return;
    const k = (e.key || '').toLowerCase();
    if (e.key === 'Escape' && !leave.hidden) { leave.hidden = true; e.stopImmediatePropagation(); return; }
    if (!(e.ctrlKey || e.metaKey || e.altKey)) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && !e.altKey && (k === 'm' || k === 'a')) { e.preventDefault(); e.stopImmediatePropagation(); exit(); return; }
    if ((e.ctrlKey || e.metaKey) && !e.altKey && (/^[acvxzy]$/.test(k) || ['arrowleft', 'arrowright', 'arrowup', 'arrowdown', 'backspace', 'delete', 'home', 'end'].includes(k))) return;
    if (['control', 'shift', 'alt', 'meta'].includes(k)) return;
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);
  document.addEventListener('keydown', e => {
    if (!isOn() && e.ctrlKey && e.shiftKey && !e.altKey && (e.key || '').toLowerCase() === 'm') { e.preventDefault(); enter(); }
  });
  window.KSMagic = { enter, exit, say, get on() { return isOn(); }, _offer: p => { const i = qa('#messages .msg.assistant').length - 1; (app() && app().busy ? early : offer)(p, i * 1000 + 1); }, _route: routeJob, _remember: remember };  // _route/_remember: used by the never-again tests

  // a folder means nothing here: the thing itself is on the screen, with its buttons
  const noPath = t => {
    const P = '[A-Za-z]:\\\\[^\\n*`"<>|]*?(?:\\.(?:png|jpe?g|webp|gif|mp4|webm|wav|mp3|flac|html?|glb|stl|3mf|pdf|txt|md|py|json|blend|exe)\\b|(?=[\\n*`"<>|]|$))';
    return t.replace(new RegExp('(^|\\n)[^\\n]{0,40}\\b(?:saved|file|find it)\\b[^\\n:]{0,30}:\\s*[*`"]*' + P + '[*`"]*\\.?[ \\t]*(?=\\n|$)', 'gi'), '$1')
      .replace(new RegExp('\\b(in|at|to|under|from)\\s+[*`"]*' + P + '[*`"]*', 'g'), 'in the app')
      .replace(new RegExp('\\s*:\\s*[*`"]*' + P + '[*`"]*\\.?', 'g'), '.').replace(new RegExp('[*`"]*\\b' + P + '[*`"]*', 'g'), '').replace(/\n{3,}/g, '\n\n');
  };
  if (typeof md === 'function') { const md0 = md; md = t => md0(isOn() ? noPath(String(t || '')) : t); }

  const forced = new URLSearchParams(location.search).get('look');
  if (forced === 'magic' || (forced !== 'dev' && localStorage.getItem(LOOK) === 'magic')) enter();
  else if (forced === 'dev') localStorage.setItem(LOOK, 'dev');
})();
