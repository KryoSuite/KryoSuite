// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// report.js - "Copy problem report" in Settings (both looks) and under Jobs. Copies a short text; nothing is sent.
(() => {
  'use strict';
  const q = s => document.querySelector(s), TIP = 'Copies numbers about this PC and how the last answers ended. No chats, names or files. Nothing is sent.', LINE = 'Copy a report you can send';
  const copy = async t => {
    try { await navigator.clipboard.writeText(t); return true; } catch (e) { /* the older way below */ }
    const a = document.createElement('textarea'); a.value = t; a.style.cssText = 'position:fixed;left:-9999px'; document.body.append(a); a.select();
    try { return document.execCommand('copy'); } catch (e) { return false; } finally { a.remove(); }
  };
  const say = (b, t) => {      // the simple look shows no messages at the edge: there it stands beside the button
    const w = b.id === 'mg-report' && b.previousElementSibling; if (!w) return toast(t, 7000);
    w.textContent = t; clearTimeout(w._t); w._t = setTimeout(() => { w.textContent = LINE; }, 9000);
  };
  const go = async e => {
    const b = e.currentTarget; b.disabled = true;
    try {
      const t = (await api('/api/report')).text;
      if (await copy(t)) return say(b, 'Copied. Look through it, then send it.');
      dialog('<h3>Problem report</h3><p>Copying didn\u2019t work. Select the text and press Ctrl+C.</p><textarea id="rp-text" readonly rows="16" style="width:100%;box-sizing:border-box"></textarea>');
      const a = q('#rp-text'); a.value = t; a.focus(); a.select();
    } catch (x) { say(b, 'The report couldn\u2019t be made. Please try again.'); } finally { b.disabled = false; }
  };
  const button = id => { const b = document.createElement('button'); b.type = 'button'; b.id = id; b.title = TIP; b.textContent = 'Copy problem report'; b.onclick = go; return b; };
  const put = () => {
    const h = q('#s-health'); if (h && !q('#s-report')) h.after(button('s-report'));                                 // Settings
    const j = q('#tab-jobs'); if (j && !q('#jobs-report')) { const b = button('jobs-report'); b.className = 'tiny'; b.style.marginTop = '10px'; j.append(b); }      // Jobs
    const m = q('#magic .th-set'); if (m && !q('#mg-report')) {                                                      // Settings in Magic
      const t = document.createElement('h3'), r = document.createElement('div'), w = document.createElement('span'), b = button('mg-report'); t.textContent = 'Something stopped too early?'; r.className = 'row'; w.setAttribute('role', 'status'); w.textContent = LINE; b.className = 'plain'; r.append(w, b); m.append(t, r);
    }
  };
  put(); const d = q('#dialog'); if (d) new MutationObserver(put).observe(d, { childList: true, subtree: true });
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('.mg-gear')) { put(); setTimeout(put, 50); } }, true);
})();
