// room.js - Raumplan: Geraete und Anzeigen (Pixel-Matrix, API-Anzeige) im Grundriss platzieren (Seite /raum). Nur ein Plan, aufs Licht wirkt er nicht.
(function () {
  'use strict';
  const SM = window.SM;
  const $ = id => document.getElementById(id);
  const NS = 'http://www.w3.org/2000/svg';
  const COLOR = { bars: '#ff7a59', wash: '#7d8cff', spot: '#cfd3e6', locked: '#ff5fa2', fx: '#c58bff', uv: '#a066ff', ambient: '#2fd4c6', nano: '#3ddc6a', display: '#5ec8ff' };
  const BAND = '#ffc83d';
  let room = null, devs = [], sel = null, dirty = false, drag = null;

  const byName = n => devs.find(d => d.name === n.split('#')[0]);
  const color = k => { const d = byName(k); return d && d.line && d.group === 'ambient' && k.startsWith('effektband') ? BAND : COLOR[(d || {}).group] || '#aab'; };
  const isDisp = k => !!(byName(k) || {}).display;              // Anzeige (Pixel-Matrix, API-Anzeige): Bildschirm, kein Licht
  const isLine = k => room.items[k].len > 0 && !isDisp(k);       // bei Anzeigen ist len die Breite des Bildschirms
  const part = k => k.includes('#') ? ' (' + k.split('#')[1] + ')' : '';
  const label = k => { const d = byName(k); return d ? (d.nr ? d.nr + ' · ' : '') + d.label + part(k) : k; };
  const short = k => { const d = byName(k); return d ? (d.short || d.label) + part(k) : k; };
  const snap = v => $('snap').checked ? Math.round(v * 10) / 10 : Math.round(v * 1000) / 1000;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  function setDirty(on) { dirty = on; $('dirty').textContent = on ? ' •' : ''; }
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  function draw() {
    const svg = $('plan'), W = room.w, H = room.h, m = 0.5;
    svg.setAttribute('viewBox', (-m) + ' ' + (-m) + ' ' + (W + 2 * m) + ' ' + (H + 2 * m));
    // Safari (iPad) rechnet die Hoehe eines SVG ohne Groesse nicht aus dem viewBox: 150 px, der Plan wird ein Streifen
    svg.style.aspectRatio = (W + 2 * m) + ' / ' + (H + 2 * m);
    svg.innerHTML = '';
    el('rect', { x: 0, y: 0, width: W, height: H, fill: '#12131c', stroke: '#5a5f76', 'stroke-width': 0.05 }, svg);
    for (let x = 0.5; x < W; x += 0.5) el('line', { x1: x, y1: 0, x2: x, y2: H, stroke: x % 1 ? '#1a1c28' : '#24273a', 'stroke-width': 0.012 }, svg);
    for (let y = 0.5; y < H; y += 0.5) el('line', { x1: 0, y1: y, x2: W, y2: y, stroke: y % 1 ? '#1a1c28' : '#24273a', 'stroke-width': 0.012 }, svg);
    const t1 = el('text', { x: W / 2, y: -0.15, fill: '#889', 'font-size': 0.2, 'text-anchor': 'middle' }, svg); t1.textContent = W + ' m';
    const t2 = el('text', { x: -0.15, y: H / 2, fill: '#889', 'font-size': 0.2, 'text-anchor': 'end', 'dominant-baseline': 'middle' }, svg); t2.textContent = H + ' m';
    const keys = Object.keys(room.items).sort((a, b) => isLine(b) - isLine(a));   // Streifen unten, Punkte obenauf
    for (const k of keys) {
      const it = room.items[k], c = color(k), on = k === sel;
      const g = el('g', { transform: 'translate(' + it.x + ' ' + it.y + ') rotate(' + it.rot + ')', style: 'cursor:grab' }, svg);
      g.dataset.k = k;
      if (isDisp(k)) {                                           // Bildschirm von oben: schmaler Balken quer zur Blickrichtung
        const bw = Math.max(it.len, 0.2);
        el('line', { x1: 0, y1: 0, x2: 0.32, y2: 0, stroke: c, 'stroke-width': 0.03, opacity: 0.8 }, g);
        el('rect', { x: -0.05, y: -bw / 2, width: 0.1, height: bw, rx: 0.02, fill: '#0d0e16', stroke: on ? '#fff' : c, 'stroke-width': on ? 0.045 : 0.03 }, g);
        el('rect', { x: -0.2, y: -bw / 2 - 0.12, width: 0.5, height: bw + 0.24, fill: 'transparent' }, g);
      } else if (it.len > 0) {
        el('line', { x1: -it.len / 2, y1: 0, x2: it.len / 2, y2: 0, stroke: c, 'stroke-width': on ? 0.12 : 0.08, 'stroke-linecap': 'round' }, g);
        el('line', { x1: -it.len / 2, y1: 0, x2: it.len / 2, y2: 0, stroke: 'transparent', 'stroke-width': 0.22 }, g);
        el('circle', { cx: 0, cy: 0, r: 0.1, fill: c, stroke: on ? '#fff' : 'none', 'stroke-width': 0.03 }, g);
        if (on) {                                        // ausgewaehlter Streifen: Enden A und B (Einmessen), sonst wo Pixel 1 ist
          const dd = byName(k), ab = dd && dd.pixels;
          const marks = ab ? [[-it.len / 2, 'A'], [it.len / 2, 'B']] : [[it.rev ? it.len / 2 : -it.len / 2, '1']];
          for (const [sx, tx] of marks) {
            el('circle', { cx: sx, cy: 0, r: 0.12, fill: '#fff' }, g);
            const one = el('text', { x: sx, y: 0.045, 'font-size': 0.14, 'text-anchor': 'middle', fill: '#000' }, g); one.textContent = tx;
          }
        }
      } else {
        el('line', { x1: 0, y1: 0, x2: 0.32, y2: 0, stroke: c, 'stroke-width': 0.03, opacity: 0.8 }, g);   // Blickrichtung
        el('circle', { cx: 0, cy: 0, r: on ? 0.17 : 0.14, fill: c, stroke: on ? '#fff' : '#0d0e16', 'stroke-width': 0.03 }, g);
        el('circle', { cx: 0, cy: 0, r: 0.35, fill: 'transparent' }, g);
      }
      const ln = isLine(k);
      const ty = ln ? (it.y < 0.4 ? 0.3 : -0.14) : (it.y < 0.4 ? 0.36 : -0.22);   // an der oberen Wand darunter
      const half = isDisp(k) ? Math.max(it.len, 0.2) / 2 * Math.abs(Math.cos(it.rot * Math.PI / 180)) : 0;   // Bildschirm: Name neben dem Balken
      const tyd = half ? (it.y < 0.4 ? half + 0.2 : -half - 0.1) : ty;
      const flat = ln && it.rot % 180 === 0;             // waagrechter Streifen: Name am linken Ende, die Mitte bleibt frei
      const anchor = flat ? 'start' : ln ? 'middle' : it.x < 0.7 ? 'start' : it.x > W - 0.7 ? 'end' : 'middle';
      const ax = flat ? it.x - it.len / 2 + 0.6 : anchor === 'start' ? it.x - 0.15 : anchor === 'end' ? it.x + 0.15 : it.x;
      const tx = el('text', { x: ax, y: it.y + tyd, fill: on ? '#fff' : '#cfd3e6', 'font-size': 0.15, 'text-anchor': anchor, 'pointer-events': 'none' }, svg);
      tx.textContent = short(k);
    }
    drawFree();
    drawSel();
  }

  function drawFree() {
    const box = $('free');
    box.innerHTML = '';
    const missing = devs.filter(d => !room.items[d.name]);
    if (!missing.length) { box.innerHTML = '<p class="dim">Alle Geräte stehen im Plan.</p>'; return; }
    for (const d of missing) {
      const b = document.createElement('button');
      b.innerHTML = '<span class="dot"></span>';
      b.firstChild.style.background = COLOR[d.group] || '#aab';
      b.appendChild(document.createTextNode(label(d.name)));
      b.onclick = () => { room.items[d.name] = { x: snap(room.w / 2), y: snap(room.h / 2), rot: 0, len: d.line ? 2 : d.size || 0 }; sel = d.name; setDirty(true); draw(); };
      box.appendChild(b);
    }
  }

  function num(lab, val, step, set) {
    const r = document.createElement('div');
    r.className = 'row';
    r.innerHTML = '<label></label><input type="number">';
    r.firstChild.textContent = lab;
    const i = r.lastChild;
    i.step = step; i.value = val;
    i.onchange = () => { const v = parseFloat(i.value); if (isFinite(v)) { set(v); setDirty(true); draw(); } };
    return r;
  }
  function btn(text, fn, title) {
    const b = document.createElement('button');
    b.textContent = text;
    if (title) b.title = title;
    b.onclick = () => { fn(); setDirty(true); draw(); };
    return b;
  }

  function drawSel() {
    const B = $('sel');
    if (!sel || !room.items[sel]) {
      B.innerHTML = '<h3>Gerät</h3><p class="dim">Ein Gerät im Plan antippen und ziehen. Fehlende Geräte unten antippen, sie kommen in die Mitte.</p>';
      return;
    }
    const it = room.items[sel], d = byName(sel);
    B.innerHTML = '<h3></h3>';
    B.firstChild.textContent = label(sel);
    B.appendChild(num('X (m von links)', it.x, 0.1, v => { it.x = clamp(v, 0, room.w); }));
    B.appendChild(num('Y (m von oben)', it.y, 0.1, v => { it.y = clamp(v, 0, room.h); }));
    B.appendChild(num(isLine(sel) ? 'Drehung (Grad)' : 'Blickrichtung (Grad)', it.rot, 15, v => { it.rot = ((v % 360) + 360) % 360; }));
    const rr = document.createElement('div');
    rr.className = 'row';
    rr.appendChild(btn('↺ 15°', () => { it.rot = (it.rot + 345) % 360; }));
    rr.appendChild(btn('↻ 15°', () => { it.rot = (it.rot + 15) % 360; }));
    rr.appendChild(btn('90°', () => { it.rot = (it.rot + 90) % 360; }, 'Um 90 Grad drehen'));
    B.appendChild(rr);
    B.appendChild(num(isDisp(sel) ? 'Breite des Bildschirms (m)' : 'Länge (m, 0 = Punkt)', it.len, 0.1, v => { it.len = clamp(v, 0, Math.max(room.w, room.h)); }));
    const r2 = document.createElement('div');
    r2.className = 'row';
    if (d && d.line && !sel.includes('#')) {
      r2.appendChild(btn('+ Stück', () => {
        let n = 2;
        while (room.items[d.name + '#' + n] && n < 9) n++;
        if (n > 9) return;
        room.items[d.name + '#' + n] = { x: it.x, y: clamp(it.y + 0.5, 0, room.h), rot: it.rot, len: it.len };
        sel = d.name + '#' + n;
      }, 'Ein weiteres Stück desselben Streifens, zum Beispiel das zweite Segment des Effektbands'));
    }
    if (d && (d.line || d.name === 'nanoleaf' || d.name === 'api_anzeige')) r2.appendChild(btn('Richtung umdrehen', () => { if (it.rev) delete it.rev; else it.rev = true; },
      'Welches Ende der erste Pixel ist (Punkt mit 1): wichtig für das Radar, das das Effektband Pixel für Pixel ansteuert'));
    r2.appendChild(btn('Aus dem Plan', () => { delete room.items[sel]; sel = null; }));
    B.appendChild(r2);
    if (d && d.pixels && it.len > 0) B.appendChild(calBox(sel, it, d));
    if (isDisp(sel)) {
      const p = document.createElement('p');
      p.className = 'dim';
      p.textContent = 'Anzeige: nur im Plan eingezeichnet, aufs Licht und den Show-Assistenten wirkt sie nicht.';
      B.appendChild(p);
    }
  }

  // Effektband einmessen (29.11.2026, Wunsch von Markus): ein heller Punkt auf einer LED des echten Bands, mit dem Regler schieben;
  // steht er am Ende A (bzw. B) dieses Stücks, die LED dort merken. Das Radar legt die LEDs dann genau so auf das Stück.
  let cal = null, calSend = 0, calTimer = 0, ebCal = null;
  async function calCmd(v) {
    try { await fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ eb_cal: v }) }); }
    catch (e) { SM.toast('Einmessen: ' + e.message, 4000); }
  }
  function calPush() {                                      // hoechstens 10 mal pro Sekunde senden
    clearTimeout(calTimer);
    const wait = Math.max(0, 100 - (Date.now() - calSend));
    calTimer = setTimeout(() => { calSend = Date.now(); if (cal) calCmd({ name: cal.name, px: cal.px }); }, wait);
  }
  function calBox(k, it, d) {
    const box = document.createElement('div');
    box.className = 'calbox';
    box.style.cssText = 'margin-top:10px;padding:8px;border:1px solid #2e3550;border-radius:8px';
    const on = cal && cal.key === k;
    const count = ebCal && ebCal.name === d.name ? ebCal.count : 0;
    const max = Math.max(1, (count || 2000) - 1);
    const head = document.createElement('div');
    head.innerHTML = '<b>Einmessen (LED für LED)</b> <span class="dim" style="font-size:13px">' +
      (typeof it.px0 === 'number' || typeof it.px1 === 'number'
        ? 'Ende A = ' + (typeof it.px0 === 'number' ? 'LED ' + it.px0 : 'noch offen') + ', Ende B = ' + (typeof it.px1 === 'number' ? 'LED ' + it.px1 : 'noch offen')
        : 'noch nicht eingemessen') + '</span>';
    box.appendChild(head);
    const row = document.createElement('div'); row.className = 'row';
    const go = document.createElement('button');
    go.textContent = on ? 'Einmessen beenden' : 'Einmessen';
    go.title = 'Am echten Band leuchtet ein heller Punkt auf einer LED. Mit dem Regler schieben, bis er an Ende A bzw. B dieses Stücks steht (A und B sind im Plan beschriftet).';
    go.onclick = () => {
      if (on) { cal = null; calCmd(null); } else { cal = { key: k, name: d.name, px: typeof it.px0 === 'number' ? it.px0 : 0 }; calCmd({ name: d.name, px: cal.px }); }
      draw();
    };
    row.appendChild(go);
    box.appendChild(row);
    if (on) {
      const lab = document.createElement('div');
      lab.style.cssText = 'margin:6px 0;font-variant-numeric:tabular-nums';
      const show = () => { lab.textContent = 'LED ' + cal.px + (count ? ' von ' + count : '') + (ebCal && ebCal.err ? ' · ' + ebCal.err : ''); };
      if (ebCal && ebCal.warn) {                            // WLED verschiebt die LEDs (DMX-Startadresse): Hinweis
        const w = document.createElement('p'); w.style.cssText = 'color:#ffcf7a;font-size:13px;margin:4px 0'; w.textContent = ebCal.warn; box.appendChild(w);
      }
      show();
      const sl = document.createElement('input');
      sl.type = 'range'; sl.min = 0; sl.max = max; sl.step = 1; sl.value = cal.px; sl.style.width = '100%';
      sl.oninput = () => { cal.px = +sl.value; show(); calPush(); };
      box.appendChild(lab); box.appendChild(sl);
      const r3 = document.createElement('div'); r3.className = 'row';
      for (const s of [-10, -1, 1, 10]) {
        const b = document.createElement('button');
        b.textContent = (s > 0 ? '+' : '−') + Math.abs(s);
        b.style.minWidth = '48px';
        b.onclick = () => { cal.px = Math.max(0, Math.min(max, cal.px + s)); sl.value = cal.px; show(); calPush(); };
        r3.appendChild(b);
      }
      box.appendChild(r3);
      const r4 = document.createElement('div'); r4.className = 'row';
      r4.appendChild(btn('Ende A = diese LED', () => { it.px0 = cal.px; }, 'Der Punkt steht am Ende A dieses Stücks'));
      r4.appendChild(btn('Ende B = diese LED', () => { it.px1 = cal.px; }, 'Der Punkt steht am Ende B dieses Stücks'));
      r4.appendChild(btn('Einmessung löschen', () => { delete it.px0; delete it.px1; }, 'Wieder nach den Segmenten von WLED'));
      box.appendChild(r4);
      const p = document.createElement('p'); p.className = 'dim'; p.style.fontSize = '13px';
      p.textContent = 'Danach Speichern. Geht das Band in der Mitte einer Wand oder um eine Ecke weiter, mit „+ Stück“ teilen und jedes Stück einzeln einmessen. Nach 60 s ohne Bedienung endet das Einmessen von selbst.';
      box.appendChild(p);
    }
    return box;
  }

  // Antippen = Geraet leuchtet am echten Licht 3 s weiss auf (30.11.2026, Wunsch von Markus: welcher Wash ist welcher?)
  function identOn() { try { return localStorage.getItem('raumident') !== '0'; } catch (e) { return true; } }
  function identify(k) {
    fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ identify: k }) }).catch(() => {});
  }

  function pt(e) {
    const svg = $('plan'), p = svg.createSVGPoint();
    p.x = e.clientX; p.y = e.clientY;
    return p.matrixTransform(svg.getScreenCTM().inverse());
  }

  function bind() {
    const svg = $('plan');
    svg.addEventListener('pointerdown', e => {
      const g = e.target.closest('g[data-k]');
      if (!g) { sel = null; draw(); return; }
      const k = g.dataset.k, p = pt(e), it = room.items[k];
      sel = k;
      drag = { k, dx: it.x - p.x, dy: it.y - p.y, moved: false };
      svg.setPointerCapture(e.pointerId);
      draw();
    });
    svg.addEventListener('pointermove', e => {
      if (!drag) return;
      const p = pt(e), it = room.items[drag.k];
      it.x = clamp(snap(p.x + drag.dx), 0, room.w);
      it.y = clamp(snap(p.y + drag.dy), 0, room.h);
      drag.moved = true;
      setDirty(true);
      draw();
    });
    const end = () => {
      if (drag && !drag.moved && identOn()) identify(drag.k);   // angetippt (nicht gezogen): am echten Licht aufleuchten lassen
      drag = null;
    };
    svg.addEventListener('pointerup', end);
    svg.addEventListener('pointercancel', end);
    $('rw').onchange = () => { room.w = clamp(parseFloat($('rw').value) || room.w, 1, 40); setDirty(true); draw(); };
    $('rh').onchange = () => { room.h = clamp(parseFloat($('rh').value) || room.h, 1, 40); setDirty(true); draw(); };
    $('bsave').onclick = save;
    $('bflipx').onclick = () => flip(true);
    $('bflipy').onclick = () => flip(false);
    window.addEventListener('beforeunload', e => { if (dirty) { e.preventDefault(); e.returnValue = ''; } });
    document.addEventListener('keydown', e => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); }
    });
  }

  // Ganzen Plan spiegeln: Positionen und Richtungen
  function flip(horiz) {
    for (const it of Object.values(room.items)) {
      if (horiz) { it.x = Math.round((room.w - it.x) * 1000) / 1000; it.rot = (540 - it.rot) % 360; }
      else { it.y = Math.round((room.h - it.y) * 1000) / 1000; it.rot = (360 - it.rot) % 360; }
    }
    setDirty(true);
    draw();
  }

  async function save() {
    try {
      const r = await SM.cmd('room_save', { room });
      room = r.room;
      setDirty(false);
      hint();
      draw();
      SM.toast('Raumplan gespeichert');
    } catch (e) { SM.toast('Nicht gespeichert: ' + e.message, 6000); }
  }

  function hint() {
    $('hint').textContent = room.guess ? 'Das ist ein erster Vorschlag aus deiner Beschreibung. Bitte die Geräte an ihren richtigen Platz ziehen und speichern.' : '';
  }

  // Radar (29.11.2026, Idee von Markus): Strahl und Leuchten wie am Licht, aus denselben Angaben gerechnet (radar.py)
  let radar = null, radarRaf = 0, lastA = null, actx = null;
  // Sonar-Ping (29.11.2026, Wunsch von Markus: wie die Echo-Peilung im U-Boot): Sinuston mit weichem Einsatz und langem Ausklingen,
  // dahinter zwei leisere Echos. Nur im Browser, WebAudio braucht einmal einen Tipp (Knopf Radar oder Haken Ping).
  function pingOn() { try { return localStorage.getItem('radarping') !== '0'; } catch (e) { return true; } }
  function audio() {
    if (!actx) { try { actx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { actx = null; } }
    if (actx && actx.state === 'suspended') actx.resume().catch(() => {});
    return actx;
  }
  function ping() {
    const c = audio(); if (!c || c.state !== 'running') return;
    const t = c.currentTime, out = c.createGain();
    out.gain.value = 0.35; out.connect(c.destination);
    const echo = c.createDelay(1.0), fb = c.createGain(), lp = c.createBiquadFilter();
    echo.delayTime.value = 0.45; fb.gain.value = 0.4; lp.type = 'lowpass'; lp.frequency.value = 1100;
    echo.connect(lp); lp.connect(fb); fb.connect(echo); lp.connect(out);
    for (const [f, a] of [[620, 1], [1240, 0.1]]) {            // Grundton und leiser Oberton (Rueckmeldung: 1180 Hz war viel zu hoch)
      const o = c.createOscillator(), g = c.createGain();
      o.type = 'sine'; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(f * 0.985, t + 1.6);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(a, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0008, t + 2.6);
      o.connect(g); g.connect(out); g.connect(echo);
      o.start(t); o.stop(t + 2.7);
    }
    setTimeout(() => { try { out.disconnect(); fb.disconnect(); } catch (e) { /* schon weg */ } }, 5000);
  }
  function pingAngle() {
    const n = room.items.nanoleaf;
    return n ? angOf(n.x, n.y) : 0;
  }
  const TAU = Math.PI * 2;
  const angOf = (x, y) => (Math.atan2(x - room.w / 2, -(y - room.h / 2)) % TAU + TAU) % TAU;
  function pts(it, disp) {
    if (!(it.len > 0)) return [[it.x, it.y]];
    const k = Math.max(2, Math.floor(it.len / 0.25) + 1), r = (it.rot + (disp ? 90 : 0)) * Math.PI / 180, out = [];   // Bildschirm: quer
    for (let i = 0; i < k; i++) { const f = (i / (k - 1) - 0.5) * it.len; out.push([it.x + Math.cos(r) * f, it.y + Math.sin(r) * f]); }
    return out;
  }
  function radarFrame() {
    radarRaf = 0;
    const svg = $('plan');
    let g = svg.querySelector('#radarg');
    if (!radar) { if (g) g.remove(); return; }
    if (!g) { g = el('g', { id: 'radarg', 'pointer-events': 'none' }, svg); }
    g.innerHTML = '';
    const cx = room.w / 2, cy = room.h / 2, R = Math.hypot(room.w, room.h) / 2;
    for (let r = R / 4; r <= R + 0.01; r += R / 4) el('circle', { cx, cy, r, fill: 'none', stroke: '#3cff78', 'stroke-opacity': 0.18, 'stroke-width': 0.02 }, g);
    const t = Date.now() / 1000, a = (((t - radar.t0 / 1000) / radar.s) * TAU) % TAU;
    if (lastA !== null && pingOn()) {                       // Strahl ueber das Nanoleaf (sonst oben): Ping
      const p = pingAngle(), d1 = ((p - lastA) % TAU + TAU) % TAU, d2 = ((a - lastA) % TAU + TAU) % TAU;
      if (d2 < Math.PI && d1 <= d2 && d1 > 0) ping();
    }
    lastA = a;
    for (let i = 0; i < 14; i++) {                          // Strahl mit Nachzieher
      const aa = a - i * 0.03 - Math.PI / 2;
      el('line', { x1: cx, y1: cy, x2: cx + Math.cos(aa) * R, y2: cy + Math.sin(aa) * R, stroke: '#3cff78', 'stroke-opacity': 0.5 * (1 - i / 14), 'stroke-width': 0.04 }, g);
    }
    const noRadar = new Set(devs.filter(d => d.radar === false).map(d => d.name));   // Laser, Nebel: am Licht nie
    for (const k of Object.keys(room.items)) {
      if (noRadar.has(k.split('#')[0])) continue;
      for (const [x, y] of pts(room.items[k], isDisp(k))) {
        const since = (((a - angOf(x, y)) % TAU + TAU) % TAU) / TAU * radar.s;
        const v = t - radar.t0 / 1000 < since ? 0 : Math.max(0, (Math.exp(-since / radar.glow) - (radar.cut || 0.04)) / (1 - (radar.cut || 0.04)));
        if (v > 0.03) el('circle', { cx: x, cy: y, r: 0.22, fill: '#3cff78', 'fill-opacity': 0.75 * v }, g);
      }
    }
    radarRaf = requestAnimationFrame(radarFrame);
  }
  let radarWarned = '';
  function radarShow() {
    if (radar && radar.warn && radar.warn !== radarWarned) { radarWarned = radar.warn; SM.toast(radar.warn, 9000); }
    $('bradar').textContent = radar ? 'Radar aus' : 'Radar';
    $('bradar').classList.toggle('on', !!radar);
    if (radar && !radarRaf) radarRaf = requestAnimationFrame(radarFrame);
    if (!radar) { lastA = null; radarFrame(); }
  }
  async function radarPoll() {
    try {
      const st = await (await fetch('/api/state', { cache: 'no-store' })).json(); radar = st.radar || null;
      const was = JSON.stringify(ebCal); ebCal = st.eb_cal || null;
      if (cal && !ebCal) { cal = null; draw(); }            // von selbst beendet (60 s ohne Bedienung)
      else if (cal && JSON.stringify(ebCal) !== was && ebCal && (ebCal.count || ebCal.err)) {   // Zahl der LEDs kam: Regler neu
        const a = document.activeElement; if (!(a && a.type === 'range')) drawSel();
      }
    } catch (e) { /* weiter versuchen */ }
    radarShow();
    setTimeout(radarPoll, 1500);
  }
  async function radarToggle() {
    audio();                                                // Tipp: Ton darf jetzt starten
    if (!radar && dirty) await save();                     // Radar rechnet mit dem gespeicherten Plan
    try {
      const r = await fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ radar: !radar }) });
      if (!r.ok) throw new Error(r.statusText);
      const st = await (await fetch('/api/state', { cache: 'no-store' })).json(); radar = st.radar || null; radarShow();
    } catch (e) { SM.toast('Radar: ' + e.message, 5000); }
  }

  async function main() {
    const r = await SM.cmd('room', {});
    room = r.room; devs = r.devices;
    $('rw').value = room.w; $('rh').value = room.h;
    hint();
    bind();
    draw();
    $('bradar').onclick = radarToggle;
    $('rping').checked = pingOn();
    $('rident').checked = identOn();
    $('rident').onchange = () => { try { localStorage.setItem('raumident', $('rident').checked ? '1' : '0'); } catch (e) { /* */ } };
    $('rping').onchange = () => { try { localStorage.setItem('radarping', $('rping').checked ? '1' : '0'); } catch (e) { /* */ } if ($('rping').checked) { audio(); ping(); } };
    radarPoll();
  }
  main().catch(e => { $('hint').textContent = 'Raumplan nicht ladbar: ' + e.message; });
})();
