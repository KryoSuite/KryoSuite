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
