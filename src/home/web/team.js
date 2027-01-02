// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// team.js: the helpers at work on one big job. See each one live, pause it, give it a new direction or stop it. Not shown in Magic.
(() => {
  const magic = () => document.body.classList.contains('magic'), $1 = s => document.querySelector(s);
  const STATE = { waiting: 'waiting for its turn', working: 'writing', paused: 'paused', done: 'ready', stopped: 'stopped', failed: 'not finished' };
  let pop = null;
  const btn = document.createElement('button'); btn.id = 'team-btn'; btn.type = 'button'; btn.className = 'pill hidden'; btn.title = 'Helpers working at the same time on this job';
  const place = () => { const a = $1('#later-btn') || $1('#full-btn'); if (a && !btn.isConnected) a.after(btn); };
  btn.onclick = () => { if (pop) { pop.remove(); pop = null; } else draw(last); };
  // Esc closes this window (or the box for a new direction in it) and the work goes on
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape' || !pop || document.querySelector('.modal:not(.hidden),#health-modal')) return;
    e.preventDefault(); e.stopImmediatePropagation(); if (e.target.closest('#team-pop input')) { e.target.blur(); tick(); } else btn.onclick();
  }, true);
  let last = [];
  const st = () => typeof S === 'undefined' ? {} : S, here = () => (st().chat || {}).id || '', busy = () => !!st().busy;   // S is app.js's own state, not a window property
  const mk = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  async function act(t, h, what, text) { try { const r = await api('/api/team', { id: t.id, n: h.n, do: what, text }); if (!r.ok) toast(r.error, 4000); } catch (e) { toast(e.message, 4000); } tick(); }
  function draw(ts) {
    const t = ts[0]; if (!t) { if (pop) { pop.remove(); pop = null; } return; }
    if (!pop) { pop = mk('div', 'team-pop'); pop.id = 'team-pop'; document.body.appendChild(pop); }
    const c = $1('#composer'); if (c) pop.style.bottom = Math.max(16, innerHeight - c.getBoundingClientRect().top + 8) + 'px';
    if (pop.contains(document.activeElement) && document.activeElement.tagName === 'INPUT') return;   // don't pull the box away while typing a new direction
    const done = t.helpers.filter(h => h.state === 'done').length, top = mk('div', 'team-top', `Helpers: ${done} of ${t.helpers.length} ready, ${KSTime.said(t.secs)}${t.steps ? `, ${t.steps} step${t.steps === 1 ? '' : 's'}` : ''}`), x = mk('button', 'tiny', 'Close'); x.type = 'button'; x.onclick = btn.onclick; top.append(x);
    const grid = mk('div', 'team-grid');
    t.helpers.forEach(h => {
      const c = mk('div', 'team-card ' + h.state); c.append(mk('b', '', h.n + '. ' + h.title), mk('div', 'team-st', (STATE[h.state] || h.state) + (h.words ? `, ${h.words} words` : '') + (h.steps ? `, ${h.steps} step${h.steps === 1 ? '' : 's'}` : '') + (h.state === 'working' && h.tps ? `, ${Math.round(h.tps)} tok/s` : '')));
      if (h.note) c.append(mk('div', 'team-note', h.note));
      c.append(mk('div', 'team-tail', h.tail));
      if (!t.over && ['waiting', 'working', 'paused'].includes(h.state)) {
        const r = mk('div', 'team-do'), b = (l, f, tip) => { const e = mk('button', 'tiny', l); e.type = 'button'; e.title = tip; e.onclick = f; r.append(e); };
        if (h.state === 'paused') b('Go on', () => act(t, h, 'go'), 'Carries on where it stopped'); else b('Pause', () => act(t, h, 'pause'), 'Keeps what it wrote');
        b('Redirect', () => { const i = mk('input'); i.placeholder = 'What should it do instead? Enter = send'; i.onkeydown = e => { if (e.key === 'Enter' && i.value.trim()) { const v = i.value; i.blur(); act(t, h, 'redirect', v); } }; r.replaceChildren(i); i.focus(); }, 'Starts this piece again with your new direction');
        b('Stop', () => act(t, h, 'stop'), 'Stops only this helper'); c.append(r);
      }
      grid.append(c);
    });
    pop.replaceChildren(top, grid);
  }
  async function tick() {
    place(); if (magic() || document.hidden) { if (pop && magic()) { pop.remove(); pop = null; } return; }
    try { last = here() ? await api('/api/team?chat=' + encodeURIComponent(here())) : []; } catch (e) { return; }
    const t = last[0], live = t && !t.over; btn.classList.toggle('hidden', !t); if (t) btn.textContent = live ? `${t.helpers.length} helpers, ${t.helpers.filter(h => h.state === 'done').length} ready` : 'Helpers';
    if (pop) draw(last);
  }
  setInterval(() => { if (pop || busy()) tick(); }, 1000); setInterval(tick, 15000); setTimeout(tick, 1500);
})();
