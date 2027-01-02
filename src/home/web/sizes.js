// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* sizes.js - the one way KryoSuite counts memory and files, as Windows does: 1 GB = 1,024 x 1,024 x 1,024 bytes. The same rules as home/sizes.py. */
window.KSSize = (() => {
  const KB = 1024, MB = KB * KB, GB = MB * KB, TB = GB * KB;
  const num = gb => gb < 9.995 ? gb.toFixed(2) : gb.toFixed(1);
  const said = n => { n = Math.max(0, +n || 0); return n >= 999.95 * GB ? (n / TB).toFixed(2) + ' TB' : n >= 1023.5 * MB ? num(n / GB) + ' GB' : n >= 1023.5 * KB ? Math.max(1, Math.round(n / MB)) + ' MB' : n ? Math.max(1, Math.round(n / KB)) + ' KB' : '0 KB'; };
  const pace = n => n < 9.95 * MB ? (n / MB).toFixed(1) + ' MB/s' : Math.round(n / MB) + ' MB/s';          // bytes a second
  return { pace, said, saidMb: mb => said((+mb || 0) * MB), num: mb => num((+mb || 0) / 1024), whole: mb => Math.round((+mb || 0) / 1024) + ' GB', saidGb: gb => said((+gb || 0) * GB) };
})();
/* A button that starts something slow: it says at once what goes on, and more clicks do nothing until it is over. KSPress(button, 'Getting ready \u2026', async () => { ... }) */
window.KSPress = async (b, words, f) => {
  if (!b) return f(); if (b.dataset.busy) return; const was = [...b.childNodes], wide = b.style.minWidth; b.dataset.busy = '1'; b.style.minWidth = b.offsetWidth + 'px'; b.setAttribute('aria-disabled', 'true'); b.setAttribute('aria-busy', 'true'); b.style.opacity = '.7'; if (words) b.textContent = words;
  try { return await f(); } finally { delete b.dataset.busy; b.style.minWidth = wide; b.style.opacity = ''; b.removeAttribute('aria-disabled'); b.removeAttribute('aria-busy'); if (words && b.textContent === words) b.replaceChildren(...was); }
};
/* How long something takes or took, in everyday words: the same rules as home/spans.py */
window.KSTime = (() => {
  const n = (x, w) => x + ' ' + w + (x === 1 ? '' : 's'), r = x => Math.floor(x + .5);
  const said = s => { s = Math.max(0, +s || 0); if (s < 1) return 'less than a second'; if (s < 59.5) return n(r(s), 'second'); let m = r(s / 60); if (m < 60) return n(m, 'minute'); if (m < 600) { m = r(m / 5) * 5; return n(Math.floor(m / 60), 'hour') + (m % 60 ? ' and ' + m % 60 + ' minutes' : ''); } const h = r(s / 3600); if (h < 48) return n(h, 'hour'); const d = r(s / 86400); return d < 21 ? n(d, 'day') : n(r(d / 7), 'week'); };
  return { said, about: s => (+s || 0) < 59.5 ? said(s) : 'about ' + said(s), ago: s => (+s || 0) < 59.5 ? 'just now' : said(s) + ' ago' };
})();
