// band.js - Seite Effektband (/effektband): Vorschau der eigenen Effekte (band_fx.py), Probe mit kuenstlicher Musik, Schalter.
(function () {
  'use strict';
  let EN = false, demo = '', M = null;
  const $ = id => document.getElementById(id);
  const LAB_EN = ['Auto', 'Plain colour', 'Colour clouds', 'Starry sky', 'Level', 'Wave', 'Beat pulse', 'Scanner', 'Carousel', 'Build-up', 'Explosion', 'Rain', 'Fire', 'Rainbow', 'Spectrum', 'Balls', 'Disco', 'Thunderstorm', 'Ping-pong', 'Spiral', 'Crash', 'Fireworks', 'Whirl', 'Colour fall', 'Wall change'];

  async function cmd(d) {
    const r = await fetch('/api/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
    if (!r.ok) { const j = await r.json().catch(() => ({})); alert(j.error || r.statusText); }
  }
  const set = (k, v) => cmd({ set: { [k]: v } });

  function paintLang() {
    document.documentElement.lang = EN ? 'en' : 'de';
    document.querySelectorAll('[data-en]').forEach(el => {
      if (el.dataset.de === undefined) el.dataset.de = el.textContent;
      el.textContent = EN ? el.dataset.en : el.dataset.de;
    });
  }

  function buttons(m) {
    if (!$('pat').children.length) {
      const mk = (box, name, fn) => { const b = document.createElement('button'); b.textContent = name; b.onclick = fn; box.appendChild(b); };
      m.effects.forEach((n, i) => {
        const name = EN ? LAB_EN[i] || n : n;
        mk($('pat'), name, () => set('band_effect', i));
        mk($('demo'), i ? name : (EN ? 'live (show)' : 'Live (Show)'), () => { demo = i ? m.keys[i] : ''; });
      });
    }
    [...$('pat').children].forEach((b, i) => b.classList.toggle('on', i === m.sel));
    [...$('demo').children].forEach((b, i) => b.classList.toggle('on', (i ? m.keys[i] : '') === demo));
    $('on').classList.toggle('on', m.on > 0.5); $('off').classList.toggle('on', !(m.on > 0.5));
    if (document.activeElement !== $('br')) { $('br').value = Math.round(m.bright * 100); }
    if (document.activeElement !== $('gm')) { $('gm').value = m.gamma; }
    $('brv').textContent = $('br').value + ' %'; $('gmv').textContent = Number($('gm').value).toFixed(1);
  }

  function draw(m) {                                  // Draufsicht auf den Raum: jedes Stueck an seinem Platz im Raumplan
    const cv = $('pv'), dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
    if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    const c = cv.getContext('2d');
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, W, H);
    const pts = m.pieces.flatMap(p => [p.a, p.b]);
    if (!pts.length) return;
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), P = 28;
    const X = x => x1 - x0 < 0.2 ? W / 2 : P + (x - x0) / (x1 - x0) * (W - 2 * P), Y = y => y1 - y0 < 0.2 ? H / 2 : P + (y - y0) / (y1 - y0) * (H - 2 * P);
    for (const p of m.pieces) {
      const raw = atob(p.px), n = p.n, dx = (X(p.b[0]) - X(p.a[0])) / n, dy = (Y(p.b[1]) - Y(p.a[1])) / n;
      const r = Math.max(2.5, Math.hypot(dx, dy) * 0.6);
      for (const [size, a] of [[r * 4, 0.16], [r, 1]]) {
        c.globalAlpha = a;
        for (let i = 0; i < n; i++) {
          const R = raw.charCodeAt(3 * i), G = raw.charCodeAt(3 * i + 1), B = raw.charCodeAt(3 * i + 2);
          if (a < 1 && R + G + B < 30) continue;
          c.fillStyle = 'rgb(' + (R + G + B < 12 ? '26,26,32' : R + ',' + G + ',' + B) + ')';
          c.beginPath(); c.arc(X(p.a[0]) + dx * (i + 0.5), Y(p.a[1]) + dy * (i + 0.5), size, 0, 7); c.fill();
        }
      }
      c.globalAlpha = 1;
    }
  }

  function status(m) {
    let t;
    if (m.dry) t = EN ? 'Dry run: preview only, nothing is sent' : 'Trockenlauf: nur Vorschau, es wird nichts gesendet';
    else if (!(m.on > 0.5)) t = EN ? 'The strip runs its WLED presets, this is only a preview' : 'Am Band laufen die WLED-Presets, hier ist nur die Vorschau';
    else if (m.err) t = (EN ? 'Strip does not answer, presets are running: ' : 'Band antwortet nicht, es laufen die Presets: ') + m.err;
    else if (!m.ready) t = EN ? 'Connecting to the strip …' : 'Verbinde mit dem Band …';
    else t = (EN ? 'Sending to the strip · ' : 'Sendet ans Band · ') + m.count + ' LEDs' + (m.errors ? ' · ' + m.errors + (EN ? ' errors' : ' Fehler') : '');
    const i = m.keys.indexOf(m.effect);
    if (!demo && i > 0) t += (EN ? ' · now: ' + LAB_EN[i] : ' · gerade: ' + m.effects[i]);
    if (!demo && !m.pieces.some(p => /[^A]/.test(p.px.replace(/=/g, '')))) t += EN ? ' · dark without music: tap an effect under Try out' : ' · ohne Musik dunkel: unten bei Ausprobieren einen Effekt antippen';
    if (m.warn) t += ' · ' + m.warn;
    $('st').textContent = t;
  }

  async function poll() {
    try {
      M = await fetch('/api/band' + (demo ? '?demo=' + demo : ''), { cache: 'no-store' }).then(r => r.json());
      if (M.error) throw new Error(M.error);
      buttons(M); draw(M); status(M);
    } catch (e) { $('st').textContent = EN ? 'No effect strip found or Light-Butler not reachable' : 'Kein Effektband gefunden oder Light-Butler nicht erreichbar'; }
    setTimeout(poll, document.hidden ? 1500 : 60);
  }

  fetch('/api/nav', { cache: 'no-store' }).then(r => r.json()).then(d => { EN = d.lang === 'en'; }).catch(() => {}).then(() => { paintLang(); poll(); });
  $('on').onclick = () => set('band_on', 1);
  $('off').onclick = () => set('band_on', 0);
  $('br').onchange = () => { set('band_bright', $('br').value / 100); $('br').blur(); };
  $('gm').onchange = () => { set('band_gamma', Number($('gm').value)); $('gm').blur(); };
})();
