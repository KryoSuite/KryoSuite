// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// creations.js: where the things a person makes are kept (creations.py). In Settings with Open and Change; and once, for somebody who had KryoSuite before, the question whether they may move.
(() => {
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }, q = (s, r) => (r || document).querySelector(s);
  const call = async b => { try { const r = await fetch('/api/creations', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }); return await r.json(); } catch (e) { return { error: 'KryoSuite didn\u2019t answer. Please try again.' }; } };
  const button = (t, f, main) => { const b = el('button', main ? 'primary' : '', t); b.type = 'button'; b.onclick = f; return b; };
  const size = n => KSSize.said(n), files = n => n === 1 ? '1 file' : n + ' files';
  const ONE = 'This folder belongs to OneDrive, so Microsoft\u2019s service copies what is in it to the internet. Choose another folder if you don\u2019t want that.';
  const css = el('style'); css.textContent = `.cr p{margin:0 0 10px;overflow-wrap:anywhere}.cr .b{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.cr .at{font-weight:600}.cr-l{max-height:38vh;overflow:auto;border:1px solid var(--line,#444);border-radius:10px;margin:10px 0}.cr-l button{display:block;width:100%;text-align:left;border:0;border-radius:0;background:none}.cr input{width:100%;box-sizing:border-box}
#cr-ask,body.magic #cr-ask{display:block!important;position:fixed;right:16px;bottom:16px;z-index:2147481000;width:min(420px,calc(100vw - 32px));max-height:70vh;overflow:auto;box-sizing:border-box;padding:16px 18px;border-radius:14px;background:var(--bg2,#1c2230);color:var(--text,#eef1f6);border:1px solid var(--line,#555);box-shadow:0 10px 34px #0008;font:14px/1.45 "Segoe UI",system-ui,sans-serif}`; document.head.append(css);
  let box = null, timer = 0;
  async function page() { const m = q('#more-pop'); if (m) m.classList.add('hidden'); dialog('<h3>Creations folder</h3><div class="cr" id="cr-page"></div>'); box = q('#cr-page'); draw(await call({})); }
  function draw(r) {
    clearTimeout(timer); if (!box || !box.isConnected) return; box.textContent = ''; const say = t => box.append(el('p', 'bad', t)); if (r.error) { say(r.error); return box.append(button('Back', page)); }
    box.append(el('p', '', 'What you make is kept in:'), el('p', 'at', r.at)); if (r.cloud) box.append(el('p', '', ONE)); const b = el('div', 'b'); b.append(button('Open', () => fetch('/api/open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: r.at }) })));
    const j = r.job || {}; if (r.mine) return box.append(b);
    if (j.state === 'moving') { box.append(el('p', '', 'Moving: ' + j.done + ' of ' + files(j.of) + '. You can go on working.')); b.append(button('Stop', async () => draw(await call({ do: 'stop' })))); timer = setTimeout(async () => draw(await call({})), 1000); return box.append(b); }
    if (j.say) box.append(el('p', '', j.say)); if (r.behind) { box.append(el('p', '', files(r.behind) + ' are still in the old folder.')); b.append(button('Move the rest', async () => draw(await call({ do: 'go on' })))); }
    if (!r.chosen) b.append(button('Move to ' + r.to, async () => draw(await call({ do: 'choose' })), true));
    b.append(button('Change', () => pick(''))); box.append(b, el('p', 'dim', 'Your creations move along. Every file is checked, and links in your chats keep working. Chats and settings stay where they are.'));
  }
  async function pick(p) {
    const d = await call({ do: 'folders', path: p }); if (!box || !box.isConnected) { dialog('<h3>Creations folder</h3><div class="cr" id="cr-page"></div>'); box = q('#cr-page'); } box.textContent = '';
    const i = el('input'); i.value = d.path || ''; i.placeholder = 'Choose below, or type a folder here'; i.setAttribute('aria-label', 'Folder'); const l = el('div', 'cr-l'), note = el('p', 'bad'); note.setAttribute('role', 'alert');
    if (d.up !== null && d.up !== undefined) l.append(button('\u2190 Up', () => pick(d.up))); for (const x of d.dirs || []) l.append(button(x.name, () => pick(x.path))); if (!l.children.length) l.append(el('p', 'dim', 'No folders in here.'));
    const b = el('div', 'b'); b.append(button('Use this folder', async () => { const r = await call({ do: 'choose', path: i.value }); if (r.error) note.textContent = r.error; else draw(r); }, true), button('Back', page)); box.append(i, l, note, b);
  }
  // one thing at a time: never over another note
  async function ask(n = 0) {
    const busy = [...document.querySelectorAll('.modal:not(.hidden),#window-note,#ks-prob,#up-bad')].some(e => e.offsetHeight); if (busy) return n < 1800 ? setTimeout(ask, 1000, n + 1) : 0; const r = await call({}); if (!r.ask || q('#cr-ask')) return; const a = el('div', 'cr'); a.id = 'cr-ask'; a.setAttribute('role', 'region'); a.setAttribute('aria-label', 'Creations folder');
    a.append(el('p', 'at', 'A better place for your creations'), el('p', '', (r.files ? 'What you made (' + files(r.files) + ', ' + size(r.bytes) + ') is' : 'What you make is kept') + ' in a folder that is hard to find. May ' + (r.files ? 'it move' : 'it go') + ' to ' + r.to + '? ' + (r.files ? 'Every file is checked, and links in your chats keep working.' : ''))); if (r.to_cloud) a.append(el('p', '', ONE));
    const b = el('div', 'b'), no = el('p', 'bad'); b.append(button(r.files ? 'Move them' : 'Use this folder', async () => { const x = await call({ do: 'choose' }); if (x.error) { no.textContent = x.error; return; } a.remove(); await page(); }, true), button('Another folder', () => { a.remove(); box = null; pick(''); }), button('Not now', async () => { a.remove(); await call({ do: 'later' }); if (typeof toast === 'function') toast('All right. You find it in Settings, Creations folder.', 5000); })); a.append(b, no); document.body.append(a);
  }
  const put = () => {
    const h = q('#s-health'); if (h && !q('#s-creations')) { const b = button('Creations folder', page); b.id = 's-creations'; b.title = 'Where the things you make are kept'; h.parentNode.append(' ', b); }
    const m = q('#magic .th-set'); if (m && !q('#mg-creations')) { const t = el('h3', '', 'Creations folder'), r = el('div', 'row'), w = el('span', '', 'Where what you make is kept'), b = button('Open', page); b.id = 'mg-creations'; b.className = 'plain'; r.append(w, b); m.append(t, r); }
  };
  put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true);
  addEventListener('load', () => setTimeout(ask, 6000)); window.KSCreations = { page, ask, call };
})();
