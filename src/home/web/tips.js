// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
// KryoSuite plain-words tooltips ("every button has a context window that explains what it does in the
// simplest term"). Fills in a tooltip ONLY where a control has none, and keeps watching for buttons that appear later.
// Add new ones here: by id, by data-attribute value, or by the visible words. Rule: say what happens when you click, in plain words.
(() => {
  const ID = {
    'new-chat': 'Start a fresh, empty chat (Ctrl+N). Your other chats stay in the list.',
    'new-project': 'Make a project: a named folder that keeps related chats, files and instructions together.',
    'send-btn': 'Send your message (Enter). Shift+Enter makes a new line instead.',
    'ideas-btn': 'Get a few ready-made ideas to try, based on what this chat is about.',
    'mu-go': 'Plan a song: picks key, tempo and structure from your words.',
    'rt-save': 'Save this routine so it runs by itself at the time you set.',
    's-save': 'Close Settings. What you changed counts already.',
    's-health': 'Check that every part of KryoSuite is working, and fix what is not.',
    's-mcp': 'See and switch the extra tool servers (the add-ons the AI can use).',
    's-models': 'Open the model list file (models.ini) for advanced edits.',
    's-nv': 'The NVIDIA graphics-card setting that decides what happens when memory runs out.',
    's-skills': 'Skills: saved know-how the AI reuses (how you like things done).',
    's-studio': 'Settings for making pictures and video.',
    'mu-bpm': 'Tempo: beats per minute (leave empty to let it choose).',
    'mu-inst': 'Instrumental: music only, no singing.',
    'mu-mode': 'Musical mode: the mood of the scale (major = bright, minor = sad, the rest are in between).',
    'rt-sched': 'What time the routine runs.',
    'rt-missed': 'What to do if the PC was off when the routine should have run.',
    's-ac': 'When a chat has filled this much of its memory, older parts are summed up by themselves so the chat can go on.',
    's-gui': 'On: PC control, Browser and Desktop use the official model, which may refuse things. Off: your own model does it.',
    's-sug': 'Show a few "what next" buttons under answers.',
    's-ws': 'The folder where the AI saves its work by default.',
    's-bp': 'Folders the AI may never open or touch, one per line.',
    's-h': 'The harness new chats use: the program that directs the work and decides how the AI uses tools and files. Leave it if unsure.',
    's-model': 'The model new chats start with.',
    'vp-perchat': 'Each chat remembers its own view (which buttons are shown).',
    'chat-title': 'The name of this chat. Click to rename it.',
    'pv-clear': 'Empty this panel. Nothing is deleted.',
    'panel-close': 'Hide the side panel. Bring it back with the button on the right edge, or Ctrl+\\.',
    'side-btn': 'Show or hide the chat list (Ctrl+Shift+B).',
    'search': 'Find a chat by words in it (Ctrl+F).',
    'attach-btn': 'Add files or pictures to your message.',
    'stop-btn': 'Stop the answer now (Esc).',
    'theme-btn': 'Switch between light and dark.',
    'settings-btn': 'Open Settings.',
    'model': 'Pick the AI model (the brain) for this chat. Click to see the list with speeds.',
    'unload-btn': 'Take the AI model off the graphics card to free its memory. It loads again by itself when you send a message.',
    'more-btn': 'More buttons that are tucked away. Change what shows with View.',
  };
  const DATA = {
    tab: { preview: 'Shows what the AI just made: pictures, files, pages.', engine: 'The Engine room: graphics cards, loaded models and speed, live.',
      status: 'The list of projects: what is done, in progress and waiting. You can only read it here.', explain: 'Type any word or topic, or select text in a chat, and get it explained simply or in detail.',
      ideas: 'Ideas to try next.', gallery: 'Everything you have made: pictures, videos, voices.', jobs: 'Work running in the background right now.',
      routines: 'Jobs that run by themselves on a schedule.', music: 'Song planner, mashups and your music library.',
      help: 'How everything works, in plain words. Search it.', improve: 'Self-improve: tell KryoSuite what is wrong or what you want better, and it fixes itself.' },
    gal: { images: 'Show your pictures.', videos: 'Show your videos.', voices: 'Show your voice clips.' },
    level: { simple: 'Explain it very simply.', normal: 'Explain it normally.', deep: 'Explain it in full detail.' },
    mus: { lib: 'Your music library.', mash: 'Mix two songs together.', plan: 'Plan a new song.' },
    preset: { everyday: 'Show only the everyday buttons. The rest go in the "..." menu.', power: 'Show most buttons.', everything: 'Show every button.' },
    group: { studio: 'Studio: lets this chat make pictures, video, voices and music.', files: 'Files: lets this chat read, write and run things in your folders.',
      desk: 'Desktop: lets this chat see your screen and click and type, like a person would.',
      pc: 'PC control: lets this chat open and switch apps and windows, use the clipboard and read what is on screen.',
      browser: 'Browser: lets this chat open websites in a browser window of its own and click there.' },
    piece: { compare: 'Show the Compare and Export buttons.', engine: 'Show the Engine room tab.', harness: 'Show the harness picker.',
      kill: 'Show the Kill everything button.', kind: 'Show the Method picker: Chat, Workflow, Plan.', meters: 'Show the graphics-card memory bars.',
      modes: (window.KS_OFF || []).includes('game') ? 'Show Priority: AI, Shared.' : 'Show Priority: AI, Shared, Sidekick.', status: 'Show the line that says what the AI is doing.', thinking: 'Show how hard the AI thinks.',
      tools: 'Show the tools row (Studio, Files, ...).', trace: 'Show the small details line under answers.' },
    fix: { users: 'List the programs using the graphics cards right now.' },
  };
  const TEXT = {  // by visible words (labels and summaries)
    'Full control': 'The AI does every step in this chat without asking. Click again to turn it off.',
    'Remember view per chat': 'Each chat remembers which buttons are shown.', 'Open Magic': 'One big box to type or talk, nothing else.',
    'Close': 'Close this.', 'Send': 'Send.', 'Instrumental': 'Music only, no singing.',
  };
  const GENERIC = [  // [test, tip]
    [e => e.matches('[data-showme]'), 'Point to where this is on the screen.'],
    [e => e.matches('[data-open]'), 'Open this file.'],
    [e => e.matches('[data-folder]'), 'Open the folder with this file highlighted.'],
    [e => e.matches('[data-proj]'), e => e.dataset.proj ? 'Open this project. The + starts a new chat in it, the pencil changes its name, folder and instructions. You can also drag a chat onto it.' : 'Show all chats. Drag a chat here to take it out of its project.'],
    [e => e.matches('#help-list summary'), 'Click to read how this works.'],
    [e => e.matches('summary') && e.closest('#tab-status'), 'Click to open or fold this group.'],
    [e => e.matches('summary'), 'Click to open or fold this.'],
    [e => e.matches('.mg-try'), 'Use this example: click and it goes.'],
    [e => e.matches('.mg-things'), 'Your chats and everything you made.'],
    [e => e.matches('.mg-wait'), 'See what waits for your OK.'],
    [e => e.matches('#mg-add'), 'More things KryoSuite can do, and more models.'],
    [e => e.matches('.mg-foot > .mg-new'), 'Start something new. What you made stays saved.'],
    [e => e.matches('.mg-stay'), 'Close this page.'],
    [e => e.matches('.mg-go'), 'Open Developer, the screen with all buttons.'],
    [e => e.matches('#magic button'), 'Click to use this.'],
    [e => e.matches('#eng .chip, .ecard .chip'), 'Live status. Hover the cards below for details.'],
  ];
  const textOf = e => (e.textContent || '').trim().replace(/\s+/g, ' ');  // not innerText: that forces a full layout of every message
  function tipFor(e) {
    if (e.id && ID[e.id]) return ID[e.id];
    for (const k in DATA) { const v = e.dataset && e.dataset[k]; if (v != null && DATA[k][v]) return DATA[k][v]; }
    const inp = e.tagName === 'LABEL' && e.querySelector('input,select');
    if (inp) { const t = tipFor(inp); if (t) return t; }
    const t = textOf(e); if (TEXT[t]) return TEXT[t];
    for (const [test, tip] of GENERIC) if (test(e)) return typeof tip === 'function' ? tip(e) : tip;
    return '';
  }
  const SEL = 'button, a[href], select, input:not([type=hidden]), textarea, label, summary, [data-tab], [data-more-tab], [role=button], [data-proj], .chip';
  const none = new WeakMap();  // controls we have no tip for, with the words they had: looked at again only when the words change
  function fill(root) {
    (root.querySelectorAll ? root.querySelectorAll(SEL) : []).forEach(e => {
      if (e.title && e.title.trim().length >= 4) return;
      if (e.tagName === 'LABEL' && e.querySelector('[title]')) { e.title = e.querySelector('[title]').title; return; }
      const now = e.textContent; if (none.get(e) === now) return;
      const t = tipFor(e); if (t) { e.title = t; const lab = e.closest('label'); if (lab && !lab.title) lab.title = t; } else none.set(e, now);
    });
    document.querySelectorAll('[data-more-tab]').forEach(e => { if (!e.title && DATA.tab[e.dataset.moreTab]) e.title = DATA.tab[e.dataset.moreTab]; });
  }
  let queued = false;
  const run = () => { queued = false; fill(document); };
  const start = () => { run(); new MutationObserver(() => { if (!queued) { queued = true; setTimeout(run, 250); } }).observe(document.body, { childList: true, subtree: true }); };
  window.KSTips = { ID, DATA, TEXT, tipFor, fill };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
