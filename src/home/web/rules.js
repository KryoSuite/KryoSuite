// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// "remember this everywhere". A rule for every chat, model, project and chat engine is saved only here, by the person, word for word as it stands in the box.
(() => {
  const LEAD = /^\s*(?:ok(?:ay)?[, ]+)?(?:please\s+)?(?:always\s+)?(?:remember|save|keep|note)\b/i;
  const EVERY = /\b(?:everywhere|(?:for|in|with|across)\s+(?:every|all|any)\s+(?:of\s+)?(?:my\s+|the\s+|other\s+|new\s+)?(?:chats?|models?|projects?|harness(?:es)?)(?:\s*(?:,|and|or)\s*(?:every\s+|all\s+|any\s+)?(?:chats?|models?|projects?|harness(?:es)?))*)\b/i;
  const SHOW = /^\s*(?:show|open|see|change|edit)\s+(?:me\s+)?(?:my|the)\s+rules(?:\s+for\s+every\s+chat)?\s*[.!?]*\s*$/i;
  const clean = t => t.replace(/\s+/g, ' ').trim();
  function meant(text) {        // null = an ordinary message; '' = "remember this", the rule itself is still open
    const t = clean(text); if (!LEAD.test(t) || !EVERY.test(t)) return null;
    const at = t.match(EVERY), colon = t.indexOf(':');
    if (colon >= 0 && at.index < colon) return clean(t.slice(colon + 1));                                   // Remember this everywhere: build after each change
    const rest = clean((t.slice(0, at.index) + ' ' + t.slice(at.index + at[0].length)).replace(LEAD, '')).replace(/^(?:this|that|it)\b(?:\s+rule)?/i, '').replace(/\b(?:for|in)\s+the\s+future(?:\s+of\s+kryosuite)?\b|\bfrom\s+now\s+on\b/i, '').trim().replace(/^to\s+/i, '').replace(/^[\s:,;.\u2013-]+|[\s:,;\u2013-]+$/g, '');
    return /^[.!?]*$/.test(rest) ? '' : rest[0].toUpperCase() + rest.slice(1);
  }
  const box = () => window.KSMagic && KSMagic.on ? document.querySelector('.mg-input') : document.querySelector('#input');
  const say = t => window.KSMagic && KSMagic.on ? KSMagic.say(t, 5000) : toast(t, 5000);
  const before = () => { const m = ((S.chat || {}).messages || []).filter(x => x.role === 'user' && !x.auto && typeof x.content === 'string').pop(); return m ? clean(m.content).slice(0, 600) : ''; };
  async function save(b) { return api('/api/rules', b); }
  function ask(rule, text) {        // -> true: done here, false: send it as an ordinary message
    return new Promise(done => {
      const given = rule || before();
      dialog(`<h3>A rule for every chat</h3><div class="form" id="kr"><label>${rule ? 'This is what I\u2019ll save, word for word:' : 'Which rule do you mean? Write it the way it should always count:'}</label><textarea id="kr-t" rows="4">${esc(given)}</textarea>
        <div style="font-size:12px;color:var(--dim)">It counts in every chat, with every model and in every project, also in OpenCode and Claude Code chats. It stays on this PC.${S.chat && S.chat.private ? ' <b>This is a private chat:</b> the rule itself will be seen in your other chats, so leave out names.' : ''}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="primary" id="kr-yes">Save this rule</button><button id="kr-send">Send it as a message</button><button id="kr-no">Cancel</button></div></div>`);
      let over = false; const end = v => { if (over) return; over = true; clearInterval(look); closeModals(); done(v); };
      const look = setInterval(() => { if (!document.querySelector('#kr')) end(true); }, 400);           // closed another way: nothing is saved, nothing is sent
      document.querySelector('#kr-no').onclick = () => end(true); document.querySelector('#kr-send').onclick = () => end(false);
      document.querySelector('#kr-yes').onclick = async () => {
        try { await save({ do: 'add', text: document.querySelector('#kr-t').value }); const b = box(); if (b && clean(b.value) === clean(text)) { b.value = ''; b.dispatchEvent(new Event('input', { bubbles: true })); } end(true); say('Saved. It counts in every chat from the next message on.'); }
        catch (e) { say(e.message); }
      };
      document.querySelector('#kr-t').focus();
    });
  }
  async function show() {
    let d; try { d = await api('/api/rules'); } catch (e) { return say(e.message); }
    let k = []; if (S.chat && S.chat.id) try { k = (await api('/api/kept?chat=' + encodeURIComponent(S.chat.id))).kept; } catch (e) { }
    const here = k.filter(x => !x.over), was = k.filter(x => x.over), line = x => `<div class="kr-kept" data-n="${x.n}" style="display:flex;gap:8px;align-items:flex-start"><textarea rows="2" style="flex:1">${esc(x.text)}</textarea><button data-k="change">Save</button><button data-k="remove">Remove</button></div>`;
    const row = r => `<div class="kr-row" data-id="${esc(r.id)}" style="display:flex;gap:8px;align-items:flex-start"><textarea rows="2" style="flex:1">${esc(r.text)}</textarea><button data-a="change">Save</button><button data-a="remove">Remove</button></div>`;
    dialog(`<h3>Rules for every chat</h3><div class="form" id="kr-all"><div style="font-size:12px;color:var(--dim)">They count with every model, in every project and every harness. Only you can change them, and they stay on this PC.</div>
      <label>Your own rules</label>${d.rules.map(row).join('') || '<i>None yet.</i>'}
      <div style="display:flex;gap:8px;align-items:flex-start"><textarea id="kr-new" rows="2" style="flex:1" placeholder="Write a new rule"></textarea><button class="primary" id="kr-add">Add</button></div>
      ${k.length ? `<label>Decided in this chat</label><div style="font-size:12px;color:var(--dim)">Your own words from the older part of this chat. The AI keeps to them, however long the chat gets.</div>${here.map(line).join('') || '<i>Nothing holds right now.</i>'}${was.length ? `<details><summary>No longer counts (${was.length})</summary>${was.map(x => `<div style="font-size:12px;margin:4px 0">${esc(x.text)}</div>`).join('')}</details>` : ''}` : ''}
      <label><input type="checkbox" id="kr-on" ${d.on ? 'checked' : ''}> KryoSuite\u2019s own rules for working on files and programs</label><details><summary>Read them</summary><div style="white-space:pre-wrap;font-size:12px">${esc(d.work)}</div></details></div>`);
    const all = document.querySelector('#kr-all'), go = async b => { try { await save(b); await show(); } catch (e) { say(e.message); } };
    all.querySelectorAll('.kr-row').forEach(r => r.querySelectorAll('button').forEach(b => b.onclick = () => go({ do: b.dataset.a, id: r.dataset.id, text: r.querySelector('textarea').value })));
    all.querySelectorAll('.kr-kept').forEach(r => r.querySelectorAll('button').forEach(b => b.onclick = async () => { try { await api('/api/kept', { chat_id: S.chat.id, n: +r.dataset.n, text: b.dataset.k === 'change' ? r.querySelector('textarea').value : '' }); await show(); } catch (e) { say(e.message); } }));
    document.querySelector('#kr-add').onclick = () => go({ do: 'add', text: document.querySelector('#kr-new').value }); document.querySelector('#kr-on').onchange = e => go({ do: 'on', on: e.target.checked }); if (window.KSBack) KSBack.on('#kr-on', true);
  }
  const older = window.KSRead && KSRead.wish;
  if (window.KSRead) KSRead.wish = async text => {
    if (SHOW.test(text)) { const b = box(); if (b) b.value = ''; await show(); return true; }
    const rule = meant(text); if (rule !== null) return ask(rule, text);
    return older ? older(text) : false;
  };
  window.KSRules = { meant, show };
})();
