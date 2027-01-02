// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// everyfile.js (0.2.19): a folder, or many files at once, can be dropped into the chat. They go along as ONE thing ("Holiday (212 files)"), so "translate all of these" can be done file by file. Nothing is added to the screen without a drop.
(() => {
  'use strict';
  const MANY = 8, JUNK = /^(?:desktop\.ini|thumbs\.db|\.ds_store)$/i, EACH = /\b(?:each|every|all|any)\b(?: \w+){0,5}? (?:files?|pictures?|photos?|pics?|images?|screenshots?|scans?|pdfs?|documents?|docs?|texts?|letters?|notes?|invoices?|receipts?|these|those|them)\b|\b(?:all|each|every) (?:one )?of (?:these|those|them)\b|\bevery ?(?:thing|one) (?:in|inside|from) (?:this|that|the|my|these)\b|\b(?:one by one|file by file|per file)\b|\b(?:translate|rename|name|summari[sz]e|describe|correct|proofread|caption|rewrite|shorten) (?:these|those|them all|the (?:files|pictures|photos|images|pdfs|documents) in)\b/i, ONE = /\b(?:one|a|an|single) (?:\w+ ){0,3}(?:of|for|from|about|out of|covering) (?:all|everything|them all|the whole|these|those)\b|^\W*(?:(?:please|now|hey|hi|can you|could you|would you)\W+)*(?:merge|combine|join|put together|compare|zip|delete|remove|move|copy|open|show me|list|count|how many|play|sort|(?:which|what|find|search)\b(?!.*\b(?:each|every|one by one|per file)\b))\b/i, big = 3e8;
  const plain = window.addFiles, send0 = window.send; if (typeof plain !== 'function' || typeof send0 !== 'function') return;
  const say = (t, ms) => window.KSMagic && KSMagic.on ? KSMagic.say(t, ms || 4000) : toast(t, ms || 4000);
  const read = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error('One of the files could not be read: ' + f.name)); r.readAsDataURL(f); });
  let busy = false;
  // list = [{ path: 'a/b.txt', file }]; -> the one attachment, or null
  async function together(name, list) {
    list = list.filter(x => !JUNK.test(x.path.split('/').pop())); if (!list.length) { say('There are no files in it.'); return null; }
    if (list.length > 5000) { say('These are more than 5000 files, too many for one job. Drop a smaller folder.', 7000); return null; }
    if (busy) { say('Wait until the files before are in.'); return null; }
    if (list.reduce((n, x) => n + x.file.size, 0) > 20e9) { say('That is too much at once. Write where the folder is instead, for example D:\\Holiday.', 9000); return null; }
    busy = true; let set = '', path = '', n = 0, left = 0; const chat = S.chat && S.chat.id, hidden = !!(S.chat && S.chat.private || $('#private') && $('#private').checked);
    try {
      for (const x of list) {
        if (n % 5 === 0 && list.length > 5) say('Taking the files: ' + n + ' of ' + list.length, 3000);
        if (x.file.size > big) { left++; continue; }
        const r = await api('/api/everyfile', { set, name, path: x.path, data: await read(x.file), chat, private: hidden }); set = r.set; path = r.folder; n++;
      }
    } catch (e) { say(e.message || 'The files could not be taken.', 7000); return null; } finally { busy = false; }
    if (left) say(left + (left > 1 ? ' files are' : ' file is') + ' too big and stayed out.', 7000);
    return n ? { kind: 'text', name: name + ' (' + n + (n > 1 ? ' files)' : ' file)'), text: '(folder saved at ' + path + ' with ' + n + ' files - use tools to work with it)' } : null;
  }
  async function add(name, list) { const a = await together(name, list); if (a) { S.attachments.push(a); renderAttachments(); } }
  window.addFiles = async files => {
    files = [...files]; if (files.length > MANY) return add('Files', files.map(f => ({ path: f.name, file: f })));
    for (const f of files) { const n = S.attachments.length; await plain([f]); if (S.attachments.length === n + 1) Object.defineProperty(S.attachments[n], 'from', { value: f }); }      // kept, in case the wish is for each of them
  };
  const all = async e => { const r = e.createReader(), out = []; for (;;) { const p = await new Promise((ok, no) => r.readEntries(ok, no)); if (!p.length) return out; out.push(...p); } };
  async function walk(e, at, out) {
    if (out.length > 5001) return;
    if (e.isFile) out.push({ path: at + e.name, file: await new Promise((ok, no) => e.file(ok, no)) }); else for (const c of await all(e)) await walk(c, at + e.name + '/', out);
  }
  document.addEventListener('drop', e => {
    const es = [...((e.dataTransfer || {}).items || [])].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean); if (!es.some(x => x.isDirectory)) return;
    e.preventDefault(); e.stopImmediatePropagation();
    (async () => { const out = []; for (const x of es) await walk(x, '', out); const one = es.length === 1; await add(one ? es[0].name : 'Files', one ? out.map(x => ({ path: x.path.slice(es[0].name.length + 1), file: x.file })) : out); })().catch(() => say('That folder could not be read.', 5000));
  }, true);
  // two to eight files and "each of these": they go along as files with their names. EACH and ONE are those of everyfile.py. Pictures stay attached too: if it is no such job after all, the model still sees them
  window.send = async (text, opts) => {
    const t = String((text ?? $('#input').value) || ''), as = S.attachments;
    if (!S.busy && !busy && as.length > 1 && as.every(a => a.from) && EACH.test(t) && !ONE.test(t) && t.length < 1500) {
      const seen = {}, a = await together('Files', as.map(x => { const n = x.from.name || 'file', k = seen[n] = (seen[n] || 0) + 1; return { path: k > 1 ? n.replace(/(\.[^.]*)?$/, ' (' + k + ')$1') : n, file: x.from }; }));
      if (a && S.attachments === as) { S.attachments = [a, ...as.filter(x => x.kind === 'image')]; renderAttachments(); }
    }
    return send0(text, opts);
  };
  const card = window.approvalCard;
  if (typeof card === 'function') window.approvalCard = (el, d) => {
    const r = card(el, d); if (!d || d.tool !== 'do_every_file') return r;
    const c = [...el.querySelectorAll('.approve')].find(x => x.dataset.rid === String(d.id)), a = d.args || {}; if (!c) return r;
    c.querySelector('b').textContent = 'Do this for ' + a.files + ' files?'; c.querySelector('pre').style.whiteSpace = 'pre-wrap'; c.querySelector('pre').textContent = a.job + '\n\nYour files:  ' + (/[\\/]uploads[\\/]/.test(a.from) ? 'the ones you dropped in' : a.from) + '\nResults:  ' + a.path; return r;
  };
})();
