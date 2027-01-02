// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// skills.js: what KryoSuite taught itself, shown in Settings > Skills. See it, switch it off, or throw it away.
(() => {
  'use strict';
  const css = document.createElement('style');
  css.textContent = `.sk-learned{border-top:1px solid var(--line);margin-top:14px;padding-top:10px}.sk-learned h4{margin:0 0 4px}
    .sk-row{display:flex;gap:12px;align-items:flex-start;padding:10px 0;border-bottom:1px solid var(--line)}.sk-row.off .sk-t,.sk-row.off .sk-d{opacity:.55}
    .sk-row label.sk-sw{display:flex;gap:6px;align-items:center;min-width:52px;cursor:pointer;font-size:13px}.sk-b{flex:1;min-width:0}.sk-t{font-weight:600}.sk-d,.sk-m{font-size:13px}.sk-m{color:var(--dim)}
    .sk-b pre{white-space:pre-wrap;font-size:12px;max-height:220px;overflow:auto}.sk-b summary{font-size:12px;color:var(--dim);cursor:pointer}`;
  document.head.appendChild(css);
  const times = n => n === 1 ? 'once' : n === 2 ? 'twice' : n + ' times';
  const ago = t => { const h = (Date.now() / 1000 - t) / 3600; return h < 1 ? 'just now' : h < 24 ? Math.round(h) + ' h ago' : Math.round(h / 24) + ' d ago'; };
  const about = s => s.about || (s.use_when ? 'Helps when you ask for: ' + s.use_when + '.' : 'A way of working it wrote down after a job went well.');
  const record = s => !s.uses ? 'Not used yet' : 'Used ' + times(s.uses) + (s.last_used ? ', last ' + ago(s.last_used) : '') + (s.wins || s.fails ? ` \u00B7 went well ${times(s.wins || 0).replace(/^0 times$/, 'never')}${s.fails ? ', went wrong ' + times(s.fails) : ''}` : '');
  async function draw(box) {
    let list; try { list = await api('/api/skills/auto'); } catch (e) { console.warn('[skills]', e); box.innerHTML = '<h4>Learned by itself</h4><div class="dim">The list could not be read just now. Close this and open it again.</div>'; return; }
    box.innerHTML = `<h4>Learned by itself</h4><div class="dim">When a longer job goes well, KryoSuite writes down how it did it and uses that again for similar jobs.</div>` + (list.length ? list.map(s => `
      <div class="sk-row ${s.enabled ? '' : 'off'}" data-learned="${esc(s.name)}"><label class="sk-sw" title="On: used by itself when a job fits. Off: kept, but never used."><input type="checkbox" ${s.enabled ? 'checked' : ''}> <span>${s.enabled ? 'On' : 'Off'}</span></label>
        <div class="sk-b"><div class="sk-t">${esc(s.title)}</div><div class="sk-d">${esc(about(s))}</div><div class="sk-m">${esc(record(s))}</div>
        ${s.text ? `<details><summary title="Show exactly what it wrote down">What it wrote down</summary><pre>${esc(s.text)}</pre></details>` : ''}</div>
        <button type="button" class="tiny" data-sk-del title="Take this skill out. It moves to the skills trash folder, so it can be put back by hand.">Delete</button></div>`).join('') : '<div class="empty">Nothing learned yet. It fills up by itself after longer jobs.</div>');
    box.querySelectorAll('.sk-row').forEach(row => {
      const name = row.dataset.learned, s = list.find(x => x.name === name), go = async (body, ok) => { try { await api('/api/skills/auto', Object.assign({ name }, body)); toast(ok); } catch (e) { console.warn('[skills]', e); toast('That did not work. Nothing was changed.', 5000); } draw(box); };
      row.querySelector('input').onchange = e => go({ enabled: e.target.checked }, e.target.checked ? 'On: it will be used when a job fits.' : 'Off: it stays here but is not used.');
      row.querySelector('[data-sk-del]').onclick = async () => { if (await askUser(`Delete the skill "${s.title}"?\n\nIt moves to the skills trash folder.`, { yes: 'Delete', danger: true })) go({ delete: true }, 'Moved to the skills trash.'); };
    });
  }
  const old = window.skillsDialog; if (typeof old !== 'function') return;
  const open = window.skillsDialog = async () => {
    await old(); const f = document.querySelector('#dialog-body .form'); if (!f) return;
    const box = document.createElement('div'); box.className = 'sk-learned'; box.id = 'sk-learned'; f.after(box); await draw(box);
  };
  const c = typeof COMMANDS !== 'undefined' && COMMANDS.find(x => x[0] === '/skills'); if (c) c[2] = open;
})();
