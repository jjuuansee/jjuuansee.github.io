// Constelación de nodos del fondo de la portada, dibujada en un hilo aparte (Web Worker + OffscreenCanvas):
// así el hilo principal de la página queda libre para el scroll, los clics y el texto, aunque el equipo sea lento.
// Mensajes que recibe de effects.js: canvas (inicio), size, colors, m (puntero), lim (dónde empieza Contacto), run.
"use strict";

const TAU = Math.PI * 2, R = Math.random;
const D = 120, MR = 160, AL = 4, HUES = 5, PICK = [0, 1, 2, 3, 0, 1, 4];
// niveles de detalle: si el equipo no llega a los cuadros por segundo pedidos, se baja uno
const LEVELS = [
  { area: 12000, max: 100, halo: true, fps: 30 },
  { area: 17000, max: 70, halo: false, fps: 30 },
  { area: 26000, max: 42, halo: false, fps: 20 },
  { area: 40000, max: 26, halo: false, fps: 12 },
];

let canvas, x, w = 0, h = 0, W = 0, H = 0, level = 0, lim = 1e9, run = true, blank = false;
let rgb = Array(HUES).fill("128,128,128");
const m = { x: 0, y: 0, in: false };
let P = [];
const buckets = Array.from({ length: HUES * AL }, () => []), near = Array.from({ length: HUES }, () => []);

const node = () => ({ x: R() * w, y: R() * h, vx: (R() - 0.5) * 24, vy: (R() - 0.5) * 24, h: PICK[Math.floor(R() * PICK.length)] });
const fit = () => {
  // al cambiar el tamaño (por ejemplo la barra del navegador en el celular) los nodos se reacomodan, no se rehacen
  const L = LEVELS[level], n = Math.max(14, Math.min(L.max, Math.round((w * h) / L.area)));
  if (W && H) P.forEach((p) => { p.x *= w / W; p.y *= h / H; });
  while (P.length < n) P.push(node());
  P.length = n;
  W = w; H = h;
};
const resize = (s) => {
  w = s.w; h = s.h;
  canvas.width = Math.max(1, Math.round(w * s.d));
  canvas.height = Math.max(1, Math.round(h * s.d));
  x.setTransform(s.d, 0, 0, s.d, 0, 0);
  fit();
  blank = false;
};

const draw = (dt) => {
  const top = Math.min(h, lim);
  if (top <= 0) { if (!blank) { x.clearRect(0, 0, w, h); blank = true; } return; }
  blank = false;
  for (const p of P) {
    if (m.in) {
      const ex = m.x - p.x, ey = m.y - p.y, d = Math.hypot(ex, ey);
      if (d < MR && d > 1) { p.vx += (ex / d) * 18 * dt; p.vy += (ey / d) * 18 * dt; }
    }
    const sp = Math.hypot(p.vx, p.vy);
    if (sp > 30) { p.vx *= 30 / sp; p.vy *= 30 / sp; }
    p.x += p.vx * dt; p.y += p.vy * dt;
    if (p.x < 0 || p.x > w) { p.vx *= -1; p.x = Math.min(w, Math.max(0, p.x)); }
    if (p.y < 0 || p.y > h) { p.vy *= -1; p.y = Math.min(h, Math.max(0, p.y)); }
  }
  buckets.forEach((b) => { b.length = 0; });
  near.forEach((b) => { b.length = 0; });
  for (let i = 0; i < P.length; i++) {
    const a = P[i];
    if (a.y > top + D) continue;
    for (let j = i + 1; j < P.length; j++) {
      const b = P[j], dx = a.x - b.x, dy = a.y - b.y;
      if (dx > D || dx < -D || dy > D || dy < -D) continue;
      const d2 = dx * dx + dy * dy;
      if (d2 < D * D) buckets[a.h * AL + Math.min(AL - 1, Math.floor((1 - Math.sqrt(d2) / D) * AL))].push(a.x, a.y, b.x, b.y);
    }
    if (m.in && Math.abs(a.x - m.x) < MR && Math.abs(a.y - m.y) < MR) near[a.h].push(a.x, a.y);
  }
  // todos los trazos de un mismo color y transparencia van en un solo camino: unas 20 llamadas de dibujo por cuadro
  x.clearRect(0, 0, w, h);
  x.lineWidth = 1;
  buckets.forEach((b, k) => {
    if (!b.length) return;
    x.strokeStyle = `rgba(${rgb[Math.floor(k / AL)]},${((((k % AL) + 0.6) / AL) * 0.58).toFixed(3)})`;
    x.beginPath();
    for (let q = 0; q < b.length; q += 4) { x.moveTo(b[q], b[q + 1]); x.lineTo(b[q + 2], b[q + 3]); }
    x.stroke();
  });
  near.forEach((b, k) => {
    if (!b.length) return;
    x.strokeStyle = `rgba(${rgb[k]},0.4)`;
    x.beginPath();
    for (let q = 0; q < b.length; q += 2) { x.moveTo(b[q], b[q + 1]); x.lineTo(m.x, m.y); }
    x.stroke();
  });
  const halo = LEVELS[level].halo;
  for (let k = 0; k < HUES; k++) {
    if (halo) {
      x.fillStyle = `rgba(${rgb[k]},0.16)`; x.beginPath();
      for (const p of P) if (p.h === k && p.y < top) { x.moveTo(p.x + 6, p.y); x.arc(p.x, p.y, 6, 0, TAU); }
      x.fill();
    }
    x.fillStyle = `rgba(${rgb[k]},0.95)`; x.beginPath();
    for (const p of P) if (p.h === k && p.y < top) { x.moveTo(p.x + 2.5, p.y); x.arc(p.x, p.y, 2.5, 0, TAU); }
    x.fill();
  }
};

// bucle propio del hilo: respeta los cuadros por segundo del nivel y baja el detalle si el ritmo real no alcanza
const raf = typeof requestAnimationFrame === "function" ? requestAnimationFrame : (f) => setTimeout(() => f(performance.now()), 16);
let last = 0, acc = 0, gap = 0, since = 0, looping = false;
const loop = (now) => {
  if (!run) { looping = false; return; }
  const raw = last ? now - last : 16;
  last = now;
  acc += raw;
  const target = 1000 / LEVELS[level].fps;
  if (acc >= target - 4) {
    const dt = Math.min(0.1, acc / 1000);
    gap = gap ? gap * 0.9 + acc * 0.1 : target;
    acc = 0;
    draw(dt);
    since += dt;
    if (since > 2.5 && gap > target * 1.5 && level < LEVELS.length - 1) { level++; fit(); since = 0; gap = 0; }
  }
  raf(loop);
};
const start = () => { if (!looping) { looping = true; last = 0; acc = 1e3; since = 0; gap = 0; raf(loop); } };

onmessage = (e) => {
  const d = e.data;
  if (d.canvas) {
    canvas = d.canvas;
    x = canvas.getContext("2d");
    if (d.low) level = 1;
    rgb = d.colors; lim = d.lim;
    resize(d.size);
    start();
    return;
  }
  if (!canvas) return;
  if (d.size) resize(d.size);
  if (d.colors) rgb = d.colors;
  if (d.m) { m.x = d.m[0]; m.y = d.m[1]; m.in = !!d.m[2]; }
  if ("lim" in d) lim = d.lim;
  if ("run" in d) { run = d.run; if (run) start(); }
};
