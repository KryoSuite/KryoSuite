// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* The sounds of KryoSuite's own look (0.2.17): short, soft, round. Made here from plain tones, by the numbers below; no file and no recording is used.
   The same handles as sound.js, so themes.js works with either. */
window.KryoSound = (() => {
  // one line per tone: [starts at s, pitch Hz, glides to Hz, loudness, falls off in s, softness of the start s, share of the octave above]
  const TONES = {
    send: [[0, 587, 622, .5, .05, .003, .2], [.055, 880, 932, .55, .085, .003, .2]],
    step: [[0, 740, 720, .34, .045, .003, .15]],
    done: [[0, 587.3, 587.3, .5, .16, .005, .22], [.11, 880, 880, .55, .3, .005, .2], [.112, 1174.7, 1174.7, .16, .34, .008, .1]],
    ask: [[0, 659.3, 659.3, .5, .14, .006, .2], [.15, 784, 784, .55, .26, .006, .2], [.62, 659.3, 659.3, .38, .14, .006, .2], [.77, 784, 784, .42, .3, .006, .2]],
    oops: [[0, 293.7, 288, .6, .13, .006, .35], [.15, 220, 212, .65, .26, .006, .35]],
    open: [[0, 420, 620, .3, .06, .008, .12]], close: [[0, 600, 400, .28, .06, .008, .12]], tap: [[0, 520, 470, .34, .03, .002, .15]],
    keep: [[0, 698.5, 698.5, .42, .08, .004, .2], [.075, 1046.5, 1046.5, .42, .17, .004, .15]], key: [[0, 380, 330, .2, .016, .0015, .1]]
  };
  const CLICK = { send: .10, step: .08, open: .05, tap: .16, keep: .07, key: .12 };      // a tiny touch of noise at the very start, like a well made switch
  function make(name, rate) {
    const list = TONES[name], len = Math.ceil(rate * Math.max(...list.map(t => t[0] + t[4] * 7 + .02))), out = new Float32Array(len);
    for (const [at, a, b, v, fall, soft, oct] of list) {
      let p = 0; for (let i = Math.round(at * rate), t = 0; i < len; i++, t += 1 / rate) {
        p += 2 * Math.PI * (b + (a - b) * Math.exp(-t / (fall * .8))) / rate; const env = Math.min(1, t / soft) ** 2 * Math.exp(-t / fall);
        out[i] += v * env * (Math.sin(p) + oct * Math.sin(2 * p) * Math.exp(-t / (fall * .4)) + .05 * Math.sin(3 * p) * Math.exp(-t / (fall * .2)));
      }
    }
    if (CLICK[name]) { let s = 7, low = 0; for (let i = 0; i < rate * .012; i++) { s = s * 16807 % 2147483647; low += ((s / 1073741823.5 - 1) - low) * .25; out[i] += CLICK[name] * low * Math.exp(-i / rate / .0022) * Math.min(1, i / (rate * .0006)); } }
    const end = Math.round(rate * .012); for (let i = 0; i < end; i++) out[len - 1 - i] *= i / end;
    for (let i = 0; i < len; i++) out[i] = Math.tanh(out[i] * .25);
    return out;
  }
  let ac = null, out = null, on = false, keys = false; const made = {};
  const wake = () => { if (!ac) { ac = new AudioContext({ latencyHint: 'interactive' }); out = ac.createGain(); out.gain.value = .85; out.connect(ac.destination); } return ac.resume(); };
  return {
    make, NAMES: Object.keys(TONES), get on() { return on; }, get keys() { return keys; },
    async turn(v) { on = v; if (v) await wake(); }, setKeys(v) { keys = v; }, theme() { }, async movie() { return 0; }, quiet() { },
    async ui(name, vol = 1, rate = 1, force = false) {
      if (!on || !ac || !TONES[name] || name === 'key' && !force) return;      // no typing sound here: this look stays calm
      if (!made[name]) { const d = make(name, ac.sampleRate); made[name] = ac.createBuffer(1, d.length, ac.sampleRate); made[name].copyToChannel(d, 0); }
      const n = ac.createBufferSource(), g = ac.createGain(); n.buffer = made[name]; n.playbackRate.value = rate; g.gain.value = vol; n.connect(g); g.connect(out); n.start();
      return { began: performance.now(), stop(s = .1) { g.gain.setTargetAtTime(0, ac.currentTime, s / 3); n.stop(ac.currentTime + s * 2); } };
    },
    get state() { return { on, keys, theme: 'kryosuite', playing: false, ctx: ac && ac.state, loaded: Object.keys(made).length }; }
  };
})();
