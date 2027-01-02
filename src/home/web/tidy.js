// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// tidy.js (0.2.21) - in the Gallery: "Put older files in order". First the plan, then the person decides. It can be stopped and undone.
(() => {
  'use strict';
  const box = () => document.querySelector('#made-sort'), ask = b => fetch('/api/made-sort', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).then(r => r.json()).catch(() => ({ say: 'KryoSuite did not answer.' }));
  const e = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]), but = (d, t) => `<button type="button" class="tiny" data-ms="${d}">${t}</button>`;
  let plan = null, at = 0, timer = 0;
  const show = (t, ...b) => { const x = box(); if (x) x.innerHTML = t ? `<div class="dim" role="status" style="margin:8px 0">${t} ${b.join(' ')}</div>` : ''; };
  function draw(r) {
    clearTimeout(timer);
    if (r.state === 'going') { show(`Sorting: ${r.done} of ${r.of}\u2026`, but('stop', 'Stop')); timer = setTimeout(() => ask({}).then(draw), 700); return; }
    if (r.say) { show(e(r.say), r.last ? but('undo', 'Undo') : '', but('hide', 'OK')); if (window.loadGallery && plan) { plan = null; loadGallery(); } return; }
    if (r.last && r.last.cut) return show('Sorting was cut off last time. Nothing is lost.', but('look', 'Go on'), but('undo', 'Undo'));
    if (r.plan) plan = r.plan;
    show(plan && plan.things ? `${plan.things} older ${plan.things === 1 ? 'thing is' : 'things are'} still in the old folders.` : '', but('plan', 'Put them in order'));
    if (!plan || !plan.things) show('');
  }
  const ask2 = () => {
    const k = Object.entries(plan.kinds).map(([a, n]) => `${n} \u00D7 ${e(a)}`).join(', '), s = plan.stay;
    show(`<b>This would happen:</b> ${k}${plan.projects ? `, some of them into ${plan.projects} project${plan.projects === 1 ? '' : 's'}` : ''} go to <b>${e(plan.to)}</b>, each in a folder with its name and its day.${plan.unsorted ? ` ${plan.unsorted} without a clear name go into \u201Cunsorted\u201D.` : ''}${s.private ? ` ${s.private} from private chats stay where they are.` : ''} Nothing is deleted, your chats still find everything, and you can undo it.<br>`, but('start', 'Do it'), but('hide', 'Not now'));
  };
  document.addEventListener('click', async ev => {
    const b = ev.target.closest('[data-ms]'); if (!b) return; const d = b.dataset.ms;
    if (d === 'hide') { show(''); at = Date.now(); return; }
    if (d === 'plan') return ask2();
    if (d === 'start') { b.disabled = true; return draw(await ask({ do: 'start', id: plan.id })); }
    if (d === 'look') { plan = null; const r = await ask({ do: 'look' }); plan = r.plan; return plan && plan.things ? ask2() : show('Everything is in order.', but('hide', 'OK')); }
    if (d === 'undo') { show('Moving everything back\u2026'); plan = {}; return draw(await ask({ do: 'undo' })); }
    draw(await ask({ do: d }));
  });
  window.KSTidy = { look() { if (Date.now() - at < 60000 || plan) return; at = Date.now(); ask({}).then(r => r.state === 'going' || r.last && r.last.cut ? draw(r) : ask({ do: 'look' }).then(draw)); } };
})();
