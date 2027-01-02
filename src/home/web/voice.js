// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// voice.js: voice typing in every look, and Read aloud on every answer. Fully on this PC:
// microphone -> /api/listen (Whisper), reading -> /api/say (the same voice maker the chats use). Never the browser's own speech services.
(() => {
  'use strict';
  const q = s => document.querySelector(s);
  const MIC = '<path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.9V21h2v-2.1A7 7 0 0 0 19 12h-2Z"/>';
  const SQUARE = '<rect x="6" y="6" width="12" height="12" rx="2"/>';
  const SPEAKER = '<path d="M4 9v6h4l5 4V5L8 9H4Zm12.5 3a4 4 0 0 0-2-3.5v7a4 4 0 0 0 2-3.5Zm-2-7v2.1a5.5 5.5 0 0 1 0 9.8V19a7.5 7.5 0 0 0 0-14Z"/>';
  const svg = p => `<svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>`;

  const css = document.createElement('style');
  css.textContent = `
    .vo-row{display:flex;gap:2px;justify-content:center}
    #mic-btn{padding:4px 6px;line-height:0}#mic-btn svg{width:18px;height:18px;fill:currentColor}
    #mic-btn.rec{background:var(--bad);color:#fff;border-radius:8px}#mic-btn:disabled{opacity:.5;cursor:wait}
    .msg.vo-on .acts{display:flex!important;opacity:1!important}
    .vo-magic{display:none}
    body.magic .msg .vo-magic{display:inline-flex;align-items:center;gap:8px;border:0;background:transparent;color:var(--dim);font-size:17px;padding:6px 10px;margin-left:-10px;border-radius:14px;opacity:.6;cursor:pointer}
    body.magic .msg .vo-magic:hover,body.magic .msg .vo-magic:focus-visible,body.magic .msg.vo-on .vo-magic{opacity:1;color:var(--fg);background:var(--bg3)}
    body.magic .msg .vo-magic[hidden]{display:none}
    .vo-magic svg{width:22px;height:22px;fill:currentColor}
    .vo-note{color:var(--dim);font-size:13px;margin-top:4px}body.magic .vo-note{font-size:18px}`;
  document.head.appendChild(css);

  /* ---------- microphone (moved here from the Magic look, so every look shares one) ----------
     o = { btn, icon(recording), say(words, ms), text(what was heard), live() } */
  function mic(o) {
    let rec = null, chunks = [], stream = null, actx = null, vad = 0, asking = false;
    const idle = 'Talk instead of typing: press once to start, again to stop. Your words land in the box; nothing is sent until you send it.';
    o.btn.title = idle;
    async function start() {
      if (!navigator.mediaDevices || !window.MediaRecorder) { o.say('This screen can\u2019t use the microphone. Just type instead.', 6000); return; }
      stopReading(); asking = true;
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } }); }
      catch (e) { console.warn('[voice] microphone', e); o.say('I can\u2019t hear you yet. If a box asks about the microphone, press Allow. Or just type.', 9000); return; }
      finally { asking = false; }
      const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus'].find(m => MediaRecorder.isTypeSupported(m)) || '';
      chunks = []; rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
      rec.onstop = transcribe; rec.start();
      o.btn.classList.add('rec'); o.icon(true); o.btn.title = 'Stop listening and write down what you said';
      o.say('I\u2019m listening\u2026 press the red button when you\u2019ve finished.');
      try {  // simple local loudness check: stop ~3 s after the talking stops (or after 12 s of nothing, max 60 s)
        actx = new AudioContext(); const an = actx.createAnalyser(); an.fftSize = 1024; actx.createMediaStreamSource(stream).connect(an);
        const buf = new Float32Array(an.fftSize), t0 = Date.now(); let heard = false, quietSince = Date.now();
        vad = setInterval(() => {
          an.getFloatTimeDomainData(buf); let sum = 0; for (const v of buf) sum += v * v; const rms = Math.sqrt(sum / buf.length);
          if (rms > 0.02) { heard = true; quietSince = Date.now(); }
          const now = Date.now();
          if ((heard && now - quietSince > 3000) || (!heard && now - t0 > 12000) || now - t0 > 60000) stop();
        }, 100);
      } catch (e) { console.warn('[voice] silence check off', e); }
    }
    function stop() {
      clearInterval(vad); vad = 0; if (actx) { actx.close().catch(() => { }); actx = null; }
      if (rec && rec.state !== 'inactive') rec.stop(); if (stream) stream.getTracks().forEach(t => t.stop()); stream = null;
      o.btn.classList.remove('rec'); o.icon(false); o.btn.title = idle;
    }
    async function transcribe() {
      const blob = new Blob(chunks, { type: (rec && rec.mimeType) || 'audio/webm' }); rec = null; chunks = [];
      const missed = () => o.say('I missed that. Press the microphone to try again, or type it.', 7000);
      if (o.live && !o.live()) return;
      if (blob.size < 800) return missed();
      o.say('Writing down what you said\u2026'); o.btn.disabled = true;
      try {
        const r = await fetch('/api/listen', { method: 'POST', headers: { 'Content-Type': blob.type }, body: blob });
        const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || r.statusText);
        const t = (j.text || '').trim(); if (!t) return missed();
        o.text(t);
      } catch (e) { console.warn('[voice] /api/listen', e); missed(); }
      finally { o.btn.disabled = false; }
    }
    const on = () => !!(rec && rec.state === 'recording');
    o.btn.addEventListener('click', () => { if (on()) stop(); else if (!asking) start(); });
    return { stop: () => { if (on()) stop(); }, get on() { return on(); } };
  }
  const join = (old, t) => (old.trim() ? old.trimEnd() + ' ' : '') + t;

  function devMic() {  // the message box of the main and Developer looks
    const attach = q('#attach-btn'), box = q('#input'); if (!attach || !box || q('#mic-btn')) return;
    const row = document.createElement('div'); row.className = 'vo-row'; attach.before(row); row.appendChild(attach);
    const b = document.createElement('button'); b.id = 'mic-btn'; b.type = 'button'; b.className = 'icon'; b.setAttribute('aria-label', 'Talk'); b.innerHTML = svg(MIC); row.appendChild(b);
    const m = mic({ btn: b, icon: r => { b.innerHTML = svg(r ? SQUARE : MIC); }, say: (t, ms) => toast(t, ms || 60000),
      text: t => { box.value = join(box.value, t); box.dispatchEvent(new Event('input', { bubbles: true })); box.focus(); box.setSelectionRange(box.value.length, box.value.length); toast('Written down. Check it, then press Send.', 3000); } });
    new MutationObserver(() => { if (document.body.classList.contains('magic')) m.stop(); }).observe(document.body, { attributes: true, attributeFilter: ['class'] });
  }

  /* ---------- read aloud ---------- */
  function speakable(raw) {  // what a person would say: no code, addresses, folder paths, table lines or symbols
    return String(raw || '').split('**Error:**')[0].replace(/```[\s\S]*?(```|$)/g, '\n').replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/https?:\/\/\S+/g, 'a link')
      .replace(/[A-Za-z]:\\(?:[^\\\n"<>|*?]+\\)*([^\\\s"<>|*?]+)/g, '$1').replace(/`([^`\n]*)`/g, '$1')
      .split('\n').filter(l => !/^\s*\|?[\s:|-]{3,}$/.test(l)).map(l => {
        l = l.replace(/^\s*(#{1,6}|>|[-*+])\s+/, '').replace(/^\s*\|(.*)\|\s*$/, (m, x) => x.split('|').map(c => c.trim()).filter(Boolean).join(', '))
          .replace(/\*\*|__|~~/g, '').replace(/(^|\W)\*([^*\n]+)\*/g, '$1$2').replace(/[\p{Extended_Pictographic}\u{FE0F}\u{200D}]/gu, '').replace(/\s+/g, ' ').trim();
        return l && /[\p{L}\p{N})"'\u201D]$/u.test(l) ? l + '.' : l;
      }).filter(l => /[\p{L}\p{N}]/u.test(l)).join('\n');
  }
  const ABBR = /(?:\b(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc|approx|no|e\.g|i\.e)\.|\b[A-Z]\.)$/i;
  function pieces(text) {  // the first piece is one short sentence, so the voice starts early; later ones are grouped
    const seg = new Intl.Segmenter('en', { granularity: 'sentence' }), sents = [];
    text.split('\n').forEach(line => { let hold = ''; for (const s of seg.segment(line)) { hold += s.segment; if (!ABBR.test(hold.trim())) { sents.push(hold.trim()); hold = ''; } } if (hold.trim()) sents.push(hold.trim()); });
    const short = sents.flatMap(s => {  // a run-on sentence: cut at a comma or a space
      const out = []; while (s.length > 320) { const w = s.slice(0, 300); let i = Math.max(w.lastIndexOf(', '), w.lastIndexOf('; ')); if (i < 120) i = w.lastIndexOf(' '); if (i < 1) i = 299; out.push(s.slice(0, i + 1).trim()); s = s.slice(i + 1).trim(); }
      return s ? [...out, s] : out; });
    const out = [];
    short.forEach(s => { const n = out.length - 1; if (n >= 0 && (n === 0 ? out[0].length < 25 : out[n].length + s.length < 260)) out[n] += ' ' + s; else out.push(s); });
    return out;
  }
  let run = null;
  const label = (msg, on) => {
    msg.classList.toggle('vo-on', on);
    const a = msg.querySelector('[data-read]'), b = msg.querySelector('.vo-magic');
    const tip = on ? 'Stop reading' : 'Read this answer out loud. The voice is made on this PC.';
    if (a) { a.textContent = on ? 'Stop reading' : 'Read aloud'; a.title = tip; }
    if (b) { b.innerHTML = svg(on ? SQUARE : SPEAKER) + (on ? '<span>Stop</span>' : ''); b.title = tip; b.setAttribute('aria-label', on ? 'Stop reading' : 'Read aloud'); }
  };
  const note = (msg, t, ms) => {
    let n = msg.querySelector('.vo-note'); if (!t) { if (n) n.remove(); return; }
    if (!n) { n = document.createElement('div'); n.className = 'vo-note'; n.setAttribute('role', 'status'); msg.appendChild(n); }
    n.textContent = t; clearTimeout(n._t); if (ms) n._t = setTimeout(() => n.remove(), ms);
  };
  function stopReading() {
    if (!run) return; const r = run; run = null;
    r.ac.abort(); if (r.audio) { r.audio.pause(); r.audio.src = ''; } if (r.release) r.release();
    label(r.msg, false); note(r.msg, '');
  }
  const play = (r, blob) => new Promise((ok, bad) => {
    const u = URL.createObjectURL(blob), a = r.audio = new Audio(u), end = f => x => { URL.revokeObjectURL(u); r.release = null; f(x); };
    a.onended = r.release = end(ok); a.onerror = end(() => bad(new Error('The sound could not be played.'))); a.play().catch(end(bad));
  });
  async function read(msg) {
    if (run && run.msg === msg) return stopReading();
    stopReading();
    const list = pieces(speakable(msg._full));
    if (!list.length) return note(msg, 'There is nothing to read aloud in this answer.', 5000);
    const r = run = { msg, ac: new AbortController(), audio: null, release: null }, seed = 1 + Math.floor(Math.random() * 1e9);  // one seed = one steady voice
    const get = async i => {
      const x = await fetch('/api/say', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: r.ac.signal, body: JSON.stringify({ text: list[i], seed, more: i + 1 < list.length }) });
      if (!x.ok) throw new Error((await x.json().catch(() => ({}))).error || 'The voice maker did not answer.');
      return x.blob();
    };
    label(msg, true); note(msg, 'Getting the voice ready\u2026');
    if (window.KSEstimate) KSEstimate('voice', { chars: list[0].length }).then(e => { const n = msg.querySelector('.vo-note'); if (run === r && !r.audio && n && e.text) note(msg, 'Getting the voice ready\u2026 ' + e.text); }).catch(() => { });
    try {
      let next = get(0);
      for (let i = 0; i < list.length; i++) {
        const blob = await next; if (run !== r) return;
        if (!document.contains(msg)) return stopReading();
        next = i + 1 < list.length ? get(i + 1) : null; if (next) next.catch(() => { });  // made while this piece plays
        note(msg, ''); await play(r, blob); if (run !== r) return;
      }
      stopReading();
    } catch (e) {
      if (run !== r) return;
      console.warn('[voice] read aloud', e); stopReading();
      note(msg, /fetch|network/i.test(e.message) ? 'The voice maker could not be reached. Try again in a minute.' : e.message, 9000);
    }
  }
  function buttons() {
    const all = document.querySelectorAll('#messages .msg.assistant');
    all.forEach(m => {
      const acts = m.querySelector('.acts');
      if (acts && !acts.querySelector('[data-read]')) { const b = document.createElement('button'); b.type = 'button'; b.dataset.read = '1'; acts.prepend(b); const s = document.createElement('button'); s.type = 'button'; s.className = 'vo-magic'; acts.before(s); label(m, false); }
      const s = m.querySelector('.vo-magic'), last = m === all[all.length - 1];
      const wait = last && typeof S !== 'undefined' && S.busy, hide = !!wait || !String(m._full || '').trim();
      if (s && s.hidden !== hide) s.hidden = hide;
      const a = m.querySelector('[data-read]'); if (a && a.hidden !== hide) a.hidden = hide;
    });
    if (run && !document.contains(run.msg)) stopReading();
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-read], .vo-magic'); if (b) read(b.closest('.msg')); });
  let queued = false;
  const start = () => { devMic(); buttons(); const box = q('#messages'); if (box) new MutationObserver(() => { if (!queued) { queued = true; setTimeout(() => { queued = false; buttons(); }, 200); } }).observe(box, { childList: true, subtree: true }); setInterval(buttons, 1000); };
  window.KSVoice = { mic, join, read, stop: stopReading, speakable, pieces };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
