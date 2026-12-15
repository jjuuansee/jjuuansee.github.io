#!/usr/bin/env node
// Chequeo en el navegador (Chromium sin ventana, con playwright-core): recorre todas las páginas publicadas
// en varios anchos, tema claro y oscuro, con "reducir movimiento" y con animaciones, y busca:
//   - errores de consola y excepciones de JS,
//   - requests fallidas o con estado >= 400 (y pedidos a otros dominios, que se bloquean),
//   - scroll horizontal (document.scrollingElement.scrollWidth > innerWidth) y qué elemento lo causa,
//   - elementos que se salen del viewport aunque no haya scroll (quedan recortados),
//   - texto que desborda su propia caja, imágenes rotas, tema que no se aplica,
//   - contraste de texto por debajo de WCAG AA (aviso): esconde el texto, saca una captura y mide el fondo real
//     detrás de cada elemento (al ancho mayor, en los dos temas, con movimiento reducido),
//   - menús de navegación e idioma abiertos que se salen de la pantalla, y la 404 en cada idioma.
//
//   node tools/check_browser.mjs                         # todo (levanta su propio servidor en 127.0.0.1:8812)
//   node tools/check_browser.mjs --quick                 # solo 360 y 1440, tema claro, sin pasada animada
//   node tools/check_browser.mjs --shots /tmp/capturas   # además guarda capturas de página completa
//   node tools/check_browser.mjs --pages es/,404 --widths 360
//
// Opciones: --port N (8812) · --base URL (usar un servidor ya levantado) · --widths 360,768,1440 · --themes light,dark
//           --pages a,b (filtra por texto en la ruta) · --no-motion · --no-contrast · --concurrency N (4)
//           --shots DIR · --json ARCHIVO (resultados crudos)
// Variables: PLAYWRIGHT_CORE (ruta del paquete playwright-core) · CHROMIUM_PATH (ejecutable de Chromium).
// Sale con 1 si hay errores, 2 si no pudo arrancar; los avisos no hacen fallar.

import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PW = process.env.PLAYWRIGHT_CORE || "/usr/lib/node_modules/@playwright/cli/node_modules/playwright-core";
const CHROMIUM = process.env.CHROMIUM_PATH || "/usr/bin/chromium";
const EXCLUDE = new Set([".git", "src", "tools", "node_modules", "__pycache__", ".github"]);
const THEME_ES = { light: "claro", dark: "oscuro" };

// ------------------------------------------------------------------ argumentos
const argv = process.argv.slice(2);
const opt = (name, def) => {
  const i = argv.indexOf(name);
  return i >= 0 && argv[i + 1] !== undefined ? argv[i + 1] : def;
};
const flag = (name) => argv.includes(name);
if (flag("--help") || flag("-h")) {
  console.log(readFileSync(fileURLToPath(import.meta.url), "utf8").split("\n").filter((l) => l.startsWith("//")).map((l) => l.slice(3)).join("\n"));
  process.exit(0);
}
const quick = flag("--quick");
const PORT = Number(opt("--port", "8812"));
let BASE = (opt("--base", "") || "").replace(/\/$/, "");
const WIDTHS = opt("--widths", quick ? "360,1440" : "360,768,1440").split(",").map(Number);
const THEMES = opt("--themes", quick ? "light" : "light,dark").split(",");
const PAGE_FILTER = opt("--pages", "").split(",").filter(Boolean);
const MOTION = !flag("--no-motion") && !quick;
const CONTRAST = !flag("--no-contrast");
const CONCURRENCY = Number(opt("--concurrency", "4"));
const SHOTS = opt("--shots", "");
const JSON_OUT = opt("--json", "");
const HEIGHT = 900;

// ------------------------------------------------------------------ páginas
function discover(dir = ROOT, rel = "") {
  const out = [];
  for (const name of readdirSync(dir)) {
    if (EXCLUDE.has(name)) continue;
    const full = path.join(dir, name), r = rel ? `${rel}/${name}` : name;
    if (statSync(full).isDirectory()) out.push(...discover(full, r));
    else if (name.endsWith(".html")) out.push(r);
  }
  return out.sort((a, b) => (a === "404.html") - (b === "404.html") || a.localeCompare(b));
}
let pages = discover();
if (PAGE_FILTER.length) pages = pages.filter((p) => PAGE_FILTER.some((f) => p.includes(f)));
if (!pages.length) { console.error("No hay páginas que coincidan."); process.exit(2); }

// ------------------------------------------------------------------ servidor
let server = null;
const stopServer = () => { if (server && server.exitCode === null) { try { process.kill(server.pid); } catch { /* ya terminó */ } } };
process.on("exit", stopServer);
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => { stopServer(); process.exit(130); });

async function probe(url) {
  try {
    const r = await fetch(url, { signal: AbortSignal.timeout(1500) });
    return { status: r.status, body: await r.text() };
  } catch { return null; }
}

async function ensureServer() {
  if (BASE) {
    if (!(await probe(`${BASE}/index.html`))) throw new Error(`no responde ${BASE}`);
    return `usando ${BASE}`;
  }
  BASE = `http://127.0.0.1:${PORT}`;
  const local = readFileSync(path.join(ROOT, "index.html"), "utf8");
  const existing = await probe(`${BASE}/index.html`);
  if (existing) {
    if (existing.body === local) return `reutilizo el servidor que ya corre en ${BASE}`;
    throw new Error(`el puerto ${PORT} está ocupado por otro servidor (sirve otra cosa); usá --port o --base`);
  }
  server = spawn("python3", ["-m", "http.server", String(PORT), "--bind", "127.0.0.1", "--directory", ROOT], { stdio: "ignore" });
  for (let i = 0; i < 50; i++) {
    await new Promise((r) => setTimeout(r, 200));
    if (await probe(`${BASE}/index.html`)) return `servidor propio en ${BASE} (pid ${server.pid})`;
    if (server.exitCode !== null) break;
  }
  throw new Error(`no pude levantar python3 -m http.server en ${BASE}`);
}

// ------------------------------------------------------------------ medición dentro de la página
// (se serializa y corre en el navegador: no puede usar nada de afuera)
function measure(opts) {
  const W = innerWidth, se = document.scrollingElement;
  const desc = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += "#" + el.id;
    const cls = [...el.classList].slice(0, 3);
    if (cls.length) s += "." + cls.join(".");
    return s;
  };
  const pathOf = (el) => {
    const parts = [];
    for (let e = el; e && e !== document.body && parts.length < 4; e = e.parentElement) parts.unshift(desc(e));
    return parts.join(" > ");
  };
  const snippet = (el) => (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 40);
  const hiddenDeco = (el) => !!el.closest('[aria-hidden="true"]');
  const visible = (el, cs) => cs.display !== "none" && cs.visibility !== "hidden" && cs.visibility !== "collapse" &&
    (!el.checkVisibility || el.checkVisibility()); // también descarta el contenido de un <details> cerrado
  const clipAncestor = (el) => {
    for (let a = el.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX !== "visible" || cs.contain.includes("paint")) return a;
    }
    return null;
  };

  const res = {
    scrollWidth: se.scrollWidth, innerWidth: W, theme: document.documentElement.dataset.theme || "",
    lang: document.documentElement.lang, title: document.title, offenders: [], textOverflow: [], brokenImgs: [],
  };

  // elementos que se salen del viewport por la derecha o la izquierda
  const off = new Set();
  for (const el of document.body.querySelectorAll("*")) {
    if (el.closest("svg") && el.tagName.toLowerCase() !== "svg") continue;
    const cs = getComputedStyle(el);
    if (!visible(el, cs)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    if (r.right <= W + 1 && r.left >= -1) continue;
    if (r.right <= 0) continue; // escondido a la izquierda a propósito (p. ej. el link "saltar al contenido")
    const clip = clipAncestor(el);
    if (clip) {
      const cr = clip.getBoundingClientRect();
      if (cr.right <= W + 1 && cr.left >= -1) continue;
    }
    off.add(el);
  }
  for (const el of off) {
    let p = el.parentElement, outer = true;
    for (; p; p = p.parentElement) if (off.has(p)) { outer = false; break; }
    if (!outer) continue;
    // el más profundo que se sale (probable causa)
    let deepest = el, best = el.getBoundingClientRect().right;
    for (const d of off) {
      if (d !== el && el.contains(d)) {
        const rr = d.getBoundingClientRect().right;
        if (rr >= best - 0.5) { deepest = d; best = rr; }
      }
    }
    const r = el.getBoundingClientRect();
    res.offenders.push({
      sel: pathOf(el), left: Math.round(r.left), right: Math.round(r.right), deco: hiddenDeco(el),
      cause: deepest !== el ? pathOf(deepest) : "", causeRight: Math.round(best), text: snippet(deepest),
    });
  }

  // texto que desborda su propia caja
  for (const el of document.body.querySelectorAll("*")) {
    if (el.closest("svg") || hiddenDeco(el)) continue;
    const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!hasText) continue;
    const cs = getComputedStyle(el);
    if (!visible(el, cs) || cs.display.startsWith("inline") && cs.display !== "inline-block" && cs.display !== "inline-flex") continue;
    if (cs.overflowX !== "visible" || el.clientWidth === 0) continue;
    if (el.scrollWidth > el.clientWidth + 2) {
      const r = el.getBoundingClientRect();
      const right = Math.round(r.left + el.scrollWidth);
      const clip = clipAncestor(el);
      const clipped = clip && clip.getBoundingClientRect().right <= W + 1;
      res.textOverflow.push({ sel: pathOf(el), over: el.scrollWidth - el.clientWidth, text: snippet(el), right, pastViewport: right > W + 1 && !clipped });
    }
  }

  // imágenes rotas
  for (const img of document.images) {
    if (img.complete && img.naturalWidth === 0 && img.getAttribute("src")) res.brokenImgs.push(img.getAttribute("src"));
  }

  return res;
}

// ------------------------------------------------------------------ contraste sobre el fondo real
// Paso 1 (en la página): lista los elementos con texto, su color (o las paradas del degradado si el texto se pinta
// con background-clip: text) y esconde todo el texto para sacar una captura solo del fondo.
function contrastPrepare() {
  const cv = document.createElement("canvas");
  cv.width = cv.height = 1;
  const cx = cv.getContext("2d", { willReadFrequently: true });
  const probe = document.createElement("i");
  probe.style.display = "none";
  document.body.append(probe);
  const rgba = (str) => { // cualquier color CSS (color-mix, oklch…) → [r, g, b, a] en sRGB, o null
    probe.style.color = "";
    probe.style.color = str;
    if (!probe.style.color) return null;
    const resolved = getComputedStyle(probe).color;
    cx.clearRect(0, 0, 1, 1);
    cx.fillStyle = "#010203";
    cx.fillStyle = resolved;
    if (cx.fillStyle === "#010203" && !/^#010203$/i.test(resolved)) return null;
    cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const COLOR_RE = /color-mix\((?:[^()]|\([^()]*\))*\)|(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)|#[0-9a-f]{3,8}\b/gi;
  const clipsText = (s) => (s.backgroundClip || "").includes("text") || (s.webkitBackgroundClip || "").includes("text");
  const desc = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += "#" + el.id;
    const cls = [...el.classList].filter((c) => c !== "in").slice(0, 3);
    if (cls.length) s += "." + cls.join(".");
    return s;
  };
  const pathOf = (el) => {
    const parts = [];
    for (let e = el; e && e !== document.body && parts.length < 4; e = e.parentElement) parts.unshift(desc(e));
    return parts.join(" > ");
  };
  const items = [];
  for (const el of document.body.querySelectorAll("*")) {
    if (el.closest("svg") || el.closest('[aria-hidden="true"]') || el.closest(".sr-only")) continue;
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility !== "visible" || (el.checkVisibility && !el.checkVisibility())) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    let opacity = 1;
    for (let a = el; a; a = a.parentElement) opacity *= Number(getComputedStyle(a).opacity);
    if (opacity < 0.1) continue;
    let fgs = [rgba(cs.color)].filter(Boolean), gradText = false;
    if (!fgs.length || fgs[0][3] === 0) {
      let a = el;
      while (a && !clipsText(getComputedStyle(a))) a = a.parentElement;
      if (!a) continue;
      fgs = (getComputedStyle(a).backgroundImage.match(COLOR_RE) || []).map(rgba).filter((c) => c && c[3] > 0);
      if (!fgs.length) continue;
      a.setAttribute("data-qa-cliptext", "");
      gradText = true;
    }
    items.push({ sel: pathOf(el), fgs, opacity, gradText, size: parseFloat(cs.fontSize), weight: Number(cs.fontWeight) || 400,
      x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height });
  }
  probe.remove();
  const st = document.createElement("style");
  st.id = "qa-hide-text";
  st.textContent = "*, *::before, *::after { color: transparent !important; -webkit-text-fill-color: transparent !important; " +
    "text-shadow: none !important; text-decoration-color: transparent !important; caret-color: transparent !important; }" +
    " [data-qa-cliptext] { background-image: none !important; }";
  document.head.append(st);
  return items;
}

// Paso 2 (en la página): dibuja la captura en un canvas, mide el fondo detrás de cada elemento y restaura el texto.
async function contrastMeasure([b64, items]) {
  document.getElementById("qa-hide-text")?.remove();
  document.querySelectorAll("[data-qa-cliptext]").forEach((e) => e.removeAttribute("data-qa-cliptext"));
  const img = new Image();
  img.src = "data:image/png;base64," + b64;
  await img.decode();
  const cv = document.createElement("canvas");
  cv.width = img.naturalWidth;
  cv.height = img.naturalHeight;
  const cx = cv.getContext("2d", { willReadFrequently: true });
  cx.drawImage(img, 0, 0);
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const hex = (c) => "#" + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
  const out = [];
  for (const it of items) {
    const samples = [];
    // puntos del interior (15–85 % del ancho, 30–70 % del alto): las esquinas de una caja redondeada son fondo ajeno
    for (let i = 0; i < 5; i++) for (let j = 0; j < 3; j++) {
      const x = Math.round(it.x + it.w * (0.15 + 0.175 * i)), y = Math.round(it.y + it.h * (0.3 + 0.2 * j));
      if (x < 0 || y < 0 || x >= cv.width || y >= cv.height) continue;
      const d = cx.getImageData(x, y, 1, 1).data;
      samples.push([d[0], d[1], d[2]]);
    }
    if (!samples.length) continue;
    const ratios = [];
    for (const bg of samples) {
      let worst = null;
      for (const f0 of it.fgs) {
        const a = f0[3] * it.opacity;
        const f = [0, 1, 2].map((k) => f0[k] * a + bg[k] * (1 - a));
        const L1 = lum(f), L2 = lum(bg);
        const r = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
        if (!worst || r < worst.r) worst = { r, f, bg };
      }
      ratios.push(worst);
    }
    ratios.sort((a, b) => a.r - b.r);
    const pick = ratios[Math.floor(ratios.length * 0.2)]; // percentil 20: tolera íconos o bordes dentro de la caja
    const large = it.size >= 24 || (it.size >= 18.66 && it.weight >= 700);
    const need = large ? 3 : 4.5;
    if (pick.r < need) {
      out.push({ sel: it.sel, ratio: Math.floor(pick.r * 100) / 100, need, fg: hex(pick.f), bg: hex(pick.bg),
        size: Math.round(it.size * 10) / 10, note: it.gradText ? "texto con degradado" : "" });
    }
  }
  return out;
}

async function checkContrast(page) {
  const items = await page.evaluate(contrastPrepare);
  let png;
  try {
    png = await page.screenshot({ fullPage: true, type: "png", animations: "disabled" });
  } finally {
    if (!png) await page.evaluate(() => { document.getElementById("qa-hide-text")?.remove(); });
  }
  return page.evaluate(contrastMeasure, [png.toString("base64"), items]);
}

// menús desplegables abiertos que se salen de la pantalla
async function checkPopups(page, baseScrollWidth) {
  const out = [];
  for (const sel of ["details.menu", "details.lang"]) {
    const visible = await page.evaluate((s) => {
      const d = document.querySelector(s);
      if (!d) return false;
      const sum = d.querySelector("summary"), r = sum && sum.getBoundingClientRect();
      return !!(r && r.width > 0 && r.height > 0 && getComputedStyle(sum).visibility !== "hidden");
    }, sel);
    if (!visible) continue;
    await page.click(`${sel} > summary`);
    await page.waitForTimeout(120);
    const info = await page.evaluate((s) => {
      const d = document.querySelector(s), list = d.querySelector("ul");
      if (!list) return null;
      const r = list.getBoundingClientRect();
      return { open: d.open, left: Math.round(r.left), right: Math.round(r.right), bottom: Math.round(r.bottom), w: innerWidth, h: innerHeight,
        visible: r.width > 0 && r.height > 0, scrollWidth: document.scrollingElement.scrollWidth };
    }, sel);
    if (info) {
      if (!info.open || !info.visible) out.push({ level: "error", msg: `${sel}: al tocarlo no se abre o la lista queda invisible` });
      else if (info.right > info.w + 1 || info.left < -1) out.push({ level: "error", msg: `${sel} abierto se sale de la pantalla (left ${info.left}, right ${info.right}, ancho ${info.w})` });
      else if (info.bottom > info.h + 1) out.push({ level: "aviso", msg: `${sel} abierto pasa el borde inferior (bottom ${info.bottom} > ${info.h})` });
      // solo si el scroll aparece al abrirlo (si ya estaba, se informa en "Scroll horizontal")
      if (info.scrollWidth > info.w && info.scrollWidth > baseScrollWidth) {
        out.push({ level: "error", msg: `${sel} abierto genera scroll horizontal (${info.scrollWidth} > ${info.w})` });
      }
    }
    await page.keyboard.press("Escape");
    await page.evaluate((s) => { const d = document.querySelector(s); if (d) d.open = false; }, sel);
  }
  return out;
}

// ------------------------------------------------------------------ recorrido
const issues = new Map(); // clave → {level, cat, page, msg, combos:Set}
const raw = [];
const external = new Set();
function add(level, cat, page, msg, combo) {
  const key = `${level}|${cat}|${page}|${msg}`;
  if (!issues.has(key)) issues.set(key, { level, cat, page, msg, combos: new Set() });
  issues.get(key).combos.add(combo);
}

async function runTask(browser, t) {
  const { rel, width, theme, motion } = t;
  const combo = `${width} ${THEME_ES[theme] || theme}${motion === "reduce" ? "" : " animado"}`;
  const ctx = await browser.newContext({
    viewport: { width, height: HEIGHT }, colorScheme: theme, reducedMotion: motion, deviceScaleFactor: 1,
    locale: t.locale || "en-US", serviceWorkers: "block",
  });
  const blocked = new Set();
  await ctx.route("**/*", (route) => {
    const u = route.request().url();
    if (u.startsWith(BASE) || u.startsWith("data:") || u.startsWith("blob:")) return route.continue();
    external.add(u);
    blocked.add(u);
    return route.abort("blockedbyclient");
  });
  const page = await ctx.newPage();
  const consoleErrors = [];
  page.on("console", (m) => {
    // "Failed to load resource" ya sale como request fallida, con la URL
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource")) add("error", "Consola y JS", rel, `console.error: ${m.text().slice(0, 200)}`, combo);
    else if (m.type() === "warning") add("aviso", "Consola y JS", rel, `console.warn: ${m.text().slice(0, 200)}`, combo);
  });
  page.on("pageerror", (e) => add("error", "Consola y JS", rel, `excepción: ${String(e.message || e).split("\n")[0].slice(0, 200)}`, combo));
  page.on("requestfailed", (r) => {
    if (blocked.has(r.url())) return;
    add("error", "Requests", rel, `falló ${r.url().replace(BASE, "")} (${r.failure()?.errorText || "?"})`, combo);
  });
  page.on("response", (r) => {
    if (r.status() >= 400) add("error", "Requests", rel, `${r.status()} en ${r.url().replace(BASE, "")}`, combo);
  });
  const url = `${BASE}/${rel}`;
  try {
    await page.goto(url, { waitUntil: "load", timeout: 30000 });
    await page.evaluate(() => document.fonts.ready);
    // recorrer la página para disparar apariciones, lazy loading y efectos
    await page.evaluate(async () => {
      const wait = (ms) => new Promise((r) => setTimeout(r, ms));
      const H = document.scrollingElement.scrollHeight;
      for (let y = 0; y < H; y += Math.round(innerHeight * 0.8)) { scrollTo({ top: y, behavior: "instant" }); await wait(50); }
      scrollTo({ top: H, behavior: "instant" });
      await wait(150);
      await Promise.all([...document.images].map((i) => (i.complete ? 0 : new Promise((r) => { i.addEventListener("load", r); i.addEventListener("error", r); setTimeout(r, 3000); }))));
      scrollTo({ top: 0, behavior: "instant" });
      await wait(motionWait());
      function motionWait() { return matchMedia("(prefers-reduced-motion: reduce)").matches ? 150 : 700; }
    });
    if (t.locale) {
      // 404 en otro idioma: el texto tiene que cambiar
      const info = await page.evaluate(() => ({ lang: document.documentElement.lang, h1: document.querySelector("h1")?.textContent.trim() }));
      if (!info.lang.startsWith(t.locale.slice(0, 2))) add("error", "Interacción", rel, `con el navegador en ${t.locale} la 404 queda en lang="${info.lang}"`, combo);
      if (info.h1 === t.enH1) add("error", "Interacción", rel, `con el navegador en ${t.locale} el título de la 404 sigue en inglés ("${info.h1}")`, combo);
      return info;
    }
    const m = await page.evaluate(measure, {});
    raw.push({ rel, width, theme, motion, ...m });
    if (m.theme !== theme) add("error", "Interacción", rel, `el tema no se aplicó: data-theme="${m.theme}" con prefers-color-scheme ${theme}`, combo);
    if (m.scrollWidth > m.innerWidth) {
      const real = m.offenders.filter((o) => !o.deco);
      const causes = (real.length ? real : m.offenders)
        .map((o) => ({ right: o.right, s: `${o.sel} (right ${o.right}px)` + (o.cause ? ` ← ${o.cause.split(" > ").slice(-2).join(" > ")}${o.text ? ` "${o.text}"` : ""}` : (o.text ? ` "${o.text}"` : "")) }))
        .concat(m.textOverflow.filter((o) => o.pastViewport).map((o) => ({ right: o.right, s: `texto de ${o.sel} llega a ${o.right}px "${o.text}"` })))
        .sort((a, b) => b.right - a.right);
      const list = causes.slice(0, 3).map((c) => c.s).join("; ");
      add("error", "Scroll horizontal", rel, `scrollWidth ${m.scrollWidth} > ${m.innerWidth}` + (list ? ` · causa: ${list}` : " · causa no identificada (¿pseudo-elemento o margen?)"), combo);
    } else {
      for (const o of m.offenders) {
        if (o.deco) continue; // fondos decorativos con aria-hidden pueden pasarse del borde
        add("aviso", "Fuera del viewport", rel, `${o.sel} va de ${o.left} a ${o.right}px con viewport ${m.innerWidth}` +
          (o.cause ? ` (lo más ancho: ${o.cause.split(" > ").slice(-2).join(" > ")})` : "") + (o.text ? ` "${o.text}"` : "") + " — queda recortado", combo);
      }
      for (const o of m.textOverflow.filter((x) => x.pastViewport)) {
        add("aviso", "Fuera del viewport", rel, `el texto de ${o.sel} llega a ${o.right}px con viewport ${m.innerWidth} "${o.text}" — queda recortado`, combo);
      }
    }
    for (const o of m.textOverflow) add("aviso", "Texto que desborda su caja", rel, `${o.sel} (+${o.over}px) "${o.text}"`, combo);
    for (const src of m.brokenImgs) add("error", "Requests", rel, `imagen rota: ${src}`, combo);
    if (SHOTS && motion === "reduce") {
      const name = rel.replace(/\.html$/, "").replace(/\//g, "_");
      await page.screenshot({ path: path.join(SHOTS, `${name}__${width}__${theme}.png`), fullPage: true });
    }
    if (CONTRAST && motion === "reduce" && width === Math.max(...WIDTHS) && !t.locale) {
      await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
      // sin el texto en el mensaje, para que el mismo problema se agrupe en todas las páginas e idiomas
      for (const c of await checkContrast(page)) {
        add("aviso", "Contraste", rel, `${c.sel} — ${c.ratio}:1 < ${c.need} (${c.fg} sobre ${c.bg}, ${c.size}px${c.note ? ", " + c.note : ""})`, combo);
      }
    }
    if (t.popups) for (const p of await checkPopups(page, m.scrollWidth)) add(p.level, "Interacción", rel, p.msg, combo);
    if (t.toggle) {
      const before = await page.evaluate(() => document.documentElement.dataset.theme);
      const btn = await page.$("[data-theme-toggle]");
      if (btn && await btn.isVisible()) {
        await btn.click();
        const after = await page.evaluate(() => document.documentElement.dataset.theme);
        if (after === before) add("error", "Interacción", rel, "el botón de tema no cambia data-theme", combo);
      }
    }
  } catch (e) {
    add("error", "Carga", rel, `no se pudo revisar: ${String(e.message || e).split("\n")[0].slice(0, 200)}`, combo);
  } finally {
    await ctx.close();
  }
}

async function main() {
  const t0 = Date.now();
  let chromium;
  try {
    ({ chromium } = createRequire(import.meta.url)(PW));
  } catch (e) {
    console.error(`No encuentro playwright-core en ${PW} (definí PLAYWRIGHT_CORE): ${e.message}`);
    process.exit(2);
  }
  let serverNote;
  try { serverNote = await ensureServer(); } catch (e) { console.error(`Servidor: ${e.message}`); process.exit(2); }
  if (SHOTS) mkdirSync(SHOTS, { recursive: true });
  let browser;
  try {
    browser = await chromium.launch({ executablePath: existsSync(CHROMIUM) ? CHROMIUM : undefined, headless: true });
  } catch (e) {
    console.error(`No pude abrir Chromium (${CHROMIUM}; definí CHROMIUM_PATH): ${e.message.split("\n")[0]}`);
    process.exit(2);
  }

  const tasks = [];
  for (const rel of pages) {
    for (const width of WIDTHS) for (const theme of THEMES) {
      tasks.push({ rel, width, theme, motion: "reduce", popups: theme === THEMES[0], toggle: theme === THEMES[0] && width === WIDTHS[0] });
    }
    if (MOTION) for (const width of [Math.min(...WIDTHS), Math.max(...WIDTHS)].filter((w, i, a) => a.indexOf(w) === i)) {
      tasks.push({ rel, width, theme: THEMES[0], motion: "no-preference" });
    }
  }
  if (pages.includes("404.html")) {
    const html = readFileSync(path.join(ROOT, "404.html"), "utf8");
    const enH1 = (html.match(/<h1[^>]*>([^<]*)<\/h1>/) || [])[1]?.trim();
    for (const locale of ["es-UY", "fr-FR", "pt-BR"]) tasks.push({ rel: "404.html", width: WIDTHS[0], theme: THEMES[0], motion: "reduce", locale, enH1 });
  }

  let next = 0, done = 0;
  const tty = process.stderr.isTTY;
  async function worker() {
    while (next < tasks.length) {
      const t = tasks[next++];
      await runTask(browser, t);
      done++;
      if (tty) process.stderr.write(`\r  ${done}/${tasks.length} cargas…`);
    }
  }
  await Promise.all(Array.from({ length: Math.max(1, CONCURRENCY) }, worker));
  if (tty) process.stderr.write("\r" + " ".repeat(40) + "\r");
  await browser.close();
  stopServer();

  // ------------------------------------------------------------------ salida
  const C = process.stdout.isTTY && !process.env.NO_COLOR
    ? { red: "\x1b[31m", yellow: "\x1b[33m", green: "\x1b[32m", bold: "\x1b[1m", dim: "\x1b[2m", off: "\x1b[0m" }
    : { red: "", yellow: "", green: "", bold: "", dim: "", off: "" };
  const secs = Math.round((Date.now() - t0) / 1000);
  console.log(`${C.bold}Chequeo en el navegador${C.off} · ${pages.length} páginas · anchos ${WIDTHS.join(", ")} · temas ${THEMES.map((t) => THEME_ES[t] || t).join(", ")}` +
    ` · reduced motion${MOTION ? " + pasada animada" : ""} · ${tasks.length} cargas · ${secs} s`);
  console.log(`${C.dim}${serverNote}${SHOTS ? ` · capturas en ${SHOTS}` : ""}${external.size ? ` · ${external.size} pedidos a otros dominios bloqueados` : ""}${C.off}`);
  const cats = ["Carga", "Consola y JS", "Requests", "Scroll horizontal", "Fuera del viewport", "Texto que desborda su caja", "Interacción", "Contraste"];
  const all = [...issues.values()];
  const comboOrder = (s) => [...s].sort((a, b) => parseInt(a) - parseInt(b) || a.localeCompare(b));
  const fmtCombos = (set) => {
    const byWidth = new Map();
    for (const c of comboOrder(set)) {
      const [w, ...rest] = c.split(" ");
      if (!byWidth.has(w)) byWidth.set(w, []);
      byWidth.get(w).push(rest.join(" "));
    }
    return [...byWidth].map(([w, r]) => `${w}px ${r.join("/")}`).join(", ");
  };
  for (const cat of cats) {
    const items = all.filter((i) => i.cat === cat);
    const e = items.filter((i) => i.level === "error").length;
    // en contraste se cuenta por elemento y tema (las páginas se agrupan en una línea)
    const w = cat === "Contraste" ? new Set(items.map((i) => `${i.msg.split(" — ")[0]}|${fmtCombos(i.combos)}`)).size : items.length - e;
    const status = !items.length ? `${C.green}OK${C.off}` :
      [e && `${C.red}${e} error${e > 1 ? "es" : ""}${C.off}`, w && `${C.yellow}${w} aviso${w > 1 ? "s" : ""}${C.off}`].filter(Boolean).join(", ");
    console.log(`\n${C.bold}${cat}${C.off}: ${status}`);
    items.sort((a, b) => (a.level === b.level ? 0 : a.level === "error" ? -1 : 1) || a.page.localeCompare(b.page) || a.msg.localeCompare(b.msg));
    // los avisos de contraste se agrupan por mensaje (suelen repetirse en todas las páginas)
    if (cat === "Contraste") {
      // mismo elemento (selector) y mismo tema → una sola línea con el peor caso y todas las páginas
      const byMsg = new Map();
      const ratioOf = (msg) => parseFloat(msg.split(" — ")[1]);
      for (const i of items) {
        const k = `${i.msg.split(" — ")[0]}|${fmtCombos(i.combos)}`;
        if (!byMsg.has(k)) byMsg.set(k, { ...i, pages: [] });
        const g = byMsg.get(k);
        if (!g.pages.includes(i.page)) g.pages.push(i.page);
        if (ratioOf(i.msg) < ratioOf(g.msg)) g.msg = i.msg;
      }
      for (const i of [...byMsg.values()].sort((a, b) => ratioOf(a.msg) - ratioOf(b.msg))) {
        const pg = i.pages.length > 3 ? `${i.pages.slice(0, 3).join(", ")} y ${i.pages.length - 3} más` : i.pages.join(", ");
        console.log(`  ${C.yellow}aviso${C.off} ${C.dim}${pg} @ ${fmtCombos(i.combos)}${C.off}  ${i.msg}`);
      }
      continue;
    }
    for (const i of items) {
      const tag = i.level === "error" ? `${C.red}ERROR${C.off}` : `${C.yellow}aviso${C.off}`;
      console.log(`  ${tag} ${C.dim}${i.page} @ ${fmtCombos(i.combos)}${C.off}  ${i.msg}`);
    }
  }
  const nErr = all.filter((i) => i.level === "error").length;
  const contrastKeys = new Set(all.filter((i) => i.cat === "Contraste").map((i) => `${i.msg.split(" — ")[0]}|${fmtCombos(i.combos)}`));
  const nWarn = all.filter((i) => i.level === "aviso" && i.cat !== "Contraste").length + contrastKeys.size;
  console.log(`\n${nErr ? C.red : C.green}${C.bold}Resumen: ${nErr} error${nErr !== 1 ? "es" : ""}, ${nWarn} aviso${nWarn !== 1 ? "s" : ""}${C.off}` +
    (nWarn ? " (los avisos no hacen fallar)" : ""));
  if (JSON_OUT) writeFileSync(JSON_OUT, JSON.stringify({ issues: all.map((i) => ({ ...i, combos: [...i.combos] })), raw }, null, 1));
  process.exit(nErr ? 1 : 0);
}

main().catch((e) => { console.error(e); stopServer(); process.exit(2); });
