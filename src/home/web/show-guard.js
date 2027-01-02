// KryoSuite. Copyright (C) 2026-2027 KryoWare
// SPDX-License-Identifier: GPL-3.0-or-later
/* KryoSuite. Goes in front of every page we made. Two jobs:
   1. check: opens the page once before anybody sees it and writes down what is really there (errors, missing files, the picture, the 3D scene).
   2. guard: the page a person sees brings a lost 3D picture back by itself; until then there is a photo of it, never a gray screen.
   It also does the small repairs that are safe by plain code: point the camera at the object, switch a light on, give the picture its size. */
(() => {
  if (window.__kryoOn) return; window.__kryoOn = 1;
  const me = document.currentScript, C = window.__kryo || {}, fix = (C.fix || (me && me.dataset.fix) || '').split(' ').filter(Boolean), check = !!C.check;
  let busy = 0, more = 0;
  const R = { errs: [], miss: [], net: [], frames: 0, draws: 0, at: [], gl: 0, nogl: 0, raf: 0 }, raf = window.requestAnimationFrame.bind(window), later = window.setTimeout.bind(window), E = window.addEventListener.bind(window);
  const add = (l, x) => { x = String(x).slice(0, 300); if (l.length < 8 && !l.includes(x)) l.push(x); };
  const calm = t => /ResizeObserver loop|NotAllowedError|play\(\) (failed|request)|user (didn.t )?interact|AudioContext/i.test(t);
  /* ---------- what goes wrong ---------- */
  const err = (t, line) => { if (!calm(t)) add(R.errs, t + (line > (C.lines || 0) ? ' @' + (line - (C.lines || 0)) : '')); };
  const own = u => { try { const x = new URL(u, location.href); return x.host === location.host || /^(blob|data):/.test(x.protocol); } catch (e) { return true; } };
  const file = u => { try { return decodeURIComponent(new URL(u, location.href).pathname.replace(/^\/page\/[^/]+\/[^/]+\//, '')); } catch (e) { return String(u); } };
  const lost = u => /favicon/.test(u) ? 0 : own(u) ? add(R.miss, file(u)) : add(R.net, String(u).slice(0, 160));
  E('error', e => { const t = e.target; if (t && t !== window && (t.src || t.href)) lost(t.src || t.href); else if (e.message) err(e.message, /\/page\//.test(e.filename || '') && !/\.js/.test(e.filename) ? e.lineno : 0); }, true);
  E('unhandledrejection', e => { const t = String(e.reason && e.reason.message || e.reason); if (!/failed to fetch|dynamically imported|^HttpError|fetch for/i.test(t)) err(t, 0); });
  document.addEventListener('securitypolicyviolation', e => { if (/^http/.test(e.blockedURI) && !own(e.blockedURI)) add(R.net, e.blockedURI); });
  if (check) {
    const f = window.fetch; window.fetch = function (u) { const s = u && u.url || String(u); busy++; return f.apply(this, arguments).then(r => { later(() => busy--, 300); if (r.status >= 400) lost(s); return r; }, e => { busy--; lost(s); throw e; }); };
    const xo = XMLHttpRequest.prototype.open; XMLHttpRequest.prototype.open = function (m, u) { busy++; this.addEventListener('loadend', () => { busy--; if (this.status >= 400 || !this.status) lost(u); }); return xo.apply(this, arguments); };
  }
  /* ---------- 3D pictures ---------- */
  const gc = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind, o) {
    if (!/webgl/i.test(kind)) return gc.apply(this, arguments);
    const x = gc.call(this, kind, check ? Object.assign({}, o, { preserveDrawingBuffer: true }) : o);
    if (x && !this._kg) { this._kg = 1; R.gl++; this.addEventListener('webglcontextlost', e => { e.preventDefault(); gone(); }); this.addEventListener('webglcontextrestored', () => { clearTimeout(back); hide(); }); }
    if (!x) { R.nogl++; gone(); }
    return x;
  };
  let main = null, best = -1, want = 0, stale = 0, fitted = 0, lit = 0, seenThings = 0; const ctls = [];
  const things = s => { const l = []; s.traverseVisible(o => { if ((o.isMesh || o.isPoints || o.isLine || o.isSprite) && (o.geometry || o.isSprite)) l.push(o); }); return l; };
  const lights = s => { let n = s.environment ? 1 : 0; s.traverseVisible(o => { if (o.isLight && o.intensity > 0) n++; }); return n; };
  const mats = o => [].concat(o.material || []);
  const dark = m => (m.isMeshStandardMaterial || m.isMeshLambertMaterial || m.isMeshPhongMaterial || m.isMeshToonMaterial) && !m.envMap && !(m.emissive && m.emissiveIntensity !== 0 && m.emissive.getHex() !== 0);
  const ball = o => { if (o.isSprite) { const e = o.matrixWorld.elements; return { c: [e[12], e[13], e[14]], r: o.scale.length() / 2 }; }
    if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere(); const b = o.geometry.boundingSphere.clone().applyMatrix4(o.matrixWorld); return { c: [b.center.x, b.center.y, b.center.z], r: b.radius }; };
  const good = b => b.c.every(isFinite) && isFinite(b.r);
  const inside = (o, cam) => { if (!o.geometry) return false; if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); const p = cam.position.clone().setFromMatrixPosition(cam.matrixWorld).applyMatrix4(o.matrixWorld.clone().invert()); return o.geometry.boundingBox.containsPoint(p); };
  /* is this thing in the camera's view, and how big (1 = half the height of the picture)? */
  function onView(b, cam) {
    const v = cam.position.clone().set(b.c[0], b.c[1], b.c[2]).applyMatrix4(cam.matrixWorld.clone().invert()), m = cam.projectionMatrix.elements, deep = -v.z;
    if (deep + b.r <= cam.near || deep - b.r >= cam.far) return { in: false, size: 0 };
    if (cam.isOrthographicCamera) return { in: Math.abs(v.x * m[0] + m[12]) < 1 + b.r * m[0] && Math.abs(v.y * m[5] + m[13]) < 1 + b.r * m[5], size: b.r * m[5] };
    if (v.length() <= b.r) return { in: true, size: 9 };
    return { in: (Math.abs(v.x) * m[0] - deep) / Math.hypot(1, m[0]) < b.r && (Math.abs(v.y) * m[5] - deep) / Math.hypot(1, m[5]) < b.r, size: b.r * m[5] / Math.max(deep, cam.near) };
  }
  function scene3(s, cam) {
    const l = things(s), out = { things: l.length, nan: 0, seen: 0, size: 0, inside: 0, lights: lights(s), dark: 0, name: '', sum: 0, cam: cam.matrixWorld.elements.concat(cam.projectionMatrix.elements).some(x => !isFinite(x)) ? 1 : 0 };
    for (const o of l) {
      let b; try { b = ball(o); } catch (e) { continue; }
      if (!good(b)) { out.nan++; out.name = out.name || o.name || (o.geometry && o.geometry.type) || o.type; continue; }
      const e = o.matrixWorld.elements; out.sum += b.c[0] + b.c[1] * 1.7 + b.c[2] * 2.3 + e[0] + e[1] * 3 + e[8] * 5;
      if (mats(o).length && mats(o).every(dark)) out.dark++;
      if (out.cam) continue; const v = onView(b, cam); if (!v.in) continue;
      if (!mats(o).some(m => m.side) && inside(o, cam)) { out.inside++; continue; }       /* from the inside a normal wall can't be seen */
      out.seen++; out.size = Math.max(out.size, v.size);
    }
    out.sum = Math.round(cam.matrixWorld.elements.reduce((a, x, i) => a + x * (i + 1), out.sum) * 1e4) / 1e4;
    return out;
  }
  function fit(s, cam) {          /* the whole object in the view, from the side the camera was meant to stand on if that makes sense */
    const l = things(s).map(o => { try { return [o, ball(o)]; } catch (e) { return [o, { c: [NaN], r: NaN }]; } }).filter(x => good(x[1]) && x[1].r > 0); if (!l.length) return false;
    const big = Math.max(...l.map(x => x[1].r)), flat = o => { if (!o.geometry) return false; if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); const g = o.geometry.boundingBox, d = [g.max.x - g.min.x, g.max.y - g.min.y, g.max.z - g.min.z].sort((a, b) => a - b); return d[0] < d[2] / 50; };
    let use = l.filter(x => !(x[1].r === big && (flat(x[0]) || mats(x[0]).some(m => m.side === 1)))); if (!use.length) use = l;     /* not the floor or the sky */
    const lo = [1e99, 1e99, 1e99], hi = [-1e99, -1e99, -1e99]; use.forEach(([, b]) => b.c.forEach((c, i) => { lo[i] = Math.min(lo[i], c - b.r); hi[i] = Math.max(hi[i], c + b.r); }));
    const mid = lo.map((x, i) => (x + hi[i]) / 2), r = Math.max(...lo.map((x, i) => (hi[i] - x) / 2)) * 1.25 || 1, d = cam.position.clone().setFromMatrixPosition(cam.matrixWorld);
    d.set(d.x - mid[0], d.y - mid[1], d.z - mid[2]); if (!isFinite(d.length()) || d.length() < r * 0.3 || Math.abs(d.y) > d.length() * 0.98) d.set(0.5, 0.45, 1); d.normalize();
    if (cam.isOrthographicCamera) { const a = Math.abs((cam.right - cam.left) / (cam.top - cam.bottom)) || 1; cam.top = r; cam.bottom = -r; cam.left = -r * a; cam.right = r * a; cam.zoom = 1; }
    const far = cam.isPerspectiveCamera ? r / Math.sin(Math.atan(Math.tan(cam.fov * Math.PI / 360) * Math.min(1, cam.aspect || 1))) : r * 4, V = cam.position.clone().set(mid[0] + d.x * far, mid[1] + d.y * far, mid[2] + d.z * far);
    if (cam.parent && !cam.parent.isScene) cam.parent.worldToLocal(V); cam.position.copy(V); cam.near = far / 200; cam.far = far * 100 + big * 2; cam.lookAt(mid[0], mid[1], mid[2]); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    ctls.forEach(c => { if (c.target && c.target.set) { c.target.set(mid[0], mid[1], mid[2]); c.maxDistance = Infinity; c.minDistance = 0; } });
    return true;
  }
  const small = c => { const b = c.getBoundingClientRect(); return !c.isConnected || c.width < 2 || c.height < 2 || b.width < 2 || b.height < 2; };
  function mend(r, s, cam) {      /* the safe repairs, before a frame is drawn */
    if (fix.includes('size')) {
      if ((R.frames < 90 || r._kr) && small(r.domElement)) { if (!r.domElement.isConnected) document.body.appendChild(r.domElement); r.setSize(innerWidth, innerHeight); if (small(r.domElement)) r.domElement.style.cssText += ';position:fixed;left:0;top:0;width:100vw;height:100vh'; if (cam.isPerspectiveCamera) { cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); } }
      r._kr = 0; if (cam.isPerspectiveCamera && !(cam.aspect > 0 && isFinite(cam.aspect))) { cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); }
    }
    const T = window.THREE;
    if (fix.includes('light') && !lit && T && !lights(s)) { lit = 1; s.add(new T.HemisphereLight(0xffffff, 0x666677, 2)); const d = new T.DirectionalLight(0xffffff, 2.2); d.position.set(4, 8, 6); s.add(d); }
    if (fix.includes('camera') && fitted < 3) { const n = things(s).length; if (n && n !== seenThings) { seenThings = n; s.updateMatrixWorld(); cam.updateMatrixWorld(); const v = scene3(s, cam); if (!fitted || !v.seen || v.size < 0.03 || v.cam) fitted += fit(s, cam) ? 1 : 0; } }
  }
  function hook(r) {
    if (r._kh) return; r._kh = 1; const draw = r.render; E('resize', () => { r._kr = 1; });
    r.render = function (s, cam) {
      const real = s && s.isScene && cam && (cam.isPerspectiveCamera || cam.isOrthographicCamera), side = r.getRenderTarget && r.getRenderTarget();
      if (real && !(side && main)) {
        if (!main || main.s !== s) { const n = things(s).length; if (n >= best) { best = n; main = { r, s, cam, draw }; } }
        if (main.s === s) { main.cam = cam; R.frames++; if (fix.length) try { mend(r, s, cam); } catch (e) { console.warn('[kryo] ' + e); } }
      }
      if (check && !want && R.draws > 3) { stale = 1; if (real) { s.updateMatrixWorld(); cam.updateMatrixWorld(); } return; }        /* the check only needs the moments it looks at: quick on a slow PC too */
      const out = draw.apply(this, arguments); if (real) { R.draws++; stale = 0; alive(); } return out;
    };
  }
  const T0 = window.__THREE_DEVTOOLS__ = window.__THREE_DEVTOOLS__ || new EventTarget(); T0.addEventListener('observe', e => { const o = e.detail; if (o && o.domElement && typeof o.render === 'function' && o.setSize) hook(o); });
  try { Object.defineProperty(window, 'THREE', { configurable: true, get: () => undefined, set: v => { Object.defineProperty(window, 'THREE', { configurable: true, writable: true, enumerable: true, value: v });
    ['OrbitControls', 'MapControls', 'TrackballControls'].forEach(n => { const O = v && v[n]; if (O) try { v[n] = class extends O { constructor(...a) { super(...a); ctls.push(this); } }; } catch (e) { } }); } }); } catch (e) { }
  /* ---------- the check ---------- */
  const shown = e => { const b = e.getBoundingClientRect(); return b.width > 1 && b.height > 1 && b.bottom > 0 && b.right > 0 && b.top < innerHeight && b.left < innerWidth && getComputedStyle(e).visibility !== 'hidden'; };
  function colours(c) {
    try { const k = document.createElement('canvas'); k.width = 160; k.height = 100; const x = gc.call(k, '2d', { willReadFrequently: true }); x.drawImage(c, 0, 0, 160, 100); const a = x.getImageData(0, 0, 160, 100).data, m = new Map(); let h = 7;
      for (let i = 0; i < a.length; i += 4) { const q = a[i + 3] < 8 ? -1 : (a[i] >> 3) << 10 | (a[i + 1] >> 3) << 5 | a[i + 2] >> 3; m.set(q, (m.get(q) || 0) + 1); h = (h * 31 + q) | 0; } return { one: Math.round(Math.max(...m.values()) / 16) / 10, h }; } catch (e) { return { one: 0, h: 0 }; }
  }
  const go = /\b(start|play|begin|go|launch|new game)\b/i, starter = () => [...document.querySelectorAll('button,a,[onclick],[role=button],input[type=button]')].find(x => shown(x) && go.test(x.innerText || x.value || ''));
  function moment() {
    if (stale && main) try { main.draw.call(main.r, main.s, main.cam); stale = 0; } catch (e) { err(e.message, 0); }
    const cs = [...document.querySelectorAll('canvas')].sort((a, b) => b.width * b.height - a.width * a.height), c = cs.find(shown) || cs[0], m = { text: (document.body && document.body.innerText || '').trim().length, pics: [...document.images, ...document.querySelectorAll('svg,video,audio')].filter(shown).length, ask: document.querySelectorAll('button,input,select,textarea').length };
    const none = on => ({ part: 0, one: 100, hash: 0, gl: true, on });
    if (main && small(main.r.domElement)) m.canvas = none(main.r.domElement.isConnected);
    else if (c) { const b = c.getBoundingClientRect(), k = colours(c); m.canvas = { part: Math.round(100 * b.width * b.height / (innerWidth * innerHeight)), one: k.one, hash: k.h, gl: !!c._kg, on: true }; }
    else if (R.gl) m.canvas = none(false);
    if (main) try { m.scene = scene3(main.s, main.cam); } catch (e) { m.scene = null; }
    R.at.push(m);
  }
  if (check) {
    /* signs of life: a slow PC gets all the time it needs, only a page that has gone silent has got stuck */
    console.log('KRYOTICK'); setInterval(() => console.log('KRYOTICK'), 1000);
    window.requestAnimationFrame = f => { R.raf++; return raf(f); };
    const gaps = [150, 250, 400, 450, 450];      /* a real clock: a frame has none of its own to turn faster */
    const next = i => later(() => { want = 1; let did = 0; const now = () => { if (did) return; did = 1; want = 0; moment();
      if (i === 1) { const b = starter(); if (b) { R.start = 1; try { b.click(); } catch (e) { } } }
      if (i === 2) ['ArrowRight', ' '].forEach(k => ['keydown', 'keyup'].forEach(n => { try { (document.activeElement || document.body).dispatchEvent(new KeyboardEvent(n, { key: k, code: k === ' ' ? 'Space' : k, bubbles: true })); } catch (e) { } }));
      const m = R.at[R.at.length - 1], none = m.scene ? !m.scene.things : m.canvas ? m.canvas.one >= 99.9 : m.text < 2;
      if (i === gaps.length - 1 && more < (busy > 0 || document.readyState !== 'complete' ? 40 : none ? 5 : 0)) { more++; console.log('KRYOTICK'); return next(i); }      /* still loading, or nothing there yet: a little longer */
      R.end = i === gaps.length - 1; console.log('KRYOCHECK ' + btoa(unescape(encodeURIComponent(JSON.stringify(R)))) + ' KRYOEND'); if (R.end) parent.postMessage({ kryo: 'done' }, '*'); else next(i + 1); }; raf(() => raf(now)); later(now, 150); }, gaps[i]);
    next(0);
    return;
  }
  /* ---------- the page a person sees ---------- */
  var back = 0, cover = null, told = 0, tries = +(/kryo-again-(\d+)/.exec(window.name) || [0, 0])[1];
  const post = k => { if (window.parent !== window) parent.postMessage({ kryo: k }, '*'); }, up = () => post('alive');
  /* a second pair of eyes, for the rare case that the check could not run: does it stumble or stay empty right here? */
  const wrong = () => { try { const v = main && scene3(main.s, main.cam); return R.errs.length || v && (!v.things || v.cam || !v.seen) || R.gl && main && !R.draws || document.body && !document.querySelector('canvas,img,svg,video,audio,button,input') && !document.body.innerText.trim(); } catch (e) { return false; } };
  [1500, 4000].forEach(t => later(() => { if (wrong() && !cover) post('bad'); }, t));
  function alive() { if (check || told) return; told = 1; if (tries) later(() => { window.name = ''; }, 20000); hide(); up(); }
  function hide() { if (cover) cover.remove(); cover = null; }
  function again() { window.name = 'kryo-again-' + (tries + 1); location.reload(); }
  function gone() {          /* the 3D picture is lost or could not start, for example while the AI needs the whole graphics card */
    if (check) return; clearTimeout(back);
    if (!cover) { cover = document.createElement('div'); cover.id = 'kryo-photo'; cover.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:#fff;color:#334;font:20px/1.5 Segoe UI,sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;text-align:center';
      cover.innerHTML = '<img alt="" style="max-width:100%;max-height:75%;object-fit:contain"><div>This is a photo. The moving picture is coming back.</div>'; const i = cover.firstChild; i.onerror = () => { i.remove(); if (cover) cover.lastChild.textContent = 'One moment, the picture is coming back.'; }; i.src = C.still || 'data:,';
      if (tries >= 3) { const b = document.createElement('button'); b.textContent = 'Show it again'; b.style.cssText = 'font:20px Segoe UI,sans-serif;padding:10px 28px;border-radius:14px;border:0;background:#2a6df4;color:#fff;cursor:pointer'; b.onclick = again; cover.appendChild(b); }
      document.documentElement.appendChild(cover); up(); }
    back = later(again, Math.min(60000, 4000 * 2 ** tries));
  }
  E('load', () => later(() => { if (R.nogl && !R.draws) return; if (!R.gl) alive(); else later(alive, 2500); }, 60));
})();
