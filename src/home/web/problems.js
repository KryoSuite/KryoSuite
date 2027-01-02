// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// Problems on the page: saved on this PC at once (problems.py), shown until the person closes them, each with the same Report button. Nothing goes out from here;
// Report opens "Tell us", and there stands exactly what would be sent: values from fixed lists, never the text of the problem.
(() => {
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }, css = el('style');
  css.textContent = `#ks-prob,body.magic #ks-prob{display:block!important;position:fixed;right:16px;bottom:16px;z-index:2147482000;width:min(380px,calc(100vw - 32px));max-height:50vh;overflow:auto;box-sizing:border-box;padding:14px 16px;border-radius:14px;background:var(--bg2,#1c2230);color:var(--text,#eef1f6);border:1px solid #a88400;box-shadow:0 10px 34px #0008;font:14px/1.45 "Segoe UI",system-ui,sans-serif}
button.ks-rep1{all:revert;cursor:pointer;font:600 12.5px/1.2 "Segoe UI",system-ui,sans-serif;color:#1f1800!important;background:#f5c518!important;border:1px solid #a88400!important;border-radius:7px;padding:5px 10px;min-height:26px}button.ks-rep1:focus-visible{outline:2px solid currentColor;outline-offset:2px}
#ks-prob[hidden]{display:none!important}#ks-prob p{margin:0 0 10px;overflow-wrap:anywhere}#ks-prob .b{display:flex;gap:8px;flex-wrap:wrap}.ks-pl{display:grid;gap:8px}.ks-pl>div{border:1px solid var(--line,#444);border-radius:10px;padding:10px 12px}.ks-pl p{margin:4px 0;overflow-wrap:anywhere}.ks-pl small{opacity:.75}`; document.head.append(css);
  const post = b => fetch('/api/problems', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b), keepalive: true }).then(r => r.ok ? r.json() : {}).catch(() => ({}));
  const where = s => [...String(s || '').split('\n').filter(l => !/^\s*at (?:\w+\.)*(?:toast|say|ksToast|tellAll|tell) /.test(l)).join('\n').matchAll(/\/static\/([\w.-]+\.js)[^:\s)]*:(\d+)/g)].map(m => m[1] + ':' + m[2]).filter(x => !x.startsWith('problems.js')).slice(0, 12);
  const note = (said, o = {}) => window.ksGone ? Promise.resolve({}) : post({ do: 'page', said: String(said || '').slice(0, 4000), ...o, at: o.at || where(new Error().stack) });
  const BAD = /could ?n.t|could not|(?:did ?n.t|did not|can.t be|cannot be) (?:work|be |open|start|save|load|finish|get|answer|go )|(?:was|were) not (?:saved|deleted|moved|renamed)|^Not switched|stopped before its end|does ?n.t answer|^The readme isn.t there|\bfailed\b|^Error\b|stopped working|went wrong|is not answering|did ?n.t answer|did not answer/i;
  let box, text, b, now = 0;
  // never over the text field and Send, in no look and no window size: it stands above them then, or under the top row when the field is high up
  const place = () => {
    if (!box || box.hidden) return; box.style.bottom = '16px'; box.style.top = '';
    for (const s of ['#top', '#composer', '#magic .mg-box']) for (const e of document.querySelectorAll(s)) { const r = e.getBoundingClientRect(), m = box.getBoundingClientRect(); if (r.width && r.height && r.left < m.right && r.right > m.left && r.top < m.bottom && r.bottom > m.top) { const up = innerHeight - r.top + 10; if (up + m.height < innerHeight) box.style.bottom = up + 'px'; else { box.style.bottom = 'auto'; box.style.top = Math.min(r.bottom + 10, Math.max(8, innerHeight - m.height - 8)) + 'px'; } } }
  };
  addEventListener('resize', place); setInterval(place, 1000);
  const show = (said, saved) => { if (window.ksGone) return;          /* KryoSuite was closed: what an emptied page still stumbles over is no problem of the person's */
    if (!box) { box = el('div'); box.id = 'ks-prob'; box.hidden = true; box.setAttribute('role', 'alert'); text = el('p'); b = el('div', 'b'); box.append(text, b); document.body.append(box); }
    const me = ++now; text.textContent = said; b.textContent = ''; const x = el('button', '', 'Close'); x.type = 'button'; x.onclick = () => { box.hidden = true; };
    if (window.KSReadme && !KSReadme.ours(said)) { const r = el('button', 'ks-rep1', 'Report this'); r.type = 'button'; r.onclick = async () => { r.disabled = true; const g = await saved; box.hidden = true; if (g && g.id) KSReadme.tellAbout(g.id); else KSReadme.tell(); }; b.append(r); }
    b.append(x); box.hidden = false; place(); return me;
  };
  // a failure said in a passing line stays until it is closed. -> true when it is shown here instead
  const toast = said => { said = String(said || ''); if (!BAD.test(said) || !document.body) return false; show(said, note(said, { code: 'other', part: 'page' })); return true; };
  let many = 0, t0 = 0;
  const fault = (e, said) => {
    const m = String(e && e.message || said || e || ''); if (!m || e && e.name === 'AbortError' || /ResizeObserver loop|^Script error\.?$/.test(m)) return;
    if (Date.now() - t0 > 60000) { t0 = Date.now(); many = 0; } if (++many > 20) return;      // one fault that repeats in a timer doesn't fill the drive
    return note(m, { code: 'page fault', part: 'page', kind: e && e.name || '', at: where(e && e.stack) });
  };
  addEventListener('error', e => { if (e.error || e.message) fault(e.error, e.message); }); addEventListener('unhandledrejection', e => { const m = String(e.reason && e.reason.message || e.reason || ''); if (!m || e.reason && e.reason.name === 'AbortError') return; const net = /^(Failed to fetch|NetworkError|Load failed|network error)/i.test(m); if (net && !(navigator.userActivation && navigator.userActivation.isActive)) return void fault(e.reason);          /* something in the background got no answer: written down; the page says by itself when KryoSuite isn't running */ show(net ? 'KryoSuite didn\u2019t answer. Please try it once more.' : window.ksPlain && ksPlain(m) !== m ? ksPlain(m) : 'That did not work: ' + m, fault(e.reason)); });
  async function list() {
    const r = await post({ do: 'list' }), rows = r.rows || []; dialog('<h3>Problems on this PC</h3><div id="ks-pl"></div>'); const at = document.querySelector('#ks-pl'); if (!at) return;
    at.append(el('p', 'dim', rows.length ? 'Only you see this list. It stays on this PC. Report shows you first what would be sent.' : 'Nothing went wrong so far.')); const all = el('div', 'ks-pl'); at.append(all);
    for (const x of rows) {
      const d = el('div'), when = String(x.last || '').replace('T', ' ').slice(0, 16); d.append(el('b', '', x.what), el('p', '', x.said || ''), el('small', '', when + (x.count > 1 ? ', ' + x.count + ' times' : '') + (x.solved ? ', solved by itself' : '') + (x.told ? ', reported' : '')));
      const w = el('div', 'b'); w.style.cssText = 'display:flex;gap:8px;margin-top:8px'; const a = el('button', 'ks-rep1', 'Report this'), c = el('button', '', 'Delete'); a.type = c.type = 'button'; a.onclick = () => KSReadme.tellAbout(x.id); c.onclick = async () => { await post({ do: 'drop', id: x.id }); d.remove(); if (!all.children.length) list(); }; w.append(a, c); d.append(w); all.append(d);
    }
    const open = rows.filter(x => !x.told).slice(0, 30); if (open.length > 1) { const g = el('button', 'ks-rep1', 'Report all'); g.type = 'button'; g.style.cssText = 'margin:10px 8px 0 0'; g.onclick = () => KSReadme.tellAbout(open.map(x => x.id).join(',')); at.append(g); }
    if (rows.length > 1) { const c = el('button', '', 'Delete all'); c.type = 'button'; c.style.marginTop = '10px'; c.onclick = async () => { await post({ do: 'drop all' }); list(); }; at.append(c); }
  }
  // once after a hard end: one quiet line, no question
  const began = async n => { if (document.querySelector('.modal:not(.hidden)') && n < 300) return setTimeout(began, 1000, n + 1); const r = await post({ do: 'start' }); if (!r.cut) return; const x = (r.rows || []).find(y => y.what === 'KryoSuite was cut off last time'); show('KryoSuite was cut off last time. Your chats are still here.', Promise.resolve({ id: x && x.id })); };
  addEventListener('load', () => setTimeout(began, 4000, 0));
  // a word with nothing beside it (the Harness picker of 0.2.28 on a small screen): looked at when the page stands, and after the window changed its size
  const seen = e => { if (!e) return false; const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 8 && r.height > 8 && c.visibility !== 'hidden' && c.display !== 'none'; }; let wt = 0;
  const alone = () => document.querySelectorAll('#top .hd-l,.hd-l').forEach(l => { let n = l.nextElementSibling; if (seen(l) && !seen(n)) note('"' + l.textContent.trim() + '" stands there without its button. Window: ' + innerWidth + ' x ' + innerHeight, { code: 'nothing there', part: /harness/i.test(l.textContent) ? 'harness' : 'page', at: [] }); });
  const look = () => { clearTimeout(wt); wt = setTimeout(() => { if (!document.hidden && !document.body.classList.contains('magic')) alone(); }, 3000); }; addEventListener('load', look); addEventListener('resize', look);
  window.KSProblems = { note, show, toast, list, post };
})();
