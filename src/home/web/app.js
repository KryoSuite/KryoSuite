// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoSuite front end. Plain JS, no internet, talks to the local KryoSuite server only.
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const api = async (path, body, method) => {
  const r = await fetch(path, body === undefined && !method ? {} : { method: method || 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.error || r.statusText), { data: j });
  return j;
};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
// a fault of the program in its own language says nothing to a person: a plain sentence instead, the exact words stay in the log
const ksPlain = t => { const s = String(t ?? ''); if (!/Cannot (read|set|access) |is not (a function|a constructor|defined|iterable)|(undefined|null) \(|Unexpected (token|end)|\b(Type|Reference|Syntax|Range)Error\b/.test(s)) return s; console.error(s); return 'That didn\u2019t work. Please try it once more.'; };
window.ksPlain = ksPlain;
const toast = (t, ms = 2500) => { const e = $('#toast'); t = ksPlain(t); if (window.KSProblems && KSProblems.toast(t)) return; e.textContent = t; e.classList.add('on'); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove('on'), ms); };
window.ksToast = toast;
const fileUrl = p => '/api/file?path=' + encodeURIComponent(p);

addEventListener('unhandledrejection', e => { const m = String((e.reason && e.reason.message) || e.reason || ''); if (m && !window.KSProblems && typeof toast === 'function' && $('#toast')) toast('That did not work: ' + m, 6000); });
let S = { state: null, chat: null, chats: [], attachments: [], busy: false, level: 'normal', gal: 'images', ctx: 0 };

// ---------- markdown (small, safe) ----------
function md(src) {
  if (!src) return '';
  const blocks = []; let s = String(src);
  s = s.replace(/```(\w*)\n?([\s\S]*?)```/g, (m, lang, code) => { blocks.push(`<pre><button class="cp tiny">Copy</button><code data-lang="${esc(lang)}">${esc(code.replace(/\n$/, ''))}</code></pre>`); return `\u0000${blocks.length - 1}\u0000`; });
  s = esc(s);
  s = s.replace(/`([^`\n]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<i>$2</i>')
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank">$1</a>')
    .replace(/\[([^\]]+)\]\(#label-([a-z0-9-]*)\)/g, '<a href="#" data-label="$2">$1</a>').replace(/\[([^\]]+)\]\(#open-tune\)/g, '<a href="#" data-open-tune>$1</a>');
  const lines = s.split('\n'); let out = '', list = null, table = [], num = {};
  const deep = i => i > 1 ? ' style="margin-left:1.4em"' : '';
  const flushTable = () => { if (!table.length) return; const rows = table.filter(r => !/^\|?\s*:?-{2,}/.test(r)); out += '<table>' + rows.map((r, i) => '<tr>' + r.replace(/^\||\|$/g, '').split('|').map(c => i ? `<td>${c.trim()}</td>` : `<th>${c.trim()}</th>`).join('') + '</tr>').join('') + '</table>'; table = []; };
  for (const l of lines) {
    if (/^\s*\|.*\|\s*$/.test(l)) { table.push(l.trim()); continue; } else flushTable();
    let m;
    if ((m = l.match(/^(#{1,4})\s+(.*)/))) { num = {}; if (list) { out += `</${list}>`; list = null; } out += `<h${m[1].length + 1}>${m[2]}</h${m[1].length + 1}>`; continue; }
    if (/^\S/.test(l) && !/^([-*]|\d+[.)])\s/.test(l)) num = {};
    if ((m = l.match(/^(\s*)[-*]\s+(.*)/))) { if (list !== 'ul') { if (list) out += `</${list}>`; out += '<ul>'; list = 'ul'; } out += `<li${deep(m[1].length)}>${m[2]}</li>`; continue; }
    if ((m = l.match(/^(\s*)(\d+)[.)]\s+(.*)/))) {
      const i = m[1].length, n = +m[2] === 1 && num[i] ? num[i] + 1 : +m[2]; Object.keys(num).forEach(k => { if (+k > i) delete num[k]; }); num[i] = n;
      if (list !== 'ol') { if (list) out += `</${list}>`; out += '<ol>'; list = 'ol'; } out += `<li value="${n}"${deep(i)}>${m[3]}</li>`; continue;
    }
    if (list) { out += `</${list}>`; list = null; }
    out += l.trim() ? `<p>${l}</p>` : '';
  }
  flushTable(); if (list) out += `</${list}>`;
  out = out.replace(/([A-Za-z]:\\+(?:[^\s"'<>|*?:\\]+(?: [^\s"'<>|*?:\\]+)*\\+)*[^\s"'<>|*?:\\]+\.(?:png|jpe?g|webp|gif|mp4|webm|wav|mp3|html|md|txt))/g, '<a href="#" class="path" data-path="$1">$1</a>');
  return out.replace(/\u0000(\d+)\u0000/g, (m, i) => blocks[+i]);
}

// ---------- boot ----------
async function fillHarnesses() {
  try {
    const r = await api('/api/harnesses'); S.harnesses = r.harnesses || [];
    const opts = S.harnesses.map(h => `<option value="${esc(h.id)}">${esc(h.id === 'direct' ? 'KryoSuite agent' : h.label + ' harness')}</option>`).join('');
    if (opts) { const sel = $('#harness'); const v = sel.value; sel.innerHTML = opts; if ([...sel.options].some(o => o.value === v)) sel.value = v; if (S.harnesses.length === 1) sel.title = 'Harness: the program around the model that opens files, runs programs and brings back results. This PC has one. Claude Code and OpenCode appear here when they are installed.'; }
  } catch (e) { /* keep the built-in list */ }
}
function harnessOptions() { return (S.harnesses && S.harnesses.length ? S.harnesses : [{ id: 'direct' }, { id: 'claude', label: 'Claude Code' }, { id: 'opencode', label: 'OpenCode' }].filter(h => !(window.KS_OFF || []).includes(h.id))).map(h => `<option value="${esc(h.id)}">${esc(h.id === 'direct' ? 'KryoSuite agent' : h.label + ' harness')}</option>`).join(''); }
// On a slow PC the first answer can take a while. Until it is there the page says so, asks again by itself, and keeps the last click: it is done as soon as it can be
const LATE = { free: '#exit-btn,.mg-exit,.mg-leave,#kill-btn,#theme-btn,#up-line,#up-bad,.up-set,.modal,#ks-gone', last: null, line: null };
LATE.show = t => { if (!t) { if (LATE.line) LATE.line.remove(); LATE.line = null; return; } if (!LATE.line) { LATE.line = document.createElement('div'); LATE.line.id = 'ks-starting'; LATE.line.setAttribute('role', 'status'); LATE.line.style.cssText = 'position:fixed;left:50%;bottom:140px;transform:translateX(-50%);z-index:9998;max-width:calc(100vw - 24px);box-sizing:border-box;padding:9px 16px;border-radius:14px;background:var(--panel,#23262d);color:var(--fg,#e8e8e8);border:1px solid var(--line,#3a3f4a);font-size:14px;pointer-events:none'; LATE.line.style.setProperty('display', 'block', 'important'); document.body.append(LATE.line); } if (LATE.line.textContent !== t) LATE.line.textContent = t; };
LATE.hold = e => {
  if (S.state || !e.target.closest) return; const b = e.type === 'click' ? e.target.closest('button,a,summary,[role=button]') : e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.target.closest('textarea,input'); if (!b || b.closest(LATE.free)) return;
  e.preventDefault(); e.stopImmediatePropagation(); LATE.last = [b, e.type]; LATE.show('Still starting. Your click is kept and done in a moment.');
};
document.addEventListener('click', LATE.hold, true); document.addEventListener('keydown', LATE.hold, true);
LATE.first = async () => { for (let n = 1; ; n++) { try { const s = await api('/api/state'); if (s && s.settings && s.models) return s; } catch (e) { console.error('first answer: ' + e.message); } await new Promise(r => setTimeout(r, Math.min(5000, 500 * n))); } };
LATE.begin = async () => {
  const t0 = Date.now(), tell = setInterval(() => { if (!S.state && Date.now() - t0 > 1500 && !LATE.last) LATE.show('Still starting. You don\u2019t need to do anything.'); if (!S.state && Date.now() - t0 > 60000) LATE.show('Still starting. This takes longer than it should. KryoSuite keeps trying by itself.'); }, 500);
  for (let n = 1; ; n++) { try { await boot(); break; } catch (e) { console.error('start of the page: ' + e.message); S.state = null; await new Promise(r => setTimeout(r, Math.min(5000, 500 * n))); } }
  if (Date.now() - t0 > 10000 && window.KSProblems) KSProblems.note('The page was ready after ' + Math.round((Date.now() - t0) / 1000) + ' seconds.' + (LATE.last ? ' Something was clicked before that.' : ''), { code: 'waited too long', part: 'page', step: 'start', solved: true, at: [] });
  clearInterval(tell); LATE.show(''); document.removeEventListener('click', LATE.hold, true); document.removeEventListener('keydown', LATE.hold, true);
  const l = LATE.last; LATE.last = null; if (l && l[0].isConnected) { if (l[1] === 'click') l[0].click(); else l[0].dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true, cancelable: true })); }
};
async function boot() {
  S.state = S.state || await LATE.first();
  const st = S.state.settings;
  document.body.classList.remove('light', 'dark'); document.body.classList.add(st.theme === 'light' ? 'light' : 'dark');  // keep other body classes (nosidebar etc.)
  fillModels();
  await fillHarnesses();  /* 23 Dec 2026 layer-agnostic: harness list comes from the server */
  $('#harness').value = st.default_harness; setThink(st.thinking);
  renderProjects();
  await refreshChats();
  const last = localStorage.getItem('lastChat');
  if (last && S.chats.find(c => c.id === last)) await openChat(last); else newChat(true);
  pollStatus(); setInterval(() => { if (!document.hidden || Date.now() - ((S.lastStatus || {})._at || 0) > 9000) pollStatus(); }, 2000); liveEvents();  // window out of sight: every 10 s is enough
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { pollStatus(); loadBoard(true); } });
  let day = new Date().toDateString(); setInterval(() => { const d = new Date().toDateString(); if (d !== day) { day = d; renderChats(); } }, 60000);
  if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission();
}
function toolTag(id) { const r = (S.state.toolcheck || {})[id]; return r && r.of ? `  · PC/browser ${r.correct}/${r.of}` : ''; }
function modelName(id) { return ((S.state && S.state.models.find(m => m.id === id)) || {}).label || id; }
// the thinking levels of the chosen model, no others. data-want = what the chat has saved; on another model it can be a level that one doesn't have: then the nearest is shown, and it says so
function setThink(want) {
  const t = $('#thinking'), m = ((S.state || {}).models || []).find(x => x.id === $('#model').value), k = m && m.think; if (want) t.dataset.want = want; want = t.dataset.want || 'high'; if (!k) { t.value = want; return ''; }
  const list = k.offers, key = JSON.stringify(list), at = list.length ? (k.map[want] || list[list.length - 1].id) : '';
  if (t.dataset.list !== key) { t.dataset.list = key; t.innerHTML = list.length ? list.map(o => `<option value="${esc(o.id)}">Think: ${esc(o.word)}</option>`).join('') : '<option value="">Think: fixed</option>'; }
  t.disabled = !list.length; t.value = at; const o = list.find(x => x.id === at), other = at !== want && !(want === 'xhigh' && at === list[list.length - 1].id) && o;
  t.title = !list.length ? 'This model decides itself how long it thinks. There is nothing to set.' : 'How hard the model thinks. More takes longer and helps with hard questions.' + (list.length === 2 && list[1].word === 'on' ? ' This model only knows on and off.' : ' These are the levels this model has.') + (other ? ` This chat is set to \u201c${want === 'extra' ? 'extra high' : want}\u201d, which this model doesn\u2019t have: it uses \u201c${o.word}\u201d.` : '');
  return other ? `This model has no thinking level \u201c${want === 'extra' ? 'extra high' : want}\u201d. It uses \u201c${o.word}\u201d.` : '';
}
function fillModels() {
  const sel = $('#model'); const cur = sel.value;
  const fam = m => (m.family || {}).title || 'Other models', groups = [...new Set(S.state.models.map(fam))].sort((a, b) => (a === 'Other models') - (b === 'Other models'));          // by family, as in the open list
  sel.innerHTML = groups.map(g => `<optgroup label="${esc(g)}">` + S.state.models.filter(m => fam(m) === g).map(m =>
    `<option value="${esc(m.id)}" title="${esc((m.about || '') + (m.speed ? (m.speed_setup ? ' | Speed ' + m.speed + ' tok/s: measured by the setup on this PC.' : m.speed_measured ? ' | Speed ' + m.speed + ' tok/s: measured from your real answers on this PC (the slower quarter, so it usually beats this).' : ' | Speed ' + m.speed + ' tok/s: estimate until you have used it a few times.') : ''))}">${esc((m.label || m.id) + (m.preset ? ' \u00b7 ' + m.preset : ''))}</option>`).join('') + '</optgroup>').join('');
  if (!S.state.models.length) sel.innerHTML = '<option value="">No model yet</option>';      // an empty field explains nothing
  const has = id => id && S.state.models.some(m => m.id === id), first = (S.state.models[0] || {}).id;
  sel.value = [cur, S.chat && S.chat.model, S.state.settings.default_model].find(has) || first || ''; setThink();
}
// a model was added, archived, brought back, renamed or measured: every open page shows it at once, an open list stays as it is
function modelsChanged(d) { if (!S.state || !d || !d.models) return; const v = $('#model').value; S.state.models = d.models; S.state.archived = d.archived || []; S.state.held = d.held || []; fillModels(); if (v && $('#model').value !== v) toast('That model isn\u2019t here any more. This chat now uses ' + modelName($('#model').value) + '.', 7000); if (window.ksModels) ksModels.fresh(); }

// Per-card state on the memory bars: Working (pulsing) / Ready, waiting (calm) / Empty. Small hysteresis so it doesn't flicker.
const CARD = {};
function cardState(s, g) {
  const idx = String(g.index), c = CARD[idx] || (CARD[idx] = { working: false, calm: 0 });
  const label = id => ((S.state && S.state.models.find(x => x.id === id)) || {}).label || id;
  const short = id => label(id).split(' - ')[0].split(' (')[0];
  const here = (s.models || []).filter(m => (m.cards || ['0']).includes(idx));
  const running = (s.jobs || []).filter(j => j.state === 'running' || j.status === 'running');
  const pictureJob = running.find(j => /video|picture|image/.test(j.kind || '') || /^tool-/.test(j.id || '')) || running.find(j => !/^ext-/.test(j.id || ''));      // 0.2.24: every job of ours, also 3D and songs
  const asks = s.reply_streaming && !s.generating && !running.length && (s.waiting_approval || []).length, writes = s.reply_streaming && !asks;      // the same rule as the line at the top
  if (writes || running.length) CARD.ours = Date.now();
  const justUs = Date.now() - (CARD.ours || 0) < 8000;       // our own work has just ended: the card needs a moment to calm down, that is no other program
  const busyNow = (+g.util || 0) >= 20 || (writes && here.length) || (idx === mainCard() && pictureJob);
  if (busyNow) { c.working = true; c.calm = 0; } else if (c.working && (+g.util || 0) < 10 && ++c.calm >= 2) c.working = false;
  const why = here.map(m => m.where).filter(Boolean).join(' '), whole = here.map(m => short(m.id)).join(', '), partOf = m => (m.cards || []).length > 1 ? 'part of ' : '';
  const name = here.length ? here.map(m => partOf(m) + short(m.id)).join(', ') : (g.used > 2048 ? 'other program' : '');
  if (here.some(m => m.status === 'loading')) return { cls: 'gs-work', text: 'Loading: ' + name, hover: 'Putting ' + name + ' into this card.' };
  if (asks && here.length) return { cls: 'gs-ready', text: 'Waiting for your OK: ' + whole, hover: whole + ' goes on as soon as you have answered.' };
  if (c.working && !writes && !pictureJob && (justUs || (+g.util || 0) < 10)) { if ((+g.util || 0) < 10) c.working = false; }
  else if (c.working) {
    const what = writes && here.length ? whole + ' writing a reply' : (idx === mainCard() && pictureJob ? (pictureJob.title || 'a job') : 'another program (not KryoSuite)');
    return { cls: (writes || pictureJob) ? 'gs-work' : 'gs-ready', text: (writes || pictureJob) ? 'Working: ' + what : 'In use by another app (Discord, game, video) - KryoSuite resting', hover: writes || pictureJob ? 'WORKING: this card is busy making something for KryoSuite right now.' : 'BUSY: something outside KryoSuite (a game, video, browser...) is using this card right now. KryoSuite itself is resting.' };
  }
  if (name) return { cls: 'gs-ready', text: 'Ready: ' + name + ' loaded, waiting', hover: 'READY, WAITING: ' + name + ' sits in this card\'s memory so it answers fast. ' + (why ? why + ' ' : '') + 'It is NOT doing any work. Jobs tab > Unload frees the memory.' };
  return { cls: 'gs-empty', text: 'Empty', hover: 'EMPTY: nothing in this card. Free for games or anything else.' };
}
// ---------- status header ----------
// Card names come from the server (home\hardware.py: detected cards + models.ini); nothing about one PC is written here.
const hwInfo = () => ((S.lastStatus || {}).hardware || (S.state || {}).hardware || {});
const cardShort = g => (hwInfo().names || {})[g.index] || String(g.name || '').replace(/NVIDIA |GeForce |RTX |GTX | SUPER| Laptop GPU/g, '').trim() || 'GPU' + g.index;
const cardNames = () => hwInfo().names || Object.fromEntries(((S.lastStatus || {}).gpus || []).map(g => [g.index, cardShort(g)]));
const mainCard = () => hwInfo().main || '0';
// One plain line so "memory full" is never mistaken for "working".
function plainStatus(s) {
  const label = id => ((S.state && S.state.models.find(x => x.id === id)) || {}).label || id;
  const running = (s.jobs || []).filter(j => j.state === 'running' || j.status === 'running');
  const work = Math.max(0, ...(s.gpus || []).map(g => +g.util || 0));
  const parked = (s.models || []).map(m => label(m.id) + (m.status === 'loading' ? ' (loading)' : '')).join(', ');
  const mem = (s.gpus || []).filter(g => g.used > 2048).map(g => cardShort(g) + ' ' + KSSize.saidMb(g.used)).join(', ');
  if (s.reply_streaming && !s.generating && !running.length && (s.waiting_approval || []).length) return '<b class="ps-work">\u25CF Waiting for your OK</b>';
  if (s.reply_streaming || running.length) {
    const j = running.find(x => x.progress) || running.find(x => !/^ext-/.test(x.id || '')) || running[running.length - 1];
    const what = s.reply_streaming && !j ? 'writing a reply' : esc((j.title || j.tool || 'a job').split('__').pop()) + (j.progress ? ', ' + Math.round(j.progress * 100) + '%' : '') + (j.stage && /left$|part|longer than usual|so far$|^waiting/.test(j.stage) ? ' (' + esc(j.stage) + ')' : '');
    return `<b class="ps-work">\u25CF Working:</b> ${what}${running.length > 1 ? ' +' + (running.length - 1) + ' more' : ''} <span class="ps-dim">- cards ${work}% busy</span>`;
  }
  if ((s.models || []).some(m => m.status === 'loading')) return `<b class="ps-work">\u25CF</b> ${esc((window.ksLoading && ksLoading(s)) || 'Getting ' + parked.replace(/ \(loading\)/g, '') + ' ready')}`;
  return `<b class="ps-idle">\u25CB Resting:</b> nothing working` + (parked ? ` <span class="ps-dim">- ${esc(parked)} loaded and ready${mem ? ' (' + mem + ' reserved)' : ''}</span>` : ' <span class="ps-dim">- cards free</span>');
}
// One bar for a card and for normal memory: the same look everywhere
const meter = (cls, tip, long, name, used, total, text) => { const p = Math.round(100 * used / total); return `<span class="gpu ${cls}" title="${tip}"><b${long ? ' class="long"' : ''}>${esc(name)}</b><span class="gbar"><i style="width:${p}%;background:${p > 92 ? 'var(--bad)' : p > 80 ? 'var(--warn)' : 'var(--acc)'}"></i></span>${KSSize.num(used)}/${KSSize.whole(total)}<span class="gst">${esc(text)}</span></span>`; };
const ramText = r => r.mostly ? 'Mostly: ' + r.mostly : KSSize.saidMb(r.total - r.used) + ' free';
async function pollStatus() {
  try {
    const asked = Date.now(), s = await api('/api/status'); s._at = Date.now(); s._asked = asked; S.lastStatus = s; if (window.ksAhead) ksAhead(s);  // turnLine reads this to tell 'swapping models' from 'stuck'
    const w = s.watchdog_last; if (w && w.time) { if (S.wdSeen === undefined) S.wdSeen = w.time; else if (w.time > S.wdSeen) { S.wdSeen = w.time; toast('\uD83D\uDEE0 ' + w.text, 8000); } }
    { const h = plainStatus(s); if (h !== S._ps) { S._ps = h; $('#plain-status').innerHTML = h; } }  // only touch the page when something changed
    $('#stats').innerHTML = s.gpus.map(g => { const cs = cardState(s, g); return meter(cs.cls, `${esc(g.name)}&#10;${esc(cs.hover)}&#10;Bar + GB = memory this card is holding. Working right now: ${g.util}%.`, /^[A-Z]/.test(cardShort(g)), cardShort(g), g.used, g.total, cs.text); }).join('') +
      (s.ram ? meter('ram', `Normal memory (RAM) of this PC&#10;Bar + GB = in use by everything that runs here. Free: ${KSSize.saidMb(s.ram.total - s.ram.used)}.&#10;A model that is too big for the graphics card keeps the rest of itself here.`, false, 'RAM', s.ram.used, s.ram.total, ramText(s.ram)) : '') +
      `<span class="speed" title="Now = the average since this part of the answer began. Last = the last finished part. Tokens per second, higher is faster. With a drafter, code and lists usually run faster than talk.${s.speed && s.speed.read_tps ? '&#10;Writing: ' + s.speed.write_tps + ' tok/s, reading your message: ' + s.speed.read_tps + ' tok/s' : ''}">${speedWords(s.speed)}</span>`; { const n = (s.speed || {}).now, e = $('#speed-text'); if (!e.title) e.title = 'Now = the average since this part of the answer began. Last = the last finished part. Tokens per second, higher is faster. With a drafter, code and lists usually run faster than talk.'; if (n && S.chat && n.chat === S.chat.id) e.textContent = speedWords(s.speed); else if (/^Now/.test(e.textContent) || !e.textContent) e.textContent = speedWords({ ...s.speed, now: null }).replace('Last: -', ''); }
    $('#plain-status').title = $('#plain-status').textContent;
    renderHealth(s.health);
    $('#mode-now').textContent = 'Priority: ' + (PRIO[s.mode] || 'nothing loaded'); if (window.ksModes) ksModes(s.modes); else if (window.ksGame) ksGame(!!s.playing);
    $$('.modes button').forEach(b => b.classList.toggle('on', b.dataset.mode === s.mode));
    renderJobs(s.jobs); if (window.KSLoads) KSLoads.draw(s.loads || []); { const w = [...(s.waiting_approval || []), ...(s.later_chats || [])].join(); if (w !== (S.asks || '')) { S.asks = w; renderChats(); } }
    if (s.writing) watchWriting(s.writing, asked);
  } catch (e) { $('#stats').textContent = 'One moment, getting ready\u2026'; }
}
let seenJobs = {}, jobSince = {};
function putHTML(box, html) {
  if (box._h === html) { box._later = null; return; }
  if (box.querySelector(':active')) { if (!box._later) setTimeout(() => { const h = box._later; box._later = null; if (h) putHTML(box, h); }, 200); box._later = html; return; }        // a button in it is being pressed right now
  const a = document.activeElement, k = box.contains(a) ? [...a.attributes].find(x => x.name === 'id' || x.name.startsWith('data-')) : null;
  box._h = html; box.innerHTML = html;
  if (k) { const b = [...box.querySelectorAll('[' + k.name + ']')].find(x => x.getAttribute(k.name) === k.value); if (b) b.focus({ preventScroll: true }); }
}
function renderJobs(jobs) {
  if (!document.hidden && $('#tab-jobs').classList.contains('on')) api('/api/parked', {}).then(r => { const el = $('#parked'); if (!el) return; putHTML(el, r.parked.length ? r.parked.map(m => `Ready on the graphics card: <b>${esc(modelName(m.id))}</b> (${esc(m.cards || '?')})`).join('<br>') + ' <button class="tiny" id="unload-btn">Unload</button>' : ''); }).catch(() => { });
  if (!$('#parked')) $('#jobs').insertAdjacentHTML('beforebegin', '<div id="parked" class="dim"></div><button class="tiny" id="pause-tests" title="Stops what KryoSuite does by itself in the background, for one hour, so the PC is free. Your chats go on.">Pause background tests</button>');
  putHTML($('#jobs'), jobs.length ? jobs.map(j => `<div class="job"><span>${esc((j.title || j.tool || '').split('__').pop())}${j.owner && j.owner !== 'kryosuite' ? ' <i>(' + esc(j.owner) + ')</i>' : ''}${j.stage ? ' - ' + esc(j.stage) : ''}${j.progress ? ' <span class="gbar" style="display:inline-block;vertical-align:middle"><i style="width:' + Math.round(j.progress * 100) + '%"></i></span> ' + Math.round(j.progress * 100) + '%' : ''}</span><span>${j.state === 'running' ? '<i class="spin"></i> ' + KSTime.said(Date.now() / 1000 - j.started) : j.state}${j.state === 'running' ? `<button class="jcancel" data-jcancel="${esc(j.id)}" ${(j.owner && j.owner !== 'kryosuite' && !j.abort_url && !j.chat) ? 'disabled title="' + esc(j.owner) + ' has not given a way to stop this job yet"' : 'title="Stop this job"'}>Cancel</button>` : ''}</span></div>`).join('') : '<div class="empty">No background jobs.</div>');
  for (const j of jobs) { if (seenJobs[j.id] === 'running' && j.state !== 'running' && !writing.size && Date.now() - (jobSince[j.id] || Date.now()) >= LONG) winNote((/^(done|finished|ok)$/.test(j.state) ? 'Finished: ' : j.state + ': ') + (j.title || j.tool || 'a job').split('__').pop(), 'ks-job-' + j.id); if (j.state === 'running') jobSince[j.id] = jobSince[j.id] || Date.now(); seenJobs[j.id] = j.state; }
}

// ---------- live bus: tasks, background approvals, "open this" requests ----------
// fix: ONE shared live connection per page. Browsers allow only 6 connections to a server; every extra
// always-open stream starved normal requests (gallery, status, graphics-card list looked broken or empty).
function ksEvents() { if (!window.__ksES || window.__ksES.readyState === 2) { const es = window.__ksES = new EventSource('/api/events'), add = es.addEventListener.bind(es); es.addEventListener = (t, f, o) => add(t, e => { if (window.ksTurn) ksTurn(); return f(e); }, o); } return window.__ksES; }
function liveEvents() {
  const es = ksEvents();
  const on = (t, f) => es.addEventListener(t, e => { try { f(JSON.parse(e.data)); } catch { } });
  // nobody sees the window (minimised, covered, screen locked): everything that only looks nice rests. Work, notices and sounds go on. Only in KryoSuite's own window: a browser knows it by itself
  const unseen = v => { if (!!window.KSUnseen === v) return; window.KSUnseen = v; document.documentElement.classList.toggle('ks-unseen', v); document.dispatchEvent(new CustomEvent('ks-seen')); };
  on('seen', ev => { if (window.chrome && window.chrome.webview) unseen(!ev.data.on); });
  for (const n of ['focus', 'pointermove', 'pointerdown', 'keydown']) window.addEventListener(n, () => unseen(false), { passive: true, capture: true });
  on('open_view', ev => {
    const d = ev.data; toast(`${d.from || 'Another program'} sent you a ${d.view} - click to open`, 6000);
    const t = $('#toast'); t.style.pointerEvents = 'auto'; t.onclick = () => { t.style.pointerEvents = 'none'; if (d.view === 'chat') openChat(d.id); else if (d.view === 'job') openTab('jobs'); else KSP.open(d.id); };
  });
  on('approval', ev => {
    if (ev.chat) chatNote(ev.chat, true);
    if (S.busy && !S.reattached && S.chat && ev.chat === S.chat.id) return; // already shown in the streaming reply
    if (S.chat && ev.chat === S.chat.id) { const el = [...$$('.msg.assistant')].pop() || addAssistant(); approvalCard(el, ev.data); }
    else if (document.body.classList.contains('magic')) { toast('Another job needs your OK. Opening it.', 5000); openChat(ev.chat); }
    else {
      toast('\u201C' + ((S.chats.find(c => c.id === ev.chat) || {}).title || 'Another chat') + '\u201D needs your OK. Click here to see it.', 15000);
      const t = $('#toast'); t.style.pointerEvents = 'auto'; t.onclick = () => { t.style.pointerEvents = 'none'; t.onclick = null; openChat(ev.chat); };
    }
  });
  on('error', ev => { if (ev.chat) wrongAt[ev.chat] = Date.now(); });
  on('approval_done', ev => { const d = ev.data || {}; approvalOver(d.id, d.ok, d.by); });
  on('locate', ev => locate(ev.data));
  on('tune_soon', ev => { if (window.KSTune) KSTune.soon(ev.data || {}); });
  on('notice', ev => { const d = ev.data; if (d && d.toast && d.text) toast(d.text, 7000); if (d && d.keep && window.KSMagic && KSMagic.on) KSMagic.say(d.text, 15000); });
  on('models', ev => modelsChanged(ev.data));
  on('board', () => loadBoard(true));  // Status board changed
  on('chat_created', () => refreshChats());
  on('projects', () => api('/api/state').then(s => {      // made, renamed or deleted, perhaps in another window
    S.state.projects = s.projects || {}; if (S.filterProject && !(S.filterProject in S.state.projects)) S.filterProject = null; renderProjects(); refreshChats();
  }).catch(() => { }));
  on('done', ev => {
    if (ev.chat) chatOver(ev.chat, !!(ev.data && ev.data.stopped), !!(ev.data && (ev.data.error || ev.data.unfinished)));
    if (!S.busy || !S.chat || ev.chat !== S.chat.id) refreshChats();
    if (ev.chat in S.left) { const q = [S.left[ev.chat], ...((ev.data && ev.data.leftover) || [])].filter(Boolean).join('\n'); delete S.left[ev.chat]; if (q) sendThere(ev.chat, q); }
  });
  on('routine_done', ev => {  // a routine finished - refresh the Routines tab, say so if it is not on screen
    loadRoutines(); const d = ev.data || {};
    if (!document.hidden || !$('#tab-routines').classList.contains('on')) toast('\u23F0 Routine done: ' + (d.routine || ''), 6000);
    winNote('Finished: ' + (d.routine || 'a routine') + (d.status && d.status !== 'done' ? ' (' + d.status + ')' : ''), 'ks-routine');
  });
  on('message', ev => { if (S.chat && ev.chat === S.chat.id && !S.busy) openChat(ev.chat, 'same'); });
}

// ---------- which chat is writing, which is finished and not read yet ----------
const keptList = k => { try { const v = JSON.parse(localStorage.getItem(k)); return Array.isArray(v) ? v : []; } catch (e) { return []; } }, LONG = 20000;      // shorter answers are never worth a note
const unread = new Set(keptList('ks-unread')), writing = new Map(keptList('ks-writing')), overAt = {}, wrongAt = {}; S.unread = unread; S.writing = writing;
const inFront = () => !document.hidden && document.hasFocus();
const keepDots = () => { try { localStorage.setItem('ks-unread', JSON.stringify([...unread].slice(-200))); localStorage.setItem('ks-writing', JSON.stringify([...writing])); } catch (e) { } renderChats(); };
function markRead(id) { if (id && inFront() && unread.delete(id)) keepDots(); }
function winNote(body, tag, id) {        // a short note in Windows, only while this window isn't in front
  if (inFront() || (S.state.settings || {}).notes === false || !('Notification' in window) || Notification.permission !== 'granted') return;
  try { const n = new Notification('KryoSuite', { body, tag }); n.onclick = () => { window.focus(); if (id && !(window.KSMagic && KSMagic.on)) openChat(id); n.close(); }; } catch (e) { console.warn('[notes]', e); }
}
async function chatNote(id, waits, wrong) {
  if (inFront()) return; const c = await api('/api/chats/' + id).catch(() => null); if (!c || c.test) return;
  winNote((waits ? 'Waiting for your OK: ' : wrong ? 'Stopped before it was finished: ' : 'Finished: ') + (c.private ? 'a private chat' : c.title || 'your chat'), 'ks-' + id, id);
}
async function chatOver(id, stopped, wrong) {        // only when the program itself said that it is over
  const since = writing.get(id), took = since ? Date.now() - since : 0; wrong = wrong || !!wrongAt[id]; delete wrongAt[id]; writing.delete(id); overAt[id] = Date.now();
  if (!stopped && !(inFront() && S.chat && S.chat.id === id)) unread.add(id); keepDots();
  if (!stopped && took >= LONG && !inFront()) { await pollStatus(); chatNote(id, !wrong && (S.asks || '').includes(id), wrong); }
}
async function vanished(id) {        // not writing any more, but nobody said "done": a restart in the middle, or this window was closed. Only a complete answer counts as finished
  if (!writing.has(id)) return; const since = writing.get(id), c = await api('/api/chats/' + id).catch(() => null); if (writing.get(id) !== since || (S.lastStatus && S.lastStatus.writing || []).includes(id)) return;
  const last = c && (c.messages || []).filter(m => m.role !== 'notice').pop(); if (last && last.role === 'assistant' && last.complete) return chatOver(id, false, !!c.go_on); writing.delete(id); keepDots();
}
function watchWriting(ids, asked) {
  let changed = false; for (const id of ids) if (!writing.has(id) && !(overAt[id] > asked)) { writing.set(id, Date.now()); unread.delete(id); delete wrongAt[id]; changed = true; }
  const over = [...writing.keys()].filter(id => !ids.includes(id)); if (changed) keepDots(); over.forEach(vanished);
}
const dotOf = c => (S.asks || '').includes(c.id) ? '' : writing.has(c.id) ? '<i class="st-dot w" role="img" aria-label="Writing" title="Writing"></i>' : unread.has(c.id) ? '<i class="st-dot" role="img" aria-label="Finished, not read yet" title="Finished, not read yet"></i>' : '';
window.addEventListener('focus', () => markRead(S.chat && S.chat.id)); document.addEventListener('visibilitychange', () => markRead(S.chat && S.chat.id));
document.addEventListener('ks-gone', e => { unread.delete(e.detail); writing.delete(e.detail); overAt[e.detail] = Date.now(); keepDots(); });

// ---------- chats sidebar ----------
function refreshChats(q) { return refreshChats.p = refreshNow(q); }
async function refreshNow(q) {        // asked again meanwhile: whoever waits here gets the newer list, not none
  if (q === undefined) q = window.KSMagic && KSMagic.on ? '' : $('#search').value.trim();        // a refresh in between keeps what is being searched
  const me = refreshChats.n = (refreshChats.n || 0) + 1, r = await api('/api/chats' + (q ? '?q=' + encodeURIComponent(q) : '')); if (me !== refreshChats.n) return refreshChats.p; S.chats = r; if (!q) S.files = []; renderChats();
  if (q) { const f = await api('/api/find-files?q=' + encodeURIComponent(q)).catch(() => []); if (me === refreshChats.n && $('#search').value.trim()) { S.files = f; renderChats(); } }
}
function renderChats() {
  const proj = S.filterProject;
  // newest-used first, quiet date headings, pin/delete only on hover
  const day = 864e5, now = new Date(), today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const when = c => { if (c.pinned) return 'Pinned'; const t = (c.updated || 0) * (c.updated > 1e12 ? 1 : 1000); return t >= today ? 'Today' : t >= today - day ? 'Yesterday' : t >= today - 7 * day ? 'This week' : 'Older'; };
  const list = S.chats.filter(c => !proj || c.project === proj).slice().sort((a, b) => (b.pinned - a.pinned) || (b.updated - a.updated));
  let last = '';
  putHTML($('#chats'), (list.map(c => { const w = when(c), head = w !== last ? `<div class="chat-when">${w}</div>` : ''; last = w;
    return head + `<div class="item ${S.chat && S.chat.id === c.id ? 'on' : ''}${(S.asks || '').includes(c.id) ? ' ask' : ''}" role="button" tabindex="${c === (list.find(x => S.chat && x.id === S.chat.id) || list[0]) ? 0 : -1}" data-chat="${c.id}" draggable="true" title="${esc(c.title)}${!proj && KSP.of(c) ? '\nProject: ' + esc(c.project) : ''}">${!proj && KSP.of(c) ? KSP.dot(c.project) : ''}${dotOf(c)}<span class="t">${esc(c.title)}</span><span class="x" data-pin="${c.id}" title="${c.pinned ? 'Unpin' : 'Pin'}">${c.pinned ? '\u2605' : '\u2606'}</span><span class="x" data-move="${c.id}" title="Move to a project">\uD83D\uDCC1</span><span class="x" data-del="${c.id}" title="Delete"${going.has(c.id) ? ' data-going' : ''}>${going.has(c.id) ? '\u2026' : '\u2715'}</span></div>`; }).join('') || `<div class="empty">${$('#search').value.trim() ? (S.files || []).length ? 'No chat found.' : 'Nothing found.' : KSP.none()}</div>`) + ((S.files || []).length ? '<div class="chat-when">Files</div>' + S.files.map(f => `<div class="item fl" role="button" tabindex="0" data-openfile="${esc(f.path)}" data-path="${esc(f.path)}" title="${esc(f.path)}"><span class="t">${esc(f.path.split('\\').pop())}</span></div>`).join('') : '') + (S.gone && !$('#search').value.trim() ? '<button type="button" class="chat-gone" data-gone>Deleted chats</button>' : ''));
  KSP.label();
}
// ---------- deleting: one click, "Undo" for some seconds, later the list of deleted chats ----------
function undoBar(host, text, back) {
  const was = $('#ks-undo'); if (was) was.remove(); const d = document.createElement('div'); d.id = 'ks-undo'; d.setAttribute('role', 'status'); d.innerHTML = '<span></span><button type="button">Undo</button>'; d.firstChild.textContent = text;
  let left = 9, over = false; const t = setInterval(() => { if (!d.isConnected || !d.matches(':hover') && !d.contains(document.activeElement) && --left <= 0) { clearInterval(t); d.remove(); } }, 1000);      // it waits while the mouse is on it
  d.lastChild.onclick = () => { if (over) return; over = true; clearInterval(t); d.remove(); back(); }; host.append(d);
}
let pressed = [-99, -99]; document.addEventListener('pointerdown', e => { if (!e.target.closest('.modal.ask')) pressed = [e.clientX, e.clientY]; }, true);      // where the last press was: the second half of a double click must not answer the question
const going = new Set();      // chats whose x was pressed: more presses do nothing, and the row shows it
async function deleteChat(id, host) {        // -> true when it is gone
  if (going.has(id)) return false; going.add(id); renderChats(); try { return await deleteNow(id, host); } finally { going.delete(id); renderChats(); }
}
async function deleteNow(id, host) {
  const known = !!(S.busy && S.chat && S.chat.id === id || S.writing && S.writing.has(id)), live = known ? { busy: true } : await Promise.race([api('/api/live?chat=' + encodeURIComponent(id)).catch(() => ({})), new Promise(r => setTimeout(() => r({ late: true }), 5000))]);
  if ((live.busy || live.late) && !await askUser(live.late ? 'KryoSuite is slow to reply, so an answer may still be being written in this chat. Stop it and delete the chat?' : 'An answer is still being written in this chat. Stop it and delete the chat?', { yes: 'Delete', danger: true, calm: 600 })) return false;
  const say = t => window.KSMagic && KSMagic.on ? KSMagic.say(t, 6000) : toast(t, 6000), open = !!S.chat && S.chat.id === id;
  try { await api('/api/chats/' + id, undefined, 'DELETE'); } catch (e) { say(e.message || 'That did not work. Please try again.'); return false; }
  document.dispatchEvent(new CustomEvent('ks-gone', { detail: id })); S.chats = S.chats.filter(c => c.id !== id); renderChats(); const onWay = () => S.moving && !S.moving.same, clear = async () => { for (let i = 0; onWay() && i < 1200; i++) await new Promise(r => setTimeout(r, 50)); if (S.chat && S.chat.id === id && !onWay() && !S.chats.some(c => c.id === id)) return newChat(true); }; const late = !!onWay(), cleared = clear();
  undoBar(host || document.body, 'Chat deleted.', async () => { const n = S.opening, made = late ? null : await cleared, to = await bringBack({ id }); if (to && open && !S.busy && n === S.opening && !moving() && (S.chat.id === id || made && S.chat.id === made.id)) openChat(to); });      // only when no other chat was chosen, before or after
           // first of all: a new chat and the count can take a while
  if (!late) await cleared; refreshChats(); await countGone(); return true;
}
async function bringBack(what) {        // -> the id of the chat that is back
  try { const r = await api('/api/bring-back', what); await refreshChats(); countGone(); document.dispatchEvent(new CustomEvent('ks-back', { detail: r.id })); return r.id; } catch (e) { if (window.KSMagic && KSMagic.on) KSMagic.say(e.message, 6000); else toast(e.message, 6000); return ''; }
}
async function countGone() { const r = await api('/api/deleted').catch(() => null); if (r) { S.goneList = r; if (r.length !== S.gone) { S.gone = r.length; renderChats(); } } return r || []; }
async function deletedDialog() {
  const r = await countGone(); dialog('<h3>Deleted chats</h3>' + (r.length ? '<div class="dim">Bring one back and it is in your list again, as it was.</div>' + r.map((c, i) => `<div class="gone-it"><span class="t">${esc(c.private ? 'Private chat' : c.title)}</span><span class="dim">${new Date(c.deleted * 1000).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</span><button type="button" data-back="${i}">Bring back</button></div>`).join('') : '<div class="dim">There are none.</div>'));
  $$('#dialog-body [data-back]').forEach(b => b.onclick = async () => { b.disabled = true; if (await bringBack({ file: r[+b.dataset.back].file })) { toast('It is back in your list.'); deletedDialog(); } else b.disabled = false; });
}
setTimeout(countGone, 1500);
function notesRow() {        // the same switch on the settings page of Magic
  const m = $('#magic .th-set:not(:has(.full-ctl))'); if (!m || $('#mg-notes')) return; const r = document.createElement('div'), b = document.createElement('button'), face = () => b.setAttribute('aria-checked', String(S.state.settings.notes !== false));
  r.className = 'row'; r.innerHTML = '<span>Note in Windows<small>When a long job is finished or waits for you, and KryoSuite isn\u2019t in front</small></span>'; b.type = 'button'; b.id = 'mg-notes'; b.className = 'sw'; b.setAttribute('role', 'switch'); b.setAttribute('aria-label', 'Note in Windows');
  b.onclick = async () => { try { S.state.settings = await api('/api/settings', { notes: S.state.settings.notes === false }); } catch (e) { KSMagic.say(e.message, 6000); } face(); }; r.append(b); const h = m.querySelector('.th-hear'); h ? h.before(r) : m.append(r); face();
}
document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { notesRow(); const b = $('#mg-notes'); if (b) b.setAttribute('aria-checked', String(S.state.settings.notes !== false)); } }, true);
function bumpChat() {  // the chat you just used jumps to the top straight away
  if (!S.chat) return;
  const i = S.chats.findIndex(c => c.id === S.chat.id), now = Date.now() / 1000;
  if (i >= 0) S.chats[i].updated = now; else S.chats.unshift({ id: S.chat.id, title: S.chat.title || 'New chat', pinned: false, project: S.chat.project, updated: now });
  renderChats();
}
function renderProjects() {
  const pr = S.state.projects || {};
  $('#projects').innerHTML = `<div class="item ${!S.filterProject ? 'on' : ''}" role="button" tabindex="0" data-proj="">All chats</div>` + Object.keys(pr).map(KSP.row).join('') + KSP.hint(); KSP.label();
}
// going to another chat never stops, mixes up or loses the answer that is still being written in the one you leave.
// Something you added there waits with its own chat (S.left) and goes out there.
S.visit = 0; S.left = {}; S.inBox = {}; S.own = S.looking = null;
const theBox = () => $(document.body.classList.contains('magic') ? '#magic .mg-input' : '#input');
// every added message exactly once. KryoSuite has the list; this only shows it: what still waits stands below the answer, a draft comes into the box of its chat.
async function addedHere(id) {
  const r = await api('/api/added?chat=' + encodeURIComponent(id)).catch(() => null); if (!r || !r.words) return null; S.kill = r.kill; if (!S.chat || S.chat.id !== id || moving()) return r;
  const waits = r.words.filter(w => w.state !== 'draft'), drafts = r.words.filter(w => w.state === 'draft'), all = $$('#messages .msg.user');
  all.forEach(b => { if (b._add && drafts.some(w => w.id === b._add)) b.remove(); });
  waits.forEach(w => { if (!$$('#messages .msg.user').some(b => b._add === w.id)) { const b = addUser(w.text, (S.chat.messages || []).length, true); if (b) b._add = w.id; followEnd(); } });
  S.midPending = S.busy ? waits.length : 0; if (waits.length) S.lastMid = waits[waits.length - 1].text; turnLine();
  const mine = S.inBox[id] || (S.inBox[id] = { ids: [], t: '' }), fresh = drafts.filter(w => !mine.ids.includes(w.id)), b = theBox();
  if (mine.ids.length && !mine.ids.some(i => drafts.some(w => w.id === i))) {      // sent or thrown away in another window: this box is emptied when nobody changed it
    if (b && b.value === mine.t) { b.value = ''; b.dispatchEvent(new Event('input', { bubbles: true })); } mine.ids = []; mine.t = '';
  }
  if (fresh.length && b) {
    b.value = [b.value.trim() ? b.value : '', ...fresh.map(w => w.text)].filter(Boolean).join('\n'); mine.ids.push(...fresh.map(w => w.id)); mine.t = b.value;
    showDraft.last = { id, t: b.value, box: document.body.classList.contains('magic') ? '#magic .mg-input' : '#input' }; b.dispatchEvent(new Event('input', { bubbles: true }));
    const note = fresh.map(w => w.note).find(Boolean); if (note) tellAll(note, 6000);
  }
  return r;
}
document.addEventListener('input', e => {      // the person emptied the box: the draft is thrown away
  if (!S.chat || e.target !== theBox() || e.target.value) return; const mine = S.inBox[S.chat.id]; if (!mine || !mine.ids.length) return;
  api('/api/added', { chat_id: S.chat.id, drop: mine.ids }).catch(() => { }); mine.ids = []; mine.t = '';
});
// How is this chat now? Shows it afresh and joins the answer that is being written, if there is one. Nothing else picks an answer up meanwhile, so it is never there twice.
async function look(id) {
  if (!S.chat || S.chat.id !== id || S.own === id || S.busy && !S.reattached || moving()) return;
  const me = S.lookNo = (S.lookNo || 0) + 1; S.looking = id; if (window.ksWatch) ksWatch.off(); S.reattached = false; if (S.busy) setBusy(false);
  try { await openChat(id, 'same'); } catch { setTimeout(() => { if (me === S.lookNo) look(id); }, 1500); } finally { if (me === S.lookNo) S.looking = null; }
}
function leaveChat(id) {
  S.visit++; S.own = null; if (S.reader) { try { S.reader.cancel(); } catch { } S.reader = null; }      // KryoSuite keeps writing, only this view lets go
  if (S.chat && S.chat.id !== id) {
    if (S.queue || S.midPending) S.left[S.chat.id] = S.queue || '';
    const l = S.left[id]; delete S.left[id]; S.queue = l || null; S.midPending = 0;
    const d = showDraft.last, b = d && $(d.box); showDraft.last = null; if (d && !S.held && d.id === S.chat.id && b && b.value && (b.value === d.t || (S.inBox[d.id] || { ids: [] }).ids.length)) { S.draft[d.id] = b.value; b.value = ''; }      // a draft stays with its own chat
  }
  if (window.ksWatch) ksWatch.off(); S.reattached = false; S.turnT0 = 0; S.turnChars = 0; if (S.busy) setBusy(false);
}
async function rejoin(id) {        // an answer is still being written here: show it live again
  const r = await api('/api/live?chat=' + encodeURIComponent(id)).catch(() => ({})); if (!S.chat || S.chat.id !== id || S.busy) return;
  const end = (S.chat.messages || []).filter(m => m.role !== 'notice').pop();
  if (r.busy === false && end && !S.chat.failed && !(end.role === 'assistant' && end.complete)) { const now = await api('/api/chats/' + id).catch(() => null); if (!S.chat || S.chat.id !== id || S.busy) return; if (now && (now.failed || JSON.stringify(now.messages) !== JSON.stringify(S.chat.messages))) { S.chat = now; renderChat(); } }
  if (r.busy) { S.turnT0 = r.started ? r.started * 1000 : Date.now(); if (window.ksWatch) ksWatch.on(); }
  else if (S.queue) { const q = S.queue; S.queue = null; sendLine(id, q, { raw: true }); }
}
// the right chat. From the person's click on another chat (or New chat, or the Private tick) until it is there, S.moving is set: Enter waits (S.held) and settings wait (S.set) for the chat that was chosen.
// It could not be opened: nothing is sent, the words stay in the box, and nothing is remembered. A later click always wins; refreshing the open chat by itself is never a click.
S.moving = S.held = S.set = S.notPrivate = null; S.draft = {};
function moving() { return !!S.moving; }
const tellAll = (t, ms) => window.KSMagic && KSMagic.on ? KSMagic.say(t, ms) : toast(t, ms);
function hold(go) {      // true = this Enter doesn't send now
  const np = S.notPrivate; if (np && !S.moving && S.chat && np.id === S.chat.id && !S.chat.private) { S.notPrivate = null; tellAll(np.same ? 'This chat is not private. Press Enter again to send it here.' : 'This is still your other chat, not the private one. Press Enter again to send it here.', 9000); return true; }
  if (!S.moving) return false;
  const h = S.held = { go }; setTimeout(() => { if (S.held === h) tellAll('Opening the chat. Your message goes out as soon as it is there.', 8000); }, 400); return true;
}
async function goChat(work, o = {}) {      // o.quiet = the caller says it itself when it fails, o.fresh = a new chat, o.same = only a setting of this chat, o.priv() = a private one was wanted
  const me = S.moving = { ...o }; S.held = S.set = S.notPrivate = null; let bad = false, out;
  try { return out = await work(); } catch (e) { bad = true; if (o.quiet || o.same || !S.chat) throw e; return false; } finally {
    setTimeout(() => {      // after everything the caller still does with the new chat
      if (S.moving !== me) return; setTimeout(() => { if (S.chat && !S.moving) showDraft(); }, 50);
      if (out === false && S.held) { S.held = null; tellAll('Another chat was opened. Nothing was sent, your words are still in the box.', 9000); }
      const h = S.held, set = S.set, priv = bad && ((o.priv && o.priv()) || set && set.private); S.moving = S.held = S.set = null;
      if (bad) {
        if (S.chat) showPicks(); if (priv && S.chat && !S.chat.private) S.notPrivate = { id: S.chat.id, same: o.same };
        if (h || !o.quiet) tellAll((o.same ? 'That change was not saved.' : 'That chat could not be opened. You are still in ' + (S.chat && S.chat.title ? '\u201C' + S.chat.title + '\u201D' : 'the chat before') + '.') + (h ? ' Nothing was sent, your words are still in the box.' : ''), 9000);
        return;
      }
      if (set) { goChat(() => saveSet(set), { same: true, priv: () => set.private }).catch(() => { }); S.held = h; } else if (h) h.go();
    }, 0);
  }
}
async function saveSet(set) { const c = S.chat; await saveNow(set); if (set.private) document.dispatchEvent(new CustomEvent('ks-private')); if (S.chat && S.chat.id === c.id) { showPicks(); if (set.private && !S.chat.private) throw Error('not saved'); } }
function saveChatMeta(patch) {
  if (S.moving && ['private', 'model', 'harness', 'kind', 'thinking', 'groups'].some(k => k in patch)) {
    if (!(patch.private === false && !S.moving.same) && !(patch.groups && !S.moving.fresh && !S.moving.same)) S.set = { ...S.set, ...patch };      // an old tick taken away never makes the chosen chat less private
    return Promise.resolve();
  }
  return patch.private && S.chat ? goChat(() => saveSet(patch), { same: true, priv: () => true }).catch(() => { }) : saveNow(patch);
}
// Words that belong to a chat that isn't open: they are in its box when it is opened again, and wait there for the person's Enter
function keepDraft(id, text) { if (S.chat && S.chat.id === id && !S.moving) return showDraft(text); S.draft[id] = [S.draft[id], text].filter(Boolean).join('\n'); }
function showDraft(text) {
  const id = S.chat.id; if (text) S.draft[id] = [S.draft[id], text].filter(Boolean).join('\n'); if (!S.draft[id] || showDraft.on === id) return;
  const look = () => {      // never mixed with what is in the box now: it comes when the box is free
    const at = document.body.classList.contains('magic') ? '#magic .mg-input' : '#input', b = $(at), t = S.draft[id]; if (!t || !S.chat || S.chat.id !== id) { showDraft.on = null; return; }
    if (S.held || !b || b.value.trim() && b.value.trim() !== t.trim()) { showDraft.on = id; setTimeout(look, 300); return; }
    showDraft.on = null; delete S.draft[id]; b.value = t; showDraft.last = { id, t, box: at }; b.dispatchEvent(new Event('input', { bubbles: true }));
  }; look();
}
function showPicks() {
  $('#model').value = S.chat.model; $('#harness').value = S.chat.harness || 'direct'; $('#kind').value = S.chat.kind || 'chat'; setThink(S.chat.thinking || 'high'); ksStraight(!!S.chat.straight);
  $$('[data-group]').forEach(x => x.checked = (S.chat.groups || []).includes(x.dataset.group)); $('#private').checked = !!S.chat.private;
}
// -> the new chat, or false when a later click won
function newChat(silent, full, quiet) { const p = $('#private').checked; return goChat(() => newChatNow(silent, full), { quiet: !!(quiet || full), fresh: true, priv: () => p }); }
async function newChatNow(silent, full) {
  const nth = S.opening = (S.opening || 0) + 1;
  const groups = $$('[data-group]').filter(x => x.checked).map(x => x.dataset.group);
  const made = await api('/api/chats', { model: $('#model').value, harness: $('#harness').value, kind: $('#kind').value, thinking: $('#thinking').dataset.auto ? S.state.settings.thinking : $('#thinking').dataset.want || $('#thinking').value, groups, project: (full && S.chat && S.chat.project) || KSP.target(), private: $('#private').checked, plain: document.body.classList.contains('magic'), handsoff: document.body.classList.contains('magic'), full: full || undefined });
  if (nth !== S.opening) return false; leaveChat(made.id); S.chat = made; KSP.label(); $('#private').checked = !!made.private;
  localStorage.setItem('lastChat', S.chat.id); renderChat(); if (!silent) $('#input').focus(); refreshChats(); return made;
}
// how: 'same' = only look at the open chat afresh, which is no click; 'quiet' = the caller says it when it fails. -> false when another chat was chosen
async function openChat(id, how) {
  if (how === 'same') return moving() && !S.moving.same || !S.chat || S.chat.id !== id ? false : openNow(id, true);
  if (S.busy && S.chat && S.chat.id === id && S.drawn === id) {        // it is on the screen already
    if (S.moving && !S.moving.same) { S.opening = (S.opening || 0) + 1; S.moving = S.held = S.set = null; showPicks(); } return;
  }
  return goChat(() => openNow(id), { id, quiet: !!how, priv: () => (S.chats.find(c => c.id === id) || {}).private });
}
async function openNow(id, same) {
  const nth = S.opening = (S.opening || 0) + (same ? 0 : 1), look = S.look = (S.look || 0) + 1, got = await api('/api/chats/' + id); if (nth !== S.opening || same && (S.busy || S.moving && !S.moving.same)) return false;        // a later click wins
  if (same && look !== S.look) return;      // a newer look is on its way
  leaveChat(id); S.chat = got; KSP.shown(got); localStorage.setItem('lastChat', id); markRead(id);
  showPicks(); renderChat(); renderChats(); setTimeout(() => { if (S.chat === got) showDraft(); }, 50); await rejoin(id); if (S.chat && S.chat.id === id) addedHere(id); openApprovals();
}
const saveNow = patch => { const c0 = S.chat; return c0 && (S.saving = (S.saving || Promise.resolve()).then(() => api('/api/chats/' + c0.id, Object.assign({ _chat: S.chat && S.chat.id === c0.id ? S.chat : c0 }, patch))).then(c => { if (S.chat && S.chat.id === c.id) S.chat = c; }).catch(e => toast('That change was not saved: ' + e.message, 6000))); };      // one after another - two quick clicks on switches used to race, and the older one could win

// ---------- message rendering ----------
async function loadAgain(b) {       // the note's button, "Reload the model" and /reload. -> true when it is loaded again
  const say = (t, ms) => window.KSMagic && KSMagic.on ? KSMagic.say(t, ms) : toast(t, ms);      // Magic hides the short messages
  if (b) b.disabled = true;
  const ask = { model: b ? b.dataset.model : S.chat && S.chat.model, typed: !b };
  try {
    say('Looking whether the model is free...', 9000); let r = await api('/api/reload', ask);
    if (r.anyway) { if (!await askUser('Something else is using the model right now, or the model is stuck. You can wait, or load it anyway. An answer that another program is waiting for can be lost.', { yes: 'Load it anyway', no: 'Wait' })) { if (b) b.disabled = false; return; } r = await api('/api/reload', { ...ask, anyway: true }); }
    if (r.error) throw new Error(r.error); say('The model is being loaded again: ' + modelName(r.reloading) + '.', 6000); if (b) b.remove(); return true;
  } catch (e) { if (b) b.disabled = false; say(e.message, 5000); }
}
const ksStraight = on => { const t = $('#thinking'); if (on) t.value = 'off'; t.dataset.auto = on ? '1' : ''; };      // KryoSuite chose "off" here, not the person
function smallNote(n, text) {      // "running smaller": the only note with a button, also seen in Magic
  if (/^This PC would think for minutes/.test(text)) {          // thinking starts off here, one click turns it on for this chat and asks again
    ksStraight(true); n.classList.add('offer'); const b = document.createElement('button'); b.type = 'button'; b.className = 'tiny'; b.style.marginLeft = '8px'; b.textContent = 'Think longer about this'; b.onclick = async () => { if (S.busy) return toast('One moment: when this answer is finished, press it again.', 4000); b.disabled = true; try { await saveChatMeta({ thinking: 'high', think_here: true }); S.chat.straight = S.chat.quick_note = null; ksStraight(false); setThink('high'); n.remove(); await retry(); } finally { b.disabled = false; } }; n.appendChild(b); return;
  }
  if (!/^The model is running smaller since /.test(text)) return;
  n.classList.add('offer'); const b = document.createElement('button'); b.type = 'button'; b.className = 'primary'; b.style.margin = '8px 0 0'; b.style.display = 'block'; b.textContent = 'Load it again'; b.dataset.model = S.small || (S.chat && S.chat.model) || ''; b.onclick = () => loadAgain(b); n.appendChild(b);
}
function goCard(el, data) {        // the job paused: one button, also after the chat was closed and opened again
  const c = document.createElement('div'); c.className = 'approve go-on'; c.innerHTML = `<b>${data.text ? data.text.replace(/[<>&]/g, '') : 'Hit the ' + data.steps + '-step limit for one answer.'}</b> Nothing is lost - it paused here. <div class="btns"><button class="primary">Continue</button></div>`;
  c.querySelector('button').onclick = () => { c.remove(); send('Continue where you left off.'); }; el.querySelector('.flow').appendChild(c);
}
function planBox(el, p) {            // 0.2.24 (F1): the steps of a big job, one line while closed; only one in a chat
  const old = $('.plan-box'), open = old && old.open; if (old) old.remove(); if (!p || !(p.steps || []).length) return;
  const n = p.steps.length, at = p.steps.filter(s => s.s === 'done').length, now = p.steps.find(s => s.s === 'now');
  const d = document.createElement('details'); d.className = 'plan-box'; d.open = !!open;
  d.innerHTML = `<summary>${p.state === 'done' ? 'Finished, all ' + n + ' steps' : p.state === 'final' ? 'Looking at the whole' : 'Step ' + Math.min(at + 1, n) + ' of about ' + n + (now ? ': ' + esc(now.do) : '') + ' \u00B7 may finish sooner'}</summary><div class="plan-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${n}" aria-valuenow="${at}"><i style="width:${100 * at / n}%"></i></div><ol>${p.steps.map((s, i) => `<li class="${esc(s.s)}">${esc(s.do)}${s.s === 'done' && s.back ? ` <button type="button" class="tiny" data-n="${i}" title="Puts the project's folder back to how it was before this step. What is there now is kept, too.">Back to before this</button>` : ''}</li>`).join('')}</ol>`;
  d.onclick = async e => { const k = e.target.dataset.n; if (k === undefined) return; e.preventDefault(); if (S.busy) return toast('Press Stop first, then go back.', 4000); const r = await api('/api/manage', { chat: S.chat.id, back: +k }).catch(() => null); if (!r || r.error) return toast(r && r.error || 'That did not work. Press it once more.', 5000); S.chat.manage = r.plan; planBox(el, r.plan); goCard(el, { steps: 0, text: 'The folder is as it was before step ' + (+k + 1) + '.' }); };
  el.querySelector('.flow').after(d);
}
function firstLine(el, text) {       // 0.2.24: what was understood and comes first, above the answer
  let d = el.querySelector('.first-line'); if (!d) { d = document.createElement('div'); d.className = 'first-line'; el.querySelector('.flow').before(d); } d.textContent = text;
}
function switchCard(el, d) {        // 0.2.24: a switch was off and the wish needed it: one sentence, two small buttons
  $$('.switch-note').forEach(x => x.remove());      // only the newest one
  const c = document.createElement('div'); c.className = 'switch-note'; c.innerHTML = `<span>${esc(d.ask ? '' : d.text || '')}</span>` + (d.ask ? `<button type="button" class="primary" data-how="once">Use ${esc(d.name)} for this</button>` : '<button type="button" class="tiny" data-how="on">Keep on</button><button type="button" class="tiny" data-how="off">Keep off</button>');
  c.onclick = async e => { const how = e.target.dataset.how; if (!how) return; const r = await api('/api/switch', { chat: S.chat.id, group: d.group, how }).catch(() => null); if (!r || r.error) return toast(r && r.error || 'That did not work. Press it once more.', 5000); c.remove(); S.chat.switch_note = null;
    if (how === 'on') { const gs = d.group.split('+'); gs.forEach(g => { const t = $(`[data-group="${g}"]`); if (t) t.checked = true; }); S.chat.groups = [...new Set([...(S.chat.groups || []), ...gs])]; toast(d.name + (gs[1] ? ' stay on in this chat.' : ' stays on in this chat.')); } else if (how === 'off') toast(d.name + (d.group.includes('+') ? ' stay off.' : ' stays off.') + ' I ask first from now on.'); else retry(); };
  el.querySelector('.flow').after(c);
}
function renderChat() {
  $('#chat-title').value = S.chat.title || ''; const box = $('#messages'), keepAt = !S.follow && S.drawn === S.chat.id ? whereAmI() : null; box.innerHTML = ''; $('#suggest').innerHTML = '';
  const msgs = S.chat.messages || []; const toolOut = {};
  msgs.forEach(m => { if (m.role === 'tool') toolOut[m.tool_call_id] = m; });
  msgs.forEach((m, i) => {
    if (m.role === 'user' && !m.auto) addUser(m.mid ? m.said : m.content, i, m.mid);
    else if (m.role === 'notice') { if (i === msgs.length - 1 && S.chat.go_on && !S.busy && S.chat.go_on.text === m.content) return; const n = document.createElement('div'); n.className = 'notice' + (/ of this chat is missing, because/.test(m.content || '') ? ' lost' : ''); n.textContent = m.content || ''; box.appendChild(n); }  // saved notes like "KryoSuite updated itself"
    else if (m.role === 'assistant' && !m.draft) { const el = addAssistant(m.harness); if (m.stp) el._stp = m.stp; if (m.first) firstLine(el, m.first); if (m.made) madeHere(el.querySelector('.flow'), m.made); if (m.thinking) setThinking(el, m.thinking); setText(el, m.content || ''); (m.tool_calls || []).forEach(tc => { const o = toolOut[tc.id]; if (o && String(o.content).startsWith('Not split')) return; let a = {}; try { a = JSON.parse(tc.function.arguments || '{}'); } catch { } const t = toolCard(el, tc.id, tc.function.name, a); if (o) finishTool(t, { text: o.content, title: o.title }); }); if ((m.photos || m.offers) && window.KSPhotos) KSPhotos(el, { photos: m.photos, offers: i === msgs.length - 1 ? m.offers : [] }); if (m.before && window.KSBefore) KSBefore(el, m.before); }
  });
  if (!msgs.length) box.innerHTML = `<div class="empty">${KSP.start(S.chat) || '<h2>KryoSuite</h2>'}${(window.KS_OFF || []).includes('pictures') ? 'Chat, write and code - all on your own PC.<br><br>Try: <i>"make a small web page about frogs"</i>' : 'Chat, code, make or edit pictures, video and voices, drive Blender, your PC or a browser - all on your own PC.<br><br>Try: <i>"make a picture of a frozen moon base"</i>'}, <i>"explain black holes simply"</i>, or press <b>Ctrl+K</b> to find anything.</div>`;
  if (S.chat.failed && !S.busy) appendText([...box.querySelectorAll('.msg.user ~ .msg.assistant')].filter(x => !$$('#messages .msg.user').some(u => x.compareDocumentPosition(u) & 4)).pop() || addAssistant(), '\n\n**Error:** ' + S.chat.failed);
  blankAnswer();
  if (S.chat.quick_note && !S.busy) { const n = document.createElement('div'); n.className = 'notice'; n.textContent = S.chat.quick_note; smallNote(n, S.chat.quick_note); box.appendChild(n); }
  if (S.chat.switch_note && !S.busy) switchCard([...box.querySelectorAll('.msg.assistant')].pop() || addAssistant(), S.chat.switch_note);
  if (S.chat.manage) planBox([...box.querySelectorAll('.msg.assistant')].pop() || addAssistant(), S.chat.manage);
  if (S.chat.go_on && !S.busy) goCard([...box.querySelectorAll('.msg.assistant')].pop() || addAssistant(), S.chat.go_on);
  if (keepAt !== null) backTo(keepAt); else { S.follow = true; jumpEnd(); }
  S.drawn = S.chat.id; updateCtx(S.chat.last_prompt_tokens || 0); if (S.chat.id) tidyLine(S.chat.id);
}
//: the chat follows new text only while you are at the end.
// Scroll up and it stays exactly where you are, until you scroll back down or press "Jump to latest".
// near the end counts as the end (a long answer runs on while you scroll), and the height is watched: pictures, code and cards grow after their words came.
S.follow = true;
const fromEnd = () => { const b = $('#messages'); return b.scrollHeight - b.scrollTop - b.clientHeight; };
const atStart = () => !!$('#messages > .empty');      // an empty chat is read from its beginning, there is nothing to follow
function followEnd() { if (S.follow && !atStart()) $('#messages').scrollTo({ top: 1e9, behavior: 'instant' }); jumpBtn(); }
function jumpBtn() { const b = $('#jump-latest'); if (!b) return; const no = S.follow || atStart() || fromEnd() < 60; b.classList.toggle('hidden', no); b.parentElement.classList.toggle('there', !no); }          // it gets a strip of its own, so it covers no words
(() => {
  const box = $('#messages'), w = document.createElement('div'); w.id = 'jump-wrap';
  w.innerHTML = '<button id="jump-latest" type="button" class="hidden">\u2193 Jump to latest</button>'; box.after(w);
  let last = 0, down = 0, bar = false, inside = false, y = 0; const NEAR = 150;
  const hold = () => { down = 0; if (box.scrollTop > 0) { S.follow = false; jumpBtn(); } };
  const back = () => { down = Date.now(); if (fromEnd() < NEAR) { S.follow = true; followEnd(); } };
  const own = (e, up) => { for (let n = e.target; n && n !== box; n = n.parentElement) if (n.scrollHeight > n.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(n).overflowY) && (up ? n.scrollTop > 0 : n.scrollTop + n.clientHeight < n.scrollHeight - 1)) return true; return false; };      // a box with its own scroll bar moves, not the chat
  const go = (e, d) => { if (d && !own(e, d < 0)) d < 0 ? hold() : back(); };
  box.addEventListener('wheel', e => { bar = false; if (!e.ctrlKey) go(e, e.deltaY); }, { passive: true });
  w.addEventListener('wheel', e => { if (!e.ctrlKey) { go({ target: box }, e.deltaY); if (!S.follow) box.scrollBy({ top: e.deltaY, behavior: 'instant' }); } }, { passive: true });      // the mouse rests on the button: the wheel still moves the chat
  box.addEventListener('touchstart', e => { y = e.touches[0].clientY; }, { passive: true });
  box.addEventListener('touchmove', e => { const n = e.touches[0].clientY; if (Math.abs(n - y) > 3) { go(e, y - n); y = n; } }, { passive: true });
  document.addEventListener('pointerdown', e => { inside = box.contains(e.target); bar = e.target === box && e.offsetX > box.clientWidth; }, true);
  document.addEventListener('pointermove', e => { if (bar && !e.buttons) bar = false; }, { passive: true });
  document.addEventListener('keydown', e => {
    if (!inside && !box.contains(document.activeElement) || e.ctrlKey && !/^(Home|End)$/.test(e.key) || e.altKey || e.target.closest && e.target.closest('input, textarea, select, button, [contenteditable]')) return;
    if (['PageUp', 'ArrowUp', 'Home'].includes(e.key) || e.key === ' ' && e.shiftKey) go(e, -1); else if (e.key === 'End') { S.follow = true; jumpEnd(); } else if (['PageDown', 'ArrowDown', ' '].includes(e.key)) go(e, 1);
  });
  box.addEventListener('scroll', () => {
    const t = box.scrollTop, to = t - last; last = t;
    if (S.follow && Date.now() - down < 600) { if (fromEnd() > 4) followEnd(); }        // the wheel's own glide may still pull back a little
    else if (to < -1 && fromEnd() > 60) S.follow = false;       // however it was moved up: scroll bar, marking text, a search
    else if (to > 0 && fromEnd() < NEAR && (bar || Date.now() - down < 1000)) S.follow = true;
    jumpBtn();
  });
  const grown = new ResizeObserver(() => followEnd()); grown.observe(box); for (const n of box.children) grown.observe(n);
  new MutationObserver(ms => { for (const m of ms) { m.removedNodes.forEach(n => n.nodeType === 1 && grown.unobserve(n)); m.addedNodes.forEach(n => n.nodeType === 1 && n.parentNode === box && grown.observe(n)); } }).observe(box, { childList: true });
  $('#jump-latest').onclick = () => { S.follow = true; jumpEnd(); jumpBtn(); };
})();
// messages get their real height only once they are near the screen (content-visibility), so a single jump stops short of the end
function jumpEnd(n = 25) { if (atStart()) return; const box = $('#messages'); box.scrollTo({ top: box.scrollHeight, behavior: 'instant' }); if (n) requestAnimationFrame(() => S.follow && jumpEnd(n - 1)); }
// Drawing the chat again gives every message a guessed height at first: the line you were reading stays where it was, not the number of dots from the top.
function whereAmI() { const b = $('#messages'), top = b.getBoundingClientRect().top, all = [...b.children], i = all.findIndex(n => n.getBoundingClientRect().bottom > top + 1); return { top: b.scrollTop, i, off: i < 0 ? 0 : all[i].getBoundingClientRect().top - top, of: S.chat.id }; }
function backTo(w, n = 6) {
  const b = $('#messages'), x = b.children[w.i]; if (S.follow || !S.chat || S.chat.id !== w.of || w.last !== undefined && Math.abs(b.scrollTop - w.last) > 1) return;
  b.scrollTo({ top: x ? b.scrollTop + x.getBoundingClientRect().top - b.getBoundingClientRect().top - w.off : w.top, behavior: 'instant' }); w.last = b.scrollTop; jumpBtn(); if (n) requestAnimationFrame(() => backTo(w, n - 1));
}
// "words, then [Attached file name] and what is in it" -> your words and the names. The rest is for the AI.
function ownWords(t) { const x = String(t || '').split(/(?:^|\n\n)\[Attached file (?=[^\n]*\](?:\n|$))/); return { words: x[0], files: x.slice(1).map(b => b.split('\n')[0].replace(/\]$/, '')) }; }
const fileTags = l => l.length ? '<div class="msg-files" style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">' + l.map(n => `<span class="msg-file" style="border:1px solid currentColor;border-radius:8px;padding:2px 9px;font-size:.86em;opacity:.8;max-width:100%;overflow-wrap:anywhere">${esc(n)}</span>`).join('') + '</div>' : '';
function addUser(content, idx, mid, files) {
  const d = document.createElement('div'); d.className = 'msg user'; d.dataset.idx = idx;
  let text = content, imgs = '';
  if (Array.isArray(content)) { text = content.filter(p => p.type === 'text').map(p => p.text).join('\n'); imgs = content.filter(p => p.type === 'image_url').map(p => `<img src="${p.image_url.url}" style="max-height:120px;border-radius:6px;margin:4px">`).join(''); }
  const w = ownWords(text);
  d.innerHTML = `<div class="who">You${mid ? ' <span class="midtag">added mid-task</span>' : ''}</div><div class="bubble">${esc(w.words)}${fileTags([...w.files, ...(files || [])])}${imgs ? '<div>' + imgs + '</div>' : ''}</div><div class="acts"><button data-copy>Copy</button><button data-edit>Edit</button></div>`;
  d._text = text; $('#messages').appendChild(d); return d;
}
function addAssistant(h) {
  const d = document.createElement('div'); d.className = 'msg assistant';
  const _hid = h || (S.chat && S.chat.harness); const _hh = (S.harnesses || []).find(x => x.id === _hid); const name = (_hid && _hid !== 'direct') ? ((_hh ? _hh.label : { claude: 'Claude Code', opencode: 'OpenCode' }[_hid] || _hid) + ' harness') : 'KryoSuite';
  d.innerHTML = `<div class="who">${name} \u00B7 ${esc(modelName((S.chat && S.chat.model) || ''))}</div><div class="flow"></div><div class="acts"><button data-copy>Copy</button><button data-retry>Retry</button><button data-explain>Explain</button></div>`;
  d._text = ''; $('#messages').appendChild(d); return d;
}
function blankAnswer() {
  const ms = (S.chat && S.chat.messages) || [], last = ms[ms.length - 1], from = ms.map(m => m.role === 'user' && !m.auto).lastIndexOf(true), el = $$('#messages .msg.assistant').pop();
  if (S.busy || !el || el.querySelector('.blank') || !last || last.role !== 'assistant' || !last.complete) return;
  if (ms.slice(from + 1).some(m => m.role === 'assistant' ? String(m.content || '').trim() : /[a-z]:\\[^\n"]+\.(png|jpe?g|webp|gif|mp4|webm|wav|mp3|glb|html?)\b/i.test(m.content || ''))) return;  // it said or made something
  const d = document.createElement('div'); d.className = 'mg-oops blank'; d.innerHTML = '<div class="mg-oops-q">No answer came back this time. Nothing is broken.</div><button type="button">Try again</button>';
  d.querySelector('button').onclick = () => retry(); el.querySelector('.flow').appendChild(d);
}
// ---------- two answers in a row went wrong: the check and repair of Settings, right here ----------
S.fails = 0;
function turnOver(bad) { S.fails = bad ? S.fails + 1 : 0; S.turnErr = false; if (S.fails >= 2) offerFix(S.chat && S.chat.id); }
async function offerFix(id) {
  const card = () => { const m = $$('#messages .msg.assistant').pop(); return m && [m, m.querySelector('.mg-oops:not(#mg-later)')]; }, magic = window.KSMagic && KSMagic.on;
  for (let i = 0; magic && i < 10 && !(card() || [])[1]; i++) await new Promise(r => setTimeout(r, 200));      // Magic makes its own card out of the error a moment later
  const [m, there] = card() || []; if (!m || S.busy || !S.chat || S.chat.id !== id || m.querySelector('.ks-fix')) return;
  let d = there; if (!d) { d = document.createElement('div'); d.className = 'mg-oops blank'; d.innerHTML = '<div class="mg-oops-q">That went wrong twice. KryoSuite can check itself and repair what it finds.</div><button type="button">Try again</button>'; d.querySelector('button').onclick = () => retry(); (m.querySelector('.flow') || m).append(d); }
  const b = document.createElement('button'); b.type = 'button'; b.className = 'ks-fix'; b.textContent = 'Check and fix'; d.append(b); const say = d.querySelector('.mg-oops-q') || d.insertBefore(Object.assign(document.createElement('div'), { className: 'mg-oops-q' }), d.firstChild);
  b.onclick = async () => {
    b.disabled = true; b.textContent = 'Checking\u2026'; say.textContent = 'KryoSuite checks itself now. This can take some minutes.';
    const r = await api('/api/fixit', {}).catch(e => ({ error: e.message || 'x' })), left = r.problems || [];
    if (r.error) { console.warn('[check and fix]', r.error); say.textContent = 'The check itself didn\u2019t work. Close KryoSuite and open it again, then try once more.'; }
    else { say.textContent = (r.started && r.started.length ? 'Something had stopped and is running again. ' : left.length ? '' : 'Everything is running. ') + (left.length ? 'Still to sort: ' + left.join('; ') : 'Please try again.'); if (!left.length) S.fails = 0; }
    b.disabled = false; b.textContent = r.error || left.length ? 'Check again' : 'Check and fix';
  };
}
async function retry() {
  if (S.busy) return toast('Press Stop first, or wait until this answer is finished.', 4000);
  if (retry.on) return; retry.on = true; try { await retryNow(); } finally { retry.on = false; }      // two quick clicks are one
}
async function retryNow() {
  const mine = S.chat.id, last = $$('#messages .msg.user').pop(), typed = $('#input').value, tell = t => window.KSMagic && KSMagic.on ? KSMagic.say(t, 6000) : toast(t, 6000);
  const go = (text, o) => { send(text, { raw: true, ...o }).catch(e => { console.warn('retry', e); setBusy(false); }); if (typed.trim() && typed.trim() !== text) { $('#input').value = typed; autosize(); } };
  const fresh = await api('/api/chats/' + mine).catch(() => null); if (!S.chat || S.chat.id !== mine || S.busy) return;
  const all = (fresh && fresh.messages) || []; let i = all.length - 1; while (i >= 0 && !(all[i].role === 'user' && !all[i].auto)) i--;
  if (last && last._uid && !all.some(m => m.uid === last._uid)) {      // it never arrived: this message goes out, what is saved stays
    let n; while ((n = last.nextElementSibling)) n.remove(); S.attachments = [...last._atts, ...S.attachments.filter(a => !last._atts.includes(a))]; return go(last._say, { again: true, uid: last._uid, ...last._step });
  }
  if (!fresh) return tell('KryoSuite didn\u2019t answer. Please try again.');
  if (i < 0) return;
  if (last && last._uid && all[i].uid !== last._uid) { await openChat(mine, 'same'); return tell('This chat has changed meanwhile. Here is how it is now.'); }
  S.chat = { ...fresh, messages: all.slice(0, i + 1) }; delete S.chat.failed; renderChat();
  go(typeof all[i].content === 'string' ? all[i].content : all[i].content[0].text, { resend: true, cut: i + 1, tries: fresh.tries || 0, back: fresh });
}
function flowPart(el, cls) { const f = el.querySelector('.flow'); let last = f.lastElementChild; if (!last || !last.classList.contains(cls)) { last = document.createElement('div'); last.className = cls; f.appendChild(last); } return last; }
function setText(el, t) { const p = flowPart(el, 'md'); p._raw = t; p.innerHTML = md(t); el._text = (el._text || '') + ''; el._full = t; }
// streaming used to re-draw the whole answer on every word (dozens of times a second, slower the longer the
// answer), which made the whole page - resizing included - lag while an answer was being written. Now: at most ~12 redraws a second.
function paintSoon(node, fn) {
  if (node._pend) return;
  const wait = Math.max(0, 80 - (performance.now() - (node._last || 0)));
  node._pend = setTimeout(() => requestAnimationFrame(() => { node._pend = 0; node._last = performance.now(); fn(); }), wait);
}
const speedWords = p => { const n = (p || {}).now, x = n || p || {}; return x.write_tps ? (n ? 'Now: ' : 'Last: ') + (x.about ? '~' : '') + x.write_tps + ' tok/s' + (!n && x.whole ? ', finished in ' + wholeTime(x.whole) : '') : 'Last: -'; };
const wholeTime = s => KSTime.said(Math.max(1, s));      // ~ = counted by KryoSuite, this engine sends no numbers
function appendText(el, t) { const p = flowPart(el, 'md'); p._raw = (p._raw || '') + t; el._full = (el._full || '') + t; paintSoon(p, () => { p.innerHTML = md(p._raw); }); }
function takeBack(el, n) { const p = flowPart(el, 'md'); const cut = s => n > 0 ? [...(s || '')].slice(0, -n).join('') : s || ''; p._raw = cut(p._raw); el._full = cut(el._full); }  // the server counts an emoji as one letter, slice() as two  // these letters come again, worded anew
function setThinking(el, t) { const f = el.querySelector('.flow'); let th = f.querySelector('details.think'); if (!th) { th = document.createElement('details'); th.className = 'think'; th.innerHTML = '<summary>Thinking</summary><div></div>'; f.prepend(th); } th.querySelector('div').textContent = t; }
function editBox(text) {        // a real box: a message of several lines stays one
  return new Promise(done => {
    dialog('<div class="form edit-box"><h3>Edit your message</h3><textarea id="ed-text"></textarea><div style="font-size:12px;color:var(--dim)">Your original chat is kept. The edited message goes on in a copy.</div><div style="display:flex;gap:8px"><button class="primary" id="ed-ok">Send</button><button id="ed-no">Cancel</button></div></div>');
    const t = $('#ed-text'), end = v => { watch.disconnect(); closeModals(); done(v); }; t.value = text; t.focus();
    const watch = new MutationObserver(() => { if ($('#dialog').classList.contains('hidden') || !t.isConnected) { watch.disconnect(); done(null); } }); watch.observe($('#dialog'), { attributes: true, childList: true, subtree: true });
    $('#ed-ok').onclick = () => { if (t.value.trim()) end(t.value); }; $('#ed-no').onclick = () => end(null);
    t.onkeydown = e => { if (e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); $('#ed-ok').click(); } };
  });
}
// what a step does, in words: [name of the tool, words, which value belongs to it]. Unknown ones keep their name, without lines
const STEP_WORDS = [[/^(read_file|read)$/i, 'Read', 'file'], [/^(write_file|write)$/i, 'Write', 'file'], [/^(edit_file|edit|multiedit)$/i, 'Change', 'file'], [/^(list_dir|list|ls)$/i, 'Look into the folder', 'file'], [/^(search_files|grep|glob)$/i, 'Look for', 'words', 'in your files'],
  [/^(run_command|bash)$/i, 'Run a command'], [/^(web_search|websearch)$/i, 'Search the web for', 'words'], [/^(web_fetch|webfetch|browser_navigate|read_page|fetch_page)$/i, 'Open the page', 'page'], [/^make_image$/, 'Make a picture'], [/^edit_image$/, 'Change a picture'], [/^make_video$/, 'Make a video'], [/^edit_video$/, 'Change a video'],
  [/^find_photos$/, 'Look for photos of', 'thing'], [/^download$/, 'Download', 'page'], [/^plan$/, 'Show you the plan'], [/^make_music$/, 'Make a song'], [/^make_app$/, 'Make a program'], [/^look_at_page$/, 'Look at the page', 'file'], [/^recall_chats$/, 'Look into earlier chats'], [/^(project_board|todowrite)$/i, 'Update the list of what is to do'], [/^do_every_file$/, 'Do it for every file']];
const stepWords = (name, args, at) => {      // at = which folder or file, as the server names it: short inside the working folder, the whole path outside
  const t = String(name || '').split('__').pop(), a = args && typeof args === 'object' ? args : {}, x = String(name || '').includes('__') && /^(read|write|edit|list|ls|bash|grep|glob)$/i.test(t) ? null : STEP_WORDS.find(s => s[0].test(t)), one = v => typeof v === 'string' ? v.trim() : '';
  if (!x) { const w = t.replace(/_/g, ' ').trim(); return w ? w[0].toUpperCase() + w.slice(1) : 'Do a step'; }
  let v = x[2] === 'file' ? (one(a.path) || one(a.file_path) || one(a.filePath) || one(a.folder)).split(/[\\/]/).filter(Boolean).pop() || '' : x[2] === 'words' ? one(a.query) || one(a.pattern) || one(a.text) : x[2] === 'thing' ? one(a.thing) : x[2] === 'page' ? one(a.url).replace(/^https?:\/\/(www\.)?/, '').split(/[?#]/)[0] : '';
  if (at && at.x != null && x[2] === 'file') v = at.x;
  if (at && at.w != null && x[2] === 'words') return 'Look ' + (at.x ? 'for \u201C' + at.x + '\u201D ' : '') + 'in ' + (at.w ? 'the folder ' + at.w : 'the working folder');
  if (at && at.x === '' && x[1] === 'Look into the folder') return 'Look into the working folder';
  if ((!at || at.x == null) && v.length > 60) v = v.slice(0, 59) + '\u2026'; if (x[2] === 'words' && v) v = '\u201C' + v + '\u201D';
  return x[2] && !v ? { Read: 'Read a file', Write: 'Write a file', Change: 'Change a file', 'Look into the folder': 'Look into a folder', 'Look for': 'Look through your files', 'Search the web for': 'Search the web', 'Open the page': 'Open a page' }[x[1]] || x[1] : [x[1], v, x[3]].filter(Boolean).join(' ');
};
function toolCard(el, id, name, args, at) {
  const f = el.querySelector('.flow'), said = f.lastElementChild; if (said && said.classList.contains('md') && (said._raw || '').trim().length < 400) said.classList.add('step-note');      // what it says before a step is a quiet line, the answer stands out
  const t = document.createElement('details'); t.className = 'tool'; t.dataset.id = id; t.dataset.step = String(name).split('__').pop();
  t.innerHTML = `<summary><i class="spin"></i><b title="${esc(String(name).split('__').pop() + ' ' + JSON.stringify(args || {}).slice(0, 200))}">${esc(stepWords(name, args, at))}</b></summary><div class="body">${esc(JSON.stringify(args || {}, null, 1))}</div>`;
  f.appendChild(t); return t;
}
function finishTool(t, d) {
  if (!t) return; const sp = t.querySelector('.spin'); if (sp) sp.outerHTML = /^Set aside/.test(d.text || '') ? '<span title="Not done: set aside for your OK">\u23F8</span>' : /^Not (?:done|run|made|split)\b/.test(d.text || '') ? '<span title="Not done">\u2013</span>' : d.text && /^Error|declined|Blocked/.test(d.text) ? '\u26A0' : '\u2713';
  t.querySelector('.body').textContent += '\n\n' + (d.text || '');
  if (d.title && window.KSTitle) (String(d.text || '').match(/[A-Za-z]:\\+(?:[^\s"'<>|*?:\\]+(?: [^\s"'<>|*?:\\]+)*\\+)*[^\s"'<>|*?:\\]+?\.(?:png|jpe?g|webp)\b/gi) || []).forEach(p => KSTitle(p, d.title));
  (d.images || []).forEach(u => { const im = document.createElement('img'); im.src = u; t.appendChild(im); });
  (d.paths || []).forEach(p => showPreview(p)); madeHere(t, d.paths && d.paths.length ? d.paths : madeIn(t.dataset.step, d.text || ''));
}
// what was made stands in the chat itself, also after opening it again: a small picture or a line, one click shows it.
const madeIn = (step, text) => {
  if (/^(Error|Not |Blocked|Set aside)/.test(text)) return []; const own = String(text).split('Files this step made:')[1]; if (own) return own.trim().split('\n').map(x => x.trim()).filter(Boolean);
  if (!/^(make_|edit_image|edit_video|enlarge_|cut_out_|speak|sing|write_file)/.test(step || '')) return [];
  return [...new Set(String(text).replace(/\\\\/g, '\\').match(/[A-Za-z]:\\(?:[^\s"'<>|*?:\\]+(?: [^\s"'<>|*?:\\]+)*\\)*[^\s"'<>|*?:\\]+?\.(?:png|jpe?g|webp|gif|svg|mp4|webm|wav|mp3|glb|stl|html?|pdf|csv)\b/gi) || [])];
};
function madeHere(at, list) {
  if (!at || !(list || []).length) return; const old = at.nextElementSibling, box = old && old.classList.contains('made-here') ? old : document.createElement('div'); box.className = 'made-here';
  list.forEach(p => {
    if ([...box.children].some(x => x.dataset.path.toLowerCase() === p.toLowerCase())) return; const b = document.createElement('button'); b.type = 'button'; b.dataset.path = p; b.title = p; b.onclick = () => showPreview(p);
    if (/\.(png|jpe?g|webp|gif|svg)$/i.test(p)) { const i = new Image(); i.loading = 'lazy'; i.alt = ''; i.onerror = () => i.remove(); i.src = fileUrl(p); b.append(i); }
    b.append(document.createTextNode(p.split('\\').pop())); box.append(b);
  });
  if (!box.querySelector('[data-work]')) { const o = document.createElement('button'); o.type = 'button'; o.dataset.work = o.dataset.path = ''; o.className = 'tiny'; o.textContent = 'Open the folder'; o.title = 'Everything this chat has made'; o.onclick = async () => { const r = await api('/api/open', { work: S.chat.id }).catch(() => null); if (!r || !r.ok) toast('There is no folder of this chat yet.'); }; box.append(o); } else box.append(box.querySelector('[data-work]'));
  at.after(box);
}

// ---------- sending ----------
async function send(text, opts = {}) {
  const typed = text === undefined; text = (text ?? $('#input').value).trim();
  if (!text && !S.attachments.length) return;
  if (typed && hold(() => window.send())) return;
  if (typed && window.KSRead && KSRead.wish && await KSRead.wish(text)) return;
  if (typed && window.KSPlay && KSPlay.wish(text)) { $('#input').value = ''; autosize(); return; }
  if (text.startsWith('/') && !opts.raw) {
    if (await slash(text)) { $('#input').value = ''; return; }
    const no = (text.match(/^\/[a-z-]+(?=\s|$)/i) || [])[0]; if (no && ((S.chat && S.chat.harness) || 'direct') === 'direct') return toast('There is no command ' + no + '. Type / to see them all.', 5000);
  }
  if (S.busy) {
    $('#input').value = ''; autosize();
    const at = S.chat.id, v = S.visit, add = Date.now().toString(36) + Math.random().toString(36).slice(2, 10), box = typed && S.inBox[at], drafts = box ? box.ids : []; if (box) S.inBox[at] = { ids: [], t: '' };
    let r; for (;;) {      // no answer: asked again with the same name, KryoSuite takes it only once
      const got = await fetch('/api/inject', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chat_id: at, text, id: add, kill: S.kill, drafts }) }).catch(() => null);
      if (got) { r = got.ok ? await got.json().catch(() => null) : {}; if (r) break; } await new Promise(x => setTimeout(x, 700));
    }
    if (r.ok) { if (S.chat && S.chat.id === at) { if (r.as === 'ready' && S.busy) { S.midPending = (S.midPending || 0) + 1; S.midAfter = r.after; S.follow = true; turnLine(); } addedHere(at); } return; }
    if (r.why === 'sent') { keepDraft(at, text); return tellAll('This was already sent from another window. Your words are still in the box.', 6000); }
    if (v !== S.visit) { if (!r.ok) keepDraft(at, text); return; }      // you went to another chat meanwhile: it stays with its own
    S.queue = [S.queue, text].filter(Boolean).join('\n'); S.queueKill = S.kill; if (!S.busy) { const q = S.queue; S.queue = null; return sendLine(at, q, { raw: true }); } toast('Your message goes out as soon as this answer is finished.', 4000); turnLine(); return;
  }
  const had = typed && S.inBox[S.chat.id], drafts = had ? had.ids : []; if (had) S.inBox[S.chat.id] = { ids: [], t: '' };
  $('#input').value = ''; autosize(); $('#suggest').innerHTML = ''; $$('#messages .go-on').forEach(c => c.remove());
  bumpChat(); const atts = S.attachments; S.attachments = []; renderAttachments();
  if ($('#messages .empty')) $('#messages').innerHTML = ''; if (window.KSSays) KSSays.clear();
  const uid = opts.resend ? '' : opts.uid || Date.now().toString(36) + Math.random().toString(36).slice(2, 10); if (!opts.resend && !opts.again) addUser(atts.some(a => a.kind === 'image') ? [{ type: 'text', text }, ...atts.filter(a => a.kind === 'image').map(a => ({ type: 'image_url', image_url: { url: a.data } }))] : text, (S.chat.messages || []).length, false, atts.filter(a => a.kind !== 'image').map(a => a.name));
  const mark = opts.resend ? null : $$('#messages .msg.user').pop(); const step = window.KSResults ? KSResults.take(opts, S.chat) : {}; if (mark) { mark._uid = uid; mark._say = text; mark._atts = atts; mark._step = step; }
  S.sent = (S.sent || 0) + 1; let el = addAssistant(); S.turnErr = S.paused = S.stoppedIt = false; S.errSaid = ''; setBusy(true); S.follow = true; followEnd(); const visit = S.visit, chat = S.chat;
  if (S.saving) await Promise.race([S.saving, new Promise(x => setTimeout(x, 4000))]);      // a switch clicked just before Enter counts for this message
  const res = await fetch('/api/send', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chat_id: chat.id, chat: S.chat && S.chat.id === chat.id ? S.chat : chat, text, about: S.about || '', attachments: atts, resend: !!opts.resend, ...step, ...(uid ? { uid } : {}), ...(drafts.length ? { drafts } : {}), ...(S.kill !== undefined ? { kill: S.kill } : {}), ...(opts.cut ? { cut: opts.cut, tries: opts.tries } : {}) }) }).catch(() => null);
  if (!res || !res.ok) {  // not sent: say why and give their words back
    const no = res ? await res.json().catch(() => ({})) : {}; if (no.keep && no.keep !== 'sent' && drafts.length) S.inBox[chat.id] = { ids: drafts, t: text };
    const why = res ? no.error || res.statusText : 'KryoSuite is not answering right now. Wait a few seconds and send it again.';
    if (visit !== S.visit) { if (!opts.resend) keepDraft(chat.id, text); tellAll('Your message in \u201C' + (chat.title || 'the other chat') + '\u201D was not sent: ' + why, 9000); return; }
    const tell = t => window.KSMagic && KSMagic.on ? KSMagic.say(t, 6000) : toast(t, 6000);
    if (res && res.status === 409) { setBusy(false); await openChat(chat.id, 'same').catch(() => { }); if (no.keep) keepDraft(chat.id, text); return tell(why); }      // it was there already: show the chat as it is
    if (opts.back) { setBusy(false); S.chat = opts.back; renderChat(); return tell(why); }      // Retry did not get through: the answer that was there is still there
    appendText(el, '**Error:** ' + why); setBusy(false); turnOver(true); if (window.KSReadme) KSReadme.problem(el.querySelector('.flow'), why, 'chat'); S.attachments = [...atts, ...S.attachments]; renderAttachments();
    if (!opts.resend) keepDraft(chat.id, text); return;
  }
  if (visit !== S.visit) { res.body.cancel().catch(() => { }); return; }        // you went to another chat meanwhile
  S.own = chat.id; const reader = S.reader = res.body.getReader(), dec = new TextDecoder(); let buf = '', think = '';
  const stick = followEnd;
  const myTurn = S.turnId = (S.turnId || 0) + 1;
  let finished = false; S.turnT0 = Date.now(); S.turnLast = Date.now(); S.turnWhat = 'Thinking'; S.turnChars = 0; S.turnNote = '';
  while (!finished) {
    let part; try { part = await reader.read(); } catch (e) { part = null; }
    if (visit !== S.visit || myTurn !== S.turnId) return;        // another chat is on the screen now, or this answer lost its place
    if (!part || (part.done && res.ok)) {  // KryoSuite went away mid-answer (update/self-repair), with or without a network error - carry on by itself
      S.own = null; S.turnWhat = 'Picking your answer back up'; S.turnLast = Date.now(); if (window.ksBack) await ksBack(); if (myTurn !== S.turnId) return;
      const gone = async () => {      // another chat was chosen meanwhile: did the message arrive? If not, it waits in the box of its own chat
        const there = await api('/api/chats/' + chat.id).catch(() => null); if (!uid || there && (there.messages || []).some(x => x.uid === uid)) return;
        keepDraft(chat.id, text); tellAll('Your message in “' + (chat.title || 'the other chat') + '” was not sent. It is in the box when you open that chat again.', 9000);
      };
      if (S.chat.id !== chat.id) return gone();
      const wanted = S.busy; S.midPending = 0; setBusy(false);      // false = Stop was pressed while it was away
      if (await openChat(chat.id, 'same').catch(() => { }) === false) return gone(); const lost = uid && S.chat.id === chat.id && !S.busy && !(S.chat.messages || []).some(x => x.uid === uid);
      if (lost && (!wanted || opts.back2)) {      // not sent by itself: the message stays in sight, Try again sends it
        if ($('#messages .empty')) $('#messages').innerHTML = ''; const pics = atts.filter(a => a.kind === 'image').map(a => ({ type: 'image_url', image_url: { url: a.data } }));
        const d = addUser(pics.length ? [{ type: 'text', text }, ...pics] : text, (S.chat.messages || []).length, false, atts.filter(a => a.kind !== 'image').map(a => a.name)); d._uid = uid; d._say = text; d._atts = atts; d._step = step; appendText(addAssistant(), '**Error:** This message was not sent.'); S.follow = true; followEnd(); return;
      }
      if (lost) { S.attachments = [...atts, ...S.attachments]; const typed = $('#input').value; send(text, { raw: true, uid, back2: true, ...step }); $('#input').value = typed; autosize(); return; }      // it went away before the message was saved: once more, it counts once
      const m = (S.chat.messages || []).filter(x => x.role !== 'notice').pop();
      if (S.queue && m && m.complete) { const q = S.queue; S.queue = null; sendLine(chat.id, q); }  // still being finished: the queue goes out at its 'done'
      return;
    }
    const { value, done } = part; if (done) break;
    buf += dec.decode(value, { stream: true }); let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const raw = buf.slice(0, i); buf = buf.slice(i + 2);
      const ev = (raw.match(/^event: (.*)$/m) || [])[1]; let data = (raw.match(/^data: (.*)$/m) || [])[1]; try { data = JSON.parse(data); } catch { }
      S.turnLast = Date.now(); if ((ev === 'delta' || ev === 'thinking') && typeof data === 'string') S.turnChars = (S.turnChars || 0) + data.length;
      if (ev === 'delta') S.turnWhat = 'Writing reply'; else if (ev === 'thinking') S.turnWhat = 'Thinking'; else if (ev === 'tool_start') S.turnWhat = 'Waiting on: ' + toolSay(data.tool); else if (ev === 'tool_end') S.turnWhat = 'Reading the result'; else if (ev === 'tool_building' && data) { S.turnWhat = buildSay(data); S.turnChars = Math.max(S.turnChars || 0, data.chars); }
      if (ev === 'thinking') S.thinkT0 = S.thinkT0 || Date.now(); else if (ev === 'think_most' && data) S.thinkMost = data.secs; else if (/^(delta|tool_start|done)$/.test(ev)) S.answering = false;
      if (ev === 'injected') { S.midPending = Math.max(0, (S.midPending || 1) - 1); S.turnWhat = 'Working your addition in'; const u = $$('#messages .msg.user').pop(); if (u && el.compareDocumentPosition(u) & 4) { el = addAssistant(); think = ''; } else if (data && data.text && !$$('#messages .msg.user').some(x => x._text === data.text)) { addUser(data.text, (S.chat.messages || []).length, true); el = addAssistant(); think = ''; } }
      if (ev === 'done' && data && data.leftover && data.leftover.length) {      // it is sent again as a message of its own, so its first bubble goes
        const box = $('#messages'); box.replaceChildren(...[...box.childNodes].filter(u => !(u.querySelector && u.querySelector('.midtag') && el.compareDocumentPosition(u) & 4)));
      }
      if (ev === 'done' && data && data.stopped) S.stoppedIt = true;
      if (ev === 'done' && data && (data.error || data.unfinished && !S.paused)) S.turnErr = true;      // a job that paused (going in circles, step limit) says so itself and has its own button. That is no fault of KryoSuite
      if (ev === 'done') { $$('#messages .notice.wait').forEach(n => n.remove()); if (data && data.leftover && data.leftover.length) S.queue = [S.queue, ...data.leftover].filter(Boolean).join('\n'); S.midPending = 0; finished = true; try { reader.cancel(); } catch { } break; }
      if (/^(delta|thinking|tool_start|done|error)$/.test(ev) && data !== '') $$('#messages .notice.wait').forEach(n => n.remove());
      if (ev === 'delta') appendText(el, data); else if (ev === 'rewind') takeBack(el, data);
      else if (ev === 'thinking') { think += data; paintSoon(el, () => setThinking(el, think)); }
      else if (ev === 'tool_start') toolCard(el, data.id, data.tool, data.args, data.at);
      else if (ev === 'tool_end') finishTool([...document.querySelectorAll(`#messages .tool[data-id="${CSS.escape(String(data.id))}"]`)].pop() || [...el.querySelectorAll('.tool')].pop(), data);
      else if (ev === 'switch') switchCard(el, data);
      else if (ev === 'first') { $$('#messages .notice.wait').forEach(n => n.remove()); firstLine(el, data.text); }
      else if (ev === 'made') { (data.paths || []).forEach(p => showPreview(p)); madeHere(el.querySelector('.flow'), data.paths); }
      else if (ev === 'photos') { if (window.KSPhotos) KSPhotos(el, data); }
      else if (ev === 'before') { if (window.KSBefore) KSBefore(el, data.id); }
      else if (ev === 'approval') { approvalCard(el, data); S.turnWhat = 'Waiting for your OK above'; }
      else if (ev === 'small') S.small = data.model;
      else if (ev === 'plan') { S.chat.manage = data; planBox(el, data); }
      else if (ev === 'second_try') S.turnNote = String((data || {}).text || '') + ' \u00B7 ';      //
      else if (ev === 'step_limit') { S.paused = true; goCard(el, data); }
      else if (ev === 'early') { if (window.KSMagic && KSMagic.on) KSMagic._offer(data.path); }
      else if (ev === 'usage') updateCtx(data.prompt, data.ctx);
      else if (ev === 'speed') $('#speed-text').textContent = `${data.about ? '~' : ''}${data.write_tps} tok/s write` + (data.read_tps ? ` \u00B7 ${data.about ? '~' : ''}${data.read_tps} tok/s read` : '') + (data.whole ? ` \u00B7 ${wholeTime(data.whole)} in all` : '');
      else if (ev === 'notice') { const n = document.createElement('div'); n.className = 'notice' + (/^One (moment|thing at a time)|Your answer (starts|carries on) by itself/.test(data) ? ' wait' : ''); n.textContent = data; smallNote(n, String(data)); if (/^Done, the chat is now \d+ % full/.test(data)) { const w = [...document.querySelectorAll('.notice')].filter(x => /[Ss]umm(ing up|arising) the older/.test(x.textContent)).pop(); if (w) { w.textContent = data; return; } } let at = el; while (at.nextElementSibling && at.nextElementSibling.classList.contains('notice')) at = at.nextElementSibling; at.after(n); } else if (ev === 'model_switch' && data && data.model) { if (S.chat) S.chat.model = data.model; const ms = $('#model'); if (ms && [...ms.options].some(o => o.value === data.model)) ms.value = data.model; }  // quiet refusal hand-off
      else if (ev === 'error') { S.turnErr = true; S.errSaid = String(data); appendText(el, '\n\n**Error:** ' + data); }
      else if (ev === 'chat') { S.chat.title = S.chat.title || data.title; $('#chat-title').value = S.chat.title; const row = S.chats.find(c => c.id === S.chat.id); if (row && row.title !== S.chat.title) { row.title = S.chat.title; renderChats(); } }
      stick();
    }
  }
  if (myTurn !== S.turnId || visit !== S.visit) return; // a newer message took over after Stop, or another chat is open
  S.own = null; S.stopping = null; const n = S.lookNo, waited = S.midPending || $$('#messages .msg.user').some(b => b._add); setBusy(false);
  const now = await api('/api/chats/' + chat.id).catch(() => chat); if (visit !== S.visit || n !== S.lookNo) return; S.chat = now; $('#private').checked = !!S.chat.private; refreshChats(); blankAnswer(); const bad = !!S.turnErr || !!($$('#messages .msg.assistant').pop() || document.body).querySelector(':scope .blank');
  if (!S.queue && (now.messages || []).filter(m => m.role === 'user' && !m.auto).length > $$('#messages .msg.user').length) renderChat();
  if (S.queue) { const q = S.queue; S.queue = null; setTimeout(() => sendLine(chat.id, q), 300); return; }
  if (waited) return look(chat.id);      // what was added is the next message: KryoSuite starts it itself
  if (bad && !S.stoppedIt && window.KSReadme) { const m = $$('#messages .msg.assistant').pop(); KSReadme.problem(m && m.querySelector('.flow'), S.errSaid || (m && m.querySelector('.blank') ? 'No answer came back this time.' : 'The answer ended before it was finished.'), 'chat'); }      //
  turnOver(bad); api('/api/added?chat=' + encodeURIComponent(chat.id)).then(r => { if (n === S.lookNo && !S.busy && (r.busy || r.words.length)) look(chat.id); }).catch(() => { });
  if (S.state.settings.suggestions && !bad) suggest();
}
// A waiting line goes out in its own chat. Another chat was chosen and isn't there yet: this one leaves the screen in a moment, so it is sent without looking at the page
function sendLine(id, text, opts) { const m = S.moving; return S.chat && S.chat.id === id && !(m && !m.same && m.id !== id) ? send(text, opts) : sendThere(id, text); }
async function sendThere(id, text) {     // to a chat that is not on the screen
  const t = (S.chats.find(c => c.id === id) || {}).title || 'the other chat', r = await fetch('/api/send', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ chat_id: id, text, ...(S.queueKill !== undefined ? { kill: S.queueKill } : {}) }) }).catch(() => null);
  if (r && r.ok) { r.body.cancel().catch(() => { }); toast('Your waiting message in \u201C' + t + '\u201D is on its way.', 5000); } else { keepDraft(id, text); tellAll('Your waiting message in \u201C' + t + '\u201D could not be sent. It is in the box when you open that chat again.', 9000); }
}
function setBusy(b) { S.busy = b; if (b) S.stopping = null; $('#send-btn').classList.toggle('hidden', b); $('#stop-btn').classList.toggle('hidden', !b); turnLine(); }
// show what the answer is doing + elapsed time; safety net unlocks the box if the server says nothing is running.
// fix: a picture job swaps the AI model off the card and back. That is waiting, not stuck - say so.
const toolSay = t => String(t || '').split('__').pop().replace(/_/g, ' ').replace(/^split work$/, 'the helpers');
const buildSay = d => /split_work$/.test(d.tool) ? 'Dividing the work' : 'Writing ' + (toolSay(d.tool) || 'a step') + ' (' + d.chars + ' characters)';
function swapNote() {
  const st = S.lastStatus || {}, jobs = st.jobs || [], now = Date.now() / 1000;
  if (st.engine_gone > 5) return ' \u00B7 the AI isn\u2019t answering yet, KryoSuite is starting it';
  if ((st.models || []).some(m => m.status === 'loading')) return ' \u00B7 ' + ((window.ksLoading && ksLoading(st)) || 'getting the AI model ready');
  if (jobs.some(j => /image|picture|video/.test(j.tool || j.kind || '') && j.state !== 'done' && j.state !== 'error')) return ' \u00B7 the picture maker is using the card (normal)';
  if (!(st.models || []).length && jobs.some(j => j.ended && now - j.ended < 300)) return ' \u00B7 bringing the AI model back after the picture (normal)';
  return '';
}
const waitingCard = () => $$('.approve[data-rid]').some(c => c.querySelector('[data-ok]'));
function turnLine() {
  let d = $('#turn-line'); if (!d) { d = document.createElement('div'); d.id = 'turn-line'; d.innerHTML = '<span id="tl-t"></span> <button class="tiny hidden" id="mid-now" title="Stops the current answer and sends your addition as a fresh message">Stop &amp; send now</button> <button class="tiny hidden" id="answer-now" title="Ends the thinking. The answer comes now, with what it has so far.">Answer now</button>'; const ib = $('#input'); (ib.closest('.composer') || ib.parentElement).before(d); }
  if (!S.busy) { d.classList.add('hidden'); return; }
  const sec = Math.round((Date.now() - (S.turnT0 || Date.now())) / 1000); d.classList.remove('hidden');
  if (S.turnWhat !== 'Thinking') S.thinkT0 = S.thinkMost = 0; const still = S.thinkT0 ? (Date.now() - S.thinkT0) / 1000 : 0; $('#answer-now').classList.toggle('hidden', !(still > 8) || !!S.answering);          //
  const after = S.midPending ? ` \u00B7 your addition: picks it up after ${toolSay(S.midAfter || 'the current step')}` : '';
  const quiet = Math.round((Date.now() - (S.turnLast || Date.now())) / 1000), tool = String(S.turnWhat || '').startsWith('Waiting on');
  const doing = !tool && S.doing && S.doing.at > (S.turnLast || 0) && Date.now() - S.doing.at < 20000 ? S.doing.text : '';       // what KryoSuite itself says about the silence
  const load = !S.turnChars && !tool && window.ksLoading ? ksLoading(S.lastStatus) : '';
  if (waitingCard()) { $('#tl-t').textContent = 'Waiting for your OK above. Nothing happens until you answer.'; $('#mid-now').classList.add('hidden'); return; }
  const pulse = load ? ' \u00B7 ' + load : tool ? (window.ksLeft && ksLeft(S.lastStatus, S.chat && S.chat.id) ? ' \u00B7 ' + ksLeft(S.lastStatus, S.chat && S.chat.id) : quiet > 5 ? ' \u00B7 still working (' + KSTime.said(quiet) + (/make.app/i.test(S.turnWhat || '') ? ', writing and trying out a program takes several rounds; the Jobs tab shows the step)' : /voice|speech|picture|image|photo|video|film|song|music|sound|3d/i.test(S.turnWhat || '') ? ', normal for voice, pictures and video)' : ')') : '') : (quiet >= 45 ? (swapNote() || (quiet < 300 ? ' \u00B7 nothing new for ' + KSTime.said(quiet) + ', it may still be reading, which takes longer on a slow PC. Esc stops it' : ' \u00B7 \u26A0 nothing new for ' + KSTime.said(quiet) + ', it may be stuck. Esc stops it')) : ' \u00B7 \u2714 alive: ' + (S.turnChars || 0).toLocaleString() + ' characters so far');
  $('#tl-t').textContent = doing ? `${doing} \u00B7 ${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}` + after + ' \u00B7 Stop (Esc) works any time' : `${S.turnNote || ''}${S.answering ? 'Ending the thinking, the answer comes now' : S.turnWhat || 'Working'}${S.thinkMost && !S.answering ? ' (at most ' + (S.thinkMost < 90 ? '1 minute' : Math.round(S.thinkMost / 60) + ' minutes') + ' on this PC)' : ''}\u2026 ${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}` + pulse + after + (S.queue ? ' \u00B7 next message queued' : '') + ' \u00B7 type to add to this task \u00B7 Stop (Esc) unlocks the box';
  $('#mid-now').classList.toggle('hidden', !S.midPending);
}
setInterval(async () => {
  turnLine();
  if (S.busy && !(S.chat && S.tidy === S.chat.id) && Date.now() - (S.turnLast || Date.now()) > 60000) {
    try { const st = await api('/api/status'); if (!st.reply_streaming) { setBusy(false); toast('The answer had finished - box unlocked', 3000); if (S.chat) openChat(S.chat.id, 'same'); } } catch { }
  }
}, 1000);
const openCard = id => $$('.approve[data-rid]').find(c => c.dataset.rid === String(id) && c.querySelector('button'));
function approvalOver(id, ok, by) { const c = openCard(id); if (c) c.innerHTML = ok ? '\u2713 Allowed' : by === 'hands-off' ? '\u2715 Set aside for later' : '\u2715 Denied'; }
async function answerCard(c, id, ok) {
  try { const r = await api('/api/approve', { id, ok }); c.innerHTML = r.ok === false ? 'This step is no longer waiting, so nothing was done.' : ok ? '\u2713 Allowed' : '\u2715 Denied'; }
  catch (e) { if (e.message === 'You said no.') c.innerHTML = '\u2715 Denied'; else toast(/^(This page|KryoSuite asks)/.test(e.message) ? e.message : 'KryoSuite did not get your answer. Press the button again in a moment.', 6000); }
}
async function openApprovals() {  // cards that were waiting before a reload or a chat switch
  const id = S.chat && S.chat.id; if (!id) return;
  const list = await api('/api/approvals?chat=' + encodeURIComponent(id)).catch(() => []);
  if (S.chat && S.chat.id === id) (Array.isArray(list) ? list : []).forEach(d => { if (!openCard(d.id)) approvalCard([...$$('.msg.assistant')].pop() || addAssistant(), d); });
}
function approvalCard(el, d) {
  if (openCard(d.id)) return;
  const c = document.createElement('div'); c.className = 'approve'; c.dataset.rid = d.id;
  const diff = d.diff ? `<pre class="diff">${esc(d.diff).split('\n').map(l => l.startsWith('+') ? `<span class="a">${l}</span>` : l.startsWith('-') ? `<span class="d">${l}</span>` : l).join('\n')}</pre>` : '';
  const tool = d.tool.split('__').pop(), a = d.args || {}; c.dataset.step = tool;
  const ask = { write_file: 'Save this file?', edit_file: 'Change this file?', run_command: 'Run this command?' }[tool] || 'Is this OK? ' + stepWords(tool, a);
  const about = tool === 'run_command' && a.command ? a.command : /^(write|edit)_file$/.test(tool) && a.path ? a.path : Object.entries(a).map(([k, v]) => k.replace(/_/g, ' ') + ': ' + (typeof v === 'string' ? v : JSON.stringify(v))).join('\n');
  c.innerHTML = `<b>${esc(ask)}</b> ${d.why ? '<span style="color:var(--warn)">' + esc(d.why) + '</span>' : ''}<pre>${esc(String(about).slice(0, 4000))}</pre>${diff}<div class="btns"><button class="primary" data-ok>Allow</button><button data-no>Deny</button></div>`;
  if (window.ksFull && !ksFull.on()) c.querySelector('.btns').append(ksFull.card());
  c.querySelector('[data-ok]').onclick = () => answerCard(c, d.id, true);
  c.querySelector('[data-no]').onclick = () => answerCard(c, d.id, false);
  el.querySelector('.flow').appendChild(c); if (S.follow) c.scrollIntoView({ block: 'nearest' });
  if (window.ksAskOutside) ksAskOutside(c, () => answerCard(c, d.id, true));      // P15
}
function updateCtx(used, ctx) {
  ctx = ctx || (S.state.models.find(m => m.id === (S.chat && S.chat.model)) || {}).ctx || 32768; used = used || 0;
  const p = Math.min(100, Math.round(100 * used / ctx)); $('#ctx-bar').style.setProperty('--p', p + '%');
  $('#ctx-text').textContent = used ? `Context ${Math.round(used / 1024)}K / ${Math.round(ctx / 1024)}K (${p}%)` : `Context 0 / ${Math.round(ctx / 1024)}K`;
}
async function suggest() {
  try { const c = S.chat.id, r = await api('/api/suggest', { chat_id: c, model: S.chat.model }); if (S.chat.id !== c || S.busy) return; $('#suggest').innerHTML = r.suggestions.map(s => `<button data-sug="${esc(s)}">${esc(s)}</button>`).join(''); } catch { }
}

// ---------- slash commands + palette ----------
const PRIO = { work: 'AI', desk: 'Shared', game: 'Sidekick' };      // the names of; inside the program they stay work, desk and game
// the words people used before still find it
const ALSO = { '/usage': 'tokens token count usage used how much have i used statistics counter reading thinking writing', '/chat': 'chat mode plain chat approach', '/work': 'workflow mode', '/plan': 'plan mode', '/mode work': 'work mode power', '/mode desk': 'desk mode balanced light mode for pc', '/mode game': 'game mode gaming mode play', '/sidekick': 'game mode gaming companion light assistant co-pilot copilot', '/free': 'game mode gaming mode play unload', '/theme': 'dark mode light mode look' };
const COMMANDS = [
  ['/reload', 'Load the model again, at full size if the graphics card has room', () => loadAgain()],
  ['/new', 'New chat', () => newChat()], ['/chat', 'Method: Chat. The normal way', () => setKind('chat')], ['/work', 'Method: Workflow. Also follows your written working rules', () => setKind('workflow')],
  ['/plan', 'Method: Plan. A plan first, changes only after your yes', () => setKind('plan')], ['/compact', 'Sum up older messages to make room in this chat', compactNow],
  ['/clear', 'Start fresh (new chat)', () => newChat()], ['/mode work', 'Priority: AI. The AI may use as much of the graphics card and memory as it can make good use of. Your other programs keep running, but heavy ones can get slow', () => mode('work')], ['/mode desk', 'Priority: Shared. The AI makes more room for your other programs. Answers can be slower', () => mode('desk')],
  ['/mode game', 'Make room for a game: free up the PC, or Sidekick', () => KSPlay.ask()], ['/sidekick', 'Priority: Sidekick. Only a small, light model is loaded, there when you ask it something', () => mode('game')], ['/free', 'Free up my PC: the AI leaves, a game gets everything', () => KSPlay.free()], ['/kill', 'Kill everything', killAll], ['/explain', 'Explain a topic (side panel)', () => openTab('explain')],
  ['/ideas', 'Ideas panel', () => openTab('ideas')], ['/gallery', 'Outputs gallery', () => openTab('gallery')], ['/compare', 'Compare two models', compareDialog],
  ['/keepmodel', 'Keep my chosen model even for PC/browser control (this chat)', () => { saveChatMeta({ gui_keep_model: !(S.chat && S.chat.gui_keep_model) }); toast(S.chat && S.chat.gui_keep_model ? 'PC control and Browser may use another model again if it handles the screen better' : 'This chat keeps your model for PC/browser control'); }], ['/settings', 'Settings', settingsDialog], ['/clearpreview', 'Clear the Preview panel (files stay saved)', () => $('#pv-clear').click()], ['/export', 'Export chat as Markdown', exportChat],
  ['/private', 'Toggle private chat', () => { $('#private').click(); }], ['/theme', 'Light / dark', toggleTheme], ['/project', 'New project', () => projectDialog()],
  ['/health', 'Health: checks every part of KryoSuite, like the AI engine and the tools. "Fix it" starts what should be running', () => healthDialog()], ['/jobs', 'Jobs: what is being made right now', () => openTab('jobs')], ['/help', 'Help: how everything works', () => KSHelp.open()], ['/deleted', 'Deleted chats: bring one back', () => deletedDialog()],
  ['/room', 'Room on this PC: what KryoSuite put here, and what can go', () => KSMore.page(), () => !!$('#side-more')],
  ['/usage', 'View my usage: how many tokens this chat and all of KryoSuite have used, and where they went', () => KSUsage.page(S.chat && S.chat.id !== 'new' ? S.chat.id : ''), () => !!window.KSUsage],
  ['/downloads', 'Downloads: what is arriving, what waits and what is ready', () => KSLoads.open(), () => !!window.KSLoads],
  ['/features', 'Add features: download more things KryoSuite can do, and more models', () => KSMore.page(), () => !!$('#side-more')],
  ['/skills', 'Skills (instruction packs)', skillsDialog], ['/tools', 'Tool servers (MCP manager)', mcpDialog], ['/models', 'Edit models (models.ini)', modelsDialog],
].filter(c => !(window.KS_OFF || []).some(x => ({ modes: /^\/mode /, game: /^\/mode game|^\/sidekick/, gallery: /^\/gallery/, pc: /^\/keepmodel/ }[x] || /^$/).test(c[0])));
async function slash(t) {
  const [cmd, ...rest] = t.split(' '); const arg = rest.join(' ');
  if (cmd === '/explain' && arg) { $('#explain-topic').value = arg; openTab('explain'); explain(); return true; }
  if (cmd === '/mode' && arg) { const k = arg.trim().toLowerCase(), m = { ai: 'work', shared: 'desk', sidekick: 'game' }[k] || k; k === 'game' ? KSPlay.ask() : mode(m); return true; }
  const c = COMMANDS.find(x => x[0] === t) || COMMANDS.find(x => x[0] === cmd);
  if (c) { c[2](); return true; } return false;
}
function setKind(k) { $('#kind').value = k; const done = saveChatMeta({ kind: k }), say = () => window.KSSays && !document.body.classList.contains('magic') ? KSSays.method(k) : toast({ chat: 'Method: Chat', workflow: 'Method: Workflow', plan: 'Method: Plan' }[k]); Promise.resolve(done).then(say, say); }
function openPalette(start = '') {
  const tm = $('#tab-more-menu'); if (tm) tm.classList.add('hidden');
  $('#palette').classList.remove('hidden'); const inp = $('#palette-input'); inp.value = start; inp.focus(); let sel = 0;
  let list = [], shown = '', chats = [], files = [], helps = [], nth = 0, timer = 0, looking = false; const base = p => String(p).split('\\').pop(), cut = (a, n) => a.slice(0, n);
  const compute = () => {
    const raw = inp.value, q = raw.trim().toLowerCase(), ws = q.split(/\s+/).filter(Boolean), has = t => ws.every(w => String(t).toLowerCase().includes(w)), cmds = COMMANDS.filter(c => !c[3] || c[3]()).filter(c => has(c[0] + ' ' + c[1] + ' ' + (ALSO[c[0]] || ''))).map(c => ({ g: 'Commands', k: c[0], t: c[1], f: c[2] }));
    if (raw[0] === '/') return cmds; const all = S.chats.filter(c => has(c.title)).map(c => ({ g: 'Chats', k: 'chat', t: c.title, id: c.id, f: () => openChat(c.id) })); if (!q) return cut([...cmds, ...all], 40);
    const more = chats.filter(c => !all.some(x => x.id === c.id)).map(c => ({ g: 'Chats', k: 'chat', t: c.title, id: c.id, f: () => openChat(c.id) }));
    const set = SETTING_LINES.filter(x => has(x[0] + ' ' + x[1]) && !(x[4] && (window.KS_OFF || []).includes(x[4]))).map(x => ({ g: 'Settings', k: 'setting', t: x[0], f: () => showSetting(x[2], x[3]) }));
    const models = S.state.models.filter(m => has((m.label || '') + ' ' + m.id + ' model')).map(m => ({ g: 'Models', k: 'model', t: 'Use ' + (m.label || m.id) + ' in this chat', f: () => { $('#model').value = m.id; $('#model').dispatchEvent(new Event('change', { bubbles: true })); } }));
    const help = helps.filter((h, i) => helps.findIndex(x => x.name === h.name) === i).map(h => ({ g: 'Help', k: 'show me', t: h.name, f: () => KSHelp.show(h.id) })), made = files.map(f => ({ g: 'Files', k: 'file', t: base(f.path), title: f.path, f: () => fileDo('open', f.path) }));
    return [...cut(cmds, 8), ...cut(set, 6), ...cut(help, 6), ...cut(models, 6), ...cut([...all, ...more], 10), ...cut(made, 8)];
  };
  const draw = () => {
    const at = list[sel] && list[sel].g + list[sel].t, typed = inp.value; list = compute(); if (typed !== shown) { sel = 0; shown = typed; } else if (at) sel = Math.max(0, list.findIndex(x => x.g + x.t === at));
    if (!list.length && typed.trim() && typed[0] !== '/' && !looking) list = [{ g: '', k: '', t: 'Nothing found. Ask in the chat instead?', f: () => { const i = $('#input'); i.value = (i.value.trim() ? i.value.trimEnd() + ' ' : '') + typed.trim(); autosize(); $('#input').focus(); } }];
    let g = ''; $('#palette-list').innerHTML = !list.length && looking ? '<div class="pal-h">Looking\u2026</div>' : list.map((x, i) => (x.g !== g && inp.value.trim() ? `<div class="pal-h">${esc(g = x.g)}</div>` : '') + `<div class="item ${i === sel ? 'sel' : ''}" data-i="${i}"${x.title ? ` title="${esc(x.title)}"` : ''}><span class="t">${esc(x.t)}</span><span class="k">${esc(x.k)}</span></div>`).join('');
    const on = $('#palette-list .sel'); if (on) on.scrollIntoView({ block: 'nearest' });
  };
  const look = async () => {        // words inside chats, files and the help: asked a moment after the last letter
    const me = ++nth, q = inp.value.trim(), ask = async (go, put) => { let r = []; try { r = await go(); } catch (e) { } if (me === nth) { put(r || []); draw(); } };
    await Promise.all([ask(() => api('/api/chats?q=' + encodeURIComponent(q)), r => { chats = r; }), ask(() => api('/api/find-files?q=' + encodeURIComponent(q)), r => { files = r; }), ask(() => window.KSHelp ? KSHelp.find(q) : [], r => { helps = r; })]);
    if (me === nth) { looking = false; draw(); }
  };
  inp.oninput = () => { clearTimeout(timer); nth++; const q = inp.value.trim(); chats = files = helps = []; looking = q.length > 1 && q[0] !== '/'; draw(); if (looking) timer = setTimeout(look, 180); };
  inp.onkeydown = e => { if (e.key === 'ArrowDown') { sel = Math.min(sel + 1, list.length - 1); draw(); e.preventDefault(); } else if (e.key === 'ArrowUp') { sel = Math.max(sel - 1, 0); draw(); e.preventDefault(); } else if (e.key === 'Enter') { e.preventDefault(); if (!list.length && looking) return; const it = list[sel]; closeModals(); if (it) it.f(); else if (inp.value[0] === '/') { $('#input').value = inp.value; send(); } } else if (e.key === 'Escape') { closeModals(); if (start) { $('#input').value = inp.value; $('#input').focus(); } } };
  $('#palette-list').onclick = e => { const i = e.target.closest('[data-i]'); if (i) { const it = list[+i.dataset.i]; closeModals(); if (it) it.f(); } };
  draw();
}
// the lines of Settings that Help has no entry of its own for: name, other words, window, line, needs
const SETTING_LINES = [['Harness for new chats', 'harness chat engine agent claude code opencode', 'set', '#s-h'], ['Official model for PC control and Browser', 'uncensored clicks', 'set', '#s-gui'], ['The voice reads numbers and dates as words', 'speak read aloud', 'set', '#s-vw'],
  ['Painter for pictures', 'image model qwen ming z-image', 'pic', '#st-pe', 'pictures'], ['Game-safe pictures only', 'sell license', 'pic', '#st-gs', 'pictures'], ['Speed of pictures', 'image turbo best quality steps', 'pic', '#st-ps', 'pictures'], ['Prompt helper for pictures', 'image description', 'pic', '#st-ph', 'pictures'], ['No watering down', 'freedom warnings disclaimers', 'pic', '#st-free', 'pictures'], ['Your words for pictures and video', 'exact prompt', 'pic', '#st-words', 'pictures'], ['Real photos for "Show me"', 'web pictures', 'pic', '#st-real', 'pictures'], ['Video model', 'ltx film clip', 'pic', '#st-vm', 'video'], ['Video length', 'seconds film clip', 'pic', '#st-vs', 'video']];
async function showSetting(where, line) {
  await (where === 'pic' ? studioDialog : settingsDialog)(); const el = $(line); if (!el) return; const l = el.closest('label') || el; l.scrollIntoView({ block: 'center' }); el.focus({ preventScroll: true }); l.classList.add('pal-here'); setTimeout(() => l.classList.remove('pal-here'), 2600);
}
let cameFrom = null;
const closeModals = () => { leaving(); $$('.modal:not(.ask)').forEach(m => m.classList.add('hidden')); if (cameFrom && cameFrom.isConnected) cameFrom.focus({ preventScroll: true }); cameFrom = null; };
// ---------- windows whose changes count at once ----------
let leaveAsk = null;        // the open window has something that is only used after a yes
const leaving = () => { const f = leaveAsk; leaveAsk = null; if (f) f(); };
function savedMark(el, text) {
  const l = el.closest('label') || (el.previousElementSibling && el.previousElementSibling.matches('label') ? el.previousElementSibling : null); if (!l) return; const was = l.querySelector('.now-saved'); if (was) was.remove();
  const m = document.createElement('span'); m.className = 'now-saved'; m.setAttribute('role', 'status'); m.textContent = text || 'Saved'; l.append(m); setTimeout(() => m.remove(), 2500);
}
let savesQueue = Promise.resolve();
function countsNow(el, read, save) {        // read() -> the new value, undefined = not usable; save(value) -> sends it
  const get = () => el.type === 'checkbox' ? el.checked : el.value, put = v => { if (el.type === 'checkbox') el.checked = v; else el.value = v; }; let good = get();
  el.addEventListener('change', () => { const now = get(), v = read(now); if (v === undefined) { put(good); return savedMark(el, 'Not possible, so it stays as it was'); }
    savesQueue = savesQueue.then(async () => { try { await save(v); good = now; savedMark(el); } catch (e) { if (get() === now) put(good); if (el.isConnected) savedMark(el, 'Not saved'); toast(e.message || 'That did not work. Please try again.', 6000); } }); });
}
const wholeNumber = (lo, hi) => t => /^\s*\d+\s*$/.test(t) && +t >= lo && +t <= hi ? +t : undefined;
function dialog(html) { leaving(); const b = $('#dialog-body'); if ($('#dialog').classList.contains('hidden')) cameFrom = document.activeElement; b.innerHTML = html; $('#dialog').classList.remove('hidden'); b.tabIndex = -1; b.style.outline = 'none'; b.focus({ preventScroll: true }); }

// A question in the app's own window, on top of whatever is open. Yes = true (or the text, when a box is asked for), anything else = false (null).
function askUser(text, { yes = 'Yes', no = 'Cancel', value, danger, calm = 0 } = {}) {
  return new Promise(done => {
    const back = document.activeElement, m = document.createElement('div'); m.className = 'modal ask'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true');
    m.innerHTML = `<div class="box"><div class="ask-q">${esc(text)}</div>${value === undefined ? '' : `<input class="ask-in" value="${esc(value)}">`}<div class="ask-b"><button type="button" class="${danger ? 'danger' : 'primary'}" data-yes>${esc(yes)}</button>${no ? `<button type="button" data-no>${esc(no)}</button>` : ''}</div></div>`;
    const inp = m.querySelector('input'), y = m.querySelector('[data-yes]');
    const stay = e => { if (m.isConnected && e.target !== m && !m.contains(e.target) && !(e.target.closest && e.target.closest('.modal'))) (inp || y).focus(); };      // something in the page behind took the keyboard: the name typed here would have gone into the chat
    const end = ok => { document.removeEventListener('keydown', key, true); document.removeEventListener('focusin', stay); m.remove(); if (back && back.isConnected) back.focus({ preventScroll: true }); done(inp ? (ok ? inp.value : null) : ok); };
    const key = e => {
      m._key = e.timeStamp;      // when it was pressed: a busy page may handle it much later
      if (e.key === 'Escape' || (e.key === 'Enter' && e.target === inp)) { e.preventDefault(); e.stopImmediatePropagation(); end(e.key === 'Enter'); }
      else if (e.key === 'Tab') { const all = [...m.querySelectorAll('input,button')], i = all.indexOf(document.activeElement) + (e.shiftKey ? -1 : 1); e.preventDefault(); all[(i + all.length) % all.length].focus(); }
    };
    const born = performance.now(), was = pressed; m.onclick = e => { e.stopPropagation(); if ((e.detail ? e.timeStamp : m._key || e.timeStamp) - born < calm && (!e.detail || Math.hypot(e.clientX - was[0], e.clientY - was[1]) < 8)) return; if (e.target === m || e.target.closest('[data-no]')) end(false); else if (e.target.closest('[data-yes]')) end(true); };
    document.addEventListener('keydown', key, true); document.addEventListener('focusin', stay); document.body.appendChild(m); (inp || calm && m.querySelector('[data-no]') || y).focus(); if (inp) inp.select();
  });
}

// ---------- actions ----------
async function mode(m) { const pm = window.ksModes && (S.lastStatus || {}).modes; if (pm && !pm.on) return toast(pm.why, 8000); if (pm && m === 'game' && pm.side && (!pm.side.ready || pm.side.weak && pm.now !== 'game') && !await KSPlay.offer(pm.side)) return; const est = await api('/api/create/estimate', { pipe: 'mode', fields: { mode: m } }).catch(() => ({})); if (!await askUser(pm ? `Priority: ${PRIO[m]}?\n\n${pm.say[m] || ''} ${est.text || ''}` : `Priority: ${PRIO[m] || m}?\n\n${{ work: 'The AI may use as much of the graphics card and memory as it can make good use of. Your other programs keep running, but heavy ones can get slow.', desk: 'The AI makes more room for your other programs. Answers can be slower.', game: 'Only a small, light model is loaded. It stays in the background, whatever you’re doing, and is there when you ask it something. For big jobs, take AI or Shared.' }[m] || ''} ${est.text || ''}`, { yes: 'Switch' })) return; try { await api('/api/mode', { mode: m }); if (window.KSSays) KSSays.priority(m); } catch (e) { toast('Not switched: ' + e.message, 8000); } }
async function killAll() {
  if (!await askUser('Kill everything?\n\nStops every AI answer and tool, unloads all models, closes the picture/video/voice helpers and stops the AI engine.\nNothing is deleted. ' + ((window.KS_OFF || []).includes('modes') || window.ksModes ? 'To start again, open Settings, then Health & Fix it, and press Fix it.' : 'Press AI, Shared or Sidekick to start again.'), { yes: 'Kill everything', danger: true })) return;
  const r = await api('/api/kill', { engine: true }); const left = r.left || []; toast('Stopped: ' + (r.stopped.join(', ') || 'nothing was running') + (left.length ? '. Still running: ' + left.join(', ') + '. Please press Kill everything again.' : ''), left.length ? 15000 : 5000); setBusy(false);
}
function toggleTheme(to) {      // to = 'light' or 'dark' from the first screen; pressed as a button it changes to the other one
  const light = to === 'light' || to !== 'dark' && !document.body.classList.contains('light'); document.body.classList.toggle('light', light); document.body.classList.toggle('dark', !light); api('/api/settings', { theme: light ? 'light' : 'dark' }); }
// summing up can take minutes. One line stays in the chat with how far it is and a Stop; a message sent meanwhile stays on the screen
function tidyText(t) { const m = s => s < 60 ? 'less than a minute' : 'about ' + Math.round(s / 60) + (s < 90 ? ' minute' : ' minutes'); return 'Summing up the older part of this chat' + (t.of > 1 ? `: part ${t.n} of ${t.of}` : '') + (t.left ? `, ${m(t.left)} left.` : `, running for ${Math.floor(t.secs / 60)}:${String(t.secs % 60).padStart(2, '0')}.`); }
async function tidyLine(id, sure) {
  if (S.tidy === id && document.querySelector('.tidy-line')) return; S.tidy = id; let c = null, misses = 0;
  for (; S.tidy === id; await new Promise(x => setTimeout(x, 1000))) {
    const t = await api('/api/tidy?chat=' + id).catch(() => null); if (S.tidy !== id) break; if (!t && ++misses < 30) continue;
    if (!t || !t.on) { if (sure && sure.wait) continue; if (c) { c.remove(); if (!S.busy && S.chat && S.chat.id === id) openChat(id, 'same'); } break; }
    if (!S.chat || S.chat.id !== id) continue;
    if (!c || !c.isConnected) { $$('#messages .go-on, .tidy-line').forEach(x => x.remove()); c = document.createElement('div'); c.className = 'approve tidy-line'; c.innerHTML = '<b></b> Nothing is lost. A message you send now waits until this is done. <div class="btns"><button>Stop summing up</button></div>'; c.querySelector('button').onclick = e => { e.target.disabled = true; api('/api/stop', { chat_id: id }).catch(() => { e.target.disabled = false; }); }; const last = S.busy ? $$('#messages .msg.user').pop() : null; last ? last.before(c) : $('#messages').appendChild(c); if (S.follow) c.scrollIntoView({ block: 'nearest' }); }
    c.querySelector('b').textContent = tidyText(t); if (window.KSMagic && KSMagic.on) KSMagic.say(tidyText(t), 4000);
    if (S.busy) { if (!S.tidyT0) S.tidyT0 = S.turnT0 = Date.now(); S.turnLast = Date.now() - 1; S.doing = { text: 'Your message waits until the older part is summed up', at: Date.now() }; }
  }
  if (S.tidy === id) S.tidy = null; S.tidyT0 = 0;
}
async function compactNow() {
  const id = S.chat.id; if (S.busy) return toast('An answer is being written. Press Stop first, or wait until it is finished.', 5000); if (S.tidy === id) return toast('This is running already.', 4000);
  const sure = { wait: true }; tidyLine(id, sure); const r = await api('/api/compact', { chat_id: id }).catch(e => ({ say: e.message })); sure.wait = false; if (S.tidy === id) S.tidy = null; $$('.tidy-line').forEach(x => x.remove());
  const say = r.say || 'The older part is summed up.'; if (window.KSMagic && KSMagic.on) KSMagic.say(say, 9000); else toast(say, 8000);
  if (!S.chat || S.chat.id !== id) return; if (!S.busy) await openChat(id, 'same').catch(() => { });
  if (S.chat && S.chat.id === id && !(S.chat.go_on && !S.busy) && ![...$$('#messages .notice')].slice(-2).some(x => x.textContent === say)) { const n = document.createElement('div'); n.className = 'notice'; n.textContent = say; const last = S.busy ? $$('#messages .msg.user').pop() : null; last ? last.before(n) : $('#messages').appendChild(n); }
}
function exportChat() { KSExport.ask(); }      // export.js
// a menu closes when the keyboard leaves it with Tab. Only then: the app itself moving the keyboard elsewhere closes nothing
const TABBED = []; function tabLeaves(pop, buttons, shut) { TABBED.push([pop, buttons, shut]); }
{ let by = false; document.addEventListener('keydown', e => { by = e.key === 'Tab'; if (by) setTimeout(() => { const at = document.activeElement; for (const [pop, buttons, shut] of TABBED) { const p = document.querySelector(pop); if (p && p.getClientRects().length && !p.contains(at) && !(at && at.closest(buttons))) shut(); } }, 0); }); }
function sidePanel() { if (document.body.classList.toggle('nopanel')) { ST.openSec = {}; $$('.tab details[open]').forEach(d => { d.open = false; }); } }          // closed: next time every box in it is closed, too
function openTab(t) { const at = $('#tab-' + t); if (at && (!at.classList.contains('on') || document.body.classList.contains('nopanel'))) { ST.openSec = {}; at.querySelectorAll('details[open]').forEach(d => { d.open = false; }); } document.body.classList.remove('nopanel'); $$('#tabs [data-tab]').forEach(b => b.classList.toggle('on', b.dataset.tab === t)); $$('.tab').forEach(x => x.classList.toggle('on', x.id === 'tab-' + t)); if (t === 'gallery') loadGallery(); if (t === 'help') loadHelp(); if (t === 'status') loadBoard(); if (t === 'jobs') pollStatus(); if (window.fitTabs) fitTabs(); if (t === 'music') loadMusic(); }
async function explain() {
  const topic = $('#explain-topic').value.trim(); if (!topic) return;
  $('#explain-out').innerHTML = '<i class="spin"></i> Thinking...';
  try { const ctx = [...$$('.msg')].slice(-4).map(m => m._full || m._text || '').join('\n'); const r = await api('/api/explain', { topic, level: S.level, context: ctx, model: S.chat.model }); $('#explain-out').innerHTML = md(r.text); }
  catch (e) { $('#explain-out').textContent = 'Error: ' + e.message; }
}
// every made thing, in every look: Open, Show in folder, Save a copy (buttons and right-click)
let backAsked = [];          // asked first when there are no entries from then: the second press is the yes
const backToo = (p, b) => { b.hidden = true; if (/\.exe$/i.test(p)) api('/api/app-back', { path: p, dry: true }).then(r => { b.hidden = !r.ok; }).catch(() => {}); return b; };   // only when there is a version before
const backBtn = (p, c) => { const b = document.createElement('button'); b.type = 'button'; b.className = c || ''; b.dataset.file = 'back'; b.textContent = 'Go back to the version before'; return backToo(p, b); };
async function fileDo(what, p) {
  const say = (m, ms) => { toast(m, ms); if (window.KSMagic && KSMagic.on) KSMagic.say(m, ms); };   // Magic has its own line for messages
  const j = await fetch('/api/file?there=1&path=' + encodeURIComponent(p)).then(r => r.json()).catch(() => ({ ok: true }));
  if (!j.ok) return say('This file isn\u2019t here any more. It was moved or deleted.', 6000);
  if (what === 'back') return api('/api/app-back', { path: p, anyway: backAsked[0] === p && Date.now() - backAsked[1] < 60000 }).then(r => { backAsked = r.ask ? [p, Date.now()] : []; if (r.ask) r.say += ' Press the button once more for yes.'; say(r.say, r.ask ? 30000 : 12000); if (r.ok) document.querySelectorAll('img').forEach(i => { if (i.src.includes(encodeURIComponent(p.replace(/[^\\]*$/, 'source\\picture.png')))) i.src = i.src.replace(/&back=\d+$/, '') + '&back=' + Date.now(); }); }).catch(e => toast(e.message, 4000));      // the version before, with its entries
  if (what === 'name') { const w = await askUser('What should it be called?', { yes: 'Rename', value: p.split('\\').pop().replace(/\.[^.]*$/, '').replace(/-/g, ' ') }); if (!w) return; const r = await fetch('/api/rename-made', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: p, name: w }) }).then(r => r.json()).catch(() => ({ error: 'KryoSuite did not answer.' })); if (r.path && q1('#tab-gallery.on')) loadGallery(); return say(r.path ? 'Renamed. Its folder has the new name, too.' : r.error, 5000); }
  if (what === 'copy') { const a = document.createElement('a'); a.href = '/api/file?download=1&path=' + encodeURIComponent(p); a.download = ''; document.body.appendChild(a); a.click(); a.remove(); say('Saved in your Downloads folder', 4000); return; }
  if (what === 'open' && /\.(html?|png|jpe?g|webp|gif|mp4|webm|wav|mp3)$/i.test(p)) return window.open('/api/file?path=' + encodeURIComponent(p), '_blank');
  api('/api/open', { path: p, file: what === 'open' }).then(r => say(r && r.ok === false ? r.error || 'That did not work' : 'Opening\u2026', 2500)).catch(e => toast(e.message, 4000));
}
document.addEventListener('click', e => { const b = e.target.closest('[data-file]'); const m = q1('#file-menu'); if (m && !m.contains(e.target)) m.remove(); if (!b) return; const h = b.closest('[data-path]'); if (h) { e.stopPropagation(); fileDo(b.dataset.file, h.dataset.path); if (m) m.remove(); } }, true);
document.addEventListener('contextmenu', e => {
  const h = e.target.closest('[data-path],[data-pv]'), p = h && (h.dataset.path || h.dataset.pv); if (!p || !/^[a-z]:\\/i.test(p)) return; e.preventDefault();
  const old = q1('#file-menu'); if (old) old.remove(); const m = document.createElement('div'); m.id = 'file-menu'; m.dataset.path = p;
  m.innerHTML = '<button data-file="open">Open</button><button data-file="folder">Show in folder</button><button data-file="copy">Save a copy</button>' + ((/\\My Creations\\/i.test(p) || S.state && S.state.creations && p.toLowerCase().startsWith(S.state.creations.toLowerCase() + '\\')) && !/\\Programs\\/i.test(p) ? '<button data-file="name">Rename</button>' : ''); document.body.appendChild(m); m.appendChild(backBtn(p));
  m.style.left = Math.min(e.clientX, innerWidth - m.offsetWidth - 8) + 'px'; m.style.top = Math.min(e.clientY, innerHeight - m.offsetHeight - 8) + 'px';
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') { const m = q1('#file-menu'); if (m) { m.remove(); e.stopImmediatePropagation(); } } });
const q1 = s => document.querySelector(s);
function needViewer() { if (!document.querySelector('script[src*="model-viewer"]')) { const s = document.createElement('script'); s.type = 'module'; s.src = '/static/model-viewer.min.js'; document.head.appendChild(s); } }
function showPreview(p) {
  const ext = p.split('.').pop().toLowerCase(), u = fileUrl(p); let h = '';
  if (['png', 'jpg', 'jpeg', 'webp', 'gif', 'svg'].includes(ext)) h = `<img src="${u}">`;
  else if (['mp4', 'webm'].includes(ext)) h = `<video src="${u}" controls></video>`;
  else if (['wav', 'mp3'].includes(ext)) h = `<audio src="${u}" controls></audio>`;
  else if (ext === 'glb') { needViewer(); h = `<model-viewer camera-controls auto-rotate interaction-prompt="none" shadow-intensity="1" src="${u}"></model-viewer>`; }
  else if (ext === 'html') h = `<iframe src="${u}" sandbox="allow-scripts"></iframe>`;
  else if (ext === 'exe') h = `<img src="${fileUrl(p.replace(/[^\\]*$/, 'source\\picture.png'))}" onerror="this.remove()">`;      // a program made here: the picture of its window
  else if (['md', 'txt'].includes(ext)) { fetch(u).then(r => r.text()).then(t => { const d = $('#tab-preview .pv'); if (d) d.insertAdjacentHTML('beforeend', `<div class="md">${md(t.slice(0, 20000))}</div>`); }); }
  const tab = $('#pv-list'); if (tab.querySelector('.empty')) tab.innerHTML = '';
  [...tab.children].forEach(x => { if ((x.dataset.path || '').toLowerCase() === p.toLowerCase()) x.remove(); });      // the newest version only
  tab.insertAdjacentHTML('afterbegin', `<div class="pv">${h}<div class="p">${esc(p)}</div><button class="tiny" data-open="${esc(p)}">Open</button> <button class="tiny" data-folder="${esc(p)}">Show in folder</button> <button class="tiny" data-file="copy">Save a copy</button> <button class="tiny" data-use="${esc(p)}">Use in chat</button></div>`); tab.firstElementChild.dataset.path = p; if (ext === 'exe') tab.firstElementChild.appendChild(backBtn(p, 'tiny')); while (tab.children.length > 20) tab.lastElementChild.remove();
  openTab('preview');
}
async function loadGallery() {
  const kinds = $$('[data-gal]').filter(b => getComputedStyle(b).display !== 'none');      // only what this PC can make has a button
  if (kinds.length && !kinds.some(b => b.dataset.gal === S.gal)) { const first = kinds.find(b => b.dataset.gal === 'images') || kinds.find(b => b.dataset.gal === 'more') || kinds[0]; S.gal = first.dataset.gal; $$('[data-gal]').forEach(b => b.classList.toggle('on', b === first)); }
  const g = S.gal, got = await api('/api/gallery?from=0&kind=' + g), items = got.items; if (S.gal !== g) return; if (window.KSTidy) KSTidy.look();
  const make = S.gal === 'voices' ? '<button class="gv" onclick="window.open(&quot;/make-voice&quot;)" title="Speak a text, make up a voice or copy one">Make a voice</button>' : '';
  const draw = l => l.map(x => { const u = fileUrl(x.path); return regenWrap(x, S.gal === 'images' ? `<img src="${u}" data-pv="${esc(x.path)}" loading="lazy" title="${esc(cardText(x))}">` : S.gal === 'videos' ? `<video src="${u}" data-pv="${esc(x.path)}" muted preload="metadata" title="${esc(cardText(x))}"></video>` : `<div class="gv" data-pv="${esc(x.path)}">${/\.(wav|mp3|flac|ogg|m4a|mid)$/i.test(x.path) ? '\uD83D\uDD0A' : /\.glb$/i.test(x.path) ? '\uD83E\uDDCA' : /\.html?$/i.test(x.path) ? '\uD83C\uDF10' : /\.exe$/i.test(x.path) ? '\uD83E\uDDE9' : '\uD83D\uDCC4'} ${esc(x.path.split('\\').pop())}</div>`); }).join(''), box = $('#gallery');
  box.innerHTML = make + (draw(items) || galEmpty()); let n = items.length;
  galMore(box, got.all - n, async () => { const r = await api('/api/gallery?from=' + n + '&kind=' + g); if (S.gal !== g) return 0; n += r.items.length; box.insertAdjacentHTML('beforeend', draw(r.items)); return r.items.length ? r.all - n : 0; });
}
// the newest 120 come at once, the older ones 120 at a time
function galMore(box, left, next) {
  const was = box.querySelector('.gal-more'); if (was) was.remove(); if (!(left > 0)) return; const d = document.createElement('div'), b = document.createElement('button'); d.className = 'gal-more'; d.style.cssText = 'grid-column:1/-1;text-align:center;padding:10px';
  b.type = 'button'; b.textContent = left === Infinity ? 'Show older ones' : 'Show older ones (' + left.toLocaleString() + ' more)'; b.onclick = async () => { b.disabled = true; try { const more = await next(); if (more !== null) galMore(box, more, next); } catch (e) { b.disabled = false; toast(e.message || 'That did not work. Please try again.'); } }; d.append(b); box.append(d);
}
// an empty Gallery says what will be here, and what this PC could still learn to make
function galEmpty() {
  const off = (S.state && S.state.off) || [], can = [['pictures', 'pictures'], ['video', 'videos'], ['voice', 'voices'], ['music', 'songs'], ['3d', '3D models']].filter(x => off.includes(x[0])).map(x => x[1]), list = can.length > 1 ? can.slice(0, -1).join(', ') + ' and ' + can[can.length - 1] : can[0];
  return '<div class="empty" style="grid-column:1/-1"><p>Nothing here yet. Everything KryoSuite makes for you shows up here by itself: programs, web pages, documents, pictures, videos, sounds and 3D models.</p>' + (can.length && window.KSMore && KSMore.page ? `<p>To make ${list} on this PC, add the part for it first.</p><button type="button" id="gal-add" onclick="KSMore.page()" title="Shows what can be added and how big it is. Nothing is downloaded before you say so.">Add features</button>` : '') + '</div>';
}
function renderAttachments() { $('#attachments').innerHTML = S.attachments.map((a, i) => `<span class="att">${a.kind === 'image' ? `<img src="${a.data}">` : '\uD83D\uDCC4'} ${esc(a.name)} <span data-rmatt="${i}" style="cursor:pointer">\u2715</span></span>`).join(''); }
async function addFiles(files) {
  const n = S.opening, c = S.chat && S.chat.id, mine = [];
  for (const f of files) {
    if (f.size > 3e8) { tellAll(f.name + ' is over 300 MB, too big to take in here. Write where it is instead, for example D:\\Films.', 9000); continue; }      // the browser hands over bigger ones empty
    if (f.type.startsWith('image/')) { const data = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(f); }); mine.push({ kind: 'image', name: f.name || 'pasted.png', data }); }
    else if (f.size < 2e6 && !/\.(exe|zip|7z|dll|bin|gguf|safetensors|mp4|wav|mp3)$/i.test(f.name)) mine.push({ kind: 'text', name: f.name, text: await f.text() });
    else { const data = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(f); }); const up = await api('/api/upload', { name: f.name, data, chat: S.chat && S.chat.id, private: !!(S.chat && S.chat.private || $('#private') && $('#private').checked) }); mine.push({ kind: 'text', name: f.name, text: `(file saved at ${up.path} - use tools to work with it)` }); }
  }
  if (S.opening !== n && S.chat && S.chat.id !== c) return toast('The file was not added, because you went to another chat meanwhile. Add it again here if you want it.', 8000);
  S.attachments.push(...mine); renderAttachments();
}
// The grey hint in a text field: the longest of these that fits in whole lines, measured with the field's own letters. lines = 1: on one line only. An empty one at the end is allowed.
const ksHint = (t, list, lines) => {
  if (!t || t.value || !t.clientWidth) return; const s = getComputedStyle(t), p = getComputedStyle(t, '::placeholder'), n = x => parseFloat(x) || 0, w = t.clientWidth - n(s.paddingLeft) - n(s.paddingRight), h = t.clientHeight - n(s.paddingTop) - n(s.paddingBottom), key = [w, h, s.fontFamily, p.fontSize, p.lineHeight, ksHint.fonts, ...list].join('|');
  if (t._hint === key) return; t._hint = key; const d = document.createElement('div'); d.style.cssText = 'position:fixed;left:-9999px;top:0;visibility:hidden;white-space:pre-wrap;padding:0;border:0'; for (const k of ['fontFamily', 'fontWeight', 'fontStyle', 'fontStretch', 'letterSpacing', 'wordSpacing', 'textTransform']) d.style[k] = s[k]; d.style.fontSize = p.fontSize || s.fontSize; d.style.lineHeight = p.lineHeight || s.lineHeight; d.style.width = w + 'px'; document.documentElement.append(d);
  d.textContent = 'x'; const one = d.offsetHeight, max = lines ? one * lines + 2 : Math.max(one, h) + 2, fit = list.find(x => { d.textContent = x; return d.scrollHeight <= max && d.scrollWidth <= Math.ceil(w); }); d.remove(); const put = fit === undefined ? '' : fit; if (t.placeholder !== put) t.placeholder = put;
};
ksHint.fonts = 0; window.ksHint = ksHint;
(() => { const t = $('#input'); if (!t) return; const all = [t.placeholder, 'Message KryoSuite...  (Enter = send, / = commands)', 'Message KryoSuite...', 'Message...', ''], go = () => ksHint(t, all); new ResizeObserver(go).observe(t); if (document.fonts) document.fonts.addEventListener('loadingdone', () => { ksHint.fonts++; go(); }); new MutationObserver(go).observe(document.body, { attributes: true, attributeFilter: ['data-th'] }); ksHint.now = go; go(); })();
function autosize() { const t = $('#input'); t.style.height = 'auto'; t.style.height = Math.min(260, t.scrollHeight) + 'px'; if (!t.value && ksHint.now) ksHint.now(); }

// ---------- dialogs ----------
function compareDialog() {
  const opts = S.state.models.map(m => `<option value="${esc(m.id)}">${m.uncensored ? '\uD83D\uDD13 ' : ''}${esc(m.label || m.id)}</option>`).join('');
  dialog(`<h3>Compare side by side</h3><div class="form"><textarea id="cmp-q" rows="3" placeholder="Question for both..."></textarea><div style="display:flex;gap:8px"><select id="cmp-a">${opts}</select><select id="cmp-b">${opts}</select><button class="primary" id="cmp-go">Ask both</button></div><div style="font-size:12px;color:var(--dim)">Only one model fits in memory at a time, so they answer one after the other.</div><div class="cmp"><div id="cmp-oa" class="md"></div><div id="cmp-ob" class="md"></div></div></div>`);
  $('#cmp-b').selectedIndex = Math.min(1, S.state.models.length - 1);
  $('#cmp-go').onclick = async () => {
    const q = $('#cmp-q').value; for (const [sel, out] of [['#cmp-a', '#cmp-oa'], ['#cmp-b', '#cmp-ob']]) {
      const m = $(sel).value; $(out).innerHTML = `<b>${esc(modelName(m))}</b><br><i class="spin"></i>`; const t0 = Date.now();
      try { const r = await api('/api/explain', { topic: q, raw: true, model: m }); $(out).innerHTML = `<b>${esc(modelName(m))}</b> <span style="color:var(--dim)">(${KSTime.said((Date.now() - t0) / 1000)})</span>` + md(r.text); } catch (e) { $(out).textContent = e.message; }
    }
  };
}
async function settingsDialog() {
  const s = S.state.settings;
  dialog(`<h3>Settings</h3><div class="form">
  <label>Model for new chats</label><select id="s-model">${S.state.models.map(m => `<option value="${esc(m.id)}" ${m.id === s.default_model ? 'selected' : ''}>${m.uncensored ? '\uD83D\uDD13 ' : ''}${esc(m.label || m.id)}</option>`).join('')}</select>
  <label>Harness for new chats</label><select id="s-h">${harnessOptions()}</select>
  <label>Sum up older messages when a chat's memory is this full (%)</label><input id="s-ac" type="number" value="${s.auto_compact_pct}">${S.state.models.some(m => m.engine) ? `
  <label>Close a big model with its own engine after so many minutes without use (0 = never). It comes back by itself.</label><input id="s-rest" type="number" min="0" max="1440" value="${s.rest_minutes}">` : ''}
  ${window.KSPlay && KSPlay.side() ? `<label>When you type "game mode"</label><select id="s-play"><option value="">Ask me each time</option><option value="free">Free up my PC: no AI, the game gets everything</option><option value="sidekick">Sidekick: a small, light model stays there for you</option></select>` : ''}
  <label>Working folder (for files and commands)</label><input id="s-ws" value="${esc(s.workspace)}">
  <label><input type="checkbox" id="s-sug" ${s.suggestions ? 'checked' : ''}> Show next-step suggestions after answers</label>
  <label><input type="checkbox" id="s-gui" ${s.gui_official ? 'checked' : ''}> Use the official model when PC control or Browser is on (off: an uncensored model that clicks well)</label>
  <label><input type="checkbox" id="s-team" ${s.team ? 'checked' : ''}> Let several helpers write at once on long jobs (same model, faster)</label>
  <label><input type="checkbox" id="s-vw" ${s.voice_words ? 'checked' : ''}> The voice reads numbers, dates and short forms as words (your text stays as it is)</label>
  <label><input type="checkbox" id="s-note" ${s.notes !== false ? 'checked' : ''}> Tell me in Windows when a long job is finished or waits for me (only while KryoSuite isn't in front)</label>
  <label>Folders the AI may never touch (one per line). Not while Full control is on.</label><textarea id="s-bp" rows="2">${esc(s.blocked_paths.join('\n'))}</textarea>
  <div style="display:flex;gap:8px"><button class="primary" id="s-save">Done</button><button id="s-models">Edit models (models.ini)</button><button id="s-mcp">Tool servers</button><button id="s-skills">Skills</button><button id="s-rules">Rules for every chat</button><button id="s-tune">Fastest settings</button><button id="s-nv">NVIDIA AI setting</button><button id="s-studio">Pictures &amp; video</button><button id="s-health">Health &amp; Fix it</button></div></div>`);
  $('#s-health').onclick = healthDialog;
  $('#s-h').value = s.default_harness; if ($('#s-play')) $('#s-play').value = s.play_choice || '';
  const now = (id, key, read = v => v) => countsNow($(id), read, async v => { S.state.settings = await api('/api/settings', { [key]: v }); });
  now('#s-model', 'default_model'); now('#s-h', 'default_harness'); now('#s-ac', 'auto_compact_pct', wholeNumber(30, 95)); if ($('#s-rest')) now('#s-rest', 'rest_minutes', wholeNumber(0, 1440)); now('#s-sug', 'suggestions'); if ($('#s-play')) now('#s-play', 'play_choice'); now('#s-gui', 'gui_official'); now('#s-team', 'team'); now('#s-vw', 'voice_words'); now('#s-note', 'notes');
  // the folders decide what the AI may touch, and a half-typed one would be a wrong one: they are asked about when this window is left
  const ws = $('#s-ws'), bp = $('#s-bp'), had = [ws.value, bp.value], folders = t => t.split('\n').map(x => x.trim()).filter(Boolean);
  leaveAsk = async () => {
    const a = ws.value.trim(), b = bp.value, was = folders(had[1]), is = folders(b), wsNew = a !== had[0].trim(), bpNew = is.join('\n') !== was.join('\n'); if (!wsNew && !bpNew) return;
    const open = was.filter(x => !is.includes(x)), shut = is.filter(x => !was.includes(x)), said = [];
    if (wsNew) said.push('Working folder: ' + (a || 'none')); if (shut.length) said.push('The AI may never touch: ' + shut.join(', ')); if (open.length) said.push('The AI may use again: ' + open.join(', ')); if (!said.length) said.push('The list of folders the AI may never touch is in a new order.');
    if (!await askUser('Use the changed folders?\n\n' + said.join('\n'), { yes: 'Use them', no: 'Keep it as it was' })) return;
    try { S.state.settings = await api('/api/settings', { ...(wsNew ? { workspace: a } : {}), ...(bpNew ? { blocked_paths: is } : {}) }); toast('Saved'); }
    catch (e) { await askUser(e.message, { yes: 'OK', no: '' }); await settingsDialog(); $('#s-ws').value = a; $('#s-bp').value = b; }
  };
  if (window.KSBack) KSBack.add([['#s-model', 'default_model'], ['#s-h', 'default_harness'], ['#s-ac', 'auto_compact_pct'], ['#s-rest', 'rest_minutes'], ['#s-play', 'play_choice'], ['#s-ws', 'workspace'], ['#s-sug', 'suggestions'], ['#s-gui', 'gui_official'], ['#s-team', 'team'], ['#s-vw', 'voice_words'], ['#s-note', 'notes'], ['#s-bp', 'blocked_paths']], 'settings');
  $('#s-save').onclick = closeModals;
  $('#s-models').onclick = modelsDialog; $('#s-mcp').onclick = mcpDialog; $('#s-skills').onclick = skillsDialog; $('#s-rules').onclick = () => KSRules.show(); $('#s-tune').onclick = () => KSTune.show(); $('#s-nv').onclick = nvidiaDialog; $('#s-studio').onclick = studioDialog;
}
// hardening: self-check results, Fix it, watchdog news, ComfyUI version pins + rollback.
async function healthDialog() {
  const h = await api('/api/health-info').catch(e => ({ error: e.message }));
  const sc = h.selfcheck || {}; const bad = (sc.results || []).filter(r => !r.ok);
  const groups = [...new Set((sc.results || []).map(r => r.group))];
  dialog(`<h3>Health &amp; Fix it</h3><div class="form">
  <div><b>${sc.total ? `Self-check: ${sc.passed} of ${sc.total} passed` : 'No self-check yet'}</b> <span style="color:var(--dim);font-size:12px">${esc(sc.when || '')} ${sc.why ? '(' + esc(sc.why) + ')' : ''}</span></div>
  ${bad.length ? bad.map(r => `<div style="color:var(--bad)">\u2717 ${esc(r.name)} <span style="color:var(--dim)">- ${esc(r.fix || r.info)}</span></div>`).join('') : sc.total ? '<div style="color:var(--ok)">\u2713 Everything checked out.</div>' : ''}
  ${!sc.later ? '' : `<div id="h-later">KryoSuite is checking itself. The quick look is done; ${sc.later} longer checks run one at a time while nobody uses this PC, and stop as soon as somebody does.</div>`}
  ${!sc.total ? '' : `<details><summary>All ${sc.total} checks</summary>${groups.map(g => `<div style="margin-top:6px"><b>${esc(g)}</b></div>` + sc.results.filter(r => r.group === g).map(r => `<div style="font-size:12px">${r.ok ? '\u2713' : '\u2717'} ${esc(r.name)} <span style="color:var(--dim)">${esc(r.info || '')}</span></div>`).join('')).join('')}</details>`}
  <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="primary" id="h-fix" title="Starts anything that should be running, then runs the self-check">Fix it</button><button id="h-run">Run self-check now</button><button id="h-said" title="What KryoSuite did by itself in the last days: what stopped, what it repaired">What happened?</button></div>
  <div id="h-out" style="font-size:13px"></div>
  <div id="h-room" hidden></div>
  <label>This PC</label><div id="h-pc"></div>
  <label>Watchdog (restarts pieces that stop unexpectedly)</label>
  <div style="font-size:12px">${(h.watchdog || []).slice(-8).reverse().map(e => `<div>${new Date(e.time * 1000).toLocaleString()} - ${esc(e.text)}</div>`).join('') || '<i>Nothing has needed restarting.</i>'}</div>
  <div class="ks-pins"><label>ComfyUI version pins (picture/video engine)</label>
  <div style="font-size:12px">${(h.pins || []).slice(-6).reverse().map(p => `<div>${esc(p.name)} ${esc(p.note || '')} <button class="tiny" data-pinroll="${esc(p.name)}">Roll back to this</button></div>`).join('') || '<i>No pins yet.</i>'}</div>
  <div><button id="h-pin">Save a pin of how it is now</button></div></div></div>`);
  const busy = (b, t) => { b.disabled = true; b.textContent = t; };
  bigFolders(); if (window.KSPc) KSPc.put($('#h-pc')); $('#h-said').onclick = () => happenedDialog();
  $('#h-fix').onclick = async e => { busy(e.target, 'Fixing\u2026'); const r = await api('/api/fixit', {}).catch(x => ({ error: x.message })); $('#h-out').innerHTML = r.error ? esc(r.error) : `${r.started && r.started.length ? 'Started: ' + esc(r.started.join(', ')) + '. ' : 'Everything was already running. '}Self-check: ${r.passed} of ${r.total} passed.${(r.problems || []).length ? '<br>Still to sort: ' + r.problems.map(esc).join('<br>') : ''}`; e.target.disabled = false; e.target.textContent = 'Fix it'; };
  const b = $('#h-run'), far = c => busy(b, c && c.done ? `Checking ${Math.min(c.done, c.of)} of ${c.of}\u2026` : 'Checking\u2026');
  const follow = async (was, since = Date.now()) => {      // the check runs by itself for some minutes; this window may be closed meanwhile
    if (!b.isConnected) return;
    const n = await api('/api/health-info').catch(() => null);
    if (!b.isConnected) return;
    if (n && !n.checking && ((n.selfcheck || {}).time !== was || Date.now() - since > 20000)) { if ((n.selfcheck || {}).time === was) toast('The self-check stopped before its end. Press the button to run it again.'); return healthDialog(); }
    if (n && n.checking) { far(n.checking); since = Date.now(); }
    setTimeout(() => follow(was, since), 2000);
  };
  if (h.checking && !h.checking.gentle) { far(h.checking); follow(sc.time); }
  b.onclick = async () => { far(); const r = await api('/api/selfcheck', {}).catch(x => ({ error: x.message })); if (r.error) { toast(r.error); return healthDialog(); } follow(sc.time); };
  $('#h-pin').onclick = async e => { busy(e.target, 'Saving\u2026'); await api('/api/comfy-pins', { action: 'save', note: 'saved from Settings' }); toast('Pin saved'); healthDialog(); };
  $$('[data-pinroll]').forEach(b => b.onclick = async () => {
    const d = await api('/api/comfy-pins', { action: 'diff', pin: b.dataset.pinroll });
    const n = d.git.length + d.packages.length;
    if (!n) { toast('Already exactly like that pin - nothing to roll back', 3500); return; }
    if (!await askUser(`Roll ComfyUI back to ${b.dataset.pinroll}?\n\n${d.git.map(x => x.what + ': ' + x.now + ' -> ' + x.pin).join('\n')}\n${d.packages.length} package version(s) change.\n\nIt saves a pin of today first, so you can roll forward again. Pictures/video stop while it runs.`, { yes: 'Roll back' })) return;
    b.disabled = true; b.textContent = 'Rolling back\u2026'; const r = await api('/api/comfy-pins', { action: 'rollback', pin: b.dataset.pinroll }).catch(x => ({ log: [x.message] }));
    await askUser((r.log || []).join('\n'), { yes: 'OK', no: '' }); healthDialog();
  });
}
// Folders that only grow: shown when they are big. KryoSuite never empties them by itself, only after a yes that names what goes.
async function bigFolders() {
  const fs = await api('/api/piles').catch(() => []), box = $('#h-room'); if (!box) return;
  const gb = n => n >= 1048576 ? KSSize.said(n) : 'under 1 MB', files = n => n.toLocaleString('en') + (n === 1 ? ' file' : ' files');
  box.hidden = !fs.length;
  box.innerHTML = fs.map(f => `<div class="room-line">${esc(f.name)} take up ${gb(f.bytes)}. <button class="tiny" data-room="${esc(f.path)}" title="Opens the folder">Look</button>${f.empty ? ` <button class="tiny" data-empty="${f.empty}" title="Counts first, then asks you">Empty\u2026</button>` : ''}</div>`).join('');
  box.querySelectorAll('[data-room]').forEach(b => b.onclick = async () => { const r = await api('/api/open', { path: b.dataset.room }).catch(e => ({ error: e.message })); if (r.error) toast(r.error, 5000); });
  box.querySelectorAll('[data-empty]').forEach(b => b.onclick = async () => {
    const up = b.dataset.empty === 'uploads', busy = t => { b.disabled = !!t; b.textContent = t || 'Empty\u2026'; };
    try {
      busy('Counting\u2026'); const n = await api('/api/piles', { count: b.dataset.empty }); busy('');
      if (!n.ok) return toast(n.error, 6000);
      const stay = up ? 'in use by a running chat, or added in the last hour' : 'in use by a running chat';
      if (!n.files) return toast('Nothing can go right now: everything in there is ' + stay + '.', 6000);
      const yes = askUser(`Delete ${files(n.files)} (${gb(n.bytes)}) for good?\n\nThis can\u2019t be undone.${up ? ' Chats that used these files can\u2019t open them any more.' : ''}${n.kept ? `\n\n${files(n.kept)} will stay: ${stay}.` : ''}`, { yes: 'Delete for good', danger: true });
      $('.ask [data-no]').focus();      // Enter alone must not delete anything
      if (!await yes) return;
      busy('Emptying\u2026'); const r = await api('/api/piles', { empty: n.id }); busy('');
      toast(r.ok ? `${files(r.files)} deleted, ${gb(r.bytes)} is free again.${r.kept ? ` ${files(r.kept)} stayed because they are in use.` : ''}` : r.error, 7000); bigFolders();
    } catch (e) { busy(''); toast(e.message, 6000); }
  });
}
async function modelsDialog() {
  const r = await api('/api/models-ini');
  dialog(`<h3>Models (models.ini)</h3><div class="form"><div style="font-size:12px;color:var(--dim)">Your model settings. A backup is saved every time you press Save.</div><textarea id="ini" rows="26">${esc(r.text)}</textarea><div style="display:flex;gap:8px"><button class="primary" id="ini-save">Save</button><button id="ini-save-r">Save + restart engine</button>${r.back ? `<button id="ini-back" title="The list of ${esc(new Date(r.back * 1000).toLocaleString())}. The engine ran with it. What is here now is kept as a backup.">Bring back the last working list</button>` : ''}</div><div id="ini-wrong" role="alert">${esc(r.told || '')}</div></div>`);
  const show = d => {        // each wrong line in plain words; a click on it goes to the line
    const w = $('#ini-wrong'), t = $('#ini'); w.innerHTML = `<b>${esc(d.error)}</b>` + d.lines.map(x => `<button type="button" class="ini-l" data-n="${x.line}">${esc(x.say)}</button>`).join('');
    w.onclick = e => { const n = +(e.target.dataset.n || 0); if (!n) return; const ls = t.value.split('\n'), a = ls.slice(0, n - 1).join('\n').length + (n > 1 ? 1 : 0); t.focus(); t.setSelectionRange(a, a + ls[n - 1].length); t.scrollTop = Math.max(0, (n - 4) * (parseFloat(getComputedStyle(t).lineHeight) || 18)); }; w.scrollIntoView({ block: 'nearest' });
  };
  const go = async (restart, back) => {
    const bs = [...document.querySelectorAll('#ini-save,#ini-save-r,#ini-back')]; bs.forEach(x => x.disabled = true); $('#ini-wrong').textContent = back ? '' : 'Checking each line...';
    try {
      const text = $('#ini').value, d = await api('/api/models-ini', back ? { back: true } : { text, restart });
      if (d.ask) { $('#ini-wrong').textContent = d.ask; if (!await askUser(d.ask, { yes: restart ? 'Save and restart anyway' : 'Save anyway', no: 'Cancel' })) return; await api('/api/models-ini', { text, restart, sure: true }); }
      toast(back ? 'The last working list is back, engine restarting...' : restart ? 'Saved, engine restarting...' : 'Saved (backup kept)'); closeModals(); }
    catch (e) { if (!$('#ini-wrong')) return; if (e.data && e.data.lines) show(e.data); else { $('#ini-wrong').textContent = ''; askUser(e.message, { yes: 'OK', no: '' }); } } finally { bs.forEach(x => x.disabled = false); }
  };
  $('#ini-save').onclick = () => go(false); $('#ini-save-r').onclick = () => go(true); if ($('#ini-back')) $('#ini-back').onclick = () => go(true, true);
}
async function mcpDialog() {
  const cfg = await api('/api/mcp-config'); const st = (await api('/api/state')).mcp;
  dialog(`<h3>Tool servers (MCP)</h3><div class="form">${Object.entries(st).map(([n, v]) => `<div>\u2022 <b>${esc(n)}</b> (${esc(v.group)}) - ${v.running ? v.tools + ' tools, running' : 'starts when its tools are switched on'} ${v.error ? '<span style="color:var(--bad)">' + esc(v.error) + '</span>' : ''}</div>`).join('')}
  <label>Configuration (JSON) - add any MCP server here</label><textarea id="mcpj" rows="18">${esc(JSON.stringify(cfg, null, 2))}</textarea><button class="primary" id="mcp-save">Save + restart tool servers</button></div>`);
  $('#mcp-save').onclick = async () => { try { await api('/api/mcp-config', JSON.parse($('#mcpj').value)); toast('Saved'); closeModals(); } catch (e) { askUser(e.message, { yes: 'OK', no: '' }); } };
}
async function skillsDialog() {
  const names = (await api('/api/state')).skills; const on = (S.chat.skills || []);
  dialog(`<h3>Skills</h3><div class="form"><div style="font-size:12px;color:var(--dim)">Skills are instruction packs (Markdown) you can switch on per chat.</div>${names.map(n => `<label><input type="checkbox" data-skill="${esc(n)}" ${on.includes(n) ? 'checked' : ''}> ${esc(n)} <a href="#" data-editskill="${esc(n)}">edit</a></label>`).join('') || '<i>No skills yet.</i>'}
  <label>New / edit skill</label><input id="sk-name" placeholder="Name"><textarea id="sk-text" rows="10" placeholder="Instructions..."></textarea><div style="display:flex;gap:8px"><button class="primary" id="sk-save">Save skill</button><button id="sk-apply">Apply checked to this chat</button></div></div>`);
  $('#sk-save').onclick = async () => { await api('/api/skill', { name: $('#sk-name').value, text: $('#sk-text').value }); toast('Skill saved'); skillsDialog(); };
  $('#sk-apply').onclick = () => { saveChatMeta({ skills: $$('[data-skill]').filter(x => x.checked).map(x => x.dataset.skill) }); toast('Skills set for this chat'); closeModals(); };
  $$('[data-editskill]').forEach(a => a.onclick = async e => { e.preventDefault(); const r = await api('/api/skill?name=' + encodeURIComponent(a.dataset.editskill)); $('#sk-name').value = r.name; $('#sk-text').value = r.text; });
}
function projectDialog(name, chat) {      // chat = one that moves into the new project
  const p = (S.state.projects || {})[name] || {};
  dialog(`<h3>${name ? 'Edit' : 'New'} project</h3><div class="form"><label>Name</label><input id="p-name" value="${esc(name || '')}"><label>Working folder (can stay empty)</label><input id="p-folder" value="${esc(p.folder || '')}" placeholder="C:\\dev\\my-app"><label>Instructions (always given to the AI in this project)</label><textarea id="p-ins" rows="6">${esc(p.instructions || '')}</textarea><label>Knowledge files (one path per line)</label><textarea id="p-kn" rows="4">${esc((p.knowledge || []).join('\n'))}</textarea><div id="p-err" role="alert" style="color:var(--bad,#e5484d)"></div><div style="display:flex;gap:8px"><button class="primary" id="p-save">Save</button>${name ? '<button class="danger" id="p-del">Delete project</button>' : ''}</div></div>`);
  $('#p-save').onclick = () => KSP.save(name, name, chat); $('#p-name').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); $('#p-save').click(); } }; if (!name) $('#p-name').focus();
  if (name) $('#p-del').onclick = () => KSP.remove(name);
}

// ---------- events ----------
document.addEventListener('click', async e => {
  const t = e.target, d = t.dataset || {};
  if (t.closest('[data-chat]') && !d.pin && !d.del && !d.move) return openChat(t.closest('[data-chat]').dataset.chat);
  if (d.pin) { const c = S.chats.find(x => x.id === d.pin); await api('/api/chats/' + d.pin, { pinned: !c.pinned }); return refreshChats(); }
  if (d.del) { await deleteChat(d.del); return; }
  if (d.gone !== undefined) return deletedDialog(); if (t.closest('[data-openfile]')) return fileDo('open', t.closest('[data-openfile]').dataset.openfile);
  if (d.move) return KSP.choose(d.move); if (d.newin) return KSP.fresh(d.newin);
  if (d.editproj) return projectDialog(d.editproj);
  if (t.closest('[data-proj]')) return KSP.open(t.closest('[data-proj]').dataset.proj);
  if (d.mode) return mode(d.mode);
  if (d.sug) return send(d.sug);
  if (d.rmatt) { S.attachments.splice(+d.rmatt, 1); return renderAttachments(); }
  if (d.level) { S.level = d.level; $$('[data-level]').forEach(b => b.classList.toggle('on', b === t)); return explain(); }
  if (d.gal) { S.gal = d.gal; $$('[data-gal]').forEach(b => b.classList.toggle('on', b === t)); return loadGallery(); }
  if (d.regen) return regen(d.regen, d.newseed === '1', t);
  if (d.showme) return showMe(d.showme);
  if (d.pv) return showPreview(d.pv);
  if (d.open) return api('/api/open', { path: d.open, file: true }).then(r => { if (r && r.ok === false) toast(r.error || 'Could not open it', 5000); else toast('Opening…', 1500); });  // say what happened
  if (d.folder) return api('/api/open', { path: d.folder }).then(r => { if (r && r.ok === false) toast(r.error || 'Could not open the folder', 5000); else toast('Opening the folder…', 1500); });
  if (d.use) { $('#input').value += (($('#input').value ? ' ' : '') + d.use); return $('#input').focus(); }
  if (d.tab) return openTab(d.tab);
  if (t.classList.contains('path')) { e.preventDefault(); return showPreview(d.path); }
  if (t.classList.contains('cp')) { navigator.clipboard.writeText(t.nextElementSibling.textContent); return toast('Copied'); }
  const msg = t.closest('.msg');
  if (msg && d.copy !== undefined) { navigator.clipboard.writeText(msg._full || msg._text || ''); return toast('Copied'); }
  if (msg && d.explain !== undefined) { const sel = String(getSelection()).trim(); $('#explain-topic').value = sel || (msg._full || '').slice(0, 300); openTab('explain'); return explain(); }
  if (msg && (d.retry !== undefined || d.edit !== undefined) && S.busy) return toast('Press Stop first, or wait until this answer is finished.', 4000);
  if (msg && d.retry !== undefined) return retry();
  if (msg && d.edit !== undefined) { let idx = +msg.dataset.idx; const at0 = S.chat.id, nt = await editBox(msg._text); if (nt == null) return; if (S.chat.id !== at0) { keepDraft(at0, nt); return tellAll('You went to another chat, so the edited message was not sent. It is in the box when you open that chat again.', 9000); }
    const said = m => m.mid ? m.said : Array.isArray(m.content) ? m.content.filter(p => p.type === 'text').map(p => p.text).join('\n') : m.content, all = S.chat.messages || [];
    if (!all[idx] || said(all[idx]) !== msg._text) { const f = all.map((m, i) => m.role === 'user' && !m.auto && said(m) === msg._text ? i : -1).filter(i => i >= 0).pop(); if (f !== undefined) idx = f; }  // a message added mid-task sits further down
    const pics = all[idx] && Array.isArray(all[idx].content) ? all[idx].content.filter(p => p.type === 'image_url').map(p => ({ kind: 'image', name: 'picture', data: p.image_url.url })) : [];
    S.attachments = [...pics, ...S.attachments]; const free = !!(window.ksFull && ksFull.on()); const nth = S.opening = (S.opening || 0) + 1, copy = await api('/api/chats/' + S.chat.id, { branch: idx }); if (nth !== S.opening) { S.attachments = S.attachments.filter(a => !pics.includes(a)); renderAttachments(); refreshChats(); keepDraft(copy.id, nt); return tellAll('You went to another chat, so the edited message was not sent. It is in the box of its copy, in the list of chats.', 9000); } S.chat = copy; renderChat(); refreshChats(); toast('Your original chat is kept. This is the edited copy.' + (free && !S.chat.full ? ' Full control is off in it.' : '')); return send(nt, { raw: true }); }
  if (t.classList.contains('modal')) closeModals();
});
$('#new-chat').onclick = () => newChat(); $('#send-btn').onclick = () => send(); $('#stop-btn').onclick = () => { const at = S.stopping = S.chat.id; api('/api/stop', { chat_id: at }).catch(() => { S.stopping = null; if (S.own === at) setBusy(true); else look(at); });      // it didn't get through: the answer goes on, and so does its Stop button
  setBusy(false); };
$('#kill-btn').onclick = killAll; $('#theme-btn').onclick = toggleTheme; $('#settings-btn').onclick = settingsDialog;
$('#compare-btn').onclick = compareDialog; $('#export-btn').onclick = exportChat; $('#new-project').onclick = () => projectDialog();
$('#ideas-btn').onclick = async () => { $('#ideas-out').innerHTML = '<i class="spin"></i>'; const ctx = [...$$('.msg')].slice(-6).map(m => m._full || m._text || '').join('\n'); try { $('#ideas-out').innerHTML = md((await api('/api/ideas', { context: ctx, model: S.chat.model })).text); } catch (e) { $('#ideas-out').textContent = e.message; } };
$('#panel-close').onclick = () => sidePanel();
$('#attach-btn').onclick = () => $('#file-input').click(); $('#file-input').onchange = async e => { await addFiles([...e.target.files]); e.target.value = ''; };
$('#search').oninput = e => { clearTimeout(S._sq); S._sq = setTimeout(() => refreshChats(e.target.value), 250); };
$('#search').onkeydown = e => { if (e.key === 'Escape' && e.target.value) { e.preventDefault(); e.stopPropagation(); clearTimeout(S._sq); e.target.value = ''; refreshChats(); } };
$('#chat-title').onchange = e => saveChatMeta({ title: e.target.value }).then(refreshChats);
window.KSUseModel = async id => { const m = $('#model'); if (![...m.options].some(o => o.value === id)) { try { modelsChanged(await api('/api/state')); } catch (e) { } } if (![...m.options].some(o => o.value === id)) return toast('It is ready. Reload the page once, then it stands in the model list.'); m.value = id; m.dispatchEvent(new Event('change')); $('#dialog').classList.add('hidden'); toast('This chat uses it from now on.'); };
$('#model').onchange = e => { const n = setThink(); if (n) toast(n, 5000); saveChatMeta({ model: e.target.value }); updateCtx(S.chat.last_prompt_tokens, (S.state.models.find(m => m.id === e.target.value) || {}).ctx); };
$('#harness').onchange = e => saveChatMeta({ harness: e.target.value }); $('#kind').onchange = e => setKind(e.target.value); $('#thinking').onchange = e => { e.target.dataset.auto = ''; setThink(e.target.value); saveChatMeta({ thinking: e.target.value }); };
$$('[data-group]').forEach(x => x.onchange = () => saveChatMeta({ groups: $$('[data-group]').filter(y => y.checked).map(y => y.dataset.group) }));
$('#private').onchange = async e => { const on = e.target.checked; const wait = S.moving && !S.moving.same; await saveChatMeta({ private: on }); refreshChats(); if (wait || !!(S.chat && S.chat.private) !== on || window.KSSays && KSSays.shows()) return; toast(on ? 'Private: saved only on this PC.' : 'Private is off for this chat.', 6000); };
$('#input').addEventListener('input', autosize);
$('#input').addEventListener('input', e => { if (e.target.value === '/' && e.inputType === 'insertText') { e.target.value = ''; openPalette('/'); } });
$('#input').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } });
document.addEventListener('paste', e => { const f = [...(e.clipboardData || {}).files || []]; if (f.length) { e.preventDefault(); addFiles(f); } });
document.addEventListener('dragover', e => e.preventDefault()); document.addEventListener('drop', e => { e.preventDefault(); if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files); });
document.addEventListener('keydown', e => {
  const k = e.key.toLowerCase();
  if (e.ctrlKey && k === 'k') { e.preventDefault(); openPalette(); }
  else if (e.ctrlKey && k === 'n') { e.preventDefault(); newChat(); }
  else if (e.ctrlKey && k === 'f' && !e.shiftKey) { e.preventDefault(); $('#search').focus(); $('#search').select(); }
  else if (e.ctrlKey && k === ',') { e.preventDefault(); settingsDialog(); }
  else if (e.ctrlKey && e.key === '\\') { e.preventDefault(); sidePanel(); }
  else if (e.ctrlKey && e.shiftKey && k === 'l') { e.preventDefault(); toggleTheme(); }
  else if (e.ctrlKey && e.shiftKey && k === 'e') { e.preventDefault(); const s = String(getSelection()).trim(); if (s) { $('#explain-topic').value = s; openTab('explain'); explain(); } }
  else if (e.key === 'Escape') { const hm = $('#health-modal'); if (hm) hm.remove(); else if (!$('#palette').classList.contains('hidden') || !$('#dialog').classList.contains('hidden')) closeModals(); else if (!$('#tab-more-menu').classList.contains('hidden')) $('#tab-more-menu').classList.add('hidden'); else if (S.busy && !document.body.classList.contains('mg-full') && !$$('#mg-things,#view-pop,#ml-pop,#more-pop,#kmodels,.next-pop').some(x => x.checkVisibility())) $('#stop-btn').click(); }
});
document.addEventListener('keydown', e => {
  const it = e.target.matches && e.target.matches('#chats .item,#projects .item') ? e.target : null; if (!it) return;
  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); it.click(); }
  else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); const all = [...it.parentNode.querySelectorAll('.item')], n = all[all.indexOf(it) + (e.key === 'ArrowDown' ? 1 : -1)]; if (n) n.focus(); }
});
// a narrow window has no room for chat and side panel together, so the panel starts closed there and comes back when there is room
{ const thin = matchMedia('(max-width:900px)'); let mine = false; const fit = () => { if (thin.matches && !document.body.classList.contains('nopanel')) { mine = true; document.body.classList.add('nopanel'); } else if (!thin.matches && mine) { mine = false; document.body.classList.remove('nopanel'); } }; thin.addEventListener('change', fit); fit(); }
if (!document.body.classList.contains('next')) { const b = document.createElement('button'); b.id = 'panel-open'; b.type = 'button'; b.title = 'Show the side panel again'; b.textContent = 'Side panel'; b.onclick = () => document.body.classList.remove('nopanel'); document.body.appendChild(b); }
$('#explain-topic').addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); explain(); } });
LATE.begin();

document.addEventListener('DOMContentLoaded', () => {
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-jcancel]'); if (!b || b.disabled) return;
    b.disabled = true; try { await api('/api/job-cancel', { id: b.dataset.jcancel }); toast('Job stopped'); } catch (err) { toast(err.message, 4000); b.disabled = false; }
  });

});
// ---------- Routines tab: scheduled routines inside KryoSuite ----------
async function loadRoutines() {
  try {
    const rs = await api('/api/routines');  // fix: GET. An empty POST created a blank routine that ran itself -> endless loop
    const fmt = t => t ? new Date(t * 1000).toLocaleString([], { weekday: 'short', hour: '2-digit', minute: '2-digit' }) : 'never';
    $('#routine-list').innerHTML = rs.filter(r => !r.deleted).map(r => `<div class="item" style="margin:6px 0;padding:8px;border:1px solid var(--line);border-radius:8px">
<div><b>${esc(r.name || r.id)}</b> <span class="dim">${esc(r.schedule_text || '@daily')}</span> ${r.enabled ? '' : '<span class="dim">(off)</span>'}</div>
<div class="dim" style="font-size:12px">${esc((r.prompt || '').slice(0, 120))}${(r.prompt || '').length > 120 ? '...' : ''}</div>
<div class="dim" style="font-size:12px">Next: ${r.running ? '<b>running now</b>' : fmt(r.next_run)}${r.last_run ? ' · last: ' + fmt(r.last_run) : ''}${r.busy_reason ? ' · waiting: ' + esc(r.busy_reason) : ''}</div>
${(r.history || []).length ? `<div class="dim" style="font-size:11px">Last result: ${esc(r.history[0].status)} (${fmt(r.history[0].time)})</div>` : ''}
<div class="mu-row">
<button class="tiny" data-rt-toggle="${esc(r.id)}" data-on="${r.enabled ? 0 : 1}">${r.enabled ? 'Turn off' : 'Turn on'}</button>
<button class="tiny" data-rt-run="${esc(r.id)}">Run now</button>
<button class="tiny" data-rt-del="${esc(r.id)}">Remove</button>
</div></div>`).join('') || '<div class="empty">No routines yet. Add one below - it runs on its own inside KryoSuite.</div>';
  } catch (e) { $('#routine-list').textContent = e.message; }
}
document.addEventListener('click', async e => {
  const t = e.target.closest('[data-rt-toggle]'), rn = e.target.closest('[data-rt-run]'), dl = e.target.closest('[data-rt-del]');
  try {
    if (t) { await api('/api/routines', { id: t.dataset.rtToggle, enabled: t.dataset.on === '1' }); loadRoutines(); return; }
    if (rn) { const rq = await api('/api/routines', { id: rn.dataset.rtRun, run_now: true }); toast(rq.running ? 'Routine running now' : 'Routine queued - it runs as soon as the PC is free', 4000); loadRoutines(); return; }
    if (dl) { if (await askUser('Remove this routine?\n\nThe Routines chat keeps its results.', { yes: 'Remove', danger: true })) { await api('/api/routines', { id: dl.dataset.rtDel, delete: true }); loadRoutines(); } return; }
  } catch (err) { toast(err.message, 4000); }
});
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => {});
$('#rt-save').onclick = async () => {
  const name = $('#rt-name').value.trim(), prompt = $('#rt-prompt').value.trim(), sched = $('#rt-sched').value.trim();
  if (!name || !prompt) return toast('Give it a name and something to do', 3000);
  try { await api('/api/routines', { name, prompt, schedule_text: sched || '09:00', missed: $('#rt-missed').value });
    $('#rt-name').value = ''; $('#rt-prompt').value = ''; $('#rt-sched').value = '09:00';
    toast('Routine saved'); loadRoutines(); } catch (err) { toast(err.message, 4000); }
};
$('#rt-run').onclick = async () => {
  const name = $('#rt-name').value.trim(), prompt = $('#rt-prompt').value.trim(), sched = $('#rt-sched').value.trim();
  if (!name || !prompt) return toast('Give it a name and something to do', 3000);
  try { const r = await api('/api/routines', { name, prompt, schedule_text: sched || '09:00', missed: $('#rt-missed').value, run_now: true });
    $('#rt-name').value = ''; $('#rt-prompt').value = ''; $('#rt-sched').value = '09:00';
    toast(r.running ? 'Routine running now' : 'Routine saved - it runs as soon as the PC is free', 4000); loadRoutines(); } catch (err) { toast(err.message, 4000); }
};

// ---------- crawl indicator: live speed vs normal, spill into RAM, out-of-memory ----------
function renderHealth(h) {
  let el = $('#health');
  if (!el) { el = document.createElement('button'); el.id = 'health'; el.className = 'health'; $('#stats').after(el); el.onclick = () => healthPanel(); }
  if (!h) { el.classList.add('hidden'); return; }
  el.classList.remove('hidden'); S.health = h;
  el.className = 'health ' + h.level; el.textContent = (h.level === 'ok' ? '\u25CF ' : '\u26A0 ') + h.label; el.title = h.text;
}
async function healthPanel() {
  const h = S.health || {}; const box = document.createElement('div'); box.className = 'modal'; box.id = 'health-modal';
  box.innerHTML = `<div class="box"><h3>${esc(h.label || 'Status')}</h3><p>${esc(h.text || '')}</p><div class="fixes">${(h.fixes || []).map((f, i) => `<button data-fix="${i}">${esc(f.label)}</button>`).join('')}${(h.fixes || []).length ? '' : '<button data-fix="users">Show what\'s using the graphics cards</button>'}</div><div id="gpu-users"></div><button class="close">Close</button></div>`;
  document.body.appendChild(box);
  box.onclick = async e => {
    if (e.target === box || e.target.classList.contains('close')) return box.remove();
    const b = e.target.closest('[data-fix]'); if (!b) return;
    const f = b.dataset.fix === 'users' ? { action: 'gpu-users' } : h.fixes[+b.dataset.fix];
    try {
      if (f.action === 'mode') { await api('/api/mode', { mode: f.arg }); toast('Switching to ' + (PRIO[f.arg] || f.arg) + '...'); box.remove(); }
      else if (f.action === 'setup') { await api('/api/setup', {}); toast('The setup opens here in a moment.', 4000); box.remove(); }
      else if (f.action === 'reload') { b.dataset.model = f.model || (S.chat && S.chat.model) || ''; if (await loadAgain(b)) box.remove(); }
      else if (f.action === 'gpu-users') {
        let r = await api('/api/gpu-users', {}); if (!r.procs.length || Date.now() / 1000 - r.time > 30) { $('#gpu-users').innerHTML = '<i class="spin"></i> Reading...'; await new Promise(z => setTimeout(z, 4000)); r = await api('/api/gpu-users', {}); }
        $('#gpu-users').innerHTML = cardList(r) + (document.body.classList.contains('adv') ? cardDetails(r) : '');
      }
    } catch (err) { const g = $('#gpu-users'); if (g && b.dataset.fix === 'users') g.textContent = 'Could not read the graphics cards just now (' + err.message + '). Press the button again in a few seconds.'; toast(err.message, 4000); }
  };
}
// ---------- NVIDIA AI setting: "CUDA - Sysmem Fallback Policy" = Prefer No Sysmem Fallback for llama-server.exe only ----------
async function nvidiaDialog() {
  const r = await api('/api/nvidia-ai', { action: 'status' }).catch(e => ({ error: e.message }));
  dialog(`<h3>NVIDIA AI setting</h3><div class="form">
  <div>${r.error ? esc(r.error) : r.active ? '&#9989; <b>On</b> for the AI engine only' : '&#11036; <b>Off</b> (NVIDIA\u2019s normal setting)'}</div>
  <div style="font-size:13px;color:var(--dim)">When on: if a model does not fit on the graphics cards, it stops with a clear "out of memory" message instead of quietly spilling into slow PC memory and crawling. Games and every other program keep NVIDIA's normal setting.</div>
  <div>${r.error ? '' : r.active ? '<button id="nv-undo" title="Go back to the normal NVIDIA setting for the AI engine. Asks first.">Undo (back to normal)</button>' : '<button class="primary" id="nv-on" title="Switch this on for the AI engine only. Explains the change and asks first.">Turn on</button>'}</div><div id="nv-out" style="font-size:13px"></div></div>`);
  const change = (id, action, ask) => {
    const b = $(id); if (!b) return;
    b.onclick = async () => {
      if (!await askUser(ask)) return;
      b.disabled = true; $('#nv-out').textContent = 'One moment\u2026';
      const x = await api('/api/nvidia-ai', { action, confirmed: true }).catch(e => ({ text: e.message }));
      if (x.ok) { toast(action === 'on' ? 'On. It counts from the next time a model loads. Undo is right here.' : 'Back to normal. It counts from the next time a model loads.', 5000); return nvidiaDialog(); }
      b.disabled = false;
      $('#nv-out').innerHTML = esc(x.text || 'That did not work. Nothing was changed.') + (x.by_hand ? `<br><br>By hand it takes a minute: ${esc(x.by_hand)}.<br><button id="nv-open" style="margin-top:8px" title="Opens NVIDIA's own settings window">Open NVIDIA Control Panel</button>` : '');
      const o = $('#nv-open'); if (o) o.onclick = async () => { const y = await api('/api/nvidia-ai', { action: 'open' }).catch(e => ({ text: e.message })); if (!y.ok) toast(y.text || 'It did not open.', 5000); };
    };
  };
  change('#nv-on', 'on', 'Turn this NVIDIA setting on?\n\nWhat changes: one graphics-driver setting, for the AI engine program only. Games and other programs are not touched.\nA copy of the driver settings is saved first.\n\nYou can undo it here at any time.');
  change('#nv-undo', 'undo', 'Go back to the normal NVIDIA setting for the AI engine?\n\nA model that is too big may then become very slow instead of stopping with a clear message. You can turn it on again here.');
}
// ---------- Pictures & video settings (Qwen-Image 2.1 / LTX-2.5, Heretic on/off switches) ----------
async function studioDialog() {
  const s = await api('/api/studio-settings', {});  // POST: the server only answers this route on POST
  const opt = (v, cur, label) => `<option value="${v}" ${v === cur ? 'selected' : ''}>${label}</option>`;
  dialog(`<h3>Pictures &amp; video</h3><div class="form">
  <div style="font-size:12px;color:var(--dim)">The <b>painter</b> draws. The <b>reader</b> turns your words into what the painter understands. The <b>prompt helper</b> rewrites a short idea into a long, detailed description first. &#128275; = Heretic (uncensored) version of the same part: it does not refuse or water down, picture quality is the same. Switch any part back to stock at any time.</div>
  <label>Pictures - painter</label><select id="st-pe" title="Qwen-Image 2.1 Plus: wider range of subjects than the standard version.">${opt('auto', s.auto_painter === false ? s.picture_engine : 'auto', 'Auto: the best tested one for each kind of picture')}${opt('ming', s.auto_painter === false ? s.picture_engine : '', 'Ming-Image 0.2 (best realism + horror)')}${opt('zimage', s.auto_painter === false ? s.picture_engine : '', 'Z-Image Turbo (fastest, wide range of subjects)')}${opt('qwen21', s.auto_painter === false ? s.picture_engine : '', 'Qwen-Image 2.1 (best text + game art; not for sale)')}${opt('qwen21plus', s.auto_painter === false ? s.picture_engine : '', 'Qwen-Image 2.1 Plus')}</select>
  <label class="mu-ck"><input type="checkbox" id="st-gs" ${s.game_safe ? 'checked' : ''}> Game-safe: only painters whose pictures I may sell</label>
  <label>Video - model</label><select id="st-vm" title="LTX-2.5 Plus and Plus Fast: wider range of subjects than the standard version.">${opt('official', s.video_model, 'LTX-2.5 official')}${opt('stubelius', s.video_model, 'LTX-2.5 Stubelius Remix')}${opt('ltxplus', s.video_model, 'LTX-2.5 Plus')}${opt('ltxplusfast', s.video_model, 'LTX-2.5 Plus Fast')}</select>
  <label>Pictures - speed</label><select id="st-ps">${opt('turbo', s.picture_speed, 'Turbo: 8 steps, quick')}${opt('best', s.picture_speed, 'Best: 25 steps, slower, finest detail')}</select>
  <label>Pictures - reader</label><select id="st-pr">${opt('stock', s.picture_reader, 'Stock (official)')}${opt('heretic', s.picture_reader, '\uD83D\uDD13 Heretic')}</select>
  <label>Pictures - prompt helper</label><select id="st-ph">${opt('off', s.picture_helper, 'Off - use my words as they are')}${opt('official', s.picture_helper, 'Official helper')}${opt('heretic', s.picture_helper, '\uD83D\uDD13 Heretic helper')}</select>
  <label>No watering down (tells the AI: no warnings, disclaimers or toned-down versions)</label><select id="st-free"><option value="1">On (recommended)</option><option value="0">Off</option></select>
  <label>Your words for pictures and video (KryoSuite agent)</label><select id="st-words"><option value="exact">Exact - send my words as I typed them (recommended)</option><option value="add">My words first, then the chat model may add detail</option><option value="model">Let the chat model write the prompt</option></select>
  <label><input type="checkbox" id="st-real"> "Show me" brings real photos from the web (off: it paints them)</label>
  <label><input type="checkbox" id="st-look"> Look at real photos before painting something real, and check the picture afterwards</label>
  <label>Video - maker</label><select id="st-ve">${opt('ltx25', s.video_engine, 'New: LTX-2.5 (video with sound)')}${opt('wan22', s.video_engine, 'Old: Wan 2.2 (no sound)')}</select>
  <label>Video - reader</label><select id="st-vr">${opt('stock', s.video_reader, 'Stock (official)')}${opt('heretic', s.video_reader, '\uD83D\uDD13 Heretic A')}${opt('heretic2', s.video_reader, '\uD83D\uDD13 Heretic B')}</select>
  <label>Video - prompt helper</label><select id="st-vh">${opt('off', s.video_helper, 'Off')}${opt('official', s.video_helper, 'Official helper')}</select>
  <label>Video - default length (seconds)</label><input id="st-vs" type="number" min="2" max="20" value="${s.video_seconds}">
  <label><input type="checkbox" id="st-2g" ${s.twogpu_reader ? 'checked' : ''}> ${esc(hwInfo().reader_tip || 'Use both graphics cards')}</label>
  <div style="display:flex;gap:8px"><button class="primary" id="st-save">Done</button><button id="st-addons" title="Some horror add-ons need your own free Civitai login">Get add-ons</button></div><div id="st-addons-out" style="font-size:12px;color:var(--dim)"></div></div>`);
  $('#st-addons').onclick = async () => { const r = await api('/api/addons', { action: 'open' }); const left = r.items.filter(x => !x.ready); $('#st-addons-out').innerHTML = left.length ? 'Opened ' + left.length + ' page(s) in your browser. On each: sign in to Civitai if asked, press <b>Download</b>, then come back and press Get add-ons again - KryoSuite checks each file and puts it in place.' : 'All add-ons are installed.'; };
  $('#st-words').value = (S.state.settings || {}).picture_words || 'exact';
  $('#st-real').checked = (S.state.settings || {}).show_real !== false; $('#st-look').checked = (S.state.settings || {}).look_first !== false;
  $('#st-free').value = (S.state.settings || {}).freedom === false ? '0' : '1';
  const one = (id, make, read = v => v) => countsNow($(id), read, v => api('/api/studio-settings', make(v))), own = (id, key, read = v => v) => countsNow($(id), read, async v => { await api('/api/settings', { [key]: v }); S.state.settings[key] = v; });
  one('#st-pe', v => ({ picture_engine: v === 'auto' ? 'ming' : v, auto_painter: v === 'auto' })); one('#st-vs', v => ({ video_seconds: v }), wholeNumber(2, 20));
  for (const [id, key] of [['gs', 'game_safe'], ['vm', 'video_model'], ['ps', 'picture_speed'], ['pr', 'picture_reader'], ['ph', 'picture_helper'], ['ve', 'video_engine'], ['vr', 'video_reader'], ['vh', 'video_helper'], ['2g', 'twogpu_reader']]) one('#st-' + id, v => ({ [key]: v }));
  own('#st-real', 'show_real'); own('#st-look', 'look_first'); own('#st-words', 'picture_words'); own('#st-free', 'freedom', v => v === '1'); $('#st-save').onclick = closeModals;
  if (window.KSBack) { KSBack.add([['#st-pe', 'picture_engine'], ['#st-gs', 'game_safe'], ['#st-vm', 'video_model'], ['#st-ps', 'picture_speed'], ['#st-pr', 'picture_reader'], ['#st-ph', 'picture_helper'], ['#st-ve', 'video_engine'], ['#st-vr', 'video_reader'], ['#st-vh', 'video_helper'], ['#st-vs', 'video_seconds'], ['#st-2g', 'twogpu_reader']], 'studio'); KSBack.add([['#st-free', 'freedom'], ['#st-words', 'picture_words'], ['#st-real', 'show_real'], ['#st-look', 'look_first']], 'settings'); }
}
// ---------- auto-refresh: when KryoSuite's page files are updated, reload once it is safe (not writing, box empty) ----------
// (done by the one check in "Live UI updates" below)
function cardText(x) {
  const c = x.card; if (!c) return x.path;
  const lock = c.reader === 'heretic' || c.reader === 'heretic2';
  return [x.path, c.original_text ? 'Your words: ' + c.original_text : '', 'Sent to the painter: ' + (c.helper_text || c.prompt_sent || ''),
    `Reader: ${lock ? '\uD83D\uDD13 Heretic' : 'stock'} · Prompt helper: ${c.helper || 'off'}${c.helper === 'heretic' ? ' \uD83D\uDD13' : ''}`].filter(Boolean).join('\n');
}
// Gallery: "Again" remakes from your exact words with the same seed + settings; "New" does the same with a new seed.
function regenWrap(x, inner) {
  if (!['images', 'videos'].includes(S.gal)) return inner;
  const p = esc(x.path);
  const again = x.card ? `<button data-regen="${p}" title="Make it again from your exact words, same seed and settings"><i>\u21BB</i><span class="gtx"> Again</span></button><button data-regen="${p}" data-newseed="1" title="Your exact words, same settings, new seed"><i>\uD83C\uDFB2</i><span class="gtx"> New</span></button>` : '';
  const tools = S.gal === 'images'
    ? `<button data-tool="precise_edit" data-src="${p}" title="${(window.KS_OFF || []).includes('owner') ? 'Say what should be different' : 'Change something but keep the face/character exactly (Qwen Edit 2511)'}"><i>\u270E</i><span class="gtx"> Edit</span></button><button data-tool="upscale_image" data-src="${p}" title="Sharper, bigger picture (SeedVR2)"><i>\u2922</i><span class="gtx"> Upscale</span></button>${!(window.KS_OFF || []).includes('no-cutout') ? `<button data-tool="cutout" data-src="${p}" title="Take the background away"><i>\u2702</i><span class="gtx"> Cut out</span></button>` : ''}<button data-tool="sing" data-src="${p}" title="Make this face sing or talk to a song/voice clip you pick"><i>\uD83C\uDFA4</i><span class="gtx"> Sing</span></button>`
    : `<button data-tool="quick_upscale" data-src="${p}" title="2x bigger in seconds (NVIDIA RTX)"><i>\u26A1</i><span class="gtx"> 2x</span></button><button data-tool="upscale_video" data-src="${p}" title="Best-quality upscale (SeedVR2). Slow, but the sharpest"><i>\u2922</i><span class="gtx"> Best</span></button><button data-tool="smooth_video" data-src="${p}" title="Twice the frames for smoother motion"><i>\u224B</i><span class="gtx"> Smooth</span></button>`;
  return `<div class="gi">${inner}<div class="gb">${again}${tools}</div></div>`;
}
async function runTool(btn) {
  const tool = btn.dataset.tool, src = btn.dataset.src, body = { tool };
  if (tool === 'precise_edit') { const w = await askUser('What should change?' + ((window.KS_OFF || []).includes('owner') ? '' : '\n\nThe face or character stays the same.'), { yes: 'Change it', value: '' }); if (!w) return; body.prompt = w; }
  if (tool === 'sing') {
    const f = await new Promise(r => { const i = document.createElement('input'); i.type = 'file'; i.accept = 'audio/*'; i.onchange = () => r(i.files[0]); i.click(); });
    if (!f) return;
    const data = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(f); });
    body.audio_path = (await api('/api/upload', { name: f.name, data })).path;
    body.prompt = await askUser('How should it be performed? You can leave this empty.\n\nFor example: sings passionately, slight head bob', { yes: 'Go on', no: 'Leave it empty', value: '' }) || '';
    if (await askUser('Sing the whole clip? That can take a long time.', { yes: 'Whole clip', no: 'Quick 3-second test' })) body.tool = 'sing_long';
  }
  if (tool.endsWith('video') || tool === 'quick_upscale') body.video_path = src; else body.image_path = src;
  if (body.tool === 'sing_long') body.image_path = src;
  await api('/api/studio-tool', body);  // the server says what it does and how long it takes
}
document.addEventListener('click', e => { const b = e.target.closest('[data-tool]'); if (b) runTool(b); });
async function regen(path, newSeed, btn) {
  btn.disabled = true; const was = btn.textContent; btn.textContent = '\u2026';
  try {
    const r = await api('/api/regen', { path, new_seed: newSeed });
    if (r.error) toast('Could not remake it: ' + r.error, 8000); else { toast('Done - added to the Gallery', 4000); loadGallery(); }
  } finally { btn.disabled = false; btn.textContent = was; }
}
// "Where is it?": open the right panel/dialog and briefly highlight the control (focus only if they pressed "Show me").
async function locate(d) {
  const ui = d.ui || {};
  try {
    if (ui.dialog && typeof window[ui.dialog] === 'function') { closeModals(); await window[ui.dialog](); }
    else if (ui.dialog) { const fn = { settingsDialog, studioDialog, nvidiaDialog, modelsDialog, mcpDialog, skillsDialog }[ui.dialog]; if (fn) { closeModals(); await fn(); } }
    if (ui.tab) { document.body.classList.remove('nopanel'); openTab(ui.tab); }
    if (ui.call === 'openPalette') openPalette();
  } catch { }
  await new Promise(r => setTimeout(r, 350));
  const el = (ui.sel && document.querySelector(ui.sel)) || (ui.tab && document.querySelector(`[data-tab="${ui.tab}"]`));
  toast(`KryoSuite: here is ${d.name}` + (d.path && d.path.length ? ` (${d.path.join(' \u2192 ')})` : ''), 5000);
  if (!el) return;
  el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  el.classList.add('kryo-locate'); setTimeout(() => el.classList.remove('kryo-locate'), 4000);
}
// One window only: if another KryoSuite page is already open in this window profile, this new one closes itself.
(() => {
  try {
    const ch = new BroadcastChannel('kryosuite-window'), me = Math.random().toString(36).slice(2), born = Date.now();
    let older = false;
    ch.onmessage = e => { const d = e.data; if (d.id === me) return; if (d.t === 'hello') ch.postMessage({ t: 'here', id: me, born }); if (d.t === 'here' && (d.born < born || (d.born === born && d.id < me))) older = true; };  // only the newer page closes
    ch.postMessage({ t: 'hello', id: me });
    setTimeout(() => { if (older) {
      const o = document.createElement('div'); o.id = 'already-open'; o.className = 'th-top'; o.textContent = 'KryoSuite is already open in another window. You can close this one.';
      o.style.cssText = 'display:block !important;position:fixed;inset:0;z-index:99999;padding:60px 40px;font:22px/1.5 Segoe UI,sans-serif;text-align:center;background:var(--bg);color:var(--fg)';
      [...document.body.children].forEach(x => { x.inert = true; }); document.body.appendChild(o);
      for (let i = setTimeout(() => { }, 0); i > 0; i--) { clearTimeout(i); clearInterval(i); } if (window.__ksES) window.__ksES.close(); setTimeout(() => window.close(), 1200); } }, 400);
  } catch { }
})();
// Help panel: search KryoSuite's own feature map; each item has click-by-click steps and "Show me".
const HELP = { map: null };
async function loadHelp() {
  HELP.map = await api('/api/features');
  const q = $('#help-q'); q.oninput = drawHelp; q.focus(); drawHelp();
}
function helpSteps(f) {
  const W = { 'Header': 'Look at the header, the rows at the very top', 'Tool row': 'Look at the tool row, right above the messages', 'Side panel': 'Look at the side panel on the right', 'Top bar': 'Look at the header, the rows at the very top', 'Chat header': 'Look at the tool row, right above the messages', 'Right panel': 'Look at the side panel on the right', 'Left side': 'Look at the left side',
    'Message box': 'Click in the message box', '\u2699 Settings': 'Click the \u2699 gear (top right)', 'Palette (Ctrl+K)': 'Press Ctrl+K', 'Keyboard': 'Use the keyboard', 'Windows taskbar': 'Look by the clock' };
  const p = (f.path || []).filter(Boolean), out = p.map((x, i) => W[x] || (x.startsWith('type ') ? 'Type ' + x.slice(5) + ' and press Enter' : (i === p.length - 1 && f.kind === 'setting' ? 'Change "' + x + '"' : 'Click "' + x + '"')));
  if (f.kind === 'setting' && p[0] === '\u2699 Settings') out.push('Click Save');
  return out;
}
function drawHelp() {
  const v = ($('#help-q').value || '').toLowerCase().trim(), all = (HELP.map && HELP.map.features) || [];
  const score = f => { if (!v) return f.auto ? 0 : 1; const hay = [f.name, f.purpose, ...(f.synonyms || [])].join(' ').toLowerCase(); return v.split(/\s+/).every(w => hay.includes(w)) ? (f.name.toLowerCase().includes(v) ? 3 : 2) - (f.auto ? 1 : 0) : 0; };
  const list = all.map(f => [score(f), f]).filter(x => x[0] > 0).sort((a, b) => b[0] - a[0]).slice(0, v ? 25 : 40).map(x => x[1]);
  $('#help-list').innerHTML = list.map(f => `<details class="help-item"><summary>${esc(f.name)}</summary><div>${esc(f.purpose || '')}</div>` +
    (f.value !== undefined && f.value !== null && typeof f.value !== 'object' ? `<div class="help-now">Right now: <b>${esc(String(f.value))}</b></div>` : '') +
    `<ol>${helpSteps(f).map(s => `<li>${esc(s)}</li>`).join('')}</ol>` +
    `<div><b>Undo:</b> ${esc(f.undo || (f.kind === 'setting' ? 'Change it back the same way.' : 'Nothing to undo.'))}</div>` +
    ((f.fixes || []).length ? `<div><b>If it goes wrong:</b><ul>${f.fixes.map(x => `<li>${esc(x.problem)} \u2192 ${esc(x.fix)}</li>`).join('')}</ul></div>` : '') +
    (f.ui ? `<button data-showme="${esc(f.id)}">Show me</button>` : '') + `</details>`).join('') || '<div class="empty">Nothing found. Try other words.</div>';
}
function showMe(id) { const f = ((HELP.map && HELP.map.features) || []).find(x => x.id === id); if (f) locate({ id: f.id, name: f.name, ui: f.ui || {}, path: f.path, from: 'help' }); }
// ---------- Music tab: Song planner (Suno-ready) + library. Local only; Suno opens only when they press the button. ----------
function musSeg(w) { $$('[data-mus]').forEach(b => b.classList.toggle('on', b.dataset.mus === w)); $('#mus-plan').classList.toggle('hidden', w !== 'plan'); $('#mus-lib').classList.toggle('hidden', w !== 'lib'); $('#mus-mash').classList.toggle('hidden', w !== 'mash'); if (w === 'lib') loadMusLib(); else if (w === 'mash') loadMash(); else loadPlans(); }
function loadMusic() { const w = $('[data-mus].on')?.dataset.mus || 'plan'; musSeg(w === 'plan' && (window.KS_OFF || []).includes('music') ? 'mash' : w); }
function planHtml(p) {
  const s = p.suno || {};
  const grid = (p.sections || []).map(x => `<tr><td>${esc(x.name)}</td><td>${esc(x.bars ?? '')}</td><td>${esc([x.key, x.mode].filter(Boolean).join(' '))}</td><td>${esc(x.meter ?? '')}</td><td>${esc(x.bpm ?? '')}</td><td>${esc([x.instruments, x.vocal, x.notes].filter(Boolean).join('; '))}</td></tr>`).join('');
  return `<div class="mu-plan"><h4>${esc(s.title || p.title || 'Song')}</h4><div class="dim">${esc([p.bpm && p.bpm + ' BPM', [p.key, p.mode].filter(Boolean).join(' '), p.meter].filter(Boolean).join(' \u00B7 '))}</div>
  ${p.note ? `<div class="dim">${esc(p.note)}</div>` : ''}
  <table class="mu-grid"><tr><th>Section</th><th>Bars</th><th>Key</th><th>Time</th><th>BPM</th><th>Sounds</th></tr>${grid}</table>
  <label>Styles box</label><textarea class="mu-style" rows="3">${esc(s.style || '')}</textarea>
  ${s.exclude ? `<label>Exclude styles box</label><textarea class="mu-ex" rows="1">${esc(s.exclude)}</textarea>` : ''}
  <label>Lyrics box</label><textarea class="mu-lyrics" rows="10">${esc(s.lyrics || '')}</textarea>
  <div class="mu-row"><button class="mu-cp" data-w="mu-style">Copy styles</button><button class="mu-cp" data-w="mu-lyrics">Copy lyrics</button>${s.exclude ? '<button class="mu-cp" data-w="mu-ex">Copy exclude</button>' : ''}<button class="primary mu-suno" title="Opens suno.com in your browser. Only what you paste there leaves your PC.">\u2601 Open Suno</button></div></div>`;
}
async function loadPlans() { try { const ps = await api('/api/music/plans', {}); S.plans = ps; $('#mu-plans').innerHTML = ps.map((p, i) => `<div class="mu-old" data-plan="${i}">${esc(p.title)} <span class="dim">${esc(p.made)} \u00B7 ${esc([p.bpm && p.bpm + ' BPM', p.key, p.mode, p.meter].filter(Boolean).join(' '))}</span></div>`).join('') || '<div class="dim">None yet.</div>'; } catch (e) { } }
async function loadMusLib() {
  const r = await api('/api/music/library', {}); if (r.moved.length) toast(`Brought in ${r.moved.length} file(s) from Downloads`);
  $('#mu-lib').innerHTML = r.items.map(x => `<div class="mu-item">${x.kind === 'audio' ? `<audio src="${fileUrl(x.path)}" controls preload="none"></audio>` : '\uD83D\uDCC4'} <span>${esc(x.name)}</span> ${x.tag ? `<span class="mu-tag">\u26A0 ${esc(x.tag)}</span>` : ''} <button class="tiny" data-folder="${esc(x.path)}">Show in folder</button> <button class="tiny" data-mine="${esc(x.path)}" data-on="${x.mine ? 0 : 1}">${x.mine ? "\u2605 Mine (undo)" : "This is mine"}</button></div>`).join('') || '<div class="empty">No songs yet.</div>';
}
document.addEventListener('click', async e => {
  const m = e.target.closest('[data-mus]'); if (m) return musSeg(m.dataset.mus);
  if (e.target.id === 'mu-go') {
    const b = { describe: $('#mu-desc').value, lyrics: $('#mu-lyr').value, bpm: $('#mu-bpm').value, key: $('#mu-key').value, mode: $('#mu-mode').value, meter: $('#mu-meter').value, instrumental: $('#mu-inst').checked };
    $('#mu-out').innerHTML = '<i class="spin"></i> Planning...';
    try { const p = await api('/api/music/plan', b); $('#mu-out').innerHTML = planHtml(p); loadPlans(); } catch (er) { $('#mu-out').textContent = er.message; }
  }
  const old = e.target.closest('[data-plan]'); if (old) { $('#mu-out').innerHTML = planHtml(S.plans[+old.dataset.plan]); }
  if (e.target.classList.contains('mu-cp')) { const ta = e.target.closest('.mu-plan').querySelector('.' + e.target.dataset.w); await navigator.clipboard.writeText(ta.value); toast('Copied - paste it into Suno'); }
  if (e.target.classList.contains('mu-suno')) { await api('/api/music/open-suno', {}); toast('Suno opened. Paste the boxes; downloads come back to Music \u2192 Library.', 4000); }
  if (e.target.id === 'mu-collect') loadMusLib();
});
document.addEventListener('change', async e => {
  if (e.target.id !== 'mu-ref' || !e.target.files[0]) return;
  const f = e.target.files[0]; const data = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(f); });
  try { await api('/api/music/add-ref', { name: f.name, data }); toast('Reference song added (reading only)'); loadMusLib(); } catch (er) { toast(er.message); }
  e.target.value = '';
});
// ---------- Mashup studio ----------
async function loadMash() {
  const refs = await api('/api/music/refs', {});
  const opt = refs.map(r => `<option value="${esc(r.path)}">${esc(r.name)}${r.tempo_says ? ' \u00B7 Tempo: ' + esc(r.tempo_says) + ' \u00B7 Key: ' + esc(r.key_says) : `${r.bpm ? ` \u00B7 ${Math.round(r.bpm)} BPM` : ''}${r.key ? ' \u00B7 ' + esc(r.key) : ''}`}</option>`).join('');
  $('#mx-a').innerHTML = opt; $('#mx-b').innerHTML = opt; if (refs.length > 1) $('#mx-b').selectedIndex = 1;
  mashPoll();
}
async function mashPoll() {
  let s; try { s = await api('/api/music/mashup-status', {}); } catch (er) { const o = $('#mx-out'); if (o) o.textContent = er.message; return; }          // no song reader here: that is said in its own place
  if (s.running) { $('#mx-out').innerHTML = `<i class="spin"></i> Making ${esc(s.running)}${s.stage ? ' (' + esc(s.stage) + ')' : ''}...`; setTimeout(mashPoll, 5000); return; }
  if (s.stopped) $('#mx-out').textContent = 'Stopped.';
  else if (s.error) $('#mx-out').textContent = 'Mashup failed: ' + s.error;
  else if (s.last) $('#mx-out').innerHTML = `<audio src="${fileUrl(s.last.file)}" controls></audio><div class="dim">Tempo stretch ${esc(s.last.stretch_pct)}% \u00B7 pitch shift ${esc(s.last.pitch_shift)} \u00B7 keys ${esc((s.last.keys_camelot || []).map(k => k || 'not sure').join(' + '))} \u00B7 ${esc(s.last.use)}</div>${s.last.note ? `<div class="dim">${esc(s.last.note)}</div>` : ''}<button class="tiny" data-folder="${esc(s.last.file)}">Show in folder (WAV + stems)</button>`;
}
document.addEventListener('click', async e => {
  if (e.target.id !== 'mx-go') return;
  if ($('#mx-a').value === $('#mx-b').value) return toast('Pick two different songs');
  try { await api('/api/music/mashup', { a: $('#mx-a').value, b: $('#mx-b').value, vocals: 'B', shift: +$('#mx-shift').value || 0 }); mashPoll(); } catch (er) { toast(er.message); }
});
document.addEventListener('click', async e => { if (e.target.id !== 'unload-btn') return; try { const r = await api('/api/unload', {}); toast('Unloaded: ' + (r.unloaded.map(modelName).join(', ') || 'nothing')); renderJobs([]); } catch (er) { toast(er.message); } });
document.addEventListener('click', async e => { const b = e.target.closest('[data-mine]'); if (!b) return; await api('/api/music/mine', { path: b.dataset.mine, on: b.dataset.on === '1' }); loadMusLib(); });

document.addEventListener('click', async e => { if (e.target.id !== 'pause-tests') return; if (!await askUser('Stop what runs by itself in the background now?\n\nTests, training and Self-improve that started on its own stop and stay away for an hour. Your chats and pictures are not touched.', { yes: 'Stop them' })) return; try { const r = await api('/api/pause-tests', {}); toast('Paused: ' + r.stopped + ' process(es) stopped'); } catch (er) { toast(er.message); } });


// keep the side panel (narrow windows) under the two-row top bar
new ResizeObserver(() => { const t = document.getElementById('top'); if (t) document.documentElement.style.setProperty('--toph', t.offsetHeight + 'px'); }).observe(document.getElementById('top'));

document.addEventListener('keydown', e => { if (e.ctrlKey && e.shiftKey && (e.key === 'X' || e.key === 'x')) { e.preventDefault(); $('#pv-clear').click(); } });
document.addEventListener('click', e => { if (e.target.id !== 'pv-clear') return; $('#pv-list').innerHTML = '<div class="empty">Pictures, videos, audio, web pages and code from the chat show here.</div>'; toast('Preview cleared (your files are still saved)', 2500); });

window.KSAnswerNow = () => { if (!S.chat) return; S.answering = true; turnLine(); api('/api/answer_now', { chat_id: S.chat.id }).catch(() => { S.answering = false; }); };
document.addEventListener('click', e => { if (e.target.id === 'answer-now') KSAnswerNow(); });
document.addEventListener('click', e => { if (e.target.id !== 'mid-now') return; S.midPending = 0; $('#stop-btn').click(); });

// ---------- Status tab: live project board. Read-only: agents, Claude and the setup log keep it current ----------
const ST = { filter: '', q: '', mtime: 0, seen: +(localStorage.getItem('stSeen') || 0), openSec: {}, prevIds: {} };
const stAgo = t => KSTime.ago(Date.now() / 1000 - t);
async function loadBoard(quiet) {
  let d; try { d = await api('/api/board'); } catch (e) { if (!quiet) $('#st-list').textContent = e.message; return; }
  const looking = $('#tab-status').classList.contains('on') && !document.body.classList.contains('nopanel');
  if (looking) { ST.seen = d.mtime; localStorage.setItem('stSeen', d.mtime); }
  $('#st-dot').classList.toggle('on', d.mtime > ST.seen);
  if (!looking && quiet) return;
  ST.mtime = d.mtime; const b = d.board, labels = d.statuses, q = ST.q.toLowerCase();
  $('#st-upd').textContent = b.updated ? 'Updated ' + stAgo(b.updated) : '';
  $('#st-chips').innerHTML = `<span class="st-chip ${ST.filter ? '' : 'on'}" data-stf="">All</span>` + Object.keys(labels).filter(k => d.counts[k]).map(k =>
    `<span class="st-chip ${ST.filter === k ? 'on' : ''}" data-stf="${k}"><i class="st-dot s-${k}" style="display:inline-block;margin:0 4px 0 0"></i>${esc(labels[k])}<b>${d.counts[k]}</b></span>`).join('');
  const L = d.live || {}, live = [];
  if ((L.models || []).length) live.push('<span>Loaded now: <b>' + L.models.map(x => esc(modelName(x))).join(', ') + '</b></span>');
  (L.downloads || []).forEach(x => live.push(`<span>Downloading ${esc(x.file)} (${KSSize.saidGb(x.gb)} so far)</span>`));
  if (L.lock) live.push('<span>Engine busy: ' + esc(L.lock) + '</span>');
  $('#st-live').innerHTML = live.join('');
  const order = Object.keys(labels), match = it => (!ST.filter || it.status === ST.filter) && (!q || (it.title + ' ' + (it.note || '')).toLowerCase().includes(q));
  const row = (it, sec) => `<div class="st-item ${it.status}${ST.prevIds[it.id] && ST.prevIds[it.id] !== it.updated ? ' st-new' : ''}"><i class="st-dot s-${it.status}" title="${esc(labels[it.status])}"></i>
<div class="st-body"><div class="st-title">${esc(it.title)}${sec ? ` <span class="dim">· ${esc(sec)}</span>` : ''}</div>${it.note ? `<div class="st-note">${esc(it.note)}</div>` : ''}${it.status === 'waiting' ? `<div class="st-ask"><button type="button" class="tiny" data-sta="done" data-id="${esc(it.id)}" title="It is done. It moves to Finished and stays there to be seen">Done</button><button type="button" class="tiny" data-sta="later" data-id="${esc(it.id)}" title="Pause it. You aren\u2019t asked again">Not now</button><button type="button" class="tiny" data-sta="keep" data-id="${esc(it.id)}" title="It stays on the list, as something to be done">Still want it</button></div>` : ''}</div>
<div class="st-meta" title="${esc(labels[it.status])} - by ${esc(it.by || '')}">${esc(labels[it.status])}<br>${stAgo(it.updated)}</div></div>`;
  let html = '';
  const waiting = b.sections.flatMap(s => s.items.filter(it => it.status === 'waiting' && match(it)).map(it => [it, s.name]));
  if (waiting.length && (!ST.filter || ST.filter === 'waiting')) html += `<details class="st-sec wait" data-sec="waiting" ${ST.openSec.waiting || ST.filter || q ? 'open' : ''}><summary>Waiting on you <span class="dim">${waiting.length}</span></summary>${waiting.map(([it, s]) => row(it, s)).join('')}</details>`;
  for (const s of b.sections) {
    const items = s.items.filter(it => match(it) && !(it.status === 'waiting' && !ST.filter)).sort((a, c) => order.indexOf(a.status) - order.indexOf(c.status) || c.updated - a.updated);
    if (!items.length) continue;
    const open = ST.openSec[s.id] || !!ST.filter || !!q, active = items.filter(i => i.status !== 'done' && i.status !== 'dropped').length;
    html += `<details class="st-sec" data-sec="${esc(s.id)}" ${open ? 'open' : ''}><summary>${esc(s.name)} <span class="dim">${active} open · ${items.length - active} done</span></summary>${items.filter(i => ST.filter || q || !i.proof).map(it => row(it)).join('')}${!ST.filter && !q && items.some(i => i.proof) ? `<details class="st-fin" data-sec="${esc(s.id)}/fin" ${ST.openSec[s.id + '/fin'] ? 'open' : ''}><summary>Finished, with proof <span class="dim">${items.filter(i => i.proof).length}</span></summary>${items.filter(i => i.proof).map(it => row(it)).join('')}</details>` : ''}</details>`;
  }
  $('#st-list').innerHTML = html || '<div class="empty">Nothing here yet.</div>';
  b.sections.forEach(s => s.items.forEach(it => ST.prevIds[it.id] = it.updated));
  const hist = (b.history || []).slice(-25).reverse().map(h => ({ t: h.time, html: `<b>${esc(h.title)}</b>: ${h.from ? esc(labels[h.from] || h.from) + ' → ' : ''}${esc(labels[h.to] || h.to)}${h.note ? ' - ' + esc(h.note) : ''}` }));
  const logs = (d.log || []).slice(0, 25).map(l => ({ t: Date.parse(l.time.replace(' ', 'T')) / 1000, html: `${l.tag ? '<span class="dim">[' + esc(l.tag) + ']</span>' : ''}${esc(l.text)}` }));
  $('#st-feed').innerHTML = hist.concat(logs).sort((a, c) => c.t - a.t).slice(0, 40).map(e => `<div class="st-ev"><span class="dim">${e.t ? stAgo(e.t) : ''}</span>${e.html}</div>`).join('') || '<div class="empty">No changes yet.</div>';
}
document.addEventListener('click', e => {
  const c = e.target.closest('[data-stf]'); if (c) { ST.filter = c.dataset.stf; loadBoard(); }
  const a = e.target.closest('[data-sta]'); if (a) { a.parentNode.querySelectorAll('button').forEach(b => { b.disabled = true; }); api('/api/board', { op: 'answer', id: a.dataset.id, what: a.dataset.sta }).catch(x => toast(x.message, 6000)).then(() => loadBoard()); }
});
document.addEventListener('toggle', e => { const s = e.target.closest && e.target.closest('details[data-sec]'); if (s && !ST.filter && !ST.q) ST.openSec[s.dataset.sec] = s.open; }, true);          // only while the page is open: every box starts closed (rule 265)
document.addEventListener('input', e => { if (e.target.id === 'st-q') { ST.q = e.target.value; loadBoard(); } });
if (location.hash === '#status') setTimeout(() => openTab('status'), 300);  // link straight to the Status tab
// changes are pushed ('board' event); with the tab closed, a look every 2 minutes is only a safety net
let stTick = 0; setInterval(() => { stTick++; const looking = $('#tab-status').classList.contains('on') && !document.body.classList.contains('nopanel'); if (!document.hidden && (looking || stTick % 8 === 0)) loadBoard(true); }, 15000); setTimeout(() => loadBoard(true), 1500);

// ---------- Side-by-side friendly layout: drag-resize panel, overflow "..." tab menu, collapsible chat list ----------
(() => {
  const panel = $('#panel'), grip = $('#panel-grip'), tabs = $('#tabs'), more = $('#tab-more'), menu = $('#tab-more-menu'), wrap = $('#tab-more-wrap');
  // (fix 2): the chat always keeps 340px; the sidebar counts whenever it is actually showing
  const over = () => getComputedStyle(panel).position === 'fixed';      // small windows: it lies over the chat, so it may take nearly all of it
  const center = $('#center'), room = () => { const m = panel.parentElement; return panel.offsetWidth + center.offsetWidth - Math.max(0, m.scrollWidth - m.clientWidth) - 340; };      // measured, so the gaps of every look count
  const clampW = w => Math.max(260, Math.min(w, over() ? window.innerWidth - 44 : room()));
  const setW = w => { panel.style.width = w ? w + 'px' : ''; if (w) panel.style.setProperty('--pw', w + 'px'); else panel.style.removeProperty('--pw'); grip.setAttribute('aria-valuenow', Math.round(w || panel.offsetWidth)); };
  const applyW = () => { const w = +localStorage.getItem('panelW'); setW(w ? clampW(w) : 0); fitTabsSoon(); };
  // Drag: at most one width change per screen frame, the mouse is captured (a preview page can't steal it), and the
  // tab bar is only re-fitted when you let go. Before this, every mouse move re-laid-out the whole chat several times.
  grip.addEventListener('pointerdown', e => {
    e.preventDefault(); grip.setPointerCapture(e.pointerId); document.body.classList.add('resizing');
    let want = 0, raf = 0; const box = panel.getBoundingClientRect(), off = box.width - (getComputedStyle(panel).order === '-1' ? e.clientX - box.left : window.innerWidth - e.clientX);      // the edge stays under the mouse
    const mv = ev => { want = clampW(window.innerWidth - ev.clientX + off); if (!raf) raf = requestAnimationFrame(() => { raf = 0; setW(want); }); };
    const up = () => {
      grip.removeEventListener('pointermove', mv); grip.removeEventListener('pointerup', up); grip.removeEventListener('pointercancel', up);
      try { grip.releasePointerCapture(e.pointerId); } catch (_) {}
      cancelAnimationFrame(raf); if (want) { setW(want); localStorage.setItem('panelW', want); }
      document.body.classList.remove('resizing'); fitTabs();
    };
    grip.addEventListener('pointermove', mv); grip.addEventListener('pointerup', up); grip.addEventListener('pointercancel', up);
  });
  const plain = () => { localStorage.removeItem('panelW'); setW(0); fitTabs(); };
  grip.addEventListener('dblclick', plain);
  grip.addEventListener('keydown', e => {
    const way = { ArrowLeft: 1, ArrowRight: -1 }[e.key]; if (e.key === 'Home') { e.preventDefault(); return plain(); } if (!way) return;
    e.preventDefault(); const w = clampW(panel.offsetWidth + way * (getComputedStyle(panel).order === '-1' ? -1 : 1) * (e.shiftKey ? 100 : 30)); setW(w); localStorage.setItem('panelW', w); fitTabsSoon();
  });
  // The whole window for the preview, one press there and one press back
  const bigB = $('#pv-big'), big = on => { if (!bigB) return; document.body.classList.toggle('pvbig', on); bigB.textContent = on ? 'Back to normal size' : 'Full window'; bigB.setAttribute('aria-pressed', on); fitTabsSoon(); };
  if (bigB) bigB.addEventListener('click', () => big(!document.body.classList.contains('pvbig')));
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('pvbig') && !q1('#file-menu')) { e.preventDefault(); e.stopPropagation(); big(false); bigB.focus(); } }, true);
  new MutationObserver(() => { const c = document.body.classList; if (c.contains('pvbig') && (c.contains('nopanel') || c.contains('magic') || !$('#tab-preview').classList.contains('on'))) big(false); }).observe(document.body, { attributes: true, attributeFilter: ['class'], subtree: true });
  // Tabs that don't fit move into the "..." menu (the open tab always stays visible)
  function fitTabs() {
    const btns = [...tabs.querySelectorAll(':scope > button[data-tab]')];
    btns.forEach(b => b.style.display = ''); wrap.classList.remove('empty');
    const hidden = [], off = new Set(btns.filter(b => getComputedStyle(b).display === 'none'));      // switched off: not in the bar, so not under More either
    const LAST = ['status', 'jobs', 'gallery', 'preview'], go = [...btns.filter(b => !LAST.includes(b.dataset.tab)).reverse(), ...LAST.map(t => btns.find(b => b.dataset.tab === t)).filter(Boolean)];      // what is used most stays in the row the longest
    for (const b of go) {
      if (tabs.scrollWidth <= tabs.clientWidth + 1) break; if (b.classList.contains('on') || off.has(b)) continue;
      b.style.display = 'none'; hidden.push(b);
    }
    hidden.sort((a, b) => btns.indexOf(a) - btns.indexOf(b)); more.title = hidden.length ? hidden.length + (hidden.length === 1 ? ' more tab: ' : ' more tabs: ') + hidden.map(b => b.textContent.trim()).join(', ') : ''; more.setAttribute('aria-label', more.title || 'More tabs');
    if (tabs.scrollWidth > tabs.clientWidth + 1) { const on = btns.find(b => b.classList.contains('on')); }  // very narrow: open tab + menu only
    menu.innerHTML = hidden.map(b => `<button data-more-tab="${b.dataset.tab}">${b.innerHTML}</button>`).join('');
    wrap.classList.toggle('empty', !hidden.length);
    more.innerHTML = hidden.length ? `More <b>${hidden.length}</b>` : '&#8943;';
  }
  const wider = new ResizeObserver(() => { if (tabs.scrollWidth > tabs.clientWidth + 1) fitTabsSoon(); }); tabs.querySelectorAll(':scope > button[data-tab]').forEach(b => wider.observe(b));      // letters of another look arrive later
  more.addEventListener('click', e => { e.stopPropagation(); menu.classList.toggle('hidden'); if (!menu.classList.contains('hidden')) { const r = more.getBoundingClientRect(); menu.style.top = (r.bottom + 4) + 'px'; menu.style.right = Math.max(4, innerWidth - r.right) + 'px'; menu.style.maxHeight = (innerHeight - r.bottom - 12) + 'px'; } });  // fixed-position so the tab bar can't clip it
  menu.addEventListener('click', e => { const b = e.target.closest('[data-more-tab]'); if (!b) return; menu.classList.add('hidden'); openTab(b.dataset.moreTab); fitTabs(); });
  document.addEventListener('click', e => { if (!e.target.closest('#tab-more-wrap')) menu.classList.add('hidden'); }); tabLeaves('#tab-more-menu', '#tab-more', () => menu.classList.add('hidden'));
  tabs.addEventListener('click', e => { if (e.target.closest('button[data-tab]')) setTimeout(fitTabs, 0); });
  // Chat list: button or Ctrl+Shift+B; remembers your choice, folds away by itself in narrow windows if you never chose
  const sideAuto = () => { const pick = localStorage.getItem('sideHidden'); document.body.classList.toggle('nosidebar', pick === null ? window.innerWidth < 1000 : pick === '1'); };
  $('#side-btn').addEventListener('click', () => { const h = !document.body.classList.contains('nosidebar'); document.body.classList.toggle('nosidebar', h); localStorage.setItem('sideHidden', h ? '1' : '0'); applyW(); });
  $('#sidebar').addEventListener('click', e => { if (innerWidth <= 700 && e.target.closest('[data-chat],#new-chat') && !e.target.closest('[data-pin],[data-del]')) document.body.classList.add('nosidebar'); });
  document.addEventListener('keydown', e => { if (e.ctrlKey && e.shiftKey && (e.key === 'B' || e.key === 'b')) { e.preventDefault(); $('#side-btn').click(); } });
  let fitRaf = 0; function fitTabsSoon() { if (!fitRaf) fitRaf = requestAnimationFrame(() => { fitRaf = 0; if (!document.body.classList.contains('resizing')) fitTabs(); }); }
  new ResizeObserver(fitTabsSoon).observe(tabs);
  let sideW = -1; new ResizeObserver(() => { const w = $('#sidebar').offsetWidth; if (w !== sideW) { sideW = w; applyW(); } }).observe($('#sidebar'));
  let winRaf = 0; addEventListener('resize', () => { if (!winRaf) winRaf = requestAnimationFrame(() => { winRaf = 0; sideAuto(); applyW(); }); });
  sideAuto(); applyW();
  window.fitTabs = fitTabs;
})();

// ---------- Live UI updates: new looks apply by themselves, no Ctrl+R needed ----------
// style.css changes are swapped in instantly; app.js changes reload the page only when it's safe (nothing being
// written, nothing typed in the message box), so fixes reach the screen without the person having to do anything.
(() => {
  let first = null, changed = false;
  async function check() {
    let b; try { b = (await api('/api/build')).build; } catch (_) { return; }  // 21 bytes; the files themselves are only read again when this moves
    if (first === null) { first = b; return; }
    if (b !== first) { first = b; changed = true; document.querySelectorAll('link[rel=stylesheet]').forEach(l => { if (/\/static\//.test(l.href)) l.href = l.href.split('?')[0] + '?v=' + b; }); }
    if (!changed) return;
    let streaming = false; try { streaming = (await api('/api/status')).reply_streaming; } catch (_) { streaming = true; }
    const busy = streaming || S.busy || (S.turnLast && Date.now() - S.turnLast < 60000) || !$('#dialog').classList.contains('hidden') || [...document.querySelectorAll('textarea')].some(x => x.value.trim() && x.value !== x.defaultValue) || document.body.classList.contains('resizing');
    if (!busy) location.reload();
  }
  check(); setInterval(check, 20000);
})();

// ---------- Lag recorder: when the page stutters, note how long and what was going on (timings only) ----------
(() => {
  let lastSent = 0;
  const report = (kind, data) => { if (Date.now() - lastSent < 3000) return; lastSent = Date.now();
    fetch('/api/perf', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.assign({ kind, msgs: document.querySelectorAll('#messages .msg').length,
      tab: (document.querySelector('#tabs button.on') || {}).dataset?.tab, w: innerWidth, busy: !!(typeof S !== 'undefined' && S.busy) }, data)) }).catch(() => {}); };
  try { new PerformanceObserver(l => l.getEntries().forEach(e => { if (e.duration > 150) report('longtask', { ms: Math.round(e.duration) }); })).observe({ type: 'longtask' }); } catch (_) {}
  // frame gaps while dragging the panel or resizing the window
  let watching = false;
  const watch = () => { if (watching) return; watching = true; let prev = performance.now(), worst = 0, frames = 0, t0 = prev;
    const tick = now => { worst = Math.max(worst, now - prev); prev = now; frames++;
      if (document.body.classList.contains('resizing') || now - lastResize < 300) requestAnimationFrame(tick);
      else { watching = false; const ms = Math.round(now - t0); if (worst > 100) report('drag', { ms, frames, worst: Math.round(worst) }); } };
    requestAnimationFrame(tick); };
  let lastResize = 0;
  addEventListener('resize', () => { lastResize = performance.now(); watch(); });
  document.addEventListener('pointerdown', e => { if (e.target.id === 'panel-grip') setTimeout(watch, 0); }, true);
})();

// ---------- Re-attach to a running answer after a reload ----------
// If the page reloads (update, Ctrl+R, crash) while an answer is being written, it picks the live answer back up
// instead of showing an idle chat until the end.
(() => {
  const es = ksEvents(); let el = null, think = '', watching = null;
  const mine = ev => !S.busy && S.chat && ev.chat === S.chat.id && S.stopping !== ev.chat && S.looking !== ev.chat && S.own !== ev.chat;      // just stopped here: its end is still coming, it isn't picked up again
  const start = () => { if (watching === S.chat.id) return; watching = S.chat.id; el = addAssistant(S.chat.harness); think = ''; S.turnT0 = S.turnT0 || Date.now(); S.turnWhat = 'Picking the answer back up'; S.reattached = true; setBusy(true); turnLine(); catchUp(watching); };
  window.ksWatch = { on: start, off: () => { watching = null; el = null; wait = null; think = ''; } };
  let wait = null;
  const catchUp = async c => { const w = wait = []; const r = await fetch('/api/live?chat=' + encodeURIComponent(c)).then(r => r.json()).catch(() => null); if (wait !== w) return; wait = null; if (!el || watching !== c) return; if (r && r.text) { appendText(el, r.text); S.turnChars = r.text.length; } w.filter(e => !r || e.seq > r.seq).forEach(put); };
  const put = e => e.type === 'rewind' ? takeBack(el, e.data) : e.type === 'tool_start' ? cardOf(e.data) || toolCard(el, e.data.id, e.data.tool, e.data.args, e.data.at) : e.type === 'tool_end' ? finishTool(cardOf(e.data), e.data) : appendText(el, e.data);
  const cardOf = d => [...document.querySelectorAll(`#messages .tool[data-id="${CSS.escape(String(d.id))}"]`)].pop();      // the steps are drawn here too, else the notes of all steps run into one text
  const on = (t, f) => es.addEventListener(t, e => { try { f(JSON.parse(e.data)); } catch (_) { } });
  on('snapshot', s => { const a = (s.data && s.data.active || []).find(x => x.busy && S.chat && x.chat === S.chat.id); if (S.chat && s.data) addedHere(S.chat.id); if (a && !S.busy && S.stopping !== a.chat && S.looking !== a.chat) look(a.chat); else if (!a && s.data && s.data.active && S.reattached && S.chat && watching === S.chat.id) { look(S.chat.id); } });      // it ended just before the live line was there
  setTimeout(() => { if (S.busy || !S.chat) return; const e2 = new EventSource('/api/events'); e2.addEventListener('snapshot', e => { e2.close(); try { const s = JSON.parse(e.data); const a = (s.data && s.data.active || []).find(x => x.busy && x.chat === S.chat.id); if (a && !S.busy && S.stopping !== a.chat && !S.looking) look(a.chat); } catch (_) { } }); }, 3000);  // the chat may not have been open yet at the first snapshot
  on('doing', ev => { if (S.chat && ev.chat === S.chat.id && S.busy) S.doing = { text: String((ev.data || {}).text || ''), at: Date.now() }; });
  on('rewind', ev => { if (el && (mine(ev) || (S.reattached && watching === ev.chat))) wait ? wait.push(ev) : takeBack(el, ev.data); });
  on('delta', ev => { if (!mine(ev) && !(S.reattached && watching === ev.chat)) return; if (!el) return look(ev.chat); S.turnLast = Date.now(); S.turnWhat = 'Writing reply'; S.turnChars = (S.turnChars || 0) + String(ev.data).length; if (wait) wait.push(ev); else appendText(el, ev.data); });
  on('thinking', ev => { if (!(S.reattached && watching === ev.chat)) return; think += ev.data; S.turnLast = Date.now(); S.turnWhat = 'Thinking'; S.thinkT0 = S.thinkT0 || Date.now(); paintSoon(el, () => setThinking(el, think)); });
  on('think_most', ev => { if (ev.data && (mine(ev) || S.reattached && watching === ev.chat)) S.thinkMost = ev.data.secs; });
  on('tool_start', ev => { if (S.reattached && watching === ev.chat) { S.turnLast = Date.now(); S.turnWhat = 'Waiting on: ' + toolSay(ev.data.tool); if (el) wait ? wait.push(ev) : put(ev); } });
  on('tool_building', ev => { if (S.reattached && watching === ev.chat) { S.turnLast = Date.now(); S.turnWhat = buildSay(ev.data); } });
  on('tool_end', ev => { if (S.reattached && watching === ev.chat) { S.turnLast = Date.now(); S.turnWhat = 'Reading the result'; if (el) wait ? wait.push(ev) : put(ev); } });
  on('chat', ev => {      // an answer begins here that this page didn't ask for: an added message, or another window
    if (!S.chat || ev.chat !== S.chat.id || S.own === ev.chat || S.busy && !S.reattached) return; S.stopping = null; look(ev.chat);
  });
  on('waiting', ev => {
    if (ev.data && ev.data.kill !== undefined) {      // Kill everything: nothing goes out by itself, also not what this page still had
      S.kill = ev.data.kill; const q = S.queue; S.queue = null; if (q && S.chat) keepDraft(S.chat.id, q); Object.entries(S.left).forEach(([id, t]) => { if (t) keepDraft(id, t); }); S.left = {};
    }
    if (S.chat && (!ev.chat || ev.chat === S.chat.id)) addedHere(S.chat.id);
  });
  on('injected', ev => {      // the reply to an added wish comes below the wish
    if (!S.reattached || watching !== ev.chat || !el) return;
    const said = String((ev.data || {}).text || ''), u = $$('#messages .msg.user').pop(); S.midPending = Math.max(0, (S.midPending || 1) - 1); S.turnWhat = 'Working your addition in';
    if (!(u && el.compareDocumentPosition(u) & 4)) {
      if (u && u.querySelector('.midtag') && u._text === said && !el.querySelector('.flow').textContent.trim()) return;      // this page was opened after the wish was taken in
      addUser(said, (S.chat.messages || []).length, true);
    }
    el = addAssistant(S.chat.harness); think = '';
  });
  on('usage', ev => { if (S.reattached && watching === ev.chat && ev.data) updateCtx(ev.data.prompt, ev.data.ctx); });
  on('done', ev => {
    if (S.stopping === ev.chat) S.stopping = null; if (!S.chat || S.chat.id !== ev.chat) return;
    if (S.own === ev.chat && !S.busy) {      // stopped, and its step may hang: this page doesn't wait for the old line
      S.own = null; S.turnId = (S.turnId || 0) + 1; try { S.reader.cancel(); } catch { } const q = S.queue; S.queue = null; look(ev.chat).then(() => { if (q) sendLine(ev.chat, q); }); return;
    }
    if (S.reattached && watching === ev.chat) { const q = S.queue; S.queue = null; S.midPending = 0; look(ev.chat).then(() => { if (q) sendLine(ev.chat, q); }); }
  });
})();

// the graphics cards in plain words. The lines of a card always add up to what the card itself says is in use (cards.py).
function cardList(r) {
  const gb = KSSize.saidMb;
  const ram = (r.procs || []).filter(p => p.part && p.ram).map(p => `<div class="cl-ram${p.ram === 'problem' ? ' bad' : ''}">${p.ram === 'problem'
    ? `Slower than usual: ${gb(p.shared_mb)} of the AI engine is in PC memory, more than normal.` : `${esc(p.test ? 'Test model' : p.part === 'engine' ? 'AI engine' : 'Maker')}: ${gb(p.shared_mb)} more is kept in PC memory on purpose.`}</div>`).join('');
  return (r.real || []).map(c => `<div class="real-card"><div class="cl-top"><b>${esc(c.name)}</b><span>${gb(c.used_mb)} in use, ${gb(c.free_mb)} free</span></div><div class="cl-do">${(c.doing || []).map(esc).join('<br>')}</div>${
    (c.lines || []).map(l => `<div class="cl-line"><span>${esc(l.name)}</span><span>${l.about ? 'about ' : ''}${gb(l.mb)}</span></div>`).join('')}</div>`).join('') + ram;
}
function cardDetails(r) {   // Developer only
  const gb = KSSize.saidMb;
  return `<details class="cl-more"><summary>Details</summary><small>${esc(r.note)}</small>${(r.procs || []).slice(0, 14).map(p => `<div class="cl-line"><span>${esc(p.plain || p.name)}</span><span>${
    Object.keys(p.cards || {}).length ? Object.entries(p.cards).sort((a, b) => b[1] - a[1]).map(([k, v]) => esc(k) + ' ' + gb(v)).join(' + ') : gb(p.dedicated_mb)}${p.ram ? ', ' + gb(p.shared_mb) + (p.ram === 'problem' ? ' too much in PC memory' : ' in PC memory (planned)') : ''}</span></div>`).join('')}</details>`;
}
