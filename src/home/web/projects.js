// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// projects.js: which project a chat belongs to, always in sight; new chats in a project; moving a chat. Loaded before app.js, uses its functions.
const KSP = (() => {
  const q = s => document.querySelector(s), all = () => (S.state && S.state.projects) || {};
  document.head.appendChild(Object.assign(document.createElement('style'), { textContent: `
.pd{display:inline-block;flex:none;width:10px;height:10px;border-radius:3px;background:hsl(var(--h) 68% 56%);box-shadow:0 0 0 1px #0003}
.pd.none{background:none;box-shadow:inset 0 0 0 1.5px currentColor;opacity:.55}
#chat-proj,#box-proj{display:inline-flex;align-items:center;gap:7px;min-width:0;flex:0 1 auto;max-width:220px;padding:3px 10px;font:inherit;font-size:12.5px;line-height:1.5;border:1px solid var(--line);border-radius:999px;background:none;color:inherit;box-shadow:none;cursor:pointer}
#box-proj{border-color:transparent;padding:1px 6px;margin-right:4px;font-size:12px}
:is(#chat-proj,#box-proj) span,#new-chat .pj-n{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
:is(#chat-proj,#box-proj):hover{border-color:currentColor}
body.magic :is(#chat-proj,#box-proj){display:none}
#new-chat.in{display:flex;justify-content:center;gap:.35em;min-width:0}#new-chat .pj-p{flex:none;white-space:pre}
#projects .pj-add{flex:none;width:24px;height:24px;padding:0;margin:-3px 0;font-size:16px;line-height:1;border:0;border-radius:7px;background:none;color:inherit;opacity:.75;cursor:pointer;box-shadow:none;min-height:0}
#projects .pj-add:hover{opacity:1;background:color-mix(in srgb,currentColor 16%,transparent)}
#projects .item.drop{outline:2px dashed var(--accent,var(--acc));outline-offset:-2px}
body.pj-out #projects [data-proj=""]::after{content:"no project";font-size:12px;opacity:.75;margin-left:auto}
.pj-hint{color:var(--dim);font-size:12.5px;line-height:1.45;padding:4px 10px 8px}
.pj-list{display:flex;flex-direction:column;gap:6px;margin:10px 0;max-height:46vh;overflow:auto}
.pj-list button{display:flex;align-items:center;gap:10px;text-align:left;width:100%;min-height:38px}.pj-list button span:nth-of-type(1){flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pj-say{margin:4px auto 0;max-width:560px}` }));
  const of = c => c && c.project && Object.prototype.hasOwnProperty.call(all(), c.project) ? c.project : null;      // a project that is gone is no project
  const hues = () => { const used = {}, out = {}; for (const n of Object.keys(all())) { let h = 7; for (const c of n) h = (h * 31 + c.codePointAt(0)) >>> 0; h %= 12; const near = x => used[x] || used[(x + 1) % 12] || used[(x + 11) % 12]; for (const no of [near, x => used[x]]) { let i = 0; while (i < 12 && no(h)) { h = (h + 5) % 12; i++; } if (i < 12) break; } used[h] = 1; out[n] = h * 30 + 8; } return out; };       // each name keeps its colour; two only share one from the 13th project on
  const dot = n => n ? `<i class="pd" style="--h:${hues()[n]}"></i>` : '<i class="pd none"></i>';
  const isMagic = () => document.body.classList.contains('magic');

  let plain = null;        // the chat that was open when "All chats" was pressed: the next new chat is a plain one
  const target = () => S.filterProject || (isMagic() || !S.chat || plain === S.chat.id ? null : of(S.chat));       // where a new chat goes
  function label() {
    const n = of(S.chat), f = target(), b = q('#new-chat');
    for (const s of ['#chat-proj', '#box-proj']) { const e = q(s); if (!e) continue; e.innerHTML = dot(n) + `<span>${esc(n || 'No project')}</span>`; e.title = n ? `This chat belongs to the project "${n}". Click to change that.` : 'This chat belongs to no project. Click to put it into one.'; }
    if (b) { b._was = b._was || b.innerHTML; const h = f ? `<span class="pj-p">+ New chat in</span><span class="pj-n">${esc(f)}</span>` : b._was; if (b._now !== h) { b._now = h; b.innerHTML = h; b.classList.toggle('in', !!f); } b.title = f ? `Start an empty chat in the project "${f}" (Ctrl+N)` : 'Start an empty chat without a project (Ctrl+N)'; }
  }
  const row = n => `<div class="item ${S.filterProject === n ? 'on' : ''}" role="button" tabindex="0" data-proj="${esc(n)}">${dot(n)}<span class="t">${esc(n)}</span><span class="x" data-editproj="${esc(n)}" title="Name, folder, instructions and files of this project">\u270E</span><button type="button" class="pj-add" data-newin="${esc(n)}" title="New chat in ${esc(n)}" aria-label="New chat in ${esc(n)}">+</button></div>`;
  const hint = () => Object.keys(all()).length ? '' : '<div class="pj-hint">A project keeps chats, a folder and your instructions together. Press + to make one.</div>';
  const none = () => S.filterProject ? 'No chats here yet. Write below: your first message starts one.' : 'No chats yet.';
  // the empty chat says what counts in it
  function start(c) {
    const n = of(c), p = all()[n]; if (!n) return '';
    const k = (p.knowledge || []).length, has = [p.folder && `works in <b>${esc(p.folder)}</b>`, p.instructions && 'follows this project\u2019s instructions', k && `knows its ${k === 1 ? 'file' : k + ' files'}`].filter(Boolean);
    return `<h2>New chat in ${esc(n)}</h2><div class="pj-say">${has.length ? 'The AI ' + (has.length > 1 ? has.slice(0, -1).join(', ') + ' and ' + has[has.length - 1] : has[0]) + '.' : 'This project has no folder, instructions or files yet. <button type="button" class="tiny" data-editproj="' + esc(n) + '">Add them</button>'}</div><br>`;
  }

  async function open(n) {        // a project was clicked: its newest chat, or an empty one. Never a chat from somewhere else
    S.filterProject = n || null; plain = !n && S.chat ? S.chat.id : null; renderProjects(); renderChats(); if (!n || isMagic()) return;
    if (q('#search').value) { q('#search').value = ''; await refreshChats(); }
    if (S.filterProject !== n || of(S.chat) === n) return;
    const last = S.chats.filter(c => c.project === n).sort((a, b) => b.updated - a.updated)[0];
    if (last) await openChat(last.id); else await newChat(true);
  }
  async function fresh(n) { S.filterProject = n; if (q('#search').value) { q('#search').value = ''; } renderProjects(); renderChats(); await newChat(); }
  function shown(c) { plain = null; if (S.filterProject && !isMagic() && of(c) !== S.filterProject) { S.filterProject = of(c); renderProjects(); } else label(); }       // a chat from elsewhere was opened: the list goes with it

  const changes = n => { const p = all()[n] || {}, w = [p.folder && 'works in its folder', p.instructions && 'follows its instructions', (p.knowledge || []).length && 'reads its knowledge files'].filter(Boolean); return w.length ? 'From your next message on the AI ' + (w.length > 1 ? w.slice(0, -1).join(', ') + ' and ' + w[w.length - 1] : w[0]) + '.' : 'It has no folder, instructions or files yet, so the AI works as before.'; };
  async function move(id, n, back) {
    const here = S.chat && S.chat.id === id, c = here ? S.chat : S.chats.find(x => x.id === id); if (!c) return;
    const was = of(c); n = n || null; if (was === n) { return toast(n ? `This chat is already in "${n}".` : 'This chat is in no project already.', 3000); }
    let r; try { r = await api('/api/chats/' + id, here && !(c.messages || []).length ? { project: n, _chat: c } : { project: n }); } catch (e) { return toast(e.message, 7000); }
    const x = S.chats.find(y => y.id === id); if (x) x.project = n;
    if (S.chat && S.chat.id === id) { S.chat.project = r.project; plain = null; if (S.filterProject) S.filterProject = n; if (!(S.chat.messages || []).length) renderChat(); }
    renderProjects(); renderChats(); refreshChats();
    if (back) return toast('Moved back.', 3000);
    toast((n ? `Moved to "${n}". ${changes(n)}` : `Taken out of "${was}". From your next message on the AI works in the general folder, without that project's instructions and files.`) + ' Click here to undo.', 12000);
    const t = q('#toast'); t.style.pointerEvents = 'auto'; t.onclick = () => { t.style.pointerEvents = 'none'; t.onclick = null; move(id, was, true); };
  }
  async function choose(id) {     // the same window for the button above the chat, the one at the box and the sign in the list
    const c = S.chat && S.chat.id === id ? S.chat : S.chats.find(x => x.id === id); if (!c) return;
    const busy = ((await api('/api/live?chat=' + encodeURIComponent(id)).catch(() => ({}))).busy) || (S.busy && S.chat && S.chat.id === id), now = of(c);
    const one = n => `<button type="button" data-to="${esc(n || '')}" ${n === now ? 'aria-current="true"' : ''} ${busy || n === now ? 'disabled' : ''}>${dot(n)}<span>${esc(n || 'No project')}</span>${n === now ? '<span class="dim">it is here</span>' : ''}</button>`;
    dialog(`<h3>Which project does this chat belong to?</h3><div class="dim">${esc(c.title || 'New chat')}</div><div class="pj-list">${[null, ...Object.keys(all())].map(one).join('')}<button type="button" data-new ${busy ? 'disabled' : ''}><b>+</b><span>New project for this chat</span></button></div><div class="pj-why">${busy ? 'An answer is being written in this chat. You can move it when it is finished, or after you press Stop.' : 'The AI then works in that project\u2019s folder and follows its instructions and knowledge files. What is written and made already stays as it is' + (c.private ? ', and the chat stays private.' : '.')}</div>`);
    q('#dialog-body').querySelectorAll('[data-to]').forEach(b => { b.onclick = () => { closeModals(); move(id, b.dataset.to || null); }; }); q('#dialog-body [data-new]').onclick = () => projectDialog(null, id);
  }
  async function save(name, was, chat) {      // from the window "New project" / "Edit project"
    const v = { name: q('#p-name').value.trim(), folder: q('#p-folder').value.trim(), instructions: q('#p-ins').value, knowledge: q('#p-kn').value.split('\n').map(x => x.trim()).filter(Boolean) };
    if (was) v.was = was; else v.fresh = true;
    let r; try { r = await api('/api/projects', v); } catch (e) { q('#p-err').textContent = e.message; q('#p-name').focus(); return; }
    S.state.projects = r; closeModals();
    if (was) { S.chats.forEach(c => { if (c.project === was) c.project = v.name; }); if (S.chat && S.chat.project === was) S.chat.project = v.name; if (S.filterProject === was) S.filterProject = v.name; renderProjects(); renderChats(); if (S.chat && !(S.chat.messages || []).length) renderChat(); return; }
    renderProjects(); if (chat) return move(chat, v.name); await fresh(v.name);
  }
  async function remove(name) {
    if (!await askUser('Delete this project?\n\nIts chats and files stay. The chats are then in no project.', { yes: 'Delete', danger: true })) return;
    try { S.state.projects = await api('/api/projects', { name, delete: true }); } catch (e) { return toast(e.message, 7000); }
    S.chats.forEach(c => { if (c.project === name) c.project = null; }); if (S.chat && S.chat.project === name) S.chat.project = null; if (S.filterProject === name) S.filterProject = null;
    closeModals(); renderProjects(); renderChats(); if (S.chat && !(S.chat.messages || []).length) renderChat();
  }

  // dragging a chat onto a project; "All chats" takes it out
  let drag = null; const over = e => drag && e.target.closest && e.target.closest('#projects [data-proj]'), clear = () => document.querySelectorAll('#projects .drop').forEach(x => x.classList.remove('drop'));
  document.addEventListener('dragstart', e => { const it = e.target.closest && e.target.closest('#chats [data-chat]'); if (!it) return; drag = it.dataset.chat; e.dataTransfer.setData('application/x-ks-chat', drag); e.dataTransfer.effectAllowed = 'move'; document.body.classList.toggle('pj-out', !!of(S.chats.find(c => c.id === drag))); });
  document.addEventListener('dragover', e => { if (!drag) return; const r = over(e); clear(); if (r) r.classList.add('drop'); e.dataTransfer.dropEffect = r ? 'move' : 'none'; });
  document.addEventListener('dragend', () => { drag = null; clear(); document.body.classList.remove('pj-out'); });
  document.addEventListener('drop', e => { const r = over(e), id = drag; if (r) move(id, r.dataset.proj || null); });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('#chat-proj,#box-proj') && S.chat) choose(S.chat.id); });
  return { target, of, dot, row, hint, none, start, label, open, fresh, shown, choose, save, remove, move };
})();
window.KSP = KSP;
