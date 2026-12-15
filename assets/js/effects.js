// Efectos animados: fondos (constelación, juego de la vida), figuras en vivo (red neuronal, descenso por gradiente,
// convolución, terminal), el detector de turbinas, texto que se descifra y cifras que cuentan.
// Cada efecto corre solo mientras está en pantalla. Con "reducir movimiento" los fondos no se dibujan
// y las figuras quedan quietas en un cuadro representativo.
(() => {
  const root = document.documentElement;
  const LANG = (root.lang || "en").slice(0, 2);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const TAU = Math.PI * 2, R = Math.random;
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const gauss = () => Math.sqrt(-2 * Math.log(R() + 1e-12)) * Math.cos(TAU * R());
  const dec = (v, d) => (LANG === "en" ? v.toFixed(d) : v.toFixed(d).replace(".", ","));
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const MONO = '"JetBrains Mono", ui-monospace, monospace';
  const NB = " ";

  const STR = {
    en: {
      layers: ["input", "hidden", "hidden", "output"], opt: ["gradient descent", "momentum", "Adam"], min: "minimum",
      kernels: ["Edges", "Sobel", "Blur"], conv: ["input", "3×3 filter", "output"],
      term: ["24 configurations · patient-grouped split", "training", "best single model (aug B, plain CE): F1 0.986",
        "averaging probabilities", "F1 on the internal test: 0.992", "F1 on the external test: 0.869  (prior shift)"],
      det: ["WIND-TURBINE EARLY WARNING", "illustrative · synthetic data", "open: z > 5 in 15 of 30 samples",
        "close: z < 2.5 sustained for 6 h", "alert opens",
        "EWMA-smoothed z-score of one vibration channel vs. its own healthy baseline (same wind bin)",
        "location consensus", "in alert", " ≥ max(3, 30%) → notice"],
    },
    es: {
      layers: ["entrada", "oculta", "oculta", "salida"], opt: ["descenso por gradiente", "momentum", "Adam"], min: "mínimo",
      kernels: ["Bordes", "Sobel", "Desenfoque"], conv: ["entrada", "filtro 3×3", "salida"],
      term: ["24 configuraciones · división agrupada por paciente", "entrenando", "mejor modelo individual (aug B, CE plana): F1 0,986",
        "promediando probabilidades", "F1 en el test interno: 0,992", "F1 en el test externo: 0,869  (cambio de prior)"],
      det: ["ALERTA TEMPRANA EN AEROGENERADORES", "ilustrativo · datos sintéticos", "abre: z > 5 en 15 de 30 muestras",
        "cierra: z < 2,5 durante 6 h", "se abre la alerta",
        "z suavizado (EWMA) de un canal vs. su línea base sana (mismo rango de viento)",
        "consenso por zona", "en alerta", " ≥ máx(3, 30%) → aviso"],
    },
    fr: {
      layers: ["entrée", "cachée", "cachée", "sortie"], opt: ["descente de gradient", "momentum", "Adam"], min: "minimum",
      kernels: ["Contours", "Sobel", "Flou"], conv: ["entrée", "filtre 3×3", "sortie"],
      term: ["24 configurations · découpage groupé par patient", "entraînement", `meilleur modèle seul (aug B, CE simple)${NB}: F1 0,986`,
        "moyenne des probabilités", `F1 sur le test interne${NB}: 0,992`, `F1 sur le test externe${NB}: 0,869  (décalage de prior)`],
      det: ["DÉTECTION PRÉCOCE · ÉOLIENNES", "illustratif · données synthétiques", `ouverture${NB}: z > 5 pour 15 des 30 derniers points`,
        `fermeture${NB}: z < 2,5 pendant 6 h`, "l'alerte s'ouvre",
        "z lissé (EWMA) d'un canal comparé à sa propre référence saine (même plage de vent)",
        "consensus par zone", "en alerte", ` ≥ max(3, 30${NB}%) → avis`],
    },
    pt: {
      layers: ["entrada", "oculta", "oculta", "saída"], opt: ["gradiente descendente", "momentum", "Adam"], min: "mínimo",
      kernels: ["Bordas", "Sobel", "Desfoque"], conv: ["entrada", "filtro 3×3", "saída"],
      term: ["24 configurações · divisão agrupada por paciente", "treinando", "melhor modelo individual (aug B, CE simples): F1 0,986",
        "calculando a média das probabilidades", "F1 no teste interno: 0,992", "F1 no teste externo: 0,869  (mudança de prior)"],
      det: ["ALERTA PRECOCE EM AEROGERADORES", "ilustrativo · dados sintéticos", "abre: z > 5 em 15 de 30 amostras",
        "fecha: z < 2,5 por 6 h", "alerta aberto",
        "z suavizado (EWMA) de um canal vs. sua linha de base saudável (mesma faixa de vento)",
        "consenso por local", "em alerta", " ≥ máx(3, 30%) → aviso"],
    },
  };
  const T = STR[LANG] || STR.en;

  // ---------- colores del tema (se releen al cambiar de tema) ----------
  const C = {};
  let themeV = 0;
  const swatch = document.createElement("div");
  swatch.hidden = true;
  swatch.innerHTML = ["text", "muted", "faint", "line", "card", "bg-2", "accent", "good", "warm"]
    .map((k) => `<i data-k="${k}" style="color:var(--${k})"></i>`).join("");
  document.body.append(swatch);
  const stills = [];
  const readColors = () => {
    swatch.querySelectorAll("i").forEach((el) => {
      C[el.dataset.k] = (getComputedStyle(el).color.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number);
    });
    themeV++;
    stills.forEach((fx) => fx.frame(fx.t, 0));
  };
  const col = (k, a = 1) => `rgba(${C[k]},${a})`;

  // ---------- lienzo que sigue el tamaño de su contenedor ----------
  const canvasIn = (el) => {
    const c = document.createElement("canvas");
    c.setAttribute("aria-hidden", "true");
    el.append(c);
    const s = { c, x: c.getContext("2d"), w: 0, h: 0, d: 1, v: 0, m: { x: 0, y: 0, in: false }, onfit: null };
    const fit = () => {
      const r = el.getBoundingClientRect();
      s.d = Math.min(devicePixelRatio || 1, 2);
      s.w = r.width; s.h = r.height;
      c.width = Math.max(1, Math.round(r.width * s.d));
      c.height = Math.max(1, Math.round(r.height * s.d));
      s.x.setTransform(s.d, 0, 0, s.d, 0, 0);
      s.v++;
      if (s.onfit) s.onfit();
    };
    new ResizeObserver(fit).observe(el);
    fit();
    return s;
  };
  const track = (s, area) => {
    area.addEventListener("pointermove", (e) => {
      const r = s.c.getBoundingClientRect();
      s.m.x = e.clientX - r.left; s.m.y = e.clientY - r.top; s.m.in = true;
    }, { passive: true });
    area.addEventListener("pointerleave", () => { s.m.in = false; });
  };
  const tag = (x, text, X, Y, color) => {
    x.font = `12px ${MONO}`;
    const w = x.measureText(text).width + 14;
    x.fillStyle = col("card", 0.88);
    x.beginPath(); x.roundRect(X, Y, w, 22, 6); x.fill();
    x.fillStyle = color; x.textAlign = "left"; x.textBaseline = "middle";
    x.fillText(text, X + 7, Y + 11.5);
    x.textBaseline = "alphabetic";
    return w;
  };

  // ---------- 5 · constelación de nodos (fondo de la portada) ----------
  const constellation = (el) => {
    const s = canvasIn(el);
    track(s, el.parentElement);
    let P = [], v = -1;
    return {
      s,
      frame(t, dt) {
        if (v !== s.v) {
          v = s.v;
          const n = Math.min(110, Math.round((s.w * s.h) / 9000));
          P = Array.from({ length: n }, () => ({ x: R() * s.w, y: R() * s.h, vx: (R() - 0.5) * 24, vy: (R() - 0.5) * 24 }));
        }
        const x = s.x, D = 120;
        x.clearRect(0, 0, s.w, s.h);
        for (const p of P) {
          if (s.m.in) {
            const dx = s.m.x - p.x, dy = s.m.y - p.y, d = Math.hypot(dx, dy);
            if (d < 160 && d > 1) { p.vx += (dx / d) * 18 * dt; p.vy += (dy / d) * 18 * dt; }
          }
          const sp = Math.hypot(p.vx, p.vy);
          if (sp > 30) { p.vx *= 30 / sp; p.vy *= 30 / sp; }
          p.x += p.vx * dt; p.y += p.vy * dt;
          if (p.x < 0 || p.x > s.w) p.vx *= -1;
          if (p.y < 0 || p.y > s.h) p.vy *= -1;
          p.x = clamp(p.x, 0, s.w); p.y = clamp(p.y, 0, s.h);
        }
        x.lineWidth = 1;
        for (let i = 0; i < P.length; i++) {
          const a = P[i];
          for (let j = i + 1; j < P.length; j++) {
            const b = P[j], d = Math.hypot(a.x - b.x, a.y - b.y);
            if (d < D) { x.strokeStyle = col("accent", (1 - d / D) * 0.3); x.beginPath(); x.moveTo(a.x, a.y); x.lineTo(b.x, b.y); x.stroke(); }
          }
          if (s.m.in) {
            const d = Math.hypot(a.x - s.m.x, a.y - s.m.y);
            if (d < 160) { x.strokeStyle = col("accent", (1 - d / 160) * 0.45); x.beginPath(); x.moveTo(a.x, a.y); x.lineTo(s.m.x, s.m.y); x.stroke(); }
          }
        }
        x.fillStyle = col("accent", 0.6);
        for (const p of P) { x.beginPath(); x.arc(p.x, p.y, 1.9, 0, TAU); x.fill(); }
      },
    };
  };

  // ---------- 14 · juego de la vida (fondo de contacto y de la página 404) ----------
  const life = (el) => {
    const s = canvasIn(el);
    track(s, el.parentElement);
    const cw = 14;
    let g, gw = 1, gh = 1, v = -1, acc = 0;
    const seed = () => {
      gw = Math.max(1, Math.ceil(s.w / cw)); gh = Math.max(1, Math.ceil(s.h / cw));
      g = new Float32Array(gw * gh);
      for (let i = 0; i < g.length; i++) g[i] = R() < 0.18 ? 1 : 0;
    };
    return {
      s,
      frame(t, dt) {
        if (v !== s.v) { v = s.v; seed(); }
        if (s.m.in) {
          const cx = Math.floor(s.m.x / cw), cy = Math.floor(s.m.y / cw);
          for (let k = 0; k < 3; k++) {
            const X = cx + Math.round(R() * 2 - 1), Y = cy + Math.round(R() * 2 - 1);
            if (X >= 0 && Y >= 0 && X < gw && Y < gh) g[Y * gw + X] = 1;
          }
        }
        if ((acc += dt) > 0.12) {
          acc = 0;
          const ng = new Float32Array(g.length);
          let alive = 0;
          for (let y = 0; y < gh; y++) for (let x = 0; x < gw; x++) {
            let n = 0;
            for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
              if ((i || j) && g[((y + j + gh) % gh) * gw + ((x + i + gw) % gw)] === 1) n++;
            }
            const k = y * gw + x, al = g[k] === 1, on = (al && (n === 2 || n === 3)) || (!al && n === 3);
            ng[k] = on ? 1 : al ? 0.5 : g[k] * 0.6;
            if (on) alive++;
          }
          g = ng;
          if (alive < g.length * 0.02) for (let i = 0; i < g.length; i++) if (R() < 0.15) g[i] = 1;
        }
        const x = s.x;
        x.clearRect(0, 0, s.w, s.h);
        x.fillStyle = col("accent", 0.06);
        for (let i = 0; i < g.length; i++) if (g[i] > 0.1 && g[i] < 1) x.fillRect((i % gw) * cw + 1, Math.floor(i / gw) * cw + 1, cw - 2, cw - 2);
        x.fillStyle = col("accent", 0.17);
        for (let i = 0; i < g.length; i++) if (g[i] === 1) x.fillRect((i % gw) * cw + 1, Math.floor(i / gw) * cw + 1, cw - 2, cw - 2);
      },
    };
  };

  // ---------- 1 · red neuronal con pulsos ----------
  const network = (el) => {
    const s = canvasIn(el);
    track(s, el);
    const L = [4, 6, 6, 3];
    let W, B, A, goal, got, P = [], next = 0;
    const build = () => {
      W = L.slice(1).map((m, l) => Array.from({ length: L[l] }, () => Array.from({ length: m }, () => R() * 2 - 1)));
      B = L.map((n) => Array.from({ length: n }, () => (R() - 0.5) * 0.6));
      A = L.map((n) => new Float32Array(n));
      P = []; next = 0;
    };
    build();
    el.addEventListener("click", build);
    const pos = (l, i) => [s.w * (0.1 + (0.8 * l) / (L.length - 1)), s.h * (0.06 + (0.8 * (i + 0.5)) / L[l])];
    const send = (l, i) => {
      for (let j = 0; j < L[l + 1]; j++) {
        const w = W[l][i][j];
        if (Math.abs(w) * goal[l][i] > 0.12) P.push({ l, a: i, b: j, p: -R() * 0.15, v: w, k: Math.abs(w) * goal[l][i] });
      }
    };
    const wave = () => {
      // valores de entrada al azar y la pasada hacia adelante completa (sigmoide); los pulsos la muestran capa por capa
      goal = [Array.from({ length: L[0] }, () => 0.15 + R() * 0.85)];
      for (let l = 1; l < L.length; l++) {
        goal.push(Array.from({ length: L[l] }, (_, j) => {
          let z = B[l][j];
          for (let i = 0; i < L[l - 1]; i++) z += W[l - 1][i][j] * goal[l - 1][i];
          return 1 / (1 + Math.exp(-2.4 * z));
        }));
      }
      got = L.map((n) => new Uint8Array(n));
      for (let i = 0; i < L[0]; i++) { A[0][i] = goal[0][i]; got[0][i] = 1; send(0, i); }
    };
    return {
      s,
      frame(t, dt) {
        const x = s.x;
        x.clearRect(0, 0, s.w, s.h);
        if (dt > 0 && t > next) { next = t + 2.4; wave(); }
        else if (!goal) wave();
        let hov = null;
        if (s.m.in) for (let l = 0; l < L.length; l++) for (let i = 0; i < L[l]; i++) {
          const [px, py] = pos(l, i);
          if ((px - s.m.x) ** 2 + (py - s.m.y) ** 2 < 320) hov = [l, i];
        }
        for (let l = 0; l < W.length; l++) for (let i = 0; i < L[l]; i++) for (let j = 0; j < L[l + 1]; j++) {
          const w = W[l][i][j], [x1, y1] = pos(l, i), [x2, y2] = pos(l + 1, j);
          const on = hov && ((hov[0] === l && hov[1] === i) || (hov[0] === l + 1 && hov[1] === j));
          x.strokeStyle = col(w > 0 ? "accent" : "warm", on ? 0.9 : hov ? 0.05 : 0.07 + 0.25 * Math.abs(w));
          x.lineWidth = on ? 1 + 2 * Math.abs(w) : 1;
          x.beginPath(); x.moveTo(x1, y1); x.lineTo(x2, y2); x.stroke();
        }
        P = P.filter((q) => {
          q.p += dt * 1.6;
          if (q.p >= 1) {
            const l = q.l + 1, b = q.b;
            A[l][b] = Math.max(A[l][b], goal[l][b]);
            if (!got[l][b]) { got[l][b] = 1; if (l < L.length - 1) send(l, b); }
            return false;
          }
          if (q.p < 0) return true;
          const [x1, y1] = pos(q.l, q.a), [x2, y2] = pos(q.l + 1, q.b);
          x.fillStyle = col(q.v > 0 ? "accent" : "warm", 0.95);
          x.beginPath(); x.arc(x1 + (x2 - x1) * q.p, y1 + (y2 - y1) * q.p, 1.6 + 2.2 * Math.min(1, q.k), 0, TAU); x.fill();
          return true;
        });
        // si ningún pulso llega a una neurona (todos sus pesos de entrada son chicos), se enciende igual al pasar la ola
        if (dt > 0 && goal && !P.length) for (let l = 1; l < L.length; l++) for (let i = 0; i < L[l]; i++) if (!got[l][i]) { got[l][i] = 1; A[l][i] = Math.max(A[l][i], goal[l][i]); }
        const r = Math.max(6, Math.min(11, s.h / 24));
        for (let l = 0; l < L.length; l++) for (let i = 0; i < L[l]; i++) {
          A[l][i] *= 1 - dt * 0.45;
          const [px, py] = pos(l, i);
          x.fillStyle = col("card");
          x.strokeStyle = col(hov && hov[0] === l && hov[1] === i ? "accent" : "line");
          x.lineWidth = 1.5;
          x.beginPath(); x.arc(px, py, r, 0, TAU); x.fill(); x.stroke();
          x.fillStyle = col("accent", 0.1 + 0.9 * A[l][i]);
          x.beginPath(); x.arc(px, py, r - 2.5, 0, TAU); x.fill();
        }
        x.fillStyle = col("faint"); x.font = `12px ${MONO}`; x.textAlign = "center";
        T.layers.forEach((n, l) => x.fillText(n, pos(l, 0)[0], s.h - 8));
      },
    };
  };

  // ---------- 7 · descenso por gradiente ----------
  const descent = (el) => {
    const s = canvasIn(el);
    const X0 = -2, X1 = 2, Y0 = -0.9, Y1 = 1.6;
    const f = (x, y) => (1 - x) ** 2 + 8 * (y - x * x) ** 2;
    const grad = (x, y) => [-2 * (1 - x) - 32 * x * (y - x * x), 16 * (y - x * x)];
    const toS = (x, y) => [((x - X0) / (X1 - X0)) * s.w, ((Y1 - y) / (Y1 - Y0)) * s.h];
    const KIND = [["gd", "text", 0.004], ["mom", "warm", 0.002], ["adam", "accent", 0.03]];
    let bg = null, bv = -1, btv = -1, O = [], T0 = 0;
    const start = (x0, y0) => {
      T0 = 0;
      O = KIND.map(([k, c, lr], i) => ({ k, c, lr, n: T.opt[i], p: [x0, y0], v: [0, 0], m: [0, 0], q: [0, 0], t: 0, path: [[x0, y0]], dead: false }));
    };
    start(-1.5, 1.3);
    el.addEventListener("click", (e) => {
      const r = el.getBoundingClientRect();
      start(X0 + ((e.clientX - r.left) / s.w) * (X1 - X0), Y1 - ((e.clientY - r.top) / s.h) * (Y1 - Y0));
    });
    const update = (o) => {
      if (o.dead) return;
      const g = grad(o.p[0], o.p[1]);
      if (o.k === "adam") {
        o.t++;
        for (let i = 0; i < 2; i++) {
          o.m[i] = 0.9 * o.m[i] + 0.1 * g[i];
          o.q[i] = 0.999 * o.q[i] + 0.001 * g[i] * g[i];
          o.p[i] -= (o.lr * (o.m[i] / (1 - Math.pow(0.9, o.t)))) / (Math.sqrt(o.q[i] / (1 - Math.pow(0.999, o.t))) + 1e-8);
        }
      } else if (o.k === "mom") {
        for (let i = 0; i < 2; i++) { o.v[i] = 0.9 * o.v[i] + g[i]; o.p[i] -= o.lr * o.v[i]; }
      } else { o.p[0] -= o.lr * g[0]; o.p[1] -= o.lr * g[1]; }
      if (!isFinite(o.p[0]) || Math.abs(o.p[0]) > 4 || Math.abs(o.p[1]) > 4) o.dead = true;
      else o.path.push([o.p[0], o.p[1]]);
    };
    const paint = () => {
      const w = Math.max(1, Math.round(s.w * s.d)), h = Math.max(1, Math.round(s.h * s.d));
      const oc = document.createElement("canvas");
      oc.width = w; oc.height = h;
      const ox = oc.getContext("2d"), im = ox.createImageData(w, h), cb = C.card, ca = C.accent, lv = new Float32Array(w * h);
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        lv[j * w + i] = Math.floor(Math.log(1 + f(X0 + ((i + 0.5) / w) * (X1 - X0), Y1 - ((j + 0.5) / h) * (Y1 - Y0))) * 2.2);
      }
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
        const k = j * w + i, L = lv[k];
        const edge = (i < w - 1 && lv[k + 1] !== L) || (j < h - 1 && lv[k + w] !== L) || (i > 0 && lv[k - 1] !== L);
        const a = edge ? 0.26 : Math.max(0, 0.14 - L * 0.012);
        for (let c = 0; c < 3; c++) im.data[k * 4 + c] = cb[c] * (1 - a) + ca[c] * a;
        im.data[k * 4 + 3] = 255;
      }
      ox.putImageData(im, 0, 0);
      bg = oc;
    };
    return {
      s,
      frame(t, dt) {
        if (bv !== s.v || btv !== themeV) { paint(); bv = s.v; btv = themeV; }
        if (dt > 0) {
          T0 += dt;
          if (T0 > 8) start(-1.8 + R() * 1.1, -0.6 + R() * 2);
          else for (let i = 0; i < 3; i++) O.forEach(update);
        }
        const x = s.x;
        x.drawImage(bg, 0, 0, s.w, s.h);
        const [mx, my] = toS(1, 1);
        x.strokeStyle = col("text"); x.lineWidth = 2;
        x.beginPath(); x.moveTo(mx - 5, my - 5); x.lineTo(mx + 5, my + 5); x.moveTo(mx + 5, my - 5); x.lineTo(mx - 5, my + 5); x.stroke();
        x.fillStyle = col("text"); x.font = `12px ${MONO}`; x.textAlign = "right";
        x.fillText(T.min, mx - 10, my - 8);
        O.forEach((o) => {
          x.strokeStyle = col(o.c, 0.85); x.lineWidth = 2;
          x.beginPath();
          o.path.forEach((p, k) => { const [a, b] = toS(p[0], p[1]); if (k) x.lineTo(a, b); else x.moveTo(a, b); });
          x.stroke();
        });
        // etiquetas: una columna a la derecha de los puntos (o a la izquierda si no entra), sin pisarse entre sí
        x.font = `12px ${MONO}`;
        const pts = O.map((o) => toS(o.p[0], o.p[1]));
        const wmax = Math.max(...O.map((o) => x.measureText(o.n).width + 14));
        const right = Math.max(...pts.map((p) => p[0])) + 14;
        const tx = right + wmax < s.w - 4 ? right : Math.max(4, Math.min(...pts.map((p) => p[0])) - 14 - wmax);
        const lab = O.map((o, i) => ({ o, p: pts[i], y: clamp(pts[i][1] - 11, 4, s.h - 26) })).sort((a, b) => a.y - b.y);
        for (let i = 1; i < lab.length; i++) lab[i].y = Math.max(lab[i].y, lab[i - 1].y + 26);
        const over = lab[lab.length - 1].y - (s.h - 26);
        if (over > 0) lab.forEach((q) => { q.y -= over; });
        lab.forEach((q) => {
          const ex = tx > q.p[0] ? tx : tx + x.measureText(q.o.n).width + 14;
          x.strokeStyle = col(q.o.c, 0.45); x.lineWidth = 1;
          x.beginPath(); x.moveTo(q.p[0], q.p[1]); x.lineTo(ex, q.y + 11); x.stroke();
          x.fillStyle = col(q.o.c); x.beginPath(); x.arc(q.p[0], q.p[1], 5, 0, TAU); x.fill();
          tag(x, q.o.n, tx, q.y, col(q.o.c));
        });
      },
    };
  };

  // ---------- 3 · convolución paso a paso ----------
  const convolution = (el) => {
    const s = canvasIn(el);
    const N = 14, M = 12, img = [];
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const r = Math.hypot(x - 6.5, y - 6.5);
      let v = Math.abs(r - 4.2) < 1 ? 1 : 0;
      if (Math.abs(x - y) < 1 && x > 2 && x < 11) v = Math.max(v, 0.75);
      img.push(Math.min(1, v * 0.9 + R() * 0.12));
    }
    const K = [[-1, -1, -1, -1, 8, -1, -1, -1, -1], [-1, 0, 1, -2, 0, 2, -1, 0, 1], Array(9).fill(1 / 9)];
    const NORM = [5, 3, 1];
    let kn = 0, out, pos, acc, hold;
    const run = () => { out = new Float32Array(M * M).fill(NaN); pos = 0; acc = 0; hold = 0; };
    run();
    const val = (ox, oy) => {
      let v = 0;
      for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) v += img[(oy + j) * N + ox + i] * K[kn][j * 3 + i];
      return v;
    };
    const ctl = document.createElement("div");
    ctl.className = "fx-ctl";
    T.kernels.forEach((label, i) => {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = label; b.setAttribute("aria-pressed", String(i === 0));
      b.addEventListener("click", () => {
        kn = i; run();
        ctl.querySelectorAll("button").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
        if (reduce) { while (pos < M * M) { out[pos] = val(pos % M, Math.floor(pos / M)); pos++; } fx.frame(fx.t, 0); }
      });
      ctl.append(b);
    });
    el.after(ctl);
    const fx = {
      s,
      frame(t, dt) {
        if (pos < M * M) {
          acc += dt * 16;
          while (acc >= 1 && pos < M * M) { out[pos] = val(pos % M, Math.floor(pos / M)); pos++; acc--; }
        } else if ((hold += dt) > 2.5) run();
        const x = s.x;
        x.clearRect(0, 0, s.w, s.h);
        const c = Math.min((s.h * 0.74) / N, (s.w * 0.32) / N);
        const iy = (s.h - N * c) / 2 + 8, ix = s.w * 0.04, oy = (s.h - M * c) / 2 + 8, ox = s.w * 0.96 - M * c;
        const kc = Math.min(s.w * 0.065, s.h * 0.14), kx = s.w / 2 - 1.5 * kc, ky = s.h / 2 - 1.5 * kc + 4;
        const cur = Math.max(0, Math.min(pos, M * M) - 1), cx = cur % M, cy = Math.floor(cur / M);
        for (let y = 0; y < N; y++) for (let i = 0; i < N; i++) {
          x.fillStyle = col("text", 0.05 + img[y * N + i] * 0.8);
          x.fillRect(ix + i * c, iy + y * c, c - 1, c - 1);
        }
        x.lineWidth = 1;
        for (let i = 0; i < M * M; i++) {
          const v = out[i], X = ox + (i % M) * c, Y = oy + Math.floor(i / M) * c;
          if (isNaN(v)) { x.strokeStyle = col("line"); x.strokeRect(X + 0.5, Y + 0.5, c - 2, c - 2); }
          else { x.fillStyle = col(v >= 0 ? "accent" : "warm", Math.min(1, 0.08 + Math.abs(v) / NORM[kn])); x.fillRect(X, Y, c - 1, c - 1); }
        }
        x.strokeStyle = col("accent", 0.35);
        x.beginPath();
        x.moveTo(ix + (cx + 3) * c, iy + cy * c); x.lineTo(kx, ky);
        x.moveTo(ix + (cx + 3) * c, iy + (cy + 3) * c); x.lineTo(kx, ky + 3 * kc);
        x.moveTo(kx + 3 * kc, ky + 1.5 * kc); x.lineTo(ox + cx * c, oy + (cy + 0.5) * c);
        x.stroke();
        x.strokeStyle = col("accent"); x.lineWidth = 2;
        x.strokeRect(ix + cx * c - 1, iy + cy * c - 1, 3 * c + 1, 3 * c + 1);
        x.strokeRect(ox + cx * c - 1, oy + cy * c - 1, c + 1, c + 1);
        x.font = `600 ${Math.max(10, Math.min(14, kc * 0.38))}px ${MONO}`;
        x.textAlign = "center"; x.textBaseline = "middle";
        for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) {
          const v = K[kn][j * 3 + i];
          x.fillStyle = col("bg-2"); x.fillRect(kx + i * kc, ky + j * kc, kc - 2, kc - 2);
          x.fillStyle = col(v > 0 ? "accent" : v < 0 ? "warm" : "faint");
          x.fillText(kn === 2 ? "1/9" : String(v), kx + (i + 0.5) * kc - 1, ky + (j + 0.5) * kc - 1);
        }
        x.font = `12px ${MONO}`;
        x.fillStyle = col("muted");
        x.fillText("Σ = " + dec(isNaN(out[cur]) ? 0 : out[cur], 2), s.w / 2, ky + 3 * kc + 14);
        x.fillStyle = col("faint");
        x.fillText(T.conv[0], ix + (N * c) / 2, iy - 11);
        x.fillText(T.conv[1], s.w / 2, ky - 13);
        x.fillText(T.conv[2], ox + (M * c) / 2, oy - 11);
        x.textBaseline = "alphabetic";
      },
    };
    fx.finish = () => { while (pos < M * M) { out[pos] = val(pos % M, Math.floor(pos / M)); pos++; } };
    return fx;
  };

  // ---------- 12 · terminal del proyecto de rayos X ----------
  const terminal = (el) => {
    const box = document.createElement("div");
    box.className = "term";
    box.setAttribute("aria-hidden", "true");
    el.append(box);
    const S = [
      ["c", "python sweep.py --aug A,B,C,D --loss ce,weighted,focal --sampler on,off"], ["o", T.term[0]], ["bar", T.term[1]],
      ["o", T.term[2]], ["c", "python ensemble.py --top 5 --soft-vote"], ["bar", T.term[3]], ["ok", T.term[4]],
      ["c", "python evaluate.py --split external"], ["wr", T.term[5]],
    ];
    const full = (label) => `${label} ${"█".repeat(20)} 100%`;
    const line = (l) => (l[0] === "c" ? `<div><b>$</b> ${esc(l[1])}</div>` : `<div class="${l[0] === "o" ? "" : l[0]}">${esc(l[1])}</div>`);
    let li = 0, ci = 0, bar = 0, wait = 0, lines = [];
    return {
      frame(t, dt) {
        const s = S[li];
        let tail = "";
        if (!s) { if ((wait += dt) > 4) { wait = 0; li = 0; lines = []; } }
        else if (wait > 0) wait -= dt;
        else if (s[0] === "c") {
          ci += dt * 42;
          const n = Math.min(s[1].length, Math.floor(ci));
          tail = `<div><b>$</b> ${esc(s[1].slice(0, n))}<span class="cur">▋</span></div>`;
          if (ci > s[1].length + 14) { lines.push(s); li++; ci = 0; tail = ""; wait = 0.25; }
        } else if (s[0] === "bar") {
          bar = Math.min(1, bar + dt * 0.6);
          const k = Math.round(bar * 20);
          tail = `<div class="dim">${esc(s[1])} ${"█".repeat(k)}${"░".repeat(20 - k)} ${Math.round(bar * 100)}%</div>`;
          if (bar >= 1) { lines.push(["dim", full(s[1])]); li++; bar = 0; tail = ""; wait = 0.3; }
        } else { lines.push(s); li++; wait = 0.45; }
        box.innerHTML = lines.map(line).join("") + tail;
      },
      finish() {
        lines = S.map((l) => (l[0] === "bar" ? ["dim", full(l[1])] : l));
        li = S.length; wait = -1e9;
        box.innerHTML = lines.map(line).join("");
      },
    };
  };

  // ---------- 17 · detector de turbinas en vivo (misma paleta y textos que la miniatura fija) ----------
  const detector = (el) => {
    const P = { bg: "#0e1726", panel: "#152238", line: "#2c3d58", text: "#e6edf7", muted: "#8fa3bf", blue: "#6aa8ff", amber: "#f6ad55", red: "#fc8181" };
    const s = canvasIn(el);
    const n = 260, L = 70, RR = 760, TOP = 90, BOT = 370, zmin = -3, zmax = 9;
    const Y = (z) => BOT - ((z - zmin) / (zmax - zmin)) * (BOT - TOP);
    const X = (i) => L + (i / (n - 1)) * (RR - L);
    const SENS = [1, 0.96, 0.9, 0.55, 0.86, 0.4, 0.25, 0.12];
    let buf = [], ph = "ok", hold = 150, k = 0, deg = 0, e = 0, hist = [], open = false, sinceOpen = 0, below = 0, acc = 0;
    const sample = () => {
      if (ph === "ok") { deg = 0; if (--hold <= 0) { ph = "deg"; k = 0; } }
      else if (ph === "deg") { k++; deg = 7.2 * (1 - Math.exp(-k / 38)); if (open && ++sinceOpen > 80) ph = "fix"; }
      else deg *= 0.93;
      e += (gauss() + deg - e) * (2 / 31);
      hist.push(e > 5 ? 1 : 0);
      if (hist.length > 30) hist.shift();
      if (!open && hist.reduce((a, b) => a + b, 0) >= 15) { open = true; sinceOpen = 0; }
      if (open && ph === "fix") {
        if (e < 2.5) { if (++below >= 40) { open = false; below = 0; ph = "ok"; hold = 110 + Math.floor(R() * 90); } }
        else below = 0;
      }
      buf.push({ e, o: open, lit: SENS.filter((sv) => e * sv > 4.2).length });
      if (buf.length > n) buf.shift();
    };
    for (let i = 0; i < 300; i++) sample();
    const text = (x, str, tx, ty, size, color, weight = 400, align = "left") => {
      x.font = `${weight} ${size}px ${MONO}`; x.fillStyle = color; x.textAlign = align; x.fillText(str, tx, ty);
    };
    const z = (v) => (LANG === "en" ? `z=${v}` : `z=${String(v).replace(".", ",")}`);
    return {
      s,
      frame(t, dt) {
        acc += dt * 30;
        while (acc >= 1) { acc--; sample(); }
        const x = s.x, sc = s.w / 800;
        x.setTransform(s.d * sc, 0, 0, s.d * sc, 0, 0);
        x.fillStyle = P.bg; x.fillRect(0, 0, 800, 500);
        if ("letterSpacing" in x) x.letterSpacing = "2px";
        text(x, T.det[0], 40, 58, 13, P.muted, 600);
        if ("letterSpacing" in x) x.letterSpacing = "0px";
        text(x, T.det[1], 760, 58, 12, P.muted, 400, "right");
        for (const [v, c, dash] of [[0, P.line, []], [2.5, P.amber, [6, 5]], [5, P.red, [6, 5]]]) {
          x.setLineDash(dash); x.strokeStyle = c; x.globalAlpha = 0.8; x.lineWidth = 1;
          x.beginPath(); x.moveTo(L, Y(v)); x.lineTo(RR, Y(v)); x.stroke();
          x.globalAlpha = 1;
          text(x, z(v), L - 10, Y(v) + 4, 11.5, P.muted, 400, "right");
        }
        x.setLineDash([]);
        x.fillStyle = "rgba(252,129,129,.08)";
        let i0 = -1;
        for (let i = 0; i <= buf.length; i++) {
          const o = i < buf.length && buf[i].o;
          if (o && i0 < 0) i0 = i;
          if (!o && i0 >= 0) { x.fillRect(X(i0), TOP, X(i - 1) - X(i0) + 2.7, BOT - TOP); i0 = -1; }
        }
        x.strokeStyle = P.blue; x.lineWidth = 2.2; x.lineJoin = "round";
        x.beginPath();
        buf.forEach((b, i) => { const yy = Y(Math.min(b.e, zmax - 0.2)); if (i) x.lineTo(X(i), yy); else x.moveTo(X(i), yy); });
        x.stroke();
        for (let i = 1; i < buf.length; i++) {
          if (buf[i].o && !buf[i - 1].o) {
            x.strokeStyle = P.red; x.lineWidth = 1.5;
            x.beginPath(); x.moveTo(X(i), TOP); x.lineTo(X(i), BOT); x.stroke();
            x.font = `600 12.5px ${MONO}`;
            const left = X(i) - 8 - x.measureText(T.det[4]).width > 8;
            text(x, T.det[4], X(i) + (left ? -8 : 8), TOP + 16, 12.5, P.red, 600, left ? "right" : "left");
          }
        }
        for (const [str, zz, c] of [[T.det[2], 5, P.red], [T.det[3], 2.5, P.amber]]) {
          x.font = `500 12px ${MONO}`;
          x.fillStyle = "rgba(14,23,38,.82)";
          x.fillRect(L + 4, Y(zz) - 22, x.measureText(str).width + 8, 18);
          text(x, str, L + 8, Y(zz) - 8, 12, c, 500);
        }
        text(x, T.det[5], L, BOT + 26, 12, P.muted);
        const lit = buf[buf.length - 1].lit, yy = 438;
        text(x, T.det[6], 40, yy + 5, 13, P.text, 600);
        for (let i = 0; i < 8; i++) {
          x.fillStyle = i < lit ? P.red : P.panel; x.strokeStyle = i < lit ? P.red : P.line; x.lineWidth = 1.5;
          x.beginPath(); x.arc(232 + i * 26, yy, 8, 0, TAU); x.fill(); x.stroke();
        }
        text(x, `${lit}/8 ${T.det[7]}${lit >= 3 ? T.det[8] : ""}`, 232 + 8 * 26 + 6, yy + 5, 13, lit >= 3 ? P.red : P.text, 500);
        x.setTransform(s.d, 0, 0, s.d, 0, 0);
      },
    };
  };

  // ---------- registro y bucle compartido ----------
  const MAKERS = { constellation, life, network, descent, convolution, terminal, detector };
  const DECOR = new Set(["constellation", "life", "detector"]);
  const live = new Set();
  let raf = 0, last = 0;
  const tick = (now) => {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    live.forEach((fx) => {
      try { fx.t += dt; fx.frame(fx.t, dt); } catch (err) { live.delete(fx); console.error(err); }
    });
    raf = live.size ? requestAnimationFrame(tick) : 0;
  };
  const io = "IntersectionObserver" in window ? new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      const fx = e.target._fx;
      if (e.isIntersecting) live.add(fx); else live.delete(fx);
    });
    if (live.size && !raf) { last = performance.now(); raf = requestAnimationFrame(tick); }
  }, { rootMargin: "80px" }) : null;

  readColors();
  new MutationObserver(readColors).observe(root, { attributes: true, attributeFilter: ["data-theme"] });

  document.querySelectorAll("[data-fx]").forEach((el) => {
    const kind = el.dataset.fx, make = MAKERS[kind];
    if (!make || (reduce && DECOR.has(kind)) || !io) return;
    let fx;
    try { fx = make(el); } catch (err) { console.error(err); return; }
    fx.t = 0;
    el._fx = fx;
    if (reduce) {
      // cuadro fijo y representativo; se vuelve a dibujar al cambiar de tema o de tamaño
      if (fx.finish) fx.finish();
      for (let i = 0; i < 90; i++) { fx.t += 1 / 60; fx.frame(fx.t, kind === "terminal" ? 0 : 1 / 60); }
      if (fx.s) fx.s.onfit = () => fx.frame(fx.t, 0);
      stills.push(fx);
      return;
    }
    io.observe(el);
  });

  if (reduce) return;

  // ---------- 11 · texto que se descifra ----------
  const GLYPHS = "abcdefghijklmnopqrstuvwxyz0123456789#%&*+=<>/";
  const scramble = (el) => {
    const txt = el.textContent, html = el.innerHTML;
    if (!txt.trim()) return;
    const head = el.closest("h1, h2");
    if (head) head.style.minHeight = head.offsetHeight + "px";
    const sr = document.createElement("span"), vis = document.createElement("span");
    sr.className = "sr-only"; sr.textContent = txt;
    vis.setAttribute("aria-hidden", "true");
    el.replaceChildren(sr, vis);
    const dur = 0.5 + Math.min(0.7, txt.length * 0.02);
    const chars = [...txt].map((c, i) => ({ c, at: (i / txt.length) * dur * 0.6 + R() * dur * 0.4, g: "" }));
    const t0 = performance.now();
    const step = (now) => {
      const t = (now - t0) / 1000;
      let html = "";
      for (const o of chars) {
        if (o.c === " " || t >= o.at) html += esc(o.c);
        else {
          if (!o.g || R() < 0.3) o.g = GLYPHS[Math.floor(R() * GLYPHS.length)];
          html += `<span class="glyph">${esc(o.g)}</span>`;
        }
      }
      vis.innerHTML = html;
      if (t < dur) requestAnimationFrame(step);
      else { el.innerHTML = html; if (head) head.style.minHeight = ""; }
    };
    requestAnimationFrame(step);
  };
  document.querySelectorAll('[data-fx="scramble"]').forEach(scramble);
  if (io) {
    const seen = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { seen.unobserve(e.target); scramble(e.target); } });
    }, { threshold: 0.9 });
    document.querySelectorAll(".sec-head h2").forEach((h) => seen.observe(h));
  }

  // ---------- 18 · cifras que cuentan ----------
  const DEC = LANG === "en" ? "." : ",";
  const counters = [...document.querySelectorAll(".stat b, .metric b")].map((el) => {
    const txt = el.textContent.trim();
    const m = txt.match(/^(\D*?)(\d(?:[\d.,   ]*\d)?)(\D*)$/);
    if (!m) return null;
    const num = m[2], di = num.lastIndexOf(DEC), fd = di >= 0 ? num.length - di - 1 : 0;
    const group = (num.slice(0, di >= 0 ? di : num.length).match(/\D/) || [""])[0];
    const val = parseFloat(num.replace(DEC === "." ? /[^\d.]/g : /[^\d,]/g, "").replace(",", "."));
    if (!(val > 0)) return null;
    const fmt = (v) => {
      let [i, f] = v.toFixed(fd).split(".");
      if (group && i.length > 3) i = i.replace(/\B(?=(\d{3})+(?!\d))/g, group);
      return m[1] + i + (fd ? DEC + f : "") + m[3];
    };
    return { el, txt, html: el.innerHTML, fmt, val };
  }).filter(Boolean);
  if (io && counters.length) {
    const byEl = new Map(counters.map((o) => [o.el, o]));
    const run = (o) => {
      const sr = document.createElement("span"), vis = document.createElement("span");
      sr.className = "sr-only"; sr.textContent = o.txt;
      vis.setAttribute("aria-hidden", "true"); vis.textContent = o.fmt(0);
      o.el.replaceChildren(sr, vis);
      const t0 = performance.now();
      const step = (now) => {
        const p = Math.min(1, (now - t0) / 1200), q = 1 - Math.pow(1 - p, 3);
        if (p < 1) { vis.textContent = o.fmt(o.val * q); requestAnimationFrame(step); }
        else o.el.innerHTML = o.html;
      };
      requestAnimationFrame(step);
    };
    const watch = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { watch.unobserve(e.target); run(byEl.get(e.target)); } });
    }, { threshold: 0.6 });
    counters.forEach((o) => watch.observe(o.el));
  }
})();
