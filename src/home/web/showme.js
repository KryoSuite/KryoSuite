// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// showme.js (0.2.17): real photos from the web below an answer, each with the page it comes from, and small buttons that say the next thing for you.
(() => {
  const mk = (tag, cls, text) => { const d = document.createElement(tag); if (cls) d.className = cls; if (text) d.textContent = text; return d; };
  const web = u => /^https?:\/\//i.test(u || '') ? u : '';
  const link = (p, cls) => { const u = web(p.url), a = mk(u ? 'a' : 'span', cls, p.site || 'the web'); if (u) { a.href = u; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.title = p.title || u; } return a; };
  function big(list, i) {
    const old = document.getElementById('sm-big'); if (old) old.remove();
    const o = mk('div'), im = mk('img'), line = mk('div', 'sm-line'), n = list.length; o.id = 'sm-big'; o.style.setProperty('display', 'flex', 'important');  // Magic hides what it doesn't know
    o.tabIndex = -1; o.setAttribute('role', 'dialog'); o.setAttribute('aria-label', 'Photo');
    const put = k => { i = (k + n) % n; im.src = fileUrl(list[i].path); im.alt = list[i].title || 'Photo'; line.replaceChildren(mk('span', '', list[i].title || ''), link(list[i], 'sm-src')); };
    const shut = () => { o.remove(); document.removeEventListener('keydown', key, true); }, key = e => { if (!o.isConnected) return document.removeEventListener('keydown', key, true); if (e.key === 'Escape') { e.stopPropagation(); shut(); } else if (e.key === 'ArrowRight') put(i + 1); else if (e.key === 'ArrowLeft') put(i - 1); };
    const step = (t, d, say) => { const b = mk('button', 'sm-step', t); b.type = 'button'; b.setAttribute('aria-label', say); b.onclick = e => { e.stopPropagation(); put(i + d); }; return b; };
    const x = mk('button', 'sm-shut', 'Close'); x.type = 'button'; x.onclick = shut;
    const mid = mk('div', 'sm-mid'); mid.append(...(n > 1 ? [step('\u2039', -1, 'Photo before'), im, step('\u203A', 1, 'Next photo')] : [im]));
    o.append(mid, line, x); o.onclick = e => { if (e.target === o || e.target === mid) shut(); }; document.addEventListener('keydown', key, true); document.body.appendChild(o); put(i); x.focus();
  }
  window.KSPhotos = (el, d) => {
    const flow = el && el.querySelector('.flow'); if (!flow || !d) return; el.querySelectorAll('.sm').forEach(x => x.remove());
    const box = mk('div', 'sm'), list = (d.photos || []).filter(p => p && p.path);
    if (list.length) {
      const g = mk('div', 'sm-grid'); g.dataset.n = list.length;
      list.forEach((p, i) => { const f = mk('figure'), b = mk('button', 'sm-pic'), im = mk('img'); b.type = 'button'; b.title = p.title || ''; im.alt = p.title || 'Photo'; im.loading = 'lazy'; im.src = fileUrl(p.path); im.onerror = () => f.remove(); b.onclick = () => big(list, i); b.appendChild(im); f.append(b, link(p, 'sm-src')); g.appendChild(f); });
      box.appendChild(g);
    }
    if ((d.offers || []).length) {
      const row = mk('div', 'sm-offers');
      d.offers.forEach(o => { const b = mk('button', '', o.label); b.type = 'button'; b.onclick = () => { if (o.open) return api('/api/open', { path: o.open, file: true }).then(r => { if (r && r.ok === false) toast(r.error, 5000); }).catch(e => toast(e.message, 5000)); if (S.busy) return toast('Wait until this answer is finished.', 3000); if ([...document.querySelectorAll('#messages .msg.assistant')].pop() === el) row.remove(); send(o.say, { raw: true }); }; row.appendChild(b); });
      box.appendChild(row);
    }
    if (box.childNodes.length) { flow.after(box); if (typeof followEnd === 'function') followEnd(); }
  };
  // the short name of a painted picture, for its card in Magic
  const KEY = 'ks-titles', read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } }, low = p => String(p).replace(/\\\\/g, '\\').toLowerCase();
  const here = new Map();       // names from private chats: only until the window closes, never in the browser's storage
  window.KSTitle = (p, t) => { if (t && typeof S === 'object' && S.chat && S.chat.private) { here.set(low(p), t); const k = read(); if (k.some(x => x[0] === low(p))) try { localStorage.setItem(KEY, JSON.stringify(k.filter(x => x[0] !== low(p)))); } catch (e) { } return t; } if (!t && here.has(low(p))) return here.get(low(p)); const all = read(), had = all.find(x => x[0] === low(p)); if (!t) return had ? had[1] : ''; if (had && had[1] === t) return t; try { localStorage.setItem(KEY, JSON.stringify([[low(p), t], ...all.filter(x => x[0] !== low(p))].slice(0, 200))); } catch (e) { } return t; };
  document.head.appendChild(Object.assign(document.createElement('style'), { textContent: `
.sm{margin:10px 0 4px}.sm-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.sm-grid[data-n="1"]{grid-template-columns:minmax(0,520px)}.sm-grid[data-n="2"],.sm-grid[data-n="4"]{grid-template-columns:repeat(2,minmax(0,1fr))}
.sm figure{margin:0;min-width:0}.sm .sm-pic{display:block;width:100%;aspect-ratio:4/3;padding:0;overflow:hidden;border-radius:12px;border:1px solid var(--line);background:var(--bg2);cursor:zoom-in}.sm .sm-pic img{display:block;width:100%;height:100%;object-fit:contain;margin:0;border-radius:0;max-width:none;max-height:none}
.sm .sm-pic:hover,.sm .sm-pic:focus-visible{border-color:var(--acc)}.sm .sm-src{display:block;margin-top:4px;font-size:12px;opacity:.85;color:inherit;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sm-offers{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}body.magic .sm-offers button{font-size:18px;padding:10px 22px;border-radius:14px}body.magic .sm .sm-src{font-size:15px}
#sm-big{position:fixed;inset:0;z-index:9000;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:24px;background:#000d;color:#fff}#sm-big .sm-mid{display:flex;align-items:center;justify-content:center;gap:16px;max-width:100%;min-height:0}
#sm-big img{max-width:min(1280px,80vw);max-height:74vh;object-fit:contain;border-radius:10px;min-width:0}#sm-big button{background:#ffffff22;color:#fff;border:1px solid #ffffff55;border-radius:12px;font-size:17px;padding:10px 22px;cursor:pointer}#sm-big .sm-step{font-size:30px;padding:6px 16px}
#sm-big .sm-line{display:flex;gap:14px;max-width:90vw;font-size:15px}#sm-big .sm-line span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#sm-big .sm-src{color:#9fd0ff;white-space:nowrap}
@media(max-width:600px){.sm-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important}.sm-grid[data-n="1"]{grid-template-columns:1fr!important}#sm-big{padding:10px}#sm-big .sm-step{padding:4px 8px}#sm-big .sm-line{flex-direction:column;align-items:center;gap:4px}}` }));
})();
