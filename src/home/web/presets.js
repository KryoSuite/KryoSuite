// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// presets.js ( part 2) - the presets of a model inside the model list: own ones first, then KryoSuite's. models.js draws the list and asks here for the part below a model.
(() => {
  'use strict';
  const e = s => String(s ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';'), chat = () => S.chat && S.chat.id && S.chat.id !== 'new' ? S.chat.id : '', got = {};
  let edit = null, ask = null, busy = false, asked = '';
  const css = document.createElement('style');
  css.textContent = `#kmodels .kp{margin-top:6px}#kmodels .kp-r{display:flex;align-items:center;gap:6px}#kmodels .kp button{font:inherit;font-size:12.5px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);background:transparent;color:var(--text);cursor:pointer;white-space:nowrap}
#kmodels .kp .kp-p{flex:1;min-width:0;display:block;white-space:normal;text-align:left;border-radius:10px;border-color:transparent;padding:6px 10px;font-size:13.5px}#kmodels .kp-as{display:grid;margin:4px 10px 6px;padding-left:10px;border-left:2px solid var(--accent)}#kmodels .kp-as>p{grid-area:1/1;margin:0;visibility:hidden;font-size:12.5px;white-space:normal}#kmodels .kp:not(:has(.kp-p:hover)):not(:has(.kp-p.kb)) .kp-as>.on{visibility:visible}#kmodels .kp:has(.kp-p[data-k="0"]:hover) .kp-as>[data-k="0"],#kmodels .kp:not(:has(.kp-p:hover)):has(.kp-p.kb[data-k="0"]) .kp-as>[data-k="0"]{visibility:visible}#kmodels .kp:has(.kp-p[data-k="1"]:hover) .kp-as>[data-k="1"],#kmodels .kp:not(:has(.kp-p:hover)):has(.kp-p.kb[data-k="1"]) .kp-as>[data-k="1"]{visibility:visible}#kmodels .kp:has(.kp-p[data-k="2"]:hover) .kp-as>[data-k="2"],#kmodels .kp:not(:has(.kp-p:hover)):has(.kp-p.kb[data-k="2"]) .kp-as>[data-k="2"]{visibility:visible}#kmodels .kp .kp-p:hover{background:var(--card)}#kmodels .kp .kp-p.on{border-color:var(--accent);background:var(--card)}#kmodels .kp .kp-p small{display:block;color:var(--dim);font-size:12px;font-weight:400}
#kmodels .kp button.kb,#kmodels .kp button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}#kmodels .kp button:disabled{opacity:.55}#kmodels .kp-f{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;align-items:center}#kmodels .kp-f input{position:static;flex:1;min-width:150px;width:auto;padding:6px 10px;border:1px solid var(--line);border-radius:8px;font-size:13px}#kmodels .kp p{margin:4px 2px;color:var(--dim);font-size:12.5px}#kmodels .kp p.w{color:var(--warn)}`;
  document.head.appendChild(css);
  const fresh = () => window.ksModels && ksModels.fresh();
  const post = b => api('/api/presets', { chat: chat() || undefined, ...b }).catch(x => ({ error: x.message }));
  async function load(id) { asked = id; const r = await api('/api/presets?model=' + encodeURIComponent(id) + (chat() ? '&chat=' + chat() : '')).catch(() => ({ can: false, rows: [] })); got[id] = r; return r; }
  const more = p => { const k = Object.keys({ ...(p.more || {}), ...(p.lines || {}) }).filter(x => !/^(ctx-size|cache-type-[kv]|ctx|kv)$/.test(x)).length; return k ? `${k} other setting${k > 1 ? 's' : ''} changed` : ''; };          // two presets that differ only there looked the same
  const line = p => [p.word, p.kv, p.speed ? (p.real ? '' : 'about ') + (p.speed < 10 ? p.speed : Math.round(p.speed)) + ' tok/s' : '', p.temp != null ? 'temperature ' + p.temp : '', more(p), p.fit === 'no' ? 'doesn\u2019t fit right now' : ''].filter(Boolean).join(' \u00b7 ');
  const form = (key, val, hint, go) => `<div class="kp-f"><input type="text" maxlength="60" data-pn="${key}" value="${e(val)}" placeholder="${e(hint)}" aria-label="Name of the preset"><button type="button" data-pd="${key}-go">${go}</button><button type="button" data-pd="cancel">Cancel</button></div>`;
  function html(id, mine) {
    const v = got[id]; if (!v) return asked === id ? '<div class="kp"><p role="status">Looking at this PC\u2026</p></div>' : ''; if (!v.can) return v.page ? '<div class="kp"><div class="kp-f"><button type="button" tabindex="-1" data-pd="page">Change settings\u2026</button></div></div>' : '';
    const off = busy ? ' disabled' : '', ours = v.rows.filter(p => !p.own);
    return '<div class="kp" aria-label="Presets">' + v.rows.map(p => edit && edit.id === p.id ? form('rename', edit.val, 'New name', 'Rename') :
      `<div class="kp-r"><button type="button" tabindex="-1" class="kp-p${p.now && mine ? ' on' : ''}" data-pu="${e(p.id)}"${p.own ? '' : ` data-k="${ours.indexOf(p)}" aria-describedby="kp-a${ours.indexOf(p)}"`}${off}><b>${e(p.name)}</b>${p.now && mine ? ' <small style="display:inline">in use</small>' : ''}<small>${e(line(p))}</small></button>${p.own ? `<button type="button" tabindex="-1" data-pd="rename" data-id="${e(p.id)}" aria-label="Rename ${e(p.name)}"${off}>Rename</button><button type="button" tabindex="-1" data-pd="remove" data-id="${e(p.id)}" aria-label="Remove ${e(p.name)}"${off}>Remove</button>` : ''}</div>`).join('') +
      (ours.length && !edit && !ask ? `<div class="kp-as">${ours.map((p, k) => `<p id="kp-a${k}" data-k="${k}"${p.now && mine ? ' class="on"' : ''}><b>${e(p.name)}:</b> ${e(p.say)} Pick it if ${e(p.when)}.${p.cost ? ` <span style="color:var(--warn);font-weight:500">Cost: ${e(p.cost)}.</span>` : ''}</p>`).join('')}${mine && ours.some(p => p.now) ? '' : '<p class="on kp-hint">Point at a preset to see what it is for.</p>'}</div>` : '') +
      (ask ? `<p class="w" role="alert">${e(ask.say)}</p><div class="kp-f"><button type="button" tabindex="-1" data-pd="sure"${off}>Use \u201c${e(ask.name)}\u201d</button><button type="button" tabindex="-1" data-pd="cancel">Keep it as it is</button></div>` : '') +
      (mine && edit && edit.id === '+' ? form('save', edit.val, (v.hint || []).join(' or ') || 'Name', 'Save') : '') +
      (mine && !edit && !ask ? `<div class="kp-f">${v.over ? `<button type="button" tabindex="-1" data-pd="over" data-id="${e(v.over)}"${off}>Save over \u201c${e(v.name)}\u201d</button>` : ''}<button type="button" tabindex="-1" data-pd="save"${off} title="Keeps the settings of now under a name">Save these settings as a preset</button>${v.gone ? `<button type="button" tabindex="-1" data-pd="undo"${off}>Undo: bring back \u201c${e(v.gone)}\u201d</button>` : ''}</div>` : '') + (edit || ask ? '' : `<div class="kp-f"><button type="button" tabindex="-1" data-pd="page">Change presets\u2026</button></div>`) + '</div>';
  }
  const focus = () => { const i = document.querySelector('#kmodels [data-pn]'); if (i) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); } return !!i; };
  async function use(id, pid, take, sure) {
    busy = true; fresh(); const p = (got[id].rows.find(x => x.id === pid) || {}), r = await post({ do: 'use', model: id, id: pid, used: S.chat && S.chat.last_prompt_tokens || 0, sure }); busy = false;
    if (r.longer) { ask = { id, pid, say: r.say, name: p.name }; return fresh(); } ask = null; if (r.error) { fresh(); return toast(r.error, 7000); }
    if (chat()) { const t = r.temp == null ? null : r.temp; await api('/api/chats/' + chat(), { temp: t }).catch(x => toast(x.message, 6000)); if (S.chat) { if (t == null) delete S.chat.temp; else S.chat.temp = t; } }
    take(id); toast(r.same ? `\u201c${p.name}\u201d is set.` : `Loading with \u201c${p.name}\u201d\u2026 Your chat stays as it is.`, 5000);
  }
  async function keep(b) { busy = true; const r = await post(b); busy = false; if (r.error) { toast(r.error, 6000); fresh(); return; } edit = null; await load(b.model); toast(r.say, 4000); fresh(); }
  function press(b, id, take) {          // -> true when the button was one of these
    if (b.dataset.pu) { edit = null; use(id, b.dataset.pu, take); return true; } const d = b.dataset.pd; if (!d) return false;
    const i = document.querySelector('#kmodels [data-pn]');
    if (d === 'page') { window.ksModels && ksModels.shut && ksModels.shut(); KSModelPage.open(id); return true; }
    if (d === 'save') { edit = { id: '+', val: '' }; fresh(); focus(); } else if (d === 'rename') { edit = { id: b.dataset.id, val: (got[id].rows.find(x => x.id === b.dataset.id) || {}).name || '' }; fresh(); focus(); }
    else if (d === 'cancel') { edit = ask = null; fresh(); const s = document.querySelector('#kmodels input[type=search]'); s && s.focus(); } else if (d === 'save-go') keep({ do: 'save', model: id, name: i.value }); else if (d === 'rename-go') keep({ do: 'rename', model: id, id: edit.id, name: i.value });
    else if (d === 'over' || d === 'remove') keep({ do: d, model: id, id: b.dataset.id }); else if (d === 'undo') keep({ do: 'undo', model: id }); else if (d === 'sure') use(ask.id, ask.pid, take, true); return true;
  }
  document.addEventListener('input', ev => { if (edit && ev.target.dataset && ev.target.dataset.pn) edit.val = ev.target.value; });
  window.KSPresets = { html, load, press, focus, on: () => !document.body.classList.contains('magic'), known: id => got[id], forget: () => { for (const k in got) delete got[k]; edit = ask = null; asked = ''; }, editing: () => !!edit };
})();
