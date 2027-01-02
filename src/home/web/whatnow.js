// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// whatnow.js (0.2.20): the ONE list of "what can I do with this", for things dropped into the chat (dropin.js) and for finished results (results.js). It draws nothing and asks nobody.
// An entry: { id, label, order (small = first), where: ['dropped','result'] (left out = both), when(item) -> can it be done with this, note(item) -> a plain sentence while it isn't set up, go(item) }
// item: { name, path, kind, size, chat, private, folder, text (its words are attached already) }. ready[id]: missing or '' = ready, a text = the reason why not; then offers() leaves it out, list() keeps it.
(() => {
  'use strict';
  const EXT = {
    picture: 'png jpg jpeg webp gif bmp tif tiff heic avif svg', pdf: 'pdf', word: 'docx docm dotx odt rtf doc', table: 'xlsx xlsm ods csv tsv xls', slides: 'pptx pptm ppsx odp ppt',
    sound: 'mp3 wav flac m4a ogg opus aac wma', video: 'mp4 mkv mov avi webm wmv m4v', model3d: 'glb gltf stl obj 3mf step stp ply fbx', zip: 'zip 7z rar tar gz', page: 'html htm',
    code: 'py js ts jsx tsx css json xml yaml yml toml ini c h cpp hpp cs java kt go rs rb php sh ps1 bat sql lua swift r gd scad', text: 'txt md log srt vtt' };
  const OF = {}; for (const k in EXT) EXT[k].split(' ').forEach(e => { OF[e] = k; });
  const all = {}, ready = {};
  const kind = (name, folder) => folder ? 'folder' : OF[(/\.([^.\\/]+)$/.exec(String(name || '')) || [])[1]?.toLowerCase()] || 'other';
  // kinds = one, several with a space between, or '*'. The same id may be there for several kinds, with other words
  function add(kinds, e) { if (!e || !e.id || typeof e.go !== 'function') return; for (const k of String(kinds).split(' ')) { const l = all[k] = (all[k] || []).filter(x => x.id !== e.id); l.push(e); } }
  const can = (e, item) => { try { return !e.when || !!e.when(item); } catch (x) { console.warn('[whatnow]', e.id, x); return false; } };
  function list(item, where) {
    const seen = new Set(), k = item.kind || (item.kind = kind(item.name || item.path, item.folder));
    return [...(all[k] || []), ...(all['*'] || [])].filter(e => (!where || !e.where || e.where.includes(where)) && !seen.has(e.id) && seen.add(e.id) && can(e, item)).sort((a, b) => (a.order || 50) - (b.order || 50));
  }
  const offers = (item, where) => list(item, where).filter(e => !ready[e.id]).slice(0, 3);
  window.KSWhat = { kind, add, list, offers, ready };
})();
