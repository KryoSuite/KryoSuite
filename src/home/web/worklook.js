// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// worklook.js: "Messages only" or "Show the work". One choice for both looks, kept on this PC. Messages only is how it starts.
// Out of the way are the step cards and the thinking. What the AI says, every card that waits for you, what was made and what went wrong always stay (style.css: body.ks-msgs).
(() => {
  const KEY = 'ks-work', box = document.querySelector('#messages'); if (!box) return;
  let show = false; try { show = localStorage.getItem(KEY) === 'show'; } catch (e) { }
  const TIP = { true: 'Hides the single steps and the thinking. Messages and cards stay.', false: 'Shows every single step and the thinking.' }, all = [];
  const paint = () => { document.body.classList.toggle('ks-msgs', !show); all.forEach(b => { b.textContent = show ? 'Messages only' : 'Show the work'; b.title = TIP[show]; b.setAttribute('aria-pressed', String(show)); }); };
  const make = c => { const b = document.createElement('button'); b.type = 'button'; b.className = 'work-btn ' + c; b.onclick = flip; all.push(b); return b; };
  // the line the person reads stays where it is; something that is only there while the work is shown can't, then it is the next message part
  const reading = () => { const top = box.getBoundingClientRect().top; return [...box.querySelectorAll('.md, .bubble, .approve, .notice')].filter(x => x.offsetHeight && !x.closest('.tool, .think') && !x.classList.contains('fold') && x.getBoundingClientRect().bottom > top + 5).slice(0, 40); };
  function flip() {
    const at = S.follow ? null : reading().map(e => [e, Math.min(e.getBoundingClientRect().top, box.getBoundingClientRect().bottom - 160)]);      // in the middle of a hundred steps the next message is far below: it comes into sight
    show = !show; try { localStorage.setItem(KEY, show ? 'show' : 'hide'); } catch (e) { } paint();
    if (!at) return followEnd();
    const settle = n => { const a = at.find(x => x[0].isConnected && x[0].offsetHeight); if (S.follow || !a) return; const by = a[0].getBoundingClientRect().top - a[1]; if (Math.abs(by) > 1) box.scrollBy({ top: by, behavior: 'instant' }); jumpBtn(); if (n) requestAnimationFrame(() => settle(n - 1)); };      // far messages get their real height only when they come near
    settle(6);
  }
  const head = document.querySelector('#center .chat-tools'); if (head) head.insertBefore(make('tiny'), head.querySelector('#compare-btn'));
  const line = make('in-line');      // Magic has no row of buttons: there it stands beside the newest line of steps
  // The short lines before a step ("Now I read the file"): while it works only the newest one stands there, afterwards they are in the list of steps and in Show the work.
  // Folded is only what is surely such a line: short, one line, begins by saying what is done next. A question, a finding, an answer to what the person added, or anything unsure stays.
  const NEXT = /^(?:(?:ok(?:ay)?|good|great|alright|sure|perfect|now|next|then|first|finally|gut|so|jetzt|dann|zuerst|als n\u00e4chstes)[,.!:]?\s+)*(?:step \d+|schritt \d+|i(?:['\u2019]ll|['\u2019]m| will| am| need to| want to)\b|let(?:['\u2019]s| me)\b|(?:reading|checking|looking|writing|creating|adding|running|opening|searching|updating|building|testing|making|changing|starting|listing|trying|continuing|moving|setting)\b|ich (?:lese|schaue|pr\u00fcfe|schreibe|suche|baue|mache|\u00e4ndere|teste|starte|erstelle)|lass mich|voy a |je vais )/i;
  const TELLS = /[?*#`|]|\b(?:found|because|problem|error|fail|wrong|broken|bug|missing|warning|careful|important|note that|instead|can(?:['\u2019]t|not)|could(?:n['\u2019]t| not)|won['\u2019]t|unable|sorry|you|your|done|finished|fixed|result|risk|delet|gefunden|weil|fehler|kaputt|fehlt|achtung|wichtig|leider|kann nicht|statt|sie|du|dein|fertig)/i;
  const small = (n, first) => { const t = (n._raw || n.textContent || '').trim(), who = n.closest('.msg'), up = who && who.previousElementSibling; return t.length <= 160 && !/\n/.test(t) && NEXT.test(t) && !TELLS.test(t) && !(first && up && up.classList.contains('user') && up.querySelector('.midtag')); };
  function notes() {
    const mine = [...box.querySelectorAll('.md')].filter(m => (m._raw || m.textContent || '').trim());
    mine.forEach(m => { if (!m.classList.contains('step-note') || m._fold !== undefined) return; m._fold = small(m, m === m.closest('.msg').querySelector('.md')); if (m._fold) m.classList.add('fold'); });
    const last = mine[mine.length - 1], stay = last && last._fold && last.closest('.msg') === [...box.querySelectorAll(':scope > .msg')].pop() ? last : null;      // nothing said after it: the newest, also when the job was stopped there
    box.querySelectorAll('.step-note.newest').forEach(m => { if (m !== stay) m.classList.remove('newest'); }); if (stay && !stay.classList.contains('newest')) stay.classList.add('newest');
  }
  const place = () => { notes(); const last = [...box.querySelectorAll(':scope > .assistant > .steps')].filter(x => !x.classList.contains('one')).pop(); if (last ? line.parentNode !== last : line.parentNode) last ? last.append(line) : line.remove(); };
  new MutationObserver(place).observe(box, { childList: true, subtree: true, attributes: true, attributeFilter: ['class'] });
  window.KSWork = { get shown() { return show; }, flip }; paint(); place();
})();
