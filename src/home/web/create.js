// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// create.js: songs, 3D models, exact 3D parts, sounds, materials and song splitting. One panel, shown in two places:
// Developer look = the "Create" side tab, Magic look = one calm button under the box that opens it as a sheet.
// Your words are read straight from the box and sent as they are. Needs app.js (S, openTab, loadGallery, COMMANDS, toast).
(() => {
  'use strict';
  const q = (s, r) => (r || document).querySelector(s), qa = (s, r) => [...(r || document).querySelectorAll(s)];
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const here = t => !(window.KS_OFF || []).includes(t), CAN = [['music', 'a song'], ['3d', 'a 3D model'], ['sound', 'a sound']].filter(x => here(x[0])).map(x => x[1]);
  const MAKE = 'Make ' + (CAN.length > 1 ? CAN.slice(0, -1).join(', ') + ' or ' + CAN[CAN.length - 1] : CAN[0] || 'something');
  const call = async (act, body) => {
    const r = await fetch('/api/create/' + act, body === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || 'That did not work. Please try again.'); return j;
  };
  const say = (t, ms) => { if (typeof toast === 'function') toast(t, ms || 4000); };
  const magic = () => document.body.classList.contains('magic');

  // ---------- what can be made. type: words | file | num | pick | check | many. adv = folded away ----------
  const seed = { k: 'seed', type: 'num', adv: 1, label: 'Seed', ph: 'different every time', min: 0, step: 1, tip: 'The same number with the same words gives the same result again. Leave it empty for something new each time.' };
  const GROUPS = [
    { id: 'song', icon: '\uD83C\uDFB5', name: 'Song', tip: 'Make a whole song from your words, with singing or without', go: 'Make the song', modes: [{ pipe: 'song', name: 'New song', tip: 'Make a new song from your words', f: [
      { k: 'words', type: 'words', label: 'What should it sound like?', ph: 'warm acoustic folk, soft voice, guitar, 96 BPM', tip: 'Style, mood, instruments, speed. Used exactly as you type it.' },
      { k: 'instrumental', type: 'check', label: 'Just music, no singing', tip: 'Makes the song without any singing' },
      { k: 'lyrics', type: 'words', rows: 5, label: 'Lyrics', ph: '[Verse]\nYour words here\n\n[Chorus]\n...', hide: v => v.instrumental, tip: 'The words that are sung, exactly as you type them. [Verse] and [Chorus] mark the parts.' },
      { k: 'seconds', type: 'pick', label: 'Length', d: '120', o: [['30', '30 seconds'], ['60', '1 minute'], ['120', '2 minutes'], ['180', '3 minutes'], ['240', '4 minutes'], ['300', '5 minutes'], ['480', '8 minutes'], ['600', '10 minutes']], tip: 'How long the song should be. Longer songs take longer to make.' },
      { k: 'engine', type: 'pick', adv: 1, label: 'Song maker', d: 'yue2', o: [['yue2', 'YuE2 (best)'], ['ace', 'ACE-Step XL']], ready: 'song:', tip: 'Which music model makes the song. YuE2 is the best one here.' },
      { k: 'plan', type: 'pick', adv: 1, label: 'Composing', d: 'full', o: [['full', 'Whole arrangement (best)'], ['melody', 'Melody only'], ['off', 'Straight to sound']], hide: v => v.engine === 'ace', tip: 'YuE2 writes the notes first and then plays them. The whole arrangement sounds best.' },
      seed, { k: 'steps', type: 'num', adv: 1, label: 'Steps', ph: 'best', min: 1, max: 200, step: 1, tip: 'How many passes over the sound. Leave it empty for the best setting.' }] },
      { pipe: 'cover', opt: 1, name: 'Cover', tip: 'Take the melody of a song and make it again in another way', f: [
        { k: 'song', type: 'file', accept: '.wav,.mp3,.flac,.ogg,.m4a,.aac', label: 'Pick a song', tip: 'The song whose melody is used. The original stays as it is.' },
        { k: 'words', type: 'words', label: 'How should it sound now?', ph: 'slow jazz, warm female voice, piano and double bass', tip: 'Style, mood, instruments, speed. Used exactly as you type it.' },
        { k: 'lyrics', type: 'words', rows: 5, label: 'Lyrics (left empty, the singing has no real words)', ph: '[Verse]\nYour words here', tip: 'Type the words that should be sung. They are used exactly as you type them.' },
        { k: 'seconds', type: 'num', adv: 1, label: 'Length in seconds', ph: 'as long as the song', min: 1, max: 900, step: 1, tip: 'Leave it empty to make it as long as the song you picked' },
        seed, { k: 'steps', type: 'num', adv: 1, label: 'Steps', ph: 'best', min: 1, max: 200, step: 1, tip: 'How many passes over the sound. Leave it empty for the best setting.' }] }] },
    { id: '3d', icon: '\uD83E\uDDCA', name: '3D model', tip: 'Make a 3D model from your words or from a picture, also ready for 3D printing', go: 'Make the 3D model', about: 'Best for figures, animals, toys and other free shapes. For a bracket, box or holder with exact sizes, use 3D part.', modes: [
      { pipe: '3d_words', name: 'From words', tip: 'Describe it. A picture is made first and then turned into 3D.', f: [
        { k: 'words', type: 'words', label: 'What should it be?', ph: 'a red toy car, plain white background', tip: 'Used exactly as you type it. A plain background gives the cleanest 3D model.' }, '3d'] },
      { pipe: '3d_picture', name: 'From a picture', tip: 'Turn one of your pictures into a 3D model.', f: [
        { k: 'picture', type: 'file', accept: '.png,.jpg,.jpeg,.webp', label: 'Pick a picture', hint: '3d:busy_pictures', tip: 'One object, seen clearly, works best' }, '3d'] }] },
    { id: 'part', icon: '\uD83D\uDCD0', name: '3D part', tip: 'Make an exact part with real sizes, ready for 3D printing, with code you can change', go: 'Make the part', about: 'Best for things with exact sizes: brackets, boxes, plates, holders, adapters. For figures, animals and other free shapes, use 3D model.', modes: [{ pipe: 'part3d', f: [
      { k: 'words', type: 'words', label: 'What part do you need?', ph: 'A mounting plate 100 mm wide, 60 mm deep and 8 mm thick, with four 6 mm holes, 10 mm in from each corner', tip: 'Describe the shape and give the sizes in mm. Used exactly as you type it. You can leave this empty if you add a picture.' },
      { k: 'pictures', type: 'file', many: 4, accept: '.png,.jpg,.jpeg,.webp', label: 'Add pictures (optional, up to 4)', hint: 'Show the same part from different sides, on a plain light background.', tip: 'Up to 4 pictures of one part' },
      { k: 'size_mm', type: 'num', label: 'Longest side in mm (optional)', ph: 'as described', min: 1, max: 2000, step: 1, tip: 'How long the longest side should be. Useful with pictures. Leave it empty when your words already say the sizes.' }] }] },
    { id: 'sound', icon: '\uD83D\uDD0A', name: 'Sound', tip: 'Make a sound effect, or give a silent video its sound', go: 'Make the sound', modes: [
      { pipe: 'sound', name: 'From words', tip: 'Describe a sound and get it as a sound file.', f: [
        { k: 'words', type: 'words', label: 'What should we hear?', ph: 'gentle rain on a tin roof', tip: 'Used exactly as you type it' },
        { k: 'seconds', type: 'num', label: 'Length in seconds', d: '10', min: 0.5, max: 30, step: 0.5, tip: 'From half a second up to 30 seconds' },
        { k: 'steps', type: 'num', adv: 1, label: 'Steps', d: '100', min: 1, max: 500, step: 1, tip: 'More steps = cleaner sound, but slower. 100 is the best-quality setting.' },
        { k: 'guidance', type: 'num', adv: 1, label: 'Follow my words', d: '4', min: 0, max: 20, step: 0.5, tip: 'Higher sticks closer to your words. 4 is the usual setting.' }, seed] },
      { pipe: 'foley', opt: 2, name: 'For a video', tip: 'Watches your video and makes the sound that fits it.', f: [
        { k: 'video', type: 'file', accept: '.mp4,.mov,.mkv,.webm', label: 'Pick a video', hint: 'From 1 to 15 seconds. The picture stays exactly as it is.', tip: 'The video that needs sound, 1 to 15 seconds long' },
        { k: 'words', type: 'words', label: 'What should we hear? (optional)', ph: 'a toy car rolls over a wooden floor', tip: 'Helps it pick the right sounds. Used exactly as you type it.' },
        { k: 'steps', type: 'num', adv: 1, label: 'Steps', d: '50', min: 1, max: 500, step: 1, tip: 'More steps = cleaner sound, but slower. 50 is the best-quality setting.' },
        { k: 'guidance', type: 'num', adv: 1, label: 'Follow my words', d: '4.5', min: 0, max: 20, step: 0.5, tip: 'Higher sticks closer to your words. 4.5 is the usual setting.' }, seed] }] },
    { id: 'material', icon: '\uD83E\uDDF1', name: 'Material', tip: 'Make a surface for 3D and games: color, bumps, height, roughness and shadows', go: 'Make the material', modes: [
      { pipe: 'material', name: 'From words', tip: 'Describe a surface and get a seamless texture with all its maps.', f: [
        { k: 'words', type: 'words', label: 'What is it made of?', ph: 'old red brick wall, white mortar', tip: 'Used exactly as you type it' },
        { k: 'painter', type: 'pick', adv: 1, label: 'Painter', d: 'zimage', o: [['zimage', 'Z-Image'], ['qwen21', 'Qwen Image 2.1']], tip: 'Which picture model paints the texture' }, seed] },
      { pipe: 'material', name: 'From a picture', tip: 'Turn a picture of a surface into maps.', f: [
        { k: 'picture', type: 'file', accept: '.png,.jpg,.jpeg,.webp', label: 'Pick a picture of the surface', tip: 'Seen straight on, without strong shadows, works best' },
        { k: 'seamless', type: 'pick', adv: 1, label: 'Repeats without edges', d: 'auto', o: [['auto', 'Check my picture'], ['yes', 'Yes'], ['no', 'No']], tip: 'Whether the maps should continue across the edges. Checking your picture is right almost always.' }, seed] }] },
    { id: 'split', icon: '\uD83C\uDF9A\uFE0F', name: 'Split a song', tip: 'Take a song apart: singing, drums, bass and more, each as its own file', go: 'Split the song', modes: [{ pipe: 'split', f: [
      { k: 'song', type: 'file', accept: '.wav,.mp3,.flac,.ogg,.m4a,.aac,.mp4,.webm', label: 'Pick a song', tip: 'The song to take apart. The original stays as it is.' },
      { k: 'stems', type: 'many', adv: 1, label: 'Which instruments', tip: 'Untick what you do not need' },
      { k: 'overlap', type: 'num', adv: 1, label: 'Overlap', d: '0.5', min: 0, max: 0.95, step: 0.05, tip: 'Higher joins the pieces more smoothly, but takes longer. 0.5 is what the makers measured their quality with; 0.75 takes twice as long.' }] }] },
  ];
  const THREE = [
    { k: 'size_mm', type: 'num', adv: 1, label: 'Printed size in mm', d: '100', min: 5, max: 1000, step: 1, tip: 'The longest side in the 3D-printing file' },
    { k: 'add_base', type: 'check', adv: 1, label: "Add a base if it can't stand", tip: 'Most models stand by themselves. If this one cannot, it gets a thin plate under it.' },
    { k: 'engine', type: 'pick', adv: 1, label: '3D maker', d: 'trellis2', o: [['trellis2', 'In color (best)'], ['hunyuan', 'Shape only']], ready: '3d:', tip: 'In color, or just the shape without color.' }, seed];
  GROUPS.forEach(g => g.modes.forEach(m => { m.f = m.f.flatMap(x => x === '3d' ? THREE : [x]); }));
  const STEM = { ac_guitar: 'Acoustic guitar', e_guitar: 'Electric guitar', pitched_perc: 'Pitched percussion', sfx: 'Effects' };
  // Music and 3D have their button already: what Create made and what came another way stand together there, so nothing has two buttons
  const SAME = { music: 'songs', models: '3d' }, shelfOf = g => /^made:/.test(g || '') ? g.slice(5) : SAME[g];
  const SHELF = { songs: 'Songs', '3d': '3D', sounds: 'Sounds', materials: 'Materials' }, SHELFTIP = { songs: 'Songs made here, and songs you split.', '3d': '3D models and 3D parts made here.', sounds: 'Sounds, and videos with sound.', materials: 'Materials and their maps.' };

  let st = { jobs: [], ready: {}, checked: false, stems: [] }, cur = null, mode = {}, sending = false, active = 0, fresh = null;
  const root = document.createElement('div'); root.id = 'ks-create';
  root.innerHTML = `<div class="kc-head"><h2 id="kc-title">What should we make?</h2></div>
    <div class="kc-tiles">${GROUPS.map(g => `<button type="button" class="kc-tile" data-kc-group="${g.id}" title="${esc(g.tip)}"><span class="kc-ic" aria-hidden="true">${g.icon}</span><span>${esc(g.name)}</span></button>`).join('')}</div>
    <div class="kc-forms"></div><div class="kc-jobs" aria-live="polite"></div><div class="kc-new"></div>`;
  const forms = q('.kc-forms', root), jobsBox = q('.kc-jobs', root), newBox = q('.kc-new', root);

  // ---------- forms: built once, so nothing you typed is ever lost by a redraw ----------
  function field(f) {
    const w = document.createElement(f.type === 'many' ? 'fieldset' : f.type === 'file' ? 'div' : 'label'); w.className = 'kc-f kc-' + f.type; w._f = f; w.title = f.tip;
    if (f.type === 'words') w.innerHTML = `<span>${esc(f.label)}</span><textarea rows="${f.rows || 3}" spellcheck="true" title="${esc(f.tip)}" placeholder="${esc(f.ph)}"></textarea>`;
    if (f.type === 'num') w.innerHTML = `<span>${esc(f.label)}</span><input type="number" title="${esc(f.tip)}" min="${f.min}" ${f.max ? `max="${f.max}"` : ''} step="${f.step}" value="${f.d || ''}" placeholder="${esc(f.ph || '')}">`;
    if (f.type === 'pick') w.innerHTML = `<span>${esc(f.label)}</span><select title="${esc(f.tip)}">${f.o.map(o => `<option value="${o[0]}" ${o[0] === f.d ? 'selected' : ''}>${esc(o[1])}</option>`).join('')}</select>`;
    if (f.type === 'check') w.innerHTML = `<input type="checkbox" title="${esc(f.tip)}"><span>${esc(f.label)}</span>`;
    if (f.type === 'many') w.innerHTML = `<legend>${esc(f.label)}</legend><div class="kc-chips"></div>`;
    if (f.type === 'file' && f.many) {
      w._list = []; w.innerHTML = `<input type="file" accept="${f.accept}" multiple tabindex="-1" hidden title="${esc(f.tip)}"><div class="kc-pics"></div><button type="button" class="kc-drop" title="${esc(f.tip)}. You can also drop them here."><span>${esc(f.label)}</span></button><div class="kc-hint">${esc(f.hint)}</div>`;
      const inp = q('input', w), b = q('.kc-drop', w), box = q('.kc-pics', w);
      const draw = () => { w._busy = w._list.some(x => !x.path); b.hidden = w._list.length >= f.many; box.replaceChildren(...w._list.map(x => x.el)); touched(); };
      const drop = x => { w._list = w._list.filter(y => y !== x); URL.revokeObjectURL(x.src); draw(); };
      const add = files => {
        const l = [...files]; if (l.length > f.many - w._list.length) say(`Up to ${f.many} pictures fit. I took the first ones.`);
        const more = l.slice(0, f.many - w._list.length).map(file => {
          const x = { src: URL.createObjectURL(file), el: document.createElement('div') }; x.el.className = 'kc-pic busy'; x.el.innerHTML = `<img alt="${esc(file.name)}" src="${x.src}"><button type="button" title="Take this picture out" aria-label="Take out ${esc(file.name)}">&times;</button>`; q('button', x.el).onclick = () => drop(x);
          fetch('/api/create/upload?name=' + encodeURIComponent(file.name), { method: 'POST', body: file }).then(async r => { const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || 'That file could not be used.'); x.path = j.path; x.el.classList.remove('busy'); if (w._list.includes(x)) draw(); }).catch(e => { if (w._list.includes(x)) { drop(x); note(e.message); } });
          return x;
        });
        w._list.push(...more); draw();
      };
      b.onclick = () => inp.click(); inp.onchange = () => { add(inp.files); inp.value = ''; };
      ['dragover', 'drop', 'dragleave'].forEach(t => b.addEventListener(t, e => { e.preventDefault(); e.stopPropagation(); b.classList.toggle('over', t === 'dragover'); if (t === 'drop') add(e.dataTransfer.files); }));
    } else if (f.type === 'file') {
      w.innerHTML = `<input type="file" accept="${f.accept}" tabindex="-1" hidden title="${esc(f.tip)}"><button type="button" class="kc-drop" title="${esc(f.tip)}. You can also drop it here."><img alt="" hidden><span>${esc(f.label)}</span></button><div class="kc-hint">${esc(/^[\w]+:/.test(f.hint || '') ? '' : f.hint || '')}</div>`;
      const inp = q('input', w), b = q('button', w), img = q('img', w), txt = q('span', b);
      const take = async file => {
        if (!file) return; const turn = w._turn = (w._turn || 0) + 1; w._path = null; w._busy = true; txt.textContent = 'Getting ' + file.name + '\u2026'; img.hidden = true; b.classList.remove('has'); touched();
        try {
          const r = await fetch('/api/create/upload?name=' + encodeURIComponent(file.name), { method: 'POST', body: file }), j = await r.json().catch(() => ({}));
          if (turn !== w._turn) return; if (!r.ok) throw new Error(j.error || 'That file could not be used.');
          w._path = j.path; txt.textContent = file.name; b.classList.add('has');
          if (file.type.startsWith('image/')) { if (img.src) URL.revokeObjectURL(img.src); img.src = URL.createObjectURL(file); img.hidden = false; }
        } catch (e) { if (turn === w._turn) { txt.textContent = f.label; note(e.message); } }
        if (turn === w._turn) { w._busy = false; touched(); }
      };
      b.onclick = () => inp.click(); inp.onchange = () => { take(inp.files[0]); inp.value = ''; };
      ['dragover', 'drop', 'dragleave'].forEach(t => b.addEventListener(t, e => { e.preventDefault(); e.stopPropagation(); b.classList.toggle('over', t === 'dragover'); if (t === 'drop') take(e.dataTransfer.files[0]); }));
    }
    return w;
  }
  GROUPS.forEach(g => {
    const s = document.createElement('section'); s.className = 'kc-group'; s.dataset.g = g.id; s.hidden = true; mode[g.id] = 0;
    if (g.about) s.insertAdjacentHTML('beforeend', `<div class="kc-hint kc-about">${esc(g.about)}</div>`);
    if (g.modes.length > 1) s.insertAdjacentHTML('beforeend', `<div class="kc-modes">${g.modes.map((m, i) => `<button type="button" data-kc-mode="${i}" title="${esc(m.tip)}">${esc(m.name)}</button>`).join('')}</div>`);
    g.modes.forEach((m, i) => {
      const f = m.el = document.createElement('form'); f.className = 'kc-form'; f.dataset.m = i; f.noValidate = true;
      m.f.filter(x => !x.adv).forEach(x => f.appendChild(field(x)));
      const d = document.createElement('details'); d.className = 'kc-more'; d.innerHTML = '<summary title="Extra settings. The best quality is already chosen, so you can leave these alone.">More choices</summary><div class="kc-adv"></div>';
      m.f.filter(x => x.adv).forEach(x => d.lastChild.appendChild(field(x))); f.appendChild(d);
      d.addEventListener('toggle', () => {      // each of these says its default and has a way back to it. Made at the first opening: backto.js comes later than this file
        if (!d.open || d._backs || !window.KSBack) return; d._backs = true;
        qa('.kc-f', d).forEach(w => { const x = w._f, e = q('input,select', w); w._back = x.type === 'many' ? KSBack.ticks(q('.kc-chips', w), w) : KSBack.on(e, x.type === 'check' ? false : x.d !== undefined ? x.d : x.type === 'pick' ? x.o[0][0] : '', { empty: x.ph, inside: w }); });
      });
      f.insertAdjacentHTML('beforeend', `<div class="kc-note" role="alert"></div><div class="kc-go"><button type="submit" class="primary" title="Start making it. If something else is running, it waits its turn.">${esc(g.go)}</button><div class="kc-est" title="How long it usually takes on this PC, what it keeps busy and what waits meanwhile"></div></div>`);
      f.addEventListener('submit', e => { e.preventDefault(); start(); }); f.addEventListener('input', touched); s.appendChild(f);
    });
    forms.appendChild(s);
  });
  const group = () => GROUPS.find(g => g.id === cur), now = () => { const g = group(); return g && g.modes[mode[g.id]]; };
  const note = t => { const m = now(); if (m) q('.kc-note', m.el).textContent = t || ''; };
  function values(m) {
    const v = {};
    qa('.kc-f', m.el).forEach(w => {
      const f = w._f;
      v[f.k] = f.type === 'file' ? f.many ? w._list.filter(x => x.path).map(x => x.path) : w._path || null : f.type === 'check' ? q('input', w).checked : f.type === 'many' ? qa('input:checked', w).map(x => x.value) : q('textarea,input,select', w).value;
    });
    return v;
  }
  function pick(id, i) {
    cur = id; if (i !== undefined) mode[id] = i; fresh = null;
    qa('.kc-tile', root).forEach(b => { const on = b.dataset.kcGroup === id; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    qa('.kc-group', root).forEach(s => { s.hidden = s.dataset.g !== id; });
    const g = group(); if (!g) return;
    const s = q(`.kc-group[data-g="${id}"]`, root);
    qa('[data-kc-mode]', s).forEach(b => b.classList.toggle('on', +b.dataset.kcMode === mode[id])); qa('.kc-form', s).forEach(f => { f.hidden = +f.dataset.m !== mode[id]; });
    touched(); const t = q('.kc-form:not([hidden]) textarea', s); if (t && visible()) t.focus();
  }
  const why = (m, v) => { const e = m.f.find(x => x.k === 'engine'); return st.ready[m.pipe] || (e && st.ready[e.ready + v.engine]) || ''; };
  let estT = 0, estN = 0;
  function touched() {
    const m = now(); if (!m) return; const v = values(m);
    qa('.kc-f', m.el).forEach(w => { if (w._f.hide) w.hidden = !!w._f.hide(v); if (w._back) w._back(); });
    note(''); dress(); clearTimeout(estT);
    estT = setTimeout(async () => {
      const n = ++estN; if (why(m, v)) return;
      try { const r = await call('estimate', { pipe: m.pipe, fields: v }); if (n === estN) q('.kc-est', m.el).textContent = r.text; } catch (e) { if (n === estN) q('.kc-est', m.el).textContent = ''; }
    }, 250);
  }
  function dress() {  // ready or not, per choice
    qa('.kc-tile', root).forEach(b => { const g = GROUPS.find(x => x.id === b.dataset.kcGroup), off = g.modes.every(m => st.ready[m.pipe]); b.classList.toggle('off', off); b.title = off ? st.ready[g.modes[0].pipe] : g.tip; });
    GROUPS.filter(g => g.modes.some(m => m.opt)).forEach(g => {  // a choice this PC doesn't have isn't shown (1 = only when it is ready, 2 = until we know it isn't); one that is left needs no buttons
      const row = q(`.kc-group[data-g="${g.id}"] .kc-modes`, root), on = g.modes.map(m => !m.opt || (st.own ? m.opt === 2 : st.checked ? !st.ready[m.pipe] : m.opt === 2));
      qa('button', row).forEach((b, i) => { b.style.display = on[i] ? '' : 'none'; }); row.style.display = on.filter(Boolean).length > 1 ? '' : 'none';
      if (st.checked && !on[mode[g.id]]) { mode[g.id] = on.indexOf(true); if (cur === g.id) pick(g.id); }
    });
    GROUPS.forEach(g => g.modes.forEach(m => {
      qa('.kc-f', m.el).forEach(w => {
        const f = w._f;
        if (f.ready) qa('option', w).forEach(o => { const y = st.ready[f.ready + o.value]; o.disabled = !!y; const t = f.o.find(x => x[0] === o.value)[1] + (y ? ' - not ready yet' : ''); if (o.textContent !== t) o.textContent = t; });
        if (f.ready && st.checked && !st.own) { const s = q('select', w), ok = qa('option', s).filter(o => !o.disabled); if (ok.length && s.selectedOptions[0].disabled) { s.value = ok[0].value; setTimeout(touched); } }
        if (f.type === 'file' && /^[\w]+:/.test(f.hint || '')) q('.kc-hint', w).textContent = st.ready[f.hint] || '';
        if (f.type === 'many' && !q('.kc-chips', w).children.length && st.stems.length) q('.kc-chips', w).innerHTML = st.stems.map(s => { const n = STEM[s] || s[0].toUpperCase() + s.slice(1); return `<label title="Make a separate file for: ${esc(n)}"><input type="checkbox" value="${s}" checked title="Make a separate file for: ${esc(n)}"> ${esc(n)}</label>`; }).join('');
      });
    }));
    const m = now(); if (!m) return; const y = why(m, values(m)), b = q('.kc-go button', m.el), busy = qa('.kc-file', m.el).some(w => w._busy);
    b.disabled = !!y || sending || busy || !st.checked; if (y) q('.kc-est', m.el).textContent = y; else if (!st.checked) q('.kc-est', m.el).textContent = 'One moment, checking what is ready\u2026';
  }
  async function start() {
    const m = now(); if (!m || sending) return; sending = true; dress();
    try { await call('start', { pipe: m.pipe, fields: values(m) }); sending = false; note(''); await poll(); jobsBox.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
    catch (e) { sending = false; note(e.message); }
    dress();
  }

  // ---------- jobs ----------
  function drawJobs() {
    const h = st.jobs.map(j => {
      const run = j.state === 'running', bad = j.state === 'failed';
      return `<div class="kc-job ${j.state}" data-id="${j.id}"><div class="kc-jt"><b>${esc(j.title)}</b>${j.words ? ` <span class="kc-w">${esc(j.words)}</span>` : ''}</div>
        <div class="kc-line">${bad ? `<b>${esc(j.error.what)}</b><br>${esc(j.error.next)}` : esc(j.line)}</div>
        ${run ? `<div class="kc-bar ${j.progress == null ? 'free' : ''}"><i style="width:${j.progress == null ? 30 : Math.round(j.progress * 100)}%"></i></div>` : ''}
        <div class="kc-b">${bad ? `<button type="button" data-kc-again="${j.id}" title="Make it again from the same words and settings">Try again</button><button type="button" data-kc-dismiss="${j.id}" title="Take this message away">Hide</button>` : `<button type="button" data-kc-cancel="${j.id}" title="${run ? 'Stop making this now. The graphics card is free again right away.' : 'Take this out of the line'}">Cancel</button>`}</div></div>`;
    }).join('');
    if (h !== jobsBox._h) {
      const f = document.activeElement && jobsBox.contains(document.activeElement) ? [...document.activeElement.attributes].find(a => a.name.startsWith('data-kc-')) : null;
      jobsBox._h = h; jobsBox.innerHTML = h; if (f) { const b = q(`[${f.name}="${f.value}"]`, jobsBox); if (b) b.focus(); }
    }
    const e = q('.kc-entry'); if (e) {
      const r = st.jobs.find(j => j.state === 'running') || st.jobs[0], t = r ? (r.state === 'failed' ? r.title + ': that one didn\u2019t work' : r.line) : fresh ? fresh.title + ' is ready' : MAKE;
      const s = q('span', e); if (s.textContent !== t) s.textContent = t; e.classList.toggle('busy', !!r && r.state === 'running'); e.classList.toggle('done', !r && !!fresh);
    }
  }
  let polling = null, again = false;
  function poll() {
    if (polling) { again = true; return polling; }
    polling = (async () => {
      const before = st.jobs.filter(j => j.state === 'running' || j.state === 'queued').map(j => j.id);
      const was = JSON.stringify([st.checked, st.ready]);
      do { again = false; try { st = await call('state'); } catch (e) { break; } } while (again);
      if (JSON.stringify([st.checked, st.ready]) !== was) touched();
      active = st.jobs.filter(j => j.state !== 'failed').length;
      const ended = before.filter(id => !st.jobs.some(j => j.id === id));
      if (ended.length) { const l = await news(); fresh = l.find(x => ended.includes(x.id)) || fresh; if (typeof S !== 'undefined' && shelfOf(S.gal) && q('#tab-gallery.on')) loadGallery(); touched(); }
      drawJobs(); dress();
    })().finally(() => { polling = null; });
    return polling;
  }

  // ---------- finished things: one card, used here and in the Gallery ----------
  const url = (id, f) => '/api/create/file?id=' + encodeURIComponent(id) + '&f=' + encodeURIComponent(f);
  const kind = f => /\.(wav|flac|mp3)$/i.test(f) ? 'audio' : /\.(mp4|webm|mov|mkv)$/i.test(f) ? 'video' : /\.(png|jpe?g|webp)$/i.test(f) ? 'image' : /\.glb$/i.test(f) ? 'glb' : 'file';
  let viewer = null;
  const needViewer = () => viewer || (viewer = new Promise(ok => { const s = document.createElement('script'); s.type = 'module'; s.src = '/static/model-viewer.min.js'; s.onload = () => { const v = customElements.get('model-viewer'); if (v) ['dracoDecoderLocation', 'ktx2TranscoderLocation', 'lottieLoaderLocation'].forEach(k => { try { v[k] = location.origin + '/static/'; } catch (_) { } }); ok(); };  // never fetches helper files from the internet
    s.onerror = ok; document.head.appendChild(s); }));
  const player = (it, f, name) => { const u = esc(url(it.id, f)), k = kind(f === 'main' ? it.main : it.files[f] || ''), t = esc(name || it.title);
    return k === 'audio' ? `<audio controls preload="none" src="${u}" title="Play: ${t}"></audio>` : k === 'video' ? `<video controls preload="metadata" src="${u}" title="Play: ${t}"></video>` : k === 'image' ? `<a href="${u}" target="_blank" title="See it big: ${t}"><img loading="lazy" src="${u}" alt="${t}"></a>` : ''; };
  function card(it) {
    const c = document.createElement('article'); c.className = 'kc-card'; c.dataset.id = it.id; const names = Object.keys(it.files), pics = names.filter(n => kind(it.files[n]) === 'image');
    let show;
    if (kind(it.main) === 'glb') { show = st.viewer ? `<model-viewer camera-controls auto-rotate interaction-prompt="none" loading="lazy" shadow-intensity="1" src="${esc(url(it.id, 'main'))}" ${it.look ? `poster="${esc(url(it.id, 'look'))}"` : ''} alt="3D model" title="Drag to turn it, scroll to zoom"></model-viewer>` : it.look ? `<div class="kc-look"><img loading="lazy" src="${esc(url(it.id, 'look'))}" alt="The picture this 3D model was made from"><span>3D</span></div>` : '<div class="kc-look none">3D model</div>'; if (st.viewer) needViewer(); }
    else if (it.pipe === 'split') show = `<details><summary title="Show a player for each instrument">${names.length} instrument${names.length === 1 ? '' : 's'}</summary>${names.map(n => `<div class="kc-track"><span>${esc(n)}</span>${player(it, n, n)}</div>`).join('')}</details>`;
    else if (pics.length > 1) show = `<div class="kc-maps">${pics.map(n => `<figure>${player(it, n, n)}<figcaption>${esc(n)}</figcaption></figure>`).join('')}</div>`;
    else show = player(it, 'main');
    const others = it.pipe === 'split' || pics.length > 1 ? [] : names.length > 1 ? names : [];
    c.innerHTML = `${show}<div class="kc-ct"><b>${esc(it.title)}</b>${it.words ? ` <span class="kc-w" title="${esc(it.words)}">${esc(it.words)}</span>` : ''}</div>${it.note ? `<div class="kc-hint">${esc(it.note)}</div>` : ''}
      <div class="kc-b">${others.map(n => `<a class="kc-dl" href="${esc(url(it.id, n))}" download="${esc(it.files[n].split(/[\\/]/).pop())}" title="Save a copy: ${esc(n)}">${esc(n)}</a>`).join('')}<button type="button" data-kc-open="${it.id}" title="Open the folder with this file">Open folder</button><button type="button" data-kc-del="${it.id}" title="Move this to KryoSuite's trash folder. It can be brought back from there.">Delete</button></div>`;
    return c;
  }
  function fill(box, items, none) {  // keeps cards that are still there, so a song keeps playing
    const old = Object.fromEntries(qa('.kc-card', box).map(c => [c.dataset.id, c])); qa(':scope > :not(.kc-card)', box).forEach(x => x.remove());
    items.forEach((it, i) => { const c = old[it.id] || card(it); delete old[it.id]; if (box.children[i] !== c) box.insertBefore(c, box.children[i] || null); });
    Object.values(old).forEach(c => c.remove()); if (!items.length && none) box.innerHTML = `<div class="empty">${none}</div>`;
  }
  async function news() { let l = []; try { l = await call('list'); } catch (e) { return l; } newBox.classList.toggle('some', !!l.length); let g = q('.kc-cards', newBox); if (!g) { newBox.innerHTML = '<h3>Made lately</h3><div class="kc-cards"></div>'; g = q('.kc-cards', newBox); } fill(g, l.slice(0, 4)); return l; }

  document.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
    try {
      if (d.kcGroup) return pick(d.kcGroup);
      if (d.kcMode) return pick(cur, +d.kcMode);
      if (d.kcCancel) { b.disabled = true; b.textContent = 'Stopping\u2026'; await call('cancel', { id: d.kcCancel }); return poll(); }
      if (d.kcAgain) { b.disabled = true; await call('again', { id: d.kcAgain }); return poll(); }
      if (d.kcDismiss) { await call('dismiss', { id: d.kcDismiss }); return poll(); }
      if (d.kcOpen) { await call('open', { id: d.kcOpen }); return say('Opening the folder\u2026', 1500); }
      if (d.kcDel) {
        if (d.sure !== '1') { d.sure = '1'; b.textContent = 'Really delete?'; setTimeout(() => { if (b.isConnected) { d.sure = ''; b.textContent = 'Delete'; } }, 4000); return; }
        qa(`.kc-card[data-id="${d.kcDel}"] audio, .kc-card[data-id="${d.kcDel}"] video`).forEach(p => { p.pause(); p.removeAttribute('src'); p.load(); });
        await call('delete', { id: d.kcDel }); if (fresh && fresh.id === d.kcDel) fresh = null; qa(`.kc-card[data-id="${d.kcDel}"]`).forEach(c => c.remove()); news(); drawJobs(); return say('Moved to the trash folder.', 2500);
      }
    } catch (err) { b.disabled = false; if (d.kcCancel) b.textContent = 'Cancel'; if (magic() || visible()) note(err.message); say(err.message, 5000); if (d.kcAgain || d.kcCancel) poll(); }
  });

  // ---------- where it lives ----------
  const tab = document.createElement('div'); tab.className = 'tab'; tab.id = 'tab-create';
  const modal = document.createElement('div'); modal.id = 'create-modal'; modal.className = 'modal hidden';
  modal.innerHTML = '<div class="box" role="dialog" aria-modal="true" aria-labelledby="kc-title"><button type="button" class="icon kc-x" title="Close. Anything being made carries on." aria-label="Close">&times;</button></div>';
  const visible = () => root.isConnected && root.offsetParent !== null;
  function shut() { modal.classList.add('hidden'); const e = q('.kc-entry'); if (e) e.focus(); }
  function open(id, words) {
    if (modal.classList.contains('hidden')) qa('details.kc-more[open]', modal).forEach(d => { d.open = false; });          // closed each time (rule 265)
    if (magic()) { q('.box', modal).appendChild(root); modal.classList.remove('hidden'); } else { tab.appendChild(root); openTab('create'); }
    if (id) pick(id); if (words) { const m = group().modes.findIndex(x => x.f.some(y => y.k === 'words')); pick(id, m); q('textarea', now().el).value = words; touched(); }
    if (fresh) fresh = null; poll(); news(); if (!q('.kc-form:not([hidden]) textarea:focus', root)) { const t = q('.kc-tile', root); if (magic() && t) t.focus(); }
  }
  modal.addEventListener('click', e => { if (e.target === modal || e.target.closest('.kc-x')) shut(); });
  window.addEventListener('keydown', e => {
    if (modal.classList.contains('hidden')) return;
    if (e.key === 'Escape') { e.stopImmediatePropagation(); e.preventDefault(); return shut(); }
    if (e.key === 'Tab') { const f = qa('button,select,input,textarea,summary,a[href],audio,video', modal).filter(x => x.offsetParent && !x.disabled && x.tabIndex >= 0), a = f[0], z = f[f.length - 1]; if (e.shiftKey && document.activeElement === a) { z.focus(); e.preventDefault(); } else if (!e.shiftKey && document.activeElement === z) { a.focus(); e.preventDefault(); } }
  }, true);
  function install() {
    if (!here('create')) return;      // no maker on this PC
    const tabs = q('#tabs'), panel = q('#panel'), gal = q('#tabs [data-tab="gallery"]');
    if (tabs && panel) {
      const b = document.createElement('button'); b.dataset.tab = 'create'; b.textContent = 'Create'; b.title = 'Make songs, 3D models, sounds and materials, or split a song'; tabs.insertBefore(b, gal); panel.appendChild(tab); tab.appendChild(root);
      const o = window.openTab; window.openTab = function (t) { const r = o.apply(this, arguments); if (t === 'create') { if (!tab.contains(root)) tab.appendChild(root); poll(); news(); } return r; };
    }
    document.body.appendChild(modal);
    const box = q('#magic .mg-box'); if (box) { const e = document.createElement('button'); e.type = 'button'; e.className = 'kc-entry'; e.title = 'Make songs, 3D models, sounds and materials, or split a song'; e.innerHTML = '<i aria-hidden="true"></i><span>' + MAKE + '</span>'; e.onclick = () => open(); box.after(e); }
    const seg = q('#tab-gallery .seg'), box2 = q('#gallery');
    if (seg && box2) {
      seg.classList.add('kc-wrap'); Object.keys(SAME).forEach(g => { const b = q(`[data-gal="${g}"]`, seg); if (b) b.title = SHELFTIP[SAME[g]]; });
      const more = q('[data-gal="more"]', seg); Object.keys(SHELF).filter(k => !Object.entries(SAME).some(([g, s]) => s === k && q(`[data-gal="${g}"]`, seg))).forEach(k => { const b = document.createElement('button'); b.dataset.gal = 'made:' + k; b.textContent = SHELF[k]; b.title = SHELFTIP[k]; seg.insertBefore(b, more); });
      const old = window.loadGallery; window.loadGallery = async function () {
        const g = S.gal, shelf = shelfOf(g); box2.classList.toggle('kc-cards', !!shelf); if (!shelf) return old.apply(this, arguments);
        if (S.galOf !== g) { S.galOf = g; S.galMost = 120; } const most = S.galMost, ask = '&most=' + (most + 1), own = SAME[g], [l, rest, snd] = await Promise.all([call('list?shelf=' + shelf + ask), own ? api('/api/gallery?kind=' + g + ask).catch(() => []) : [], g === 'music' ? call('list?shelf=sounds' + ask).catch(() => []) : []]); if (S.gal !== g) return; const older = l.length > most || rest.length > most; l.splice(most); if (Array.isArray(rest)) rest.splice(most);
        const low = p => String(p || '').replace(/\//g, '\\').toLowerCase(), known = new Set([...l, ...snd].flatMap(x => [x.main, ...Object.values(x.files || {})].map(f => low(x.dir ? x.dir + '\\' + f : f)))), others = (Array.isArray(rest) ? rest : []).filter(x => !known.has(low(x.path)));
        fill(box2, l, others.length ? '' : 'Nothing yet. Make something in the Create tab.'); if (own && window.KSTidy) KSTidy.look();
        if (others.length) { const d = document.createElement('div'); d.className = 'kc-others'; d.innerHTML = `<h3>${g === 'music' ? 'Other music and sounds' : 'Other 3D models'}</h3>` + others.map(x => `<div class="gv" data-pv="${esc(x.path)}">${g === 'music' ? '\uD83D\uDD0A' : '\uD83E\uDDCA'} ${esc(x.path.split(/[\\/]/).pop())}</div>`).join(''); box2.appendChild(d); }
        if (older) galMore(box2, Infinity, async () => { S.galMost += 120; await window.loadGallery(); return null; });
      };
    }
    const rj = window.renderJobs; if (rj) window.renderJobs = function (jobs) {  // waiting jobs can be cancelled from the Jobs tab too
      const r = rj.apply(this, arguments); qa('#jobs .job').forEach((el, i) => { const j = jobs[i]; if (j && /^create-/.test(j.id) && j.state === 'queued') el.lastElementChild.insertAdjacentHTML('beforeend', `<button class="jcancel" data-kc-cancel="${esc(j.id)}" title="Take this out of the line">Cancel</button>`); }); return r;
    };
    if (typeof COMMANDS !== 'undefined') {
      COMMANDS.push(['/create', 'Create: songs, 3D models, sounds, materials', () => open()], ...[['/song', 'Make a song', 'song'], ['/3d', 'Make a 3D model', '3d'], ['/part', 'Make an exact 3D part for printing', 'part'], ['/sound', 'Make a sound, or sound for a video', 'sound'], ['/material', 'Make a material with its maps', 'material'], ['/split', 'Split a song into instruments', 'split']].filter(c => here({ song: 'music', split: 'music', part: 'parts', sound: 'sound' }[c[2]] || '3d')).map(c => [c[0], c[1], () => open(c[2])]));
      const os = window.slash; if (os) window.slash = async function (t) { const m = /^\/(song|3d|part|sound|material)\s([\s\S]+)$/.exec(t); if (m) { open(m[1], m[2]); return true; } return os.apply(this, arguments); };
    }
    // the same estimate for the Gallery's picture and video tools: shown when you point at them
    document.addEventListener('mouseover', async e => {
      const b = e.target.closest && e.target.closest('[data-tool]'); if (!b || b._est) return; b._est = 1; const t = b.title;
      try { const k = /video|sing|quick_upscale/.test(b.dataset.tool) ? 'video' : 'picture', r = await window.KSEstimate(k, { tool: b.dataset.tool, src: b.dataset.src }); if (r.text) b.title = t + '\n' + r.text; } catch (_) { }
    });
    if (window.fitTabs) window.fitTabs(); pick('song'); poll(); news();
    let n = 0; setInterval(() => { n++; if (document.hidden && n % 10) return; if (active || (visible() && n % 3 === 0) || n % 20 === 0) poll(); }, 1500);
  }
  window.KSEstimate = (what, settings) => call('estimate', { pipe: what, fields: settings || {} });
  window.KSCreate = { open, poll, get state() { return st; } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install); else install();
})();
