// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// dropin.js (0.2.20): drop or paste anything into the chat, a file or a folder. It is taken in as a copy, KryoSuite says what it is and offers at most three things; one click starts. Without a drop nothing of this is on the screen.
(() => {
  'use strict';
  const W = window.KSWhat; if (!W || typeof S === 'undefined' || typeof window.addFiles !== 'function') return;
  const MANY = 8, MOST = 5000, SHOWN = 25e6, JUNK = /^(?:desktop\.ini|thumbs\.db|\.ds_store)$/i, SEEN = /^image\/(?:png|jpeg|webp|gif|bmp)$/, D = ['dropped'];
  const q = (s, e = document) => e.querySelector(s), magic = () => !!(window.KSMagic && KSMagic.on), say = (t, ms) => magic() ? KSMagic.say(t, ms || 6000) : toast(t, ms || 6000);
  const mk = (tag, cls, text) => { const d = document.createElement(tag); if (cls) d.className = cls; if (text) d.textContent = text; return d; };
  const hidden = () => !!(S.chat && S.chat.private || q('#private') && q('#private').checked);
  const files = n => n === 1 ? '1 file' : n.toLocaleString() + ' files', bytes = KSSize.said;
  const NAMES = { picture: 'Picture', pdf: 'PDF', word: 'Text document', table: 'Table', slides: 'Slides', sound: 'Sound', video: 'Video', model3d: '3D model', zip: 'Packed files', page: 'Web page', code: 'Program code', text: 'Text', folder: 'Folder', several: 'Files', other: 'File' };
  const css = mk('style'); css.textContent = `.di{display:flex;flex-direction:column;gap:8px;box-sizing:border-box;width:100%;max-width:100%;margin:0 0 10px;padding:10px 12px;border:1px solid var(--line);border-radius:14px;background:var(--sheet,var(--pane,var(--bg2)));color:var(--ink,var(--fg));font-size:15px;line-height:1.45;text-align:left;max-height:46vh;overflow:auto}
.di .di-top{display:flex;gap:10px;align-items:center}.di .di-name{flex:1;min-width:0;font-weight:600;overflow-wrap:anywhere}.di .di-kind{font-weight:400;opacity:.8}.di .di-x{flex:none;width:32px;height:32px;padding:0}.di .di-note:empty,.di .di-acts:empty{display:none}.di .di-note{overflow-wrap:anywhere;white-space:pre-wrap}
.di .di-acts{display:flex;gap:8px;flex-wrap:wrap}.di button{font:inherit;min-height:34px;padding:5px 14px;border:1px solid var(--line);border-radius:min(var(--round,10px),18px);background:var(--bg3,transparent);color:inherit;cursor:pointer}.di button:hover{border-color:var(--hot,var(--accent,var(--acc)))}.di button:disabled{opacity:.5;cursor:default}
.di-bar{height:6px;border-radius:9px;background:var(--line);overflow:hidden}.di-bar i{display:block;height:100%;width:0;background:var(--hot,var(--accent,var(--acc)))}.di{flex:none}
.mg-box:has(>.di){position:relative}.mg-box>.di{position:absolute;left:0;right:0;bottom:calc(100% + 8px);margin:0;z-index:6;max-height:var(--di-room,46vh);box-shadow:0 8px 28px #0006;backdrop-filter:blur(16px)}.mg-box>.di.di-low{bottom:auto;top:calc(100% + 8px)}
body:has(.di-all) #attachments,body:has(.di-all) #magic .mg-att{display:none!important}`;

  // ---------- the card ----------
  let now = null;        // what the card shows: { items, atts, card, stop }
  function place(card) { if (!css.isConnected) document.head.append(css); const b = magic() ? q('.mg-box') : null; if (b) { b.append(card); room(card); see.observe(card); see.observe(document.body); } else q('#composer').prepend(card); }
  // in Magic it lies over the page beside the box, above it or (little room) below it, so nothing on the page moves
  function room(card) { const b = card.closest('.mg-box'); if (!b) return; const r = b.getBoundingClientRect(), z = r.width / (b.offsetWidth || 1), g = q('.mg-gear'), k = g && g.offsetWidth ? g.getBoundingClientRect() : null, up = (r.top - (k && k.left < r.right && k.bottom < r.top ? k.bottom : 0)) / z - 16, down = (innerHeight - r.bottom) / z - 16, low = up < 120 && down > up; card.classList.toggle('di-low', low); card.style.setProperty('--di-room', Math.max(90, Math.min(420, low ? down : up)) + 'px'); }
  const see = new ResizeObserver(() => { if (now && now.card.isConnected) room(now.card); });
  function show(title, kind, fresh) {
    if (now && now.card) now.card.remove(); const card = mk('div', 'di'), top = mk('div', 'di-top'), name = mk('div', 'di-name', title), x = mk('button', 'di-x', '\u2715'), note = mk('div', 'di-note'), acts = mk('div', 'di-acts');
    if (kind) name.append(mk('span', 'di-kind', '  ' + kind)); x.type = 'button'; x.title = 'Take it out again'; x.setAttribute('aria-label', 'Take ' + title + ' out again'); note.setAttribute('role', 'status'); card.setAttribute('role', 'group'); card.setAttribute('aria-label', title); acts.setAttribute('role', 'group'); acts.setAttribute('aria-label', 'What to do with it');
    top.append(name, x); card.append(top, note, acts); now = Object.assign(fresh || {}, { card, note, acts }); const me = now;
    x.onclick = () => { me.gone = true; if (me.stop) me.stop(); if (me.atts) S.attachments = S.attachments.filter(a => !me.atts.includes(a)); renderAttachments(); drop(me); back(); };
    card.addEventListener('keydown', e => { if (e.key === 'Escape' && !me.stop) { e.preventDefault(); e.stopPropagation(); drop(me); back(); } });       // the file stays with the message, only the offers go
    place(card); return me;
  }
  const back = () => { const b = magic() ? q('.mg-input') : q('#input'); if (b) b.focus(); };
  function drop(me) { if (me && me.card) me.card.remove(); if (now === me) now = null; see.disconnect(); }
  // the message is on its way (or the file was taken out below): the offers go, too
  const draw = window.renderAttachments; window.renderAttachments = (...a) => { const r = draw(...a); if (now && now.atts) { if (!now.atts.some(x => S.attachments.includes(x))) drop(now); else now.card.classList.toggle('di-all', S.attachments.every(x => now.atts.includes(x))); } return r; };        // the card has its name already, so the small label waits until the card is closed
  function offers(me, item, more) {
    item.where = 'dropped';
    const l = ((S.state || {}).settings || {}).suggestions === false ? [] : W.offers(item, 'dropped'); me.acts.replaceChildren(...l.map(o => { const b = mk('button', '', o.label); b.type = 'button'; b.dataset.do = o.id; b.onclick = async () => {
      if (S.busy) return say('One moment, another answer is just being finished.'); const bs = [...me.acts.querySelectorAll('button')]; bs.forEach(x => { x.disabled = true; });
      try { await o.go(item); if (!o.own && o.id !== 'change' && me.atts) { S.attachments = S.attachments.filter(a => !me.atts.includes(a)); renderAttachments(); } } catch (e) { me.note.textContent = (e && e.message) || 'That didn\u2019t work. Please try again.'; } finally { bs.forEach(x => { x.disabled = false; }); } }; return b; }));
    me.note.textContent = [item.note, more, l.length || item.note ? '' : 'Just write what you want to do with it.'].filter(Boolean).join(' ');
  }

  // ---------- taking in: as a stream from the disk, so a big file fills no memory and the page stays quick ----------
  const post = async (what, b) => { const r = await fetch('/api/dropin/' + what, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }), j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || 'That didn\u2019t work. Please try again.'); return j; };
  const put = (f, o, me, tell) => new Promise((ok, no) => {
    const x = new XMLHttpRequest(), p = new URLSearchParams(); for (const k in o) if (o[k]) p.set(k, o[k]); x.open('POST', '/api/dropin/file?' + p); x.setRequestHeader('Content-Type', 'application/octet-stream');
    x.upload.onprogress = e => tell && e.lengthComputable && tell(e.loaded / Math.max(1, e.total)); x.onload = () => { let j = {}; try { j = JSON.parse(x.responseText); } catch (e) { } if (x.status === 200) ok(j); else no(new Error(j.error || 'The file couldn\u2019t be taken in. Please try again.')); };
    x.onerror = () => no(new Error('The file couldn\u2019t be taken in. Is it still there, and is there room on the drive?')); x.onabort = () => no(new Error('')); me.stop = () => { me.gone = true; x.abort(); }; x.send(f); });
  const data = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error('The picture couldn\u2019t be read.')); r.readAsDataURL(f); });
  const bar = me => { const b = mk('div', 'di-bar'), i = mk('i'); b.append(i); me.note.after(b); return v => { if (v === null) b.remove(); else i.style.width = Math.round(100 * v) + '%'; }; };
  const saved = (path, t) => '(file saved at ' + path + ' - use tools to work with it)' + (t ? '\n\n' + t : '');
  async function one(f, me, chat, priv, tell) {
    const name = f.name || 'pasted.png', up = await put(f, { name, chat, private: priv ? '1' : '' }, me, tell); me.stop = null; if (me.gone) throw new Error(''); const l = await post('look', { path: up.path }), pics = l.pictures || [], atts = [], own = SEEN.test(f.type) && f.size < SHOWN;
    if (l.kind === 'picture' && pics.length) atts.push({ kind: 'image', name, data: own ? await data(f) : pics[0] });
    else { atts.push({ kind: 'text', name, text: saved(up.path, l.text) }); pics.forEach((p, i) => atts.push({ kind: 'image', name: 'Page ' + (i + 1), data: p })); }
    if (atts.length === 1) { if (f.size < 5e7) Object.defineProperty(atts[0], 'from', { value: f }); }        // everyfile.js: when the wish is for each of them (it packs them once more, so not the big ones)
    return { atts, item: { name, path: up.path, kind: l.kind, size: f.size, note: l.note, count: l.count, text: !!l.text, measured: l.kind === 'model3d' && !!l.text, chat, private: priv } };
  }
  let going = null;
  // work(me, chat, priv, tell) -> { items, atts }. One after the other; the chat it was dropped into counts
  function start(title, work) {
    if (going) { say('One moment, the files before are still being taken in.'); return going; }
    const chat = S.chat && S.chat.id, n = S.opening, priv = hidden(), old = now, me = show(title, '', {}); me.note.textContent = 'Taking it in'; const tell = bar(me);
    return going = (async () => {
      try {
        const r = await work(me, chat, priv, tell); if (me.gone) return; if (S.opening !== n && (S.chat && S.chat.id) !== chat) { drop(me); return say('The file was not added, because you went to another chat meanwhile. Add it again here if you want it.', 8000); }
        const kept = old && old.atts && old.atts.some(a => S.attachments.includes(a)) ? old : null, items = [...(kept ? kept.items : []), ...r.items], atts = [...(kept ? kept.atts : []), ...r.atts]; S.attachments.push(...r.atts);
        const item = items.length === 1 ? items[0] : { name: items.length + ' things', kind: 'several', chat, private: priv, items, note: items.map(i => i.note ? i.name + ': ' + i.note : '').filter(Boolean).join('\n') };
        const m = show(item.name, items.length > 1 ? items.map(i => i.name).join(', ') : NAMES[item.kind] + (item.count ? ', ' + files(item.count) : item.size ? ', ' + bytes(item.size) : ''), {}); m.items = items; m.atts = atts; renderAttachments(); offers(m, item);
      } catch (e) { if (me.gone || !e.message) return; tell(null); me.stop = null; me.note.textContent = e.message; me.note.setAttribute('role', 'alert'); } finally { going = null; }
    })();
  }
  const folder = (name, list) => start(name, async (me, chat, priv, tell) => {
    list = list.filter(x => !JUNK.test(x.path.split('/').pop())); if (!list.length) throw new Error('There are no files in it.'); if (list.length > MOST) throw new Error('These are more than 5000 files, too many for one job. Drop a smaller folder.');
    let set = '', path = '', n = 0, k = 0, size = 0; const sum = list.reduce((a, x) => a + x.file.size, 0) || 1, bad = [];
    for (const x of list) { if (me.gone) throw new Error(''); if (n % 5 === 0) me.note.textContent = 'Taking the files in: ' + n + ' of ' + list.length; n++;
      try { const r = await put(x.file, { set, name, path: x.path, chat, private: priv ? '1' : '' }, me, v => tell((size + v * x.file.size) / sum)); set = r.set; path = r.folder; k++; } catch (e) { if (me.gone) throw e; bad.push(x.path); if (bad.length > 20) throw e; }
      size += x.file.size; }
    me.stop = null; if (!k) throw new Error('None of the files could be taken in.'); const l = await post('look', { path });
    return { items: [{ name, path, kind: 'folder', folder: true, count: k, note: bad.length ? files(bad.length) + ' couldn\u2019t be read and stayed out: ' + bad.slice(0, 5).join(', ') + (bad.length > 5 ? ' \u2026' : '') : '', chat, private: priv }], atts: [{ kind: 'text', name: name + ' (' + files(k) + ')', text: '(folder saved at ' + path + ' with ' + k + ' files - use tools to work with it)\n\n' + l.text }] };
  });
  window.addFiles = async fs => { fs = [...fs]; if (!fs.length) return; if (fs.length > MANY) return folder('Files', fs.map(f => ({ path: f.name, file: f })));
    return start(fs.length > 1 ? files(fs.length) : fs[0].name || 'Picture', async (me, chat, priv, tell) => { const items = [], atts = [], bad = []; for (let i = 0; i < fs.length; i++) { if (fs.length > 1) me.note.textContent = 'Taking them in: ' + i + ' of ' + fs.length; try { const r = await one(fs[i], me, chat, priv, v => tell((i + v) / fs.length)); items.push(r.item); atts.push(...r.atts); } catch (e) { if (me.gone || fs.length === 1) throw e; bad.push(fs[i].name + ': ' + e.message); } } if (!items.length) throw new Error(bad.join('\n')); if (bad.length) say(bad.join('\n'), 9000); return { items, atts }; }); };

  // ---------- dropping ----------
  const all = async e => { const r = e.createReader(), out = []; for (;;) { const p = await new Promise((ok, no) => r.readEntries(ok, no)); if (!p.length) return out; out.push(...p); } };
  async function walk(e, at, out) { if (out.length > MOST) return; if (e.isFile) out.push({ path: at + e.name, file: await new Promise((ok, no) => e.file(ok, no)) }); else for (const c of await all(e)) await walk(c, at + e.name + '/', out); }
  window.addEventListener('drop', e => {
    const t = e.dataTransfer; if (!t || ![...t.types].includes('Files') || e.target.closest && e.target.closest('.kc-drop,#create-modal,.modal:not(.hidden)')) return;       // other places that take files keep theirs
    const es = [...(t.items || [])].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean), fs = [...t.files]; e.preventDefault(); e.stopImmediatePropagation();
    if (!es.some(x => x.isDirectory)) return void addFiles(fs);
    (async () => { const out = [], single = es.length === 1; for (const x of es) await walk(x, '', out); await folder(single ? es[0].name : 'Files', single ? out.map(x => ({ path: x.path.slice(es[0].name.length + 1), file: x.file })) : out); })().catch(() => say('That folder could not be read.'));
  }, true);
  // Enter while a file is still coming in: the message waits for it, so it never goes out without
  const hold = e => { const b = e.target.closest && e.target.closest('.mg-box'); if (!going || !b || q('.mg-send', b).classList.contains('stopping') || e.type === 'keydown' && (e.key !== 'Enter' || e.shiftKey || e.isComposing || !e.target.matches('.mg-input'))) return; e.preventDefault(); e.stopImmediatePropagation(); if (waits || !q('.mg-input').value.trim()) return;
    waits = true; const c = S.chat && S.chat.id; say('Your message goes out as soon as the file is in.'); going.then(() => { waits = false; if ((S.chat && S.chat.id) === c && !(now && q('[role=alert]', now.card))) q('.mg-send').click(); }); };
  let waits = false; window.addEventListener('submit', hold, true); window.addEventListener('keydown', hold, true);
  // the same for Developer; when the file couldn't be taken in, the words stay in the box
  const send0 = window.send; window.send = async (text, o) => { if (going && text === undefined) { const c = S.chat && S.chat.id; say('Your message goes out as soon as the file is in.'); await going; if ((S.chat && S.chat.id) !== c || now && q('[role=alert]', now.card)) return; } return send0(text, o); };

  // ---------- what can be done with it ----------
  // says it in the chat, as if it had been typed. What is half typed stays in the box
  async function wish(t) {
    const m = magic(), b = q(m ? '.mg-input' : '#input'), old = b.value, again = () => { if (old.trim() && !b.value) { b.value = old; b.dispatchEvent(new Event('input', { bubbles: true })); } };
    if (m) { b.value = t; b.dispatchEvent(new Event('input', { bubbles: true })); q('.mg-send').click(); } else window.send(t);
    setTimeout(again, 400);
  }
  const ask = (kinds, order, id, label, t) => W.add(kinds, { id, own: 1, label, order, where: D, go: () => wish(t) });
  ask('picture', 10, 'tell', 'Say what it shows', 'Tell me what this picture shows.'); ask('picture', 20, 'textout', 'Write down its text', 'Write down all the text in this picture, exactly as it is there.');
  const DOC = 'pdf word text slides'; ask(DOC, 10, 'sum', 'Sum it up', 'Sum up this file in a few clear sentences.'); ask(DOC, 20, 'points', 'List what matters', 'List the important points, dates, amounts and tasks in this file.'); ask(DOC, 30, 'simple', 'Explain it simply', 'Explain what is in this file in simple words.');
  ask('table', 10, 'standout', 'What stands out?', 'What stands out in this table? Tell me the most important things in it.'); ask('table', 20, 'mistakes', 'Look for mistakes', 'Check this table for mistakes: missing, double or unlikely values, and sums that are wrong.'); ask('table', 30, 'chart', 'Make a chart', 'Make a web page with a clear chart of the most important numbers in this table.');
  ask('code page', 10, 'explain', 'Explain it', 'Explain in simple words what this code does.'); ask('code page', 20, 'faults', 'Look for faults', 'Look for faults in this code and tell me how to repair them. Do not change the file.'); ask('code', 30, 'runit', 'How do I start it?', 'Tell me step by step how to run this code on this PC.');
  ask('folder', 10, 'about', 'Say what is in it', 'Tell me what is in this folder and what it is for.'); ask('folder', 20, 'sumeach', 'Sum up every file', 'Sum up every file in this folder.'); ask('folder', 30, 'betternames', 'Give better names', 'Rename every file in this folder so that its name says what is in it.');
  ask('several', 10, 'about', 'Say what they are', 'Tell me what these files are and what belongs together.'); ask('several', 20, 'sumeach', 'Sum up each', 'Sum up each of these files.');
  ask('zip', 20, 'inside', 'Say what is in it', 'Tell me what is in this packed file and what it is for.');
  W.add('model3d', { id: 'printable', label: 'Can it be printed?', order: 10, where: D, own: 1, when: i => !!i.measured, go: () => wish('Can this 3D model be printed on a usual home 3D printer? Go by the size and number of faces that were measured, and say what I should check.') });
  W.add('zip', { id: 'unpack', label: 'Unpack it', order: 10, where: D, own: 1, go: async i => { const me = now; me.note.textContent = 'Unpacking'; const r = await post('unpack', { path: i.path }), l = await post('look', { path: r.path }); if (now !== me) return; const name = i.name.replace(/\.zip$/i, '');
    const a = { kind: 'text', name: name + ' (' + files(r.count) + ')', text: '(folder saved at ' + r.path + ' with ' + r.count + ' files - use tools to work with it)\n\n' + l.text }, item = { name, path: r.path, kind: 'folder', folder: true, count: r.count, chat: i.chat, private: i.private }; S.attachments = [...S.attachments.filter(x => !me.atts.includes(x)), a];
    const m = show(name, 'Folder, ' + files(r.count), {}); m.atts = [a]; m.items = [item]; renderAttachments(); offers(m, item, 'Unpacked into a new folder. Your packed file is as it was.'); } });
  const hear = async i => { const me = now; me.note.textContent = 'Writing down what is said. A long one takes a while.'; const r = await post('hear', { path: i.path }); if (now !== me) return null; const a = { kind: 'text', name: 'What is said in ' + i.name, text: r.text }; S.attachments.push(a); me.atts.push(a); renderAttachments(); i.heard = r.text; return r.text; };
  W.add('sound video', { id: 'hear', label: 'Write down what is said', order: 10, where: D, own: 1, when: i => !i.heard, go: async i => { const me = now; if (await hear(i) && now === me) offers(me, { ...i, note: i.heard }); } });
  W.add('sound video', { id: 'saidsum', label: 'Sum up what is said', order: 20, where: D, own: 1, go: async i => { const me = now; if (i.heard || await hear(i)) { if (now === me) me.note.textContent = ''; await wish('Sum up what is said in this recording.'); } } });
  window.KSDrop = { wish, get items() { return now && now.items; } };
})();
