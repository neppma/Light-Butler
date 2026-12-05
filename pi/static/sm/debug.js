// debug.js - DMX-Debugger: jeder Kanal einzeln. Die Seite hält ihn am Leben (Totmann, siehe dmx_debug.py).
(function () {
  'use strict';
  const SM = window.SM, $ = id => document.getElementById(id), esc = SM.esc;
  let holding = false, holdChain = Promise.resolve();
  let armed = false, values = new Array(512).fill(0), pending = {}, timer = null, fixtures = [];

  const inputs = new Map();                 // Kanal -> [Regler, Zahl, Zeile]
  function show(s) {
    if (!s) return;
    const was = armed;
    armed = !!s.armed;
    values = s.values || values;
    $('arm').classList.toggle('on', armed);
    $('arm').textContent = armed ? 'Debug AN: ausschalten' : 'Debug einschalten';
    $('rows').classList.toggle('live', armed);
    $('hold').disabled = !armed;
    if (!armed) { holding = false; $('hold').classList.remove('on'); }
    if (was && !armed) { pending = {}; SM.toast(s.blackout ? 'BLACKOUT: Debug aus' : 'Debug aus', 3000); }
    $('st').textContent = armed ? 'An. Die Show ruht auf der DMX-Kette, oben im Panel steht DMX-DEBUG AN.' : (s.blackout ? 'Aus: BLACKOUT ist an.' : 'Aus. Die Show steuert das Licht.');
    for (const [ch, x] of inputs) {
      if (document.activeElement === x[0] || document.activeElement === x[1] || pending[ch] !== undefined) continue;
      const v = values[ch - 1] || 0;
      x[0].value = v; x[1].value = v; x[2].classList.toggle('nz', v > 0);
    }
  }
  const flush = () => {
    timer = null;
    const send = pending;
    pending = {};
    if (Object.keys(send).length) SM.cmd('debug_set', { values: send }).then(show).catch(e => SM.toast(e.message));
  };
  function setChannel(ch, v) {
    v = SM.clamp(Math.round(+v) || 0, 0, 255);
    pending[ch] = v;
    const x = inputs.get(ch);
    if (x) { x[0].value = v; x[1].value = v; x[2].classList.toggle('nz', v > 0); }
    if (!timer) timer = setTimeout(flush, 40);
  }
  // Taster: drücken = alles 0, loslassen = wieder die Regler. Der Reihe nach senden, sonst könnte ein spätes Loslassen zuerst ankommen.
  function setHold(on) {
    if (on === holding || (on && !armed)) return;
    holding = on;
    $('hold').classList.toggle('on', on);
    $('hold').textContent = on ? 'DUNKEL: loslassen = Werte zurück' : 'Kurz dunkel (halten)';
    holdChain = holdChain.then(() => SM.cmd('debug_hold', { on })).catch(e => SM.toast(e.message));
  }
  function render() {
    const R = $('rows'), sel = $('fx').value;
    R.innerHTML = '';
    inputs.clear();
    const rows = [];
    if (sel === 'all') for (let c = 1; c <= 512; c++) rows.push({ ch: c, name: 'Kanal ' + c, desc: '' });
    else {
      const f = fixtures.find(x => x.name === sel);
      for (const m of f.map) rows.push({ ch: f.address + m.ch - 1, name: m.param, desc: f.desc[m.param] || '' });
    }
    for (const r of rows) {
      const d = document.createElement('div');
      d.className = 'dr';
      d.innerHTML = '<i>' + r.ch + '</i><span>' + esc(r.name) + '</span><input type="range" min="0" max="255" step="1" value="0"><input type="number" min="0" max="255" value="0">' + (r.desc ? '<small>' + esc(r.desc) + '</small>' : '');
      const [rg, nu] = d.querySelectorAll('input');
      rg.oninput = () => setChannel(r.ch, rg.value);
      nu.onchange = () => setChannel(r.ch, nu.value);
      inputs.set(r.ch, [rg, nu, d]);
      R.appendChild(d);
    }
    show({ armed, values });
  }
  async function main() {
    const m = await SM.get('/api/sm/meta');
    fixtures = m.fixtures.filter(f => !f.target);
    const want = new URLSearchParams(location.search).get('fx') || 'laser';
    $('fx').innerHTML = fixtures.map(f => '<option value="' + esc(f.name) + '"' + (f.name === want ? ' selected' : '') + '>' + esc((f.nr ? f.nr + ' · ' : '') + f.label + ' (DMX ' + f.address + '–' + (f.address + f.channels - 1) + ')') + '</option>').join('') + '<option value="all">Alle Kanäle 1 bis 512</option>';
    $('fx').onchange = render;
    $('arm').onclick = () => SM.cmd('debug_arm', { on: !armed }).then(show).catch(e => SM.toast(e.message, 5000));
    $('zero').onclick = () => { const a = {}; for (let c = 1; c <= 512; c++) a[c] = 0; pending = {}; SM.cmd('debug_set', { values: a }).then(show).catch(e => SM.toast(e.message)); };
    const H = $('hold');
    H.addEventListener('pointerdown', e => { e.preventDefault(); try { H.setPointerCapture(e.pointerId); } catch (x) { /* schon weg */ } setHold(true); });
    for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) H.addEventListener(t, () => setHold(false));
    H.addEventListener('contextmenu', e => e.preventDefault());
    document.addEventListener('keydown', e => { if (e.code === 'Space' && !e.repeat && e.target.tagName !== 'INPUT' && e.target.tagName !== 'SELECT') { e.preventDefault(); setHold(true); } });
    document.addEventListener('keyup', e => { if (e.code === 'Space') setHold(false); });
    window.addEventListener('blur', () => setHold(false));
    render();
    show(await SM.cmd('debug_state'));
    setInterval(() => { SM.cmd(armed ? 'debug_beat' : 'debug_state').then(show).catch(() => { $('st').textContent = 'Keine Verbindung: Nach 2 s schaltet der Light-Butler den Debugger aus.'; }); }, 400);
    window.addEventListener('pagehide', () => { if (armed && navigator.sendBeacon) navigator.sendBeacon('/api/sm/cmd', JSON.stringify({ op: 'debug_arm', on: false })); });
  }
  main().catch(e => SM.toast(e.message, 8000));
})();

// Reaktionstest (29.11.2026, Washes reagierten nicht aufs Radar): Show-Befehl react_test, Stand aus /api/state
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const cmd = async d => {
    const r = await fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
    if (!r.ok) throw new Error((await r.text()) || r.statusText);
  };
  let filled = false;
  async function poll() {
    try {
      const st = await (await fetch('/api/state', { cache: 'no-store' })).json();
      if (!filled && st.react_fx) {
        $('rfx').innerHTML = st.react_fx.map(f => '<option value="' + SM.esc(f.name) + '">' +            // Nummer und Startadresse (Wunsch von Markus:
          SM.esc((f.nr ? 'Nr. ' + f.nr + ' · ' : '') + f.label + ' · Adresse ' + f.address + (f.target ? ' (' + f.target + ')' : '')) + '</option>').join('');   // alle Washes hiessen gleich)
        $('rfx').innerHTML += (st.react_all || []).map(a => '<option value="' + SM.esc(a.name) + '">' +            // 30.11.2026: alle eines Typs
          SM.esc('Alle ' + a.n + ' gleichzeitig · ' + a.label) + '</option>').join('');                              // zugleich (Radar)
        const w = st.react_fx.find(f => /wash|4in1|rgbuv/i.test(f.name + f.label));
        if (w) $('rfx').value = w.name;
        $('rpats').innerHTML = (st.react_phases || []).map(p => '<button data-ph="' + SM.esc(p[0]) + '" style="text-align:left;min-height:44px"><b>' + SM.esc(p[0]) + '</b> · ' + SM.esc(p[1]) + '</button>').join('');
        $('rpats').onclick = e => {                                     // ein Muster antippen: laeuft bis zum naechsten oder Stopp
          const b = e.target.closest('[data-ph]');
          if (b) cmd({ react_test: { name: $('rfx').value, phase: b.dataset.ph } }).catch(er => SM.toast('Reaktionstest: ' + er.message, 5000));
        };
        filled = true;
      }
      const R = st.react_test;
      const rf = R && (st.react_fx || []).find(f => f.name === R.name);
      const ra = R && (st.react_all || []).find(a => a.name === R.name);
      $('rst').textContent = R ? (rf && rf.nr ? 'Nr. ' + rf.nr + ', Adresse ' + rf.address + ' · ' : '') + (ra ? 'Alle ' + ra.n + ' gleichzeitig · ' : '') + 'Muster ' + R.phase + ': ' + R.label + (R.only ? ' (läuft bis Stopp)' : ' (noch ' + Math.ceil(R.left) + ' s)') : '';
      for (const b of $('rpats').children) b.style.outline = R && R.phase === b.dataset.ph ? '3px solid #ff9f1a' : '';
      $('rgo').disabled = !!R; $('rstop').disabled = !R;
    } catch (e) { /* weiter versuchen */ }
    setTimeout(poll, 300);
  }
  $('rgo').onclick = () => cmd({ react_test: $('rfx').value }).catch(e => SM.toast('Reaktionstest: ' + e.message, 5000));
  $('rstop').onclick = () => cmd({ react_test: null }).catch(() => {});
  poll();
})();

// Matrix-Test (02.12.2026, Wunsch von Markus: zwei gedruckte 4x4-Diffusoren vergleichen): Befehl matrix_test, Stand aus /api/matrix
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const COL = [['rot', 'Rot'], ['gruen', 'Grün'], ['blau', 'Blau'], ['weiss', 'Weiß'], ['aus', 'Aus']];
  const PAT = [['voll', 'Ganzes Feld'], ['schach', 'Schachbrett'], ['zelle', 'Eine Zelle'], ['spalten', 'Jede 2. Spalte'], ['farben', 'Vier Farben'], ['stufen', 'Vier Stufen']];
  let T = null, M = null, which = 'a', same = true;
  const cmd = async d => {
    const r = await fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ matrix_test: d }) });
    if (!r.ok) SM.toast('Matrix-Test: ' + ((await r.json().catch(() => ({}))).error || r.statusText), 5000);
    poll();
  };
  const field = (k, v) => cmd(same ? { a: v, b: v } : { [k]: v });
  const btn = (box, text, fn) => { const b = document.createElement('button'); b.textContent = text; b.onclick = fn; box.appendChild(b); return b; };
  const mark = (b, on) => { b.style.outline = on ? '3px solid #ff9f1a' : ''; b.disabled = !T; };

  for (const [k, n] of PAT) btn($('mpat'), n, () => cmd({ pattern: k })).dataset.k = k;
  for (const k of ['a', 'b']) {
    btn($('mwhich'), 'Feld ' + k.toUpperCase(), () => { which = k; show(); }).dataset.k = k;
    const d = document.createElement('div');
    d.id = 'mf_' + k;
    d.innerHTML = '<div class="dim mfh"></div><div class="row mfc"></div><div class="row mfl"></div>';
    $('mfields').appendChild(d);
    for (const [c, n] of COL) btn(d.querySelector('.mfc'), n, () => field(k, { color: c })).dataset.c = c;
    for (const l of [25, 50, 75, 100]) btn(d.querySelector('.mfl'), l + ' %', () => field(k, { level: l })).dataset.l = l;
  }
  for (const [n, dx, dy] of [['←', -1, 0], ['→', 1, 0], ['↑', 0, -1], ['↓', 0, 1]]) {
    btn($('marr'), n, () => T && cmd({ [which]: { x: T[which].x + dx, y: T[which].y + dy } }));
  }
  $('msame').onclick = () => { same = !same; if (same && T) cmd({ b: { color: T.a.color, level: T.a.level } }); show(); };
  $('mgo').onclick = () => cmd({});
  $('mstop').onclick = () => cmd(null);
  $('mpv').onclick = e => {
    if (!T || !M) return;
    const r = $('mpv').getBoundingClientRect();
    cmd({ [which]: { x: Math.floor((e.clientX - r.left) / r.width * M.w) - 2, y: Math.floor((e.clientY - r.top) / r.height * M.h) - 2 } });
  };

  function show() {
    $('mgo').disabled = !!T; $('mstop').disabled = !T;
    for (const b of $('mpat').children) mark(b, T && T.pattern === b.dataset.k);
    for (const b of $('mwhich').children) mark(b, which === b.dataset.k);
    for (const b of $('marr').children) b.disabled = !T;
    mark($('msame'), same);
    for (const k of ['a', 'b']) {
      const d = $('mf_' + k);
      d.style.display = same && k === 'b' ? 'none' : '';
      d.querySelector('.mfh').textContent = same ? 'Feld A und B' : 'Feld ' + k.toUpperCase();
      for (const b of d.querySelectorAll('.mfc button')) mark(b, T && T[k].color === b.dataset.c);
      for (const b of d.querySelectorAll('.mfl button')) mark(b, T && T[k].level === Number(b.dataset.l));
    }
    let t = T ? 'Test läuft' : '';
    if (M && !M.ip) t = 'Keine Adresse (Einstellungen → Pixel-Matrix)';
    else if (M && M.dry) t = 'Trockenlauf: nur Vorschau';
    else if (M && T && M.reach === false) t = 'Matrix antwortet nicht';
    $('mst').textContent = t;
  }

  function draw() {
    const cv = $('mpv');
    if (cv.width !== M.w || cv.height !== M.h) { cv.width = M.w; cv.height = M.h; }
    const raw = T ? atob(M.px) : '', c = cv.getContext('2d'), img = c.createImageData(M.w, M.h);
    for (let i = 0, j = 0; j < img.data.length; i += 3, j += 4) {
      for (let q = 0; q < 3; q++) img.data[j + q] = T ? raw.charCodeAt(i + q) : 0;
      img.data[j + 3] = 255;
    }
    c.putImageData(img, 0, 0);
    if (T) for (const k of ['a', 'b']) {
      c.strokeStyle = which === k ? '#ff9f1a' : '#556'; c.lineWidth = 0.4;
      c.strokeRect(T[k].x - 0.5, T[k].y - 0.5, 5, 5);
    }
  }

  let busy = false;
  async function poll() {
    if (busy) return;
    busy = true;
    try {
      const r = await fetch('/api/matrix', { cache: 'no-store' });
      if (r.ok) { M = await r.json(); T = M.test; draw(); show(); }
    } catch (e) { /* weiter versuchen */ }
    busy = false;
  }
  show();
  poll();
  setInterval(() => { if (!document.hidden) poll(); }, 700);
})();
