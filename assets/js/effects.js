// Efectos animados: fondos (constelación, juego de la vida), figuras en vivo (red neuronal, descenso por gradiente,
// convolución, terminal), el detector de turbinas, texto que se descifra y cifras que cuentan.
// Cada efecto corre solo mientras está en pantalla. Con "reducir movimiento" los fondos no se dibujan
// y las figuras quedan quietas en un cuadro representativo.
(() => {
  const root = document.documentElement;
  const SELF = (document.currentScript && document.currentScript.src) || location.href;
  const LANG = (root.lang || "en").slice(0, 2);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const TAU = Math.PI * 2, R = Math.random;
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const gauss = () => Math.sqrt(-2 * Math.log(R() + 1e-12)) * Math.cos(TAU * R());
  const dec = (v, d) => (LANG === "en" ? v.toFixed(d) : v.toFixed(d).replace(".", ","));
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const MONO = '"JetBrains Mono", ui-monospace, monospace';
  const LOW = (navigator.hardwareConcurrency || 8) <= 2 || (navigator.deviceMemory || 8) <= 2 || !!(navigator.connection && navigator.connection.saveData);
  const NB = " ";

  const STR = {
    en: {
      kernels: ["Edges", "Sobel", "Blur"], filters: "Convolution filter", conv: ["input", "3×3 filter", "output"],
      term: ["24 configurations · patient-grouped split", "training", "best single model (aug B, plain CE): F1 0.986",
        "averaging probabilities", "F1 on the internal test: 0.992", "F1 on the external test: 0.869  (prior shift)"],
      det: ["WIND-TURBINE EARLY WARNING", "illustrative · synthetic data", "open: z > 5 in 15 of 30 samples",
        "close: z < 2.5 sustained for 6 h", "alert opens",
        "EWMA-smoothed z-score of one vibration channel vs. its own healthy baseline (same wind bin)",
        "location consensus", "in alert", " ≥ max(3, 30%) → notice"],
    },
    es: {
      kernels: ["Bordes", "Sobel", "Desenfoque"], filters: "Filtro de la convolución", conv: ["entrada", "filtro 3×3", "salida"],
      term: ["24 configuraciones · división agrupada por paciente", "entrenando", "mejor modelo individual (aug B, CE estándar): F1 0,986",
        "promediando probabilidades", "F1 en el test interno: 0,992", "F1 en el test externo: 0,869  (cambio de prior)"],
      det: ["ALERTA TEMPRANA EN MOLINOS DE VIENTO", "ilustrativo · datos sintéticos", "abre: z > 5 en 15 de 30 muestras",
        "cierra: z < 2,5 durante 6 h", "se abre la alerta",
        "z suavizado (EWMA) de un canal vs. su línea base sana (mismo rango de viento)",
        "consenso por zona", "en alerta", " ≥ máx(3, 30%) → aviso"],
    },
    fr: {
      kernels: ["Contours", "Sobel", "Flou"], filters: "Filtre de la convolution", conv: ["entrée", "filtre 3×3", "sortie"],
      term: ["24 configurations · découpage groupé par patient", "entraînement", `meilleur modèle seul (aug B, CE simple)${NB}: F1 0,986`,
        "moyenne des probabilités", `F1 sur le test interne${NB}: 0,992`, `F1 sur le test externe${NB}: 0,869  (décalage de prior)`],
      det: ["DÉTECTION PRÉCOCE · ÉOLIENNES", "illustratif · données synthétiques", `ouverture${NB}: z > 5 pour 15 des 30 derniers points`,
        `fermeture${NB}: z < 2,5 pendant 6 h`, "l'alerte s'ouvre",
        "z lissé (EWMA) d'un canal comparé à sa propre référence saine (même plage de vent)",
        "consensus par zone", "en alerte", ` ≥ max(3, 30${NB}%) → avis`],
    },
    pt: {
      kernels: ["Bordas", "Sobel", "Desfoque"], filters: "Filtro da convolução", conv: ["entrada", "filtro 3×3", "saída"],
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
  swatch.innerHTML = ["text", "muted", "faint", "line", "card", "bg-2", "accent", "good", "warm", "c1", "c2", "c3", "c4", "c5", "c6"]
    .map((k) => `<i data-k="${k}" style="color:var(--${k})"></i>`).join("");
  document.body.append(swatch);
  const stills = [], themeHooks = [];
  const readColors = () => {
    swatch.querySelectorAll("i").forEach((el) => {
      C[el.dataset.k] = (getComputedStyle(el).color.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number);
    });
    themeV++;
    stills.forEach((fx) => fx.frame(fx.t, 0));
    themeHooks.forEach((f) => f());
  };
  const col = (k, a = 1) => `rgba(${C[k]},${a})`;

  // ---------- lienzo que sigue el tamaño de su contenedor ----------
  const canvasIn = (el, maxD = 2) => {
    const c = document.createElement("canvas");
    c.setAttribute("aria-hidden", "true");
    el.append(c);
    const s = { c, x: c.getContext("2d"), w: 0, h: 0, d: 1, v: 0, m: { x: 0, y: 0, in: false }, onfit: null };
    const fit = () => {
      const r = el.getBoundingClientRect();
      s.d = Math.min(devicePixelRatio || 1, maxD);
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
  // ---------- 5 · constelación de nodos (fondo de toda la portada) ----------
  // Se dibuja en un hilo aparte (constellation-worker.js con OffscreenCanvas), así no compite con la página.
  // Este lado solo le pasa tamaño, colores, puntero y hasta dónde llega la sección de contacto.
  // Si el navegador no permite transferir el lienzo, el fondo simplemente no se muestra.
  const constellation = (el) => {
    const c = document.createElement("canvas");
    c.setAttribute("aria-hidden", "true");
    if (!c.transferControlToOffscreen || !("Worker" in window)) return null;
    el.append(c);
    const cover = document.getElementById("contact");
    const size = () => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, d: 1 }; };
    const colors = () => ["c1", "c2", "c3", "c4", "c5"].map((k) => C[k].join(","));
    const lim = () => (cover ? cover.getBoundingClientRect().top + 170 : 1e9);
    let wk;
    try {
      const off = c.transferControlToOffscreen();
      wk = new Worker(new URL("constellation-worker.js", SELF));
      wk.postMessage({ canvas: off, size: size(), colors: colors(), lim: lim(), low: LOW }, [off]);
    } catch (err) { c.remove(); console.error(err); return null; }
    new ResizeObserver(() => wk.postMessage({ size: size(), lim: lim() })).observe(el);
    themeHooks.push(() => wk.postMessage({ colors: colors() }));
    // puntero y scroll se juntan en un mensaje por cuadro como mucho
    let pm = null, pending = false;
    const flush = () => { pending = false; wk.postMessage(pm ? { m: pm, lim: lim() } : { lim: lim() }); pm = null; };
    const later = () => { if (!pending) { pending = true; requestAnimationFrame(flush); } };
    addEventListener("pointermove", (e) => { pm = [e.clientX, e.clientY, 1]; later(); }, { passive: true });
    root.addEventListener("pointerleave", () => wk.postMessage({ m: [0, 0, 0] }));
    addEventListener("scroll", later, { passive: true });
    document.addEventListener("visibilitychange", () => wk.postMessage({ run: !document.hidden }));
    return null; // no usa el bucle compartido
  };

  // ---------- 14 · juego de la vida (fondo de contacto y de la página 404) ----------
  const life = (el) => {
    const s = canvasIn(el, 1);
    s.c.style.imageRendering = "pixelated";
    track(s, el.parentElement);
    const cw = 14, BAND = ["c1", "c2", "c4", "c3"];
    let g, gw = 1, gh = 1, v = -1, acc = 0, drawnTheme = -1, dirty = true;
    const seed = () => {
      gw = Math.max(1, Math.ceil(s.w / cw)); gh = Math.max(1, Math.ceil(s.h / cw));
      g = new Float32Array(gw * gh);
      for (let i = 0; i < g.length; i++) g[i] = R() < 0.18 ? 1 : 0;
    };
    return {
      s,
      fps: 30,
      frame(t, dt) {
        if (v !== s.v) { v = s.v; seed(); dirty = true; }
        if (s.m.in) {
          const cx = Math.floor(s.m.x / cw), cy = Math.floor(s.m.y / cw);
          for (let k = 0; k < 3; k++) {
            const X = cx + Math.round(R() * 2 - 1), Y = cy + Math.round(R() * 2 - 1);
            if (X >= 0 && Y >= 0 && X < gw && Y < gh) g[Y * gw + X] = 1;
          }
        }
        if ((acc += dt) > 0.12) {
          acc = 0; dirty = true;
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
        if (!dirty && drawnTheme === themeV) return;
        dirty = false; drawnTheme = themeV;
        const x = s.x;
        x.clearRect(0, 0, s.w, s.h);
        for (let cx = 0; cx < gw; cx++) {
          // color de la columna: un degradado azul → violeta → rosa → cian a lo ancho
          const u = (cx / Math.max(1, gw - 1)) * (BAND.length - 1), b0 = Math.floor(u), f = u - b0;
          const A = C[BAND[b0]], Bc = C[BAND[Math.min(BAND.length - 1, b0 + 1)]];
          const rgb = [0, 1, 2].map((q) => Math.round(A[q] + (Bc[q] - A[q]) * f)).join(",");
          for (const alive of [false, true]) {
            x.fillStyle = `rgba(${rgb},${alive ? 0.44 : 0.15})`;
            for (let cy = 0; cy < gh; cy++) {
              const v = g[cy * gw + cx];
              if (alive ? v === 1 : v > 0.1 && v < 1) x.fillRect(cx * cw + 1, cy * cw + 1, cw - 2, cw - 2);
            }
          }
        }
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
    ctl.setAttribute("role", "group");
    ctl.setAttribute("aria-label", T.filters);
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
      s, fps: 24,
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
          else { x.fillStyle = col(v >= 0 ? "c1" : "c4", Math.min(1, 0.12 + Math.abs(v) / NORM[kn])); x.fillRect(X, Y, c - 1, c - 1); }
        }
        x.strokeStyle = col("c2", 0.5);
        x.beginPath();
        x.moveTo(ix + (cx + 3) * c, iy + cy * c); x.lineTo(kx, ky);
        x.moveTo(ix + (cx + 3) * c, iy + (cy + 3) * c); x.lineTo(kx, ky + 3 * kc);
        x.moveTo(kx + 3 * kc, ky + 1.5 * kc); x.lineTo(ox + cx * c, oy + (cy + 0.5) * c);
        x.stroke();
        x.strokeStyle = col("c2"); x.lineWidth = 2;
        x.strokeRect(ix + cx * c - 1, iy + cy * c - 1, 3 * c + 1, 3 * c + 1);
        x.strokeRect(ox + cx * c - 1, oy + cy * c - 1, c + 1, c + 1);
        x.font = `600 ${Math.max(10, Math.min(14, kc * 0.38))}px ${MONO}`;
        x.textAlign = "center"; x.textBaseline = "middle";
        for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) {
          const v = K[kn][j * 3 + i];
          x.fillStyle = col("bg-2"); x.fillRect(kx + i * kc, ky + j * kc, kc - 2, kc - 2);
          x.fillStyle = col(v > 0 ? "c1" : v < 0 ? "c4" : "faint");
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
    const barLine = (label, p) => {
      const k = Math.round(p * 20);
      return `<div class="dim">${esc(label)} <span class="bar">${"█".repeat(k)}</span>${"░".repeat(20 - k)} ${Math.round(p * 100)}%</div>`;
    };
    const line = (l) => (l[0] === "c" ? `<div><b>$</b> ${esc(l[1])}</div>` : l[0] === "bar" ? barLine(l[1], 1)
      : `<div class="${l[0] === "o" ? "" : l[0]}">${esc(l[1])}</div>`);
    let li = 0, ci = 0, bar = 0, wait = 0, lines = [], shown = "";
    const show = (html) => { if (html !== shown) { box.innerHTML = html; shown = html; } };
    return {
      fps: 30,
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
          tail = barLine(s[1], bar);
          if (bar >= 1) { lines.push(s); li++; bar = 0; tail = ""; wait = 0.3; }
        } else { lines.push(s); li++; wait = 0.45; }
        show(lines.map(line).join("") + tail);
      },
      finish() {
        lines = S.slice();
        li = S.length; wait = -1e9;
        show(lines.map(line).join(""));
      },
    };
  };

  // ---------- 17 · detector de turbinas en vivo (misma paleta y textos que la miniatura fija) ----------
  const detector = (el) => {
    const P = { bg: "#0b1020", panel: "#141b36", line: "#2a3560", text: "#eceffa", muted: "#9aa3c4", blue: "#5f8dff", amber: "#ffc233", red: "#ff6b8b" };
    const s = canvasIn(el, 1.5);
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
    const spaced = (x, px) => { if ("letterSpacing" in x) x.letterSpacing = px; };
    return {
      s, fps: 24,
      frame(t, dt) {
        acc += dt * 30;
        while (acc >= 1) { acc--; sample(); }
        // ancho: el diseño de la miniatura (800×500) escalado; angosto (celular): diseño propio en píxeles reales,
        // con menos textos y letra de 10–11 px para que se lea
        const x = s.x, wide = s.w >= 560, sc = wide ? s.w / 800 : 1;
        const VW = wide ? 800 : s.w, VH = wide ? 500 : s.h;
        const L = wide ? 70 : 42, RR = VW - (wide ? 40 : 12), TOP = wide ? 90 : 46, BOT = wide ? 370 : VH - 36;
        const Y = (v) => BOT - ((v - zmin) / (zmax - zmin)) * (BOT - TOP);
        const X = (i) => L + (i / (n - 1)) * (RR - L);
        x.setTransform(s.d * sc, 0, 0, s.d * sc, 0, 0);
        x.fillStyle = P.bg; x.fillRect(0, 0, VW, VH);
        if (wide) {
          spaced(x, "2px"); text(x, T.det[0], 40, 58, 13, P.muted, 600); spaced(x, "0px");
          text(x, T.det[1], 760, 58, 12, P.muted, 400, "right");
        } else {
          spaced(x, "1px"); text(x, T.det[0], 12, 19, 10.5, P.text, 600); spaced(x, "0px");
          text(x, T.det[1], 12, 33, 10, P.muted);
        }
        for (const [v, c, dash] of [[0, P.line, []], [2.5, P.amber, [6, 5]], [5, P.red, [6, 5]]]) {
          x.setLineDash(dash); x.strokeStyle = c; x.globalAlpha = 0.8; x.lineWidth = 1;
          x.beginPath(); x.moveTo(L, Y(v)); x.lineTo(RR, Y(v)); x.stroke();
          x.globalAlpha = 1;
          text(x, z(v), L - (wide ? 10 : 5), Y(v) + 4, wide ? 11.5 : 10, P.muted, 400, "right");
        }
        x.setLineDash([]);
        x.fillStyle = "rgba(255,107,139,.09)";
        let i0 = -1;
        for (let i = 0; i <= buf.length; i++) {
          const o = i < buf.length && buf[i].o;
          if (o && i0 < 0) i0 = i;
          if (!o && i0 >= 0) { x.fillRect(X(i0), TOP, X(i - 1) - X(i0) + 2.7, BOT - TOP); i0 = -1; }
        }
        x.strokeStyle = P.blue; x.lineWidth = wide ? 2.2 : 1.8; x.lineJoin = "round";
        x.beginPath();
        buf.forEach((b, i) => { const yy = Y(Math.min(b.e, zmax - 0.2)); if (i) x.lineTo(X(i), yy); else x.moveTo(X(i), yy); });
        x.stroke();
        const fs = wide ? 12.5 : 10.5, off = wide ? 8 : 5;
        for (let i = 1; i < buf.length; i++) {
          if (buf[i].o && !buf[i - 1].o) {
            x.strokeStyle = P.red; x.lineWidth = 1.5;
            x.beginPath(); x.moveTo(X(i), TOP); x.lineTo(X(i), BOT); x.stroke();
            x.font = `600 ${fs}px ${MONO}`;
            const left = X(i) - off - x.measureText(T.det[4]).width > L;
            text(x, T.det[4], X(i) + (left ? -off : off), TOP + (wide ? 16 : 12), fs, P.red, 600, left ? "right" : "left");
          }
        }
        const lit = buf[buf.length - 1].lit, hot = lit >= 3;
        if (wide) {
          for (const [str, zz, c] of [[T.det[2], 5, P.red], [T.det[3], 2.5, P.amber]]) {
            x.font = `500 12px ${MONO}`;
            x.fillStyle = "rgba(11,16,32,.82)";
            x.fillRect(L + 4, Y(zz) - 22, x.measureText(str).width + 8, 18);
            text(x, str, L + 8, Y(zz) - 8, 12, c, 500);
          }
          text(x, T.det[5], L, BOT + 26, 12, P.muted);
          const yy = 438;
          text(x, T.det[6], 40, yy + 5, 13, P.text, 600);
          for (let i = 0; i < 8; i++) {
            x.fillStyle = i < lit ? P.red : P.panel; x.strokeStyle = i < lit ? P.red : P.line; x.lineWidth = 1.5;
            x.beginPath(); x.arc(232 + i * 26, yy, 8, 0, TAU); x.fill(); x.stroke();
          }
          text(x, `${lit}/8 ${T.det[7]}${hot ? T.det[8] : ""}`, 232 + 8 * 26 + 6, yy + 5, 13, hot ? P.red : P.text, 500);
        } else {
          // umbrales de apertura y cierre, si el gráfico tiene lugar para leerlos
          x.font = `500 10px ${MONO}`;
          for (const [str, zz, c] of [[T.det[2], 5, P.red], [T.det[3], 2.5, P.amber]]) {
            const tw = x.measureText(str).width;
            if (L + 6 + tw > RR - 4 || BOT - TOP < 150) continue;
            x.fillStyle = "rgba(11,16,32,.82)";
            x.fillRect(L + 3, Y(zz) - 15, tw + 6, 13);
            text(x, str, L + 6, Y(zz) - 5, 10, c, 500);
          }
          // consenso: etiqueta, ocho sensores y el conteo; lo que no entra en el ancho se omite
          const yy = VH - 14, r = 4.5, step = 12;
          x.font = `600 10.5px ${MONO}`;
          const lw = x.measureText(T.det[6]).width, need = 8 * step + 28;
          let cx = 12;
          if (12 + lw + 10 + need <= VW - 12) { text(x, T.det[6], 12, yy + 4, 10.5, P.text, 600); cx = 12 + lw + 10; }
          for (let i = 0; i < 8; i++) {
            x.fillStyle = i < lit ? P.red : P.panel; x.strokeStyle = i < lit ? P.red : P.line; x.lineWidth = 1;
            x.beginPath(); x.arc(cx + r + i * step, yy, r, 0, TAU); x.fill(); x.stroke();
          }
          x.font = `500 10.5px ${MONO}`;
          const tx = cx + 8 * step + 4, full = `${lit}/8 ${T.det[7]}`;
          text(x, tx + x.measureText(full).width <= VW - 10 ? full : `${lit}/8`, tx, yy + 4, 10.5, hot ? P.red : P.text, 500);
        }
        x.setTransform(s.d, 0, 0, s.d, 0, 0);
      },
    };
  };

  // ---------- registro y bucle compartido ----------
  const MAKERS = { constellation, life, convolution, terminal, detector };
  const DECOR = new Set(["constellation", "life", "detector"]);
  const live = new Set();
  let raf = 0, last = 0, gap = 16, since = 0;
  const BUDGET = 5; // ms de cálculo por cuadro que puede gastar un efecto antes de simplificarse
  const tick = (now) => {
    const raw = now - last, dt = Math.min(0.1, raw / 1000);
    last = now;
    // ritmo real de la pantalla: si cae por debajo de ~35 cuadros por segundo, los fondos se simplifican
    gap = gap * 0.94 + Math.min(raw, 200) * 0.06;
    since += dt;
    let slow = since > 2 && gap > 28;
    live.forEach((fx) => {
      fx.acc += dt;
      if (fx.acc < 1 / fx.fps - 0.004) return;
      const step = Math.min(0.1, fx.acc), t0 = performance.now();
      fx.acc = 0;
      try { fx.t += step; fx.frame(fx.t, step); } catch (err) { live.delete(fx); console.error(err); return; }
      fx.cost = fx.cost * 0.92 + (performance.now() - t0) * 0.08;
      if (fx.lighter && (slow || (since > 2 && fx.cost > BUDGET))) {
        if (fx.lighter()) { since = 0; gap = 16; fx.cost = 0; slow = false; }
      }
    });
    raf = live.size ? requestAnimationFrame(tick) : 0;
  };
  const io = "IntersectionObserver" in window ? new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      const fx = e.target._fx;
      if (e.isIntersecting) live.add(fx); else live.delete(fx);
    });
    if (live.size && !raf) { last = performance.now(); since = 0; gap = 16; raf = requestAnimationFrame(tick); }
  }, { rootMargin: "80px" }) : null;

  readColors();
  new MutationObserver(readColors).observe(root, { attributes: true, attributeFilter: ["data-theme"] });

  document.querySelectorAll("[data-fx]").forEach((el) => {
    const kind = el.dataset.fx, make = MAKERS[kind];
    if (!make || (reduce && DECOR.has(kind)) || !io) return;
    let fx;
    try { fx = make(el); } catch (err) { console.error(err); return; }
    if (!fx) return;
    fx.t = 0; fx.acc = 1; fx.cost = 0; fx.fps = fx.fps || 60;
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
          if (!o.g || R() < 0.3) { o.g = GLYPHS[Math.floor(R() * GLYPHS.length)]; o.k = 1 + Math.floor(R() * 5); }
          html += `<span class="glyph k${o.k}">${esc(o.g)}</span>`;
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
