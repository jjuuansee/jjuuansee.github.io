#!/usr/bin/env python3
"""Control de calidad del portfolio (solo librería estándar, sin dependencias).

    python3 tools/check.py                # todos los chequeos
    python3 tools/check.py --no-build     # sin regenerar en una copia temporal (más rápido)
    python3 tools/check.py --errors-only  # oculta los avisos
    python3 tools/check.py --strict       # los avisos también hacen fallar

Qué revisa:
  1. Build: build.py corre (en una copia temporal, sin tocar el repo ni git) y lo publicado está al día con src/.
  2. HTML: etiquetas sin cerrar, ids duplicados, marcadores {{...}} sin reemplazar, JSON-LD válido, cada logo con su <symbol>.
  3. Enlaces y recursos: links internos y anclas #id, img/css/js/fuentes, url() del CSS, recursos del JS,
     relación de aspecto de las imágenes y archivos de assets/ que nadie usa.
  4. SEO: <html lang> por carpeta, canonical, hreflang recíproco con x-default, og:*, un solo <h1>, título y descripción.
  5. Accesibilidad: alt, nombres accesibles, referencias aria, aria-hidden con foco, orden de títulos, roles.
  6. Paridad entre idiomas (sobre src/content): ids, data-fx, métricas, cifras, figuras, tablas, links y estructura.
  7. Traducción: texto en inglés olvidado (heurística) y espacio insécable del francés antes de : ; ? ! (avisos).
  8. CSS y JS: sintaxis (node --check si hay node), llaves del CSS, variables CSS usadas y no definidas.

Sale con código 1 si hay errores; los avisos no hacen fallar (salvo con --strict).
"""
import argparse
import difflib
import importlib.util
import json
import os
import posixpath
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent

# Valores de respaldo por si build.py no se puede importar (lo normal es leerlos de build.py)
FALLBACK_BASE = "https://jjuuansee.github.io/"
FALLBACK_LANGS = [("en", "", "English", "en", "en_US"), ("es", "es/", "Español", "es", "es_LA"),
                  ("fr", "fr/", "Français", "fr", "fr_FR"), ("pt", "pt/", "Português", "pt-BR", "pt_BR")]
FALLBACK_PAGES = [("index", "index.html"),
                  ("privacy-first-face-recognition", "projects/privacy-first-face-recognition.html"),
                  ("wind-turbine-anomaly-detection", "projects/wind-turbine-anomaly-detection.html"),
                  ("chest-xray-pneumonia-detection", "projects/chest-xray-pneumonia-detection.html")]

SECTIONS = [
    ("build", "Build: páginas al día con src/"),
    ("html", "HTML"),
    ("links", "Enlaces y recursos"),
    ("seo", "SEO y metadatos"),
    ("a11y", "Accesibilidad"),
    ("parity", "Paridad entre idiomas"),
    ("i18n", "Traducción y tipografía"),
    ("code", "CSS y JS"),
]
EXCLUDE_DIRS = {".git", "src", "tools", "node_modules", "__pycache__", ".github"}


# ----------------------------------------------------------------------------------------------- informe
class Report:
    def __init__(self):
        self.items = []  # (sección, nivel, dónde, mensaje)

    def error(self, sec, where, msg):
        self.items.append((sec, "error", where, msg))

    def warn(self, sec, where, msg):
        self.items.append((sec, "aviso", where, msg))

    def count(self, level):
        return sum(1 for it in self.items if it[1] == level)


def colors(enabled):
    if not enabled:
        return dict(red="", yellow="", green="", bold="", dim="", off="")
    return dict(red="\033[31m", yellow="\033[33m", green="\033[32m", bold="\033[1m", dim="\033[2m", off="\033[0m")


# ----------------------------------------------------------------------------------------------- árbol HTML
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
OPTIONAL_END = {"p", "li", "dt", "dd", "tr", "td", "th", "thead", "tbody", "tfoot", "option", "optgroup",
                "colgroup", "caption", "rt", "rp", "html", "head", "body"}
P_CLOSERS = {"address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset", "figcaption", "figure",
             "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr", "main", "menu", "nav",
             "ol", "p", "pre", "section", "table", "ul"}
SKIP_TEXT = {"script", "style", "template", "noscript"}


class Node:
    __slots__ = ("tag", "attrs", "children", "parent", "line")

    def __init__(self, tag, attrs, parent, line):
        self.tag = tag
        self.attrs = {k: ("" if v is None else v) for k, v in attrs}
        self.children = []
        self.parent = parent
        self.line = line

    def get(self, key, default=""):
        return self.attrs.get(key, default)

    def classes(self):
        return self.attrs.get("class", "").split()

    def iter(self):
        stack = [self]
        while stack:
            n = stack.pop()
            yield n
            stack.extend(reversed([c for c in n.children if isinstance(c, Node)]))

    def ancestors(self):
        n = self.parent
        while n is not None:
            yield n
            n = n.parent

    def find_all(self, tag):
        return [n for n in self.iter() if n.tag == tag]


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", [], None, 0)
        self.stack = [self.root]
        self.problems = []  # (línea, mensaje)

    def _implicit_close(self, tag):
        top = self.stack[-1].tag
        if tag in P_CLOSERS and top == "p":
            self.stack.pop()
        elif tag == "li" and top == "li":
            self.stack.pop()
        elif tag in ("dt", "dd") and top in ("dt", "dd"):
            self.stack.pop()
        elif tag in ("td", "th") and top in ("td", "th"):
            self.stack.pop()
        elif tag == "tr" and top in ("td", "th", "tr"):
            while self.stack[-1].tag in ("td", "th", "tr"):
                self.stack.pop()

    def handle_starttag(self, tag, attrs):
        self._implicit_close(tag)
        node = Node(tag, attrs, self.stack[-1], self.getpos()[0])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1], self.getpos()[0])
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        line = self.getpos()[0]
        if tag in VOID:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                for n in self.stack[i + 1:]:
                    if n.tag not in OPTIONAL_END:
                        self.problems.append((n.line, f"<{n.tag}> sin cerrar (lo cierra a la fuerza </{tag}> de la línea {line})"))
                del self.stack[i:]
                return
        self.problems.append((line, f"</{tag}> sin etiqueta de apertura"))

    def handle_data(self, data):
        self.stack[-1].children.append(data)

    def finish(self):
        self.close()
        for n in self.stack[1:]:
            if n.tag not in OPTIONAL_END:
                self.problems.append((n.line, f"<{n.tag}> sin cerrar al final del documento"))
        return self.root


def parse_html(text):
    tb = TreeBuilder()
    tb.feed(text)
    return tb.finish(), tb.problems


def text_of(node, alt=True, skip_hidden=False):
    out = []

    def walk(n):
        for c in n.children:
            if isinstance(c, str):
                out.append(c)
                continue
            if c.tag in SKIP_TEXT:
                continue
            if skip_hidden and c.get("aria-hidden") == "true":
                continue
            if c.tag == "img":
                if alt:
                    out.append(c.get("alt"))
                continue
            if c.tag == "svg":
                titles = [t for t in c.find_all("title")]
                if titles and not skip_hidden:
                    out.append(text_of(titles[0]))
                elif titles and c.get("aria-hidden") != "true":
                    out.append(text_of(titles[0]))
                continue
            walk(c)

    walk(node)
    return "".join(out)


def norm_ws(s):
    return re.sub(r"\s+", " ", s).strip()


# ----------------------------------------------------------------------------------------------- páginas
class Page:
    def __init__(self, rel, code=None, prefix=None, html_lang=None, og_locale=None, slug=None, page_path=None):
        self.rel = rel
        self.path = ROOT / rel
        self.code, self.prefix, self.html_lang, self.og_locale = code, prefix, html_lang, og_locale
        self.slug, self.page_path = slug, page_path
        self.text = self.path.read_text(encoding="utf-8")
        self.root, self.problems = parse_html(self.text)
        self.ids = defaultdict(list)
        for n in self.root.iter():
            if "id" in n.attrs:
                self.ids[n.attrs["id"]].append(n.line)
            elif n.tag == "a" and n.get("name"):
                self.ids[n.get("name")].append(n.line)
        self.src = None
        self.map = None  # (línea de <main> en la página, primera línea del contenido en la fuente)
        if code and slug:
            src = ROOT / "src" / "content" / code / f"{slug}.html"
            if src.exists():
                self.src = src
                self.map = self._line_map(src)

    def _line_map(self, src):
        main_line = None
        for i, line in enumerate(self.text.splitlines(), 1):
            if "<main" in line:
                main_line = i
                break
        if main_line is None:
            return None
        stext = src.read_text(encoding="utf-8")
        m = re.match(r"\s*<!--.*?-->\n?", stext, re.S)
        first = stext[: m.end()].count("\n") + 1 if m else 1
        return main_line, first

    def where(self, line=None):
        if line is None:
            return self.rel
        loc = f"{self.rel}:{line}"
        if self.map and self.src and line >= self.map[0]:
            src_line = self.map[1] + (line - self.map[0])
            loc += f" (src/{self.src.relative_to(ROOT / 'src')}:{src_line})"
        return loc


def load_build_config(rep):
    path = ROOT / "tools" / "build.py"
    try:
        spec = importlib.util.spec_from_file_location("portfolio_build_cfg", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.BASE, list(mod.LANGS), list(mod.PAGES)
    except Exception as e:  # noqa: BLE001
        rep.error("build", "tools/build.py", f"no se pudo importar para leer LANGS/PAGES ({type(e).__name__}: {e}); uso valores por defecto")
        return FALLBACK_BASE, FALLBACK_LANGS, FALLBACK_PAGES


def discover_html():
    found = []
    for p in ROOT.rglob("*.html"):
        rel = p.relative_to(ROOT)
        if rel.parts[0] in EXCLUDE_DIRS or any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        found.append(rel.as_posix())
    return sorted(found)


# ----------------------------------------------------------------------------------------------- 1. build
def check_build(rep, langs, pages):
    tmp = Path(tempfile.mkdtemp(prefix="portfolio-check-"))
    try:
        copy = tmp / "site"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"), symlinks=True)
        before = {p.relative_to(copy).as_posix() for p in copy.rglob("*") if p.is_file()}
        try:
            res = subprocess.run([sys.executable, "-B", str(copy / "tools" / "build.py")], cwd=copy,
                                 capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            rep.error("build", "tools/build.py", "build.py tardó más de 120 s")
            return
        if res.returncode != 0:
            tail = (res.stderr or res.stdout).strip().splitlines()[-6:]
            rep.error("build", "tools/build.py", "build.py falló:\n" + "\n".join("      " + t for t in tail))
            return
        changed, created = [], []
        for p in sorted(copy.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(copy).as_posix()
            if rel not in before:
                created.append(rel)
                continue
            orig = ROOT / rel
            if not orig.exists() or orig.read_bytes() != p.read_bytes():
                changed.append((rel, orig, p))
        for rel in created:
            rep.error("build", rel, "build.py genera este archivo y no está en el repo: correr python3 tools/build.py")
        for rel, orig, new in changed:
            try:
                a = orig.read_text(encoding="utf-8").splitlines()
                b = new.read_text(encoding="utf-8").splitlines()
                diff = [d for d in difflib.unified_diff(a, b, "en disco", "build.py", n=0, lineterm="")
                        if not d.startswith(("---", "+++"))]
                shown = [("      " + d)[:160] for d in diff[:6]]
                more = f"\n      … ({len(diff) - 6} líneas más)" if len(diff) > 6 else ""
                detail = "\n" + "\n".join(shown) + more if shown else ""
            except UnicodeDecodeError:
                detail = ""
            rep.error("build", rel, "desactualizado respecto de src/ y build.py: correr python3 tools/build.py" + detail)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------------------------------------------- utilidades de URL
def url_to_rel(page_rel, url, base):
    """Devuelve (tipo, ruta relativa a la raíz o None, fragmento). tipo: internal | external | skip."""
    url = url.strip()
    if not url or url.startswith(("mailto:", "tel:", "javascript:", "data:", "blob:", "about:")):
        return "skip", None, ""
    if url.startswith(base):
        url = "/" + url[len(base):]
    parts = urlsplit(url)
    if parts.scheme or parts.netloc:
        return "external", url, ""
    path = unquote(parts.path)
    if path == "":
        target = page_rel
    elif path.startswith("/"):
        target = posixpath.normpath(path.lstrip("/") or ".")
    else:
        target = posixpath.normpath(posixpath.join(posixpath.dirname(page_rel), path))
    if target == ".":
        target = ""
    if target.startswith(".."):
        return "internal", None, parts.fragment
    if path.endswith("/") or target == "" or (ROOT / target).is_dir():
        target = posixpath.join(target, "index.html") if target else "index.html"
    return "internal", target, parts.fragment


def image_size(path):
    """(ancho, alto) intrínsecos de png/webp/svg/jpg o None."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    suf = path.suffix.lower()
    try:
        if suf == ".png" and data[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", data[16:24])
        if suf == ".webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            chunk = data[12:16]
            if chunk == b"VP8X":
                return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
            if chunk == b"VP8L":
                b = int.from_bytes(data[21:25], "little")
                return 1 + (b & 0x3FFF), 1 + ((b >> 14) & 0x3FFF)
            if chunk == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                return w & 0x3FFF, h & 0x3FFF
        if suf in (".jpg", ".jpeg") and data[:2] == b"\xff\xd8":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return w, h
                i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
        if suf == ".svg":
            head = data[:4000].decode("utf-8", "replace")
            m = re.search(r"<svg\b[^>]*>", head, re.S)
            if not m:
                return None
            tag = m.group(0)
            vb = re.search(r'viewBox\s*=\s*"([^"]+)"', tag)
            w = re.search(r'\swidth\s*=\s*"([\d.]+)(px)?"', tag)
            h = re.search(r'\sheight\s*=\s*"([\d.]+)(px)?"', tag)
            if w and h:
                return float(w.group(1)), float(h.group(1))
            if vb:
                nums = [float(x) for x in re.split(r"[\s,]+", vb.group(1).strip())]
                if len(nums) == 4:
                    return nums[2], nums[3]
    except (struct.error, ValueError, IndexError):
        return None
    return None


# ----------------------------------------------------------------------------------------------- 2. HTML
def check_html(rep, pages):
    for pg in pages.values():
        for line, msg in pg.problems:
            rep.error("html", pg.where(line), msg)
        for ident, lines in pg.ids.items():
            if len(lines) > 1:
                rep.error("html", pg.where(lines[1]), f'id duplicado "{ident}" (líneas {", ".join(map(str, lines))})')
        for i, line in enumerate(pg.text.splitlines(), 1):
            for m in re.finditer(r"\{\{\s*[\w.-]+\s*\}\}", line):
                rep.error("html", pg.where(i), f"marcador sin reemplazar {m.group(0)}")
        for n in pg.root.find_all("script"):
            if n.get("type") == "application/ld+json":
                raw = "".join(c for c in n.children if isinstance(c, str))
                try:
                    json.loads(raw)
                except ValueError as e:
                    rep.error("html", pg.where(n.line), f"JSON-LD inválido: {e}")
        # logos (tools/logos.py): cada <use href="#logo-…"> necesita su <symbol> en el sprite de la misma página
        symbols = {n.get("id") for n in pg.root.find_all("symbol")}
        used = set()
        for n in pg.root.find_all("use"):
            ref = n.get("href") or n.get("xlink:href")
            if ref.startswith("#logo-"):
                used.add(ref[1:])
                if ref[1:] not in symbols:
                    rep.error("html", pg.where(n.line), f'el logo "{ref}" no tiene su <symbol> en la página (correr python3 tools/build.py)')
        for ident in sorted(i for i in symbols if i.startswith("logo-") and i not in used):
            rep.warn("html", pg.rel, f'<symbol id="{ident}"> que ningún logo de la página usa (sobra en el sprite)')
        if not pg.text.lstrip().lower().startswith("<!doctype html>"):
            rep.error("html", pg.where(1), "falta <!DOCTYPE html> al principio")


# ----------------------------------------------------------------------------------------------- 3. enlaces y recursos
LINK_ATTRS = [("a", "href"), ("area", "href"), ("link", "href"), ("script", "src"), ("img", "src"), ("img", "srcset"),
              ("source", "src"), ("source", "srcset"), ("video", "src"), ("video", "poster"), ("audio", "src"),
              ("iframe", "src"), ("object", "data"), ("embed", "src"), ("use", "href"), ("use", "xlink:href"),
              ("image", "href"), ("form", "action")]
CSS_URL = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)")


def check_links(rep, pages, base, referenced):
    external = Counter()
    for pg in pages.values():
        for n in pg.root.iter():
            urls = []
            for tag, attr in LINK_ATTRS:
                if n.tag == tag and attr in n.attrs:
                    val = n.attrs[attr]
                    if attr == "srcset":
                        urls += [u.strip().split()[0] for u in val.split(",") if u.strip()]
                    else:
                        urls.append(val)
            if n.tag == "meta" and (n.get("property") in ("og:image", "twitter:image") or n.get("name") == "twitter:image"):
                urls.append(n.get("content"))
            if "style" in n.attrs:
                urls += [m.group(2) for m in CSS_URL.finditer(n.get("style"))]
            for url in urls:
                if n.tag == "a" and url.strip() == "#":
                    rep.warn("links", pg.where(n.line), 'enlace a "#" sin destino')
                    continue
                kind, target, frag = url_to_rel(pg.rel, url, base)
                if kind == "external":
                    external[url] += 1
                    continue
                if kind == "skip":
                    continue
                if target is None:
                    rep.error("links", pg.where(n.line), f'"{url}" apunta fuera del sitio')
                    continue
                if not (ROOT / target).is_file():
                    rep.error("links", pg.where(n.line), f'<{n.tag}> apunta a un archivo que no existe: "{url}" → {target}')
                    continue
                referenced.add(target)
                if frag and n.tag in ("a", "area"):
                    tp = pages.get(target)
                    if tp is None:
                        continue
                    if frag == "top" and "top" not in tp.ids:
                        continue  # "#top" siempre lleva al principio
                    if unquote(frag) not in tp.ids:
                        rep.error("links", pg.where(n.line), f'ancla inexistente "#{frag}" en {target} ("{url}")')
    return external


def check_assets(rep, pages, referenced):
    # url() del CSS
    for css in sorted((ROOT / "assets").rglob("*.css")):
        rel = css.relative_to(ROOT).as_posix()
        text = css.read_text(encoding="utf-8")
        for m in CSS_URL.finditer(text):
            url = m.group(2).strip()
            if url.startswith(("data:", "#", "http:", "https:")):
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), unquote(urlsplit(url).path)))
            line = text.count("\n", 0, m.start()) + 1
            if not (ROOT / target).is_file():
                rep.error("links", f"{rel}:{line}", f'url() a un archivo que no existe: "{url}"')
            else:
                referenced.add(target)
    # recursos que carga el JS (worker, URL relativas al script, fetch)
    for js in sorted((ROOT / "assets").rglob("*.js")):
        rel = js.relative_to(ROOT).as_posix()
        text = js.read_text(encoding="utf-8")
        pat = r"""(?:new\s+URL|new\s+Worker|importScripts|fetch)\(\s*(['"])([^'"]+\.(?:js|json|svg|png|webp|jpg|woff2|css))\1"""
        for m in re.finditer(pat, text):
            url = m.group(2)
            if urlsplit(url).scheme:
                continue
            target = (url.lstrip("/") if url.startswith("/")
                      else posixpath.normpath(posixpath.join(posixpath.dirname(rel), url)))
            line = text.count("\n", 0, m.start()) + 1
            if not (ROOT / target).is_file():
                rep.error("links", f"{rel}:{line}", f'el script carga un archivo que no existe: "{url}"')
            else:
                referenced.add(target)
    # relación de aspecto declarada vs. real
    for pg in pages.values():
        for img in pg.root.find_all("img"):
            w, h = img.get("width"), img.get("height")
            kind, target, _ = url_to_rel(pg.rel, img.get("src"), BASE_URL[0])
            if kind != "internal" or not target or not (ROOT / target).is_file():
                continue
            if not (w and h):
                rep.warn("links", pg.where(img.line), f"<img> sin width/height (salto de diseño al cargar): {img.get('src')}")
                continue
            size = image_size(ROOT / target)
            try:
                dw, dh = float(w), float(h)
            except ValueError:
                continue
            if size and size[0] and size[1] and dh:
                real, decl = size[0] / size[1], dw / dh
                if abs(real - decl) / real > 0.02:
                    rep.warn("links", pg.where(img.line),
                             f"{target}: width/height dicen {w}×{h} (relación {decl:.2f}) y la imagen mide "
                             f"{size[0]:g}×{size[1]:g} (relación {real:.2f})")
    # archivos de assets/ que nada usa
    unused = []
    for p in sorted((ROOT / "assets").rglob("*")):
        if p.is_file():
            rel = p.relative_to(ROOT).as_posix()
            if rel not in referenced:
                unused.append(rel)
    if unused:
        rep.warn("links", "assets/", f"{len(unused)} archivo(s) que ninguna página, CSS ni JS usa: " + ", ".join(unused))


# ----------------------------------------------------------------------------------------------- 4. SEO
def head_meta(pg):
    out = {"canonical": [], "alternates": [], "meta": {}, "title": None}
    for n in pg.root.iter():
        if n.tag == "link":
            rels = n.get("rel").lower().split()
            if "canonical" in rels:
                out["canonical"].append(n)
            if "alternate" in rels and n.get("hreflang"):
                out["alternates"].append(n)
        elif n.tag == "meta":
            key = n.get("property") or n.get("name")
            if key:
                out["meta"].setdefault(key.lower(), []).append(n)
        elif n.tag == "title" and out["title"] is None:
            out["title"] = n
    return out


def check_seo(rep, pages, langs, page_list, base):
    by_code = {c: (prefix, html_lang, og_locale) for c, prefix, _, html_lang, og_locale in langs}
    html_langs = {html_lang for _, _, _, html_lang, _ in langs}
    url_of = lambda prefix, page_path: base + prefix + ("" if page_path == "index.html" else page_path)  # noqa: E731
    titles, descs, long_desc = defaultdict(list), defaultdict(list), []
    metas = {rel: head_meta(pg) for rel, pg in pages.items()}

    for rel, pg in pages.items():
        hm = metas[rel]
        htmls = pg.root.find_all("html")
        lang_attr = htmls[0].get("lang") if htmls else ""
        h1s = pg.root.find_all("h1")
        if len(h1s) != 1:
            rep.error("seo", pg.where(h1s[1].line if len(h1s) > 1 else None),
                      f"tiene {len(h1s)} <h1> (debe haber exactamente uno)")
        if "viewport" not in hm["meta"]:
            rep.error("seo", pg.where(), 'falta <meta name="viewport">')
        if not any(n.get("charset") for n in pg.root.find_all("meta")):
            rep.error("seo", pg.where(), "falta <meta charset>")
        title = norm_ws(text_of(hm["title"])) if hm["title"] is not None else ""
        if not title:
            rep.error("seo", pg.where(), "falta <title> o está vacío")

        if pg.code is None:  # 404 u otra página suelta
            if rel == "404.html":
                robots = " ".join(n.get("content") for n in hm["meta"].get("robots", []))
                if "noindex" not in robots:
                    rep.warn("seo", pg.where(), 'la 404 debería tener <meta name="robots" content="noindex">')
                if not lang_attr:
                    rep.error("seo", pg.where(), "<html> sin atributo lang")
            continue

        titles[(pg.code, title)].append(rel)
        prefix, html_lang, og_locale = by_code[pg.code]
        if lang_attr != html_lang:
            rep.error("seo", pg.where(htmls[0].line if htmls else None),
                      f'<html lang="{lang_attr}"> pero la carpeta corresponde a "{html_lang}"')
        canonical = url_of(prefix, pg.page_path)
        if len(hm["canonical"]) != 1:
            rep.error("seo", pg.where(), f'tiene {len(hm["canonical"])} <link rel="canonical"> (debe haber uno)')
        elif hm["canonical"][0].get("href") != canonical:
            rep.error("seo", pg.where(hm["canonical"][0].line),
                      f'canonical "{hm["canonical"][0].get("href")}" ≠ "{canonical}"')
        desc_nodes = hm["meta"].get("description", [])
        desc = norm_ws(desc_nodes[0].get("content")) if desc_nodes else ""
        if not desc:
            rep.error("seo", pg.where(), "falta meta description o está vacía")
        else:
            descs[(pg.code, desc)].append(rel)
            if len(desc) > 160 or len(desc) < 50:
                long_desc.append(f"{rel} ({len(desc)})")
        for key in ("og:title", "og:description", "og:image", "og:url", "og:locale", "og:type", "twitter:card"):
            if not hm["meta"].get(key) or not hm["meta"][key][0].get("content").strip():
                rep.error("seo", pg.where(), f'falta <meta property="{key}">')
        if hm["meta"].get("og:url") and hm["meta"]["og:url"][0].get("content") != canonical:
            rep.error("seo", pg.where(hm["meta"]["og:url"][0].line), f'og:url ≠ canonical ({canonical})')
        if hm["meta"].get("og:locale") and hm["meta"]["og:locale"][0].get("content") != og_locale:
            rep.error("seo", pg.where(hm["meta"]["og:locale"][0].line),
                      f'og:locale "{hm["meta"]["og:locale"][0].get("content")}" ≠ "{og_locale}"')
        if hm["meta"].get("og:image"):
            node = hm["meta"]["og:image"][0]
            kind, target, _ = url_to_rel(rel, node.get("content"), base)
            if not node.get("content").startswith("http"):
                rep.error("seo", pg.where(node.line), "og:image debe ser una URL absoluta")
            if kind == "internal" and target and (ROOT / target).is_file():
                size = image_size(ROOT / target)
                if size and tuple(size) != (1200, 630):
                    rep.warn("seo", pg.where(node.line), f"og:image {target} mide {size[0]}×{size[1]} (lo habitual es 1200×630)")
        for n in pg.root.find_all("script"):
            if n.get("type") == "application/ld+json":
                try:
                    data = json.loads("".join(c for c in n.children if isinstance(c, str)))
                except ValueError:
                    continue
                if isinstance(data, dict) and data.get("url") and data["url"] != canonical:
                    rep.warn("seo", pg.where(n.line), f'JSON-LD "url" {data["url"]} ≠ canonical')

        # hreflang
        seen = Counter(n.get("hreflang") for n in hm["alternates"])
        for hl, k in seen.items():
            if k > 1:
                rep.error("seo", pg.where(), f'hreflang="{hl}" repetido {k} veces')
        expected = html_langs | {"x-default"}
        missing, extra = expected - set(seen), set(seen) - expected
        if missing:
            rep.error("seo", pg.where(), "faltan hreflang: " + ", ".join(sorted(missing)))
        if extra:
            rep.error("seo", pg.where(), "hreflang de más o mal escritos: " + ", ".join(sorted(extra)))
        for n in hm["alternates"]:
            hl, href = n.get("hreflang"), n.get("href")
            if not href.startswith("http"):
                rep.error("seo", pg.where(n.line), f'hreflang="{hl}" con URL relativa "{href}" (deben ser absolutas)')
            if hl == "x-default":
                want = url_of(by_code["en"][0] if "en" in by_code else "", pg.page_path)
                if href != want:
                    rep.error("seo", pg.where(n.line), f'x-default "{href}" debería ser la versión en inglés "{want}"')
            if hl == html_lang and href != canonical:
                rep.error("seo", pg.where(n.line), f'el hreflang de la propia página ({hl}) no coincide con el canonical')
            kind, target, _ = url_to_rel(rel, href, base)
            tp = pages.get(target) if target else None
            if tp is None:
                rep.error("seo", pg.where(n.line), f'hreflang="{hl}" apunta a una página que no existe: {href}')
                continue
            if hl != "x-default":
                tlang = (tp.root.find_all("html") or [Node("html", [], None, 0)])[0].get("lang")
                if tlang != hl:
                    rep.error("seo", pg.where(n.line), f'hreflang="{hl}" apunta a {target}, que tiene <html lang="{tlang}">')
            back = [a for a in metas[target]["alternates"] if a.get("hreflang") == html_lang]
            if not back or back[0].get("href") != canonical:
                rep.error("seo", pg.where(n.line),
                          f'hreflang no recíproco: {target} no enlaza de vuelta a esta página con hreflang="{html_lang}"')

        # menú de idiomas: cada opción lleva a la misma página en ese idioma
        for a in pg.root.find_all("a"):
            code = a.get("data-lang")
            if not code:
                continue
            if code not in by_code:
                rep.error("seo", pg.where(a.line), f'opción de idioma desconocida data-lang="{code}"')
                continue
            kind, target, _ = url_to_rel(rel, a.get("href"), base)
            want = by_code[code][0] + pg.page_path
            if target != want:
                rep.error("seo", pg.where(a.line), f'el menú de idioma "{code}" lleva a {target}, no a {want}')
            if ("aria-current" in a.attrs) != (code == pg.code):
                rep.error("seo", pg.where(a.line), f'aria-current del menú de idiomas mal puesto en "{code}"')

    for (code, title), rels in titles.items():
        if len(rels) > 1:
            rep.warn("seo", ", ".join(rels), f'mismo <title> en varias páginas: "{title}"')
    for (code, desc), rels in descs.items():
        if len(rels) > 1:
            rep.warn("seo", ", ".join(rels), "misma meta description en varias páginas")
    if long_desc:
        rep.warn("seo", "meta description", "fuera de 50–160 caracteres (Google la corta): " + ", ".join(long_desc))

    # sitemap.xml y robots.txt, si existen
    sitemap = ROOT / "sitemap.xml"
    if sitemap.exists():
        sm_text = sitemap.read_text(encoding="utf-8")
        try:
            import xml.etree.ElementTree as ET
            ET.fromstring(sm_text.encode("utf-8"))
        except ET.ParseError as e:
            rep.error("seo", "sitemap.xml", f"XML inválido: {e}")
        targets = set()
        for block in re.findall(r"<url>(.*?)</url>", sm_text, re.S):
            m = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block)
            if not m:
                rep.error("seo", "sitemap.xml", "<url> sin <loc>")
                continue
            loc = m.group(1)
            kind, target, _ = url_to_rel("index.html", loc, base)
            if kind != "internal" or not target or not (ROOT / target).is_file():
                rep.error("seo", "sitemap.xml", f"URL sin página: {loc}")
                continue
            targets.add(target)
            # las versiones por idioma del sitemap tienen que coincidir con los hreflang de la página
            sm_alts = set(re.findall(r'<xhtml:link[^>]*hreflang="([^"]+)"[^>]*href="([^"]+)"', block))
            if sm_alts and target in metas:
                page_alts = {(n.get("hreflang"), n.get("href")) for n in metas[target]["alternates"]}
                if sm_alts != page_alts:
                    diff = sorted(sm_alts ^ page_alts)[:3]
                    rep.error("seo", "sitemap.xml", f"los hreflang de {loc} no coinciden con los de {target}: {diff}")
        for rel, pg in pages.items():
            if pg.code and rel not in targets:
                rep.warn("seo", "sitemap.xml", f"no incluye {rel}")
    robots = ROOT / "robots.txt"
    if robots.exists():
        for m in re.finditer(r"(?im)^\s*sitemap:\s*(\S+)", robots.read_text(encoding="utf-8")):
            kind, target, _ = url_to_rel("index.html", m.group(1), base)
            if kind != "internal" or not target or not (ROOT / target).is_file():
                rep.error("seo", "robots.txt", f"Sitemap apunta a un archivo que no existe: {m.group(1)}")


# ----------------------------------------------------------------------------------------------- 5. accesibilidad
FOCUSABLE = {"button", "input", "select", "textarea", "summary", "iframe"}
ROLE_CHILDREN = {"table": {"row", "rowgroup"}, "grid": {"row", "rowgroup"}, "rowgroup": {"row"},
                 "row": {"cell", "columnheader", "rowheader", "gridcell"}, "list": {"listitem"},
                 "tablist": {"tab"}, "menu": {"menuitem", "menuitemcheckbox", "menuitemradio"}}
NATIVE_ROLE = {"tr": "row", "td": "cell", "th": "columnheader", "li": "listitem", "thead": "rowgroup",
               "tbody": "rowgroup", "tfoot": "rowgroup"}


def hidden_by_aria(n):
    return n.get("aria-hidden") == "true" or any(a.get("aria-hidden") == "true" for a in n.ancestors())


def is_focusable(n):
    if n.get("tabindex") and n.get("tabindex").strip() != "-1":
        return True
    if n.get("tabindex").strip() == "-1":
        return False
    if n.tag == "a" and "href" in n.attrs:
        return True
    return n.tag in FOCUSABLE and "disabled" not in n.attrs


def acc_name(n, pg):
    if n.get("aria-label").strip():
        return n.get("aria-label").strip()
    if n.get("aria-labelledby"):
        return "(aria-labelledby)"
    t = norm_ws(text_of(n, alt=True, skip_hidden=True))
    if t:
        return t
    return n.get("title").strip()


def check_a11y(rep, pages):
    for pg in pages.values():
        body = (pg.root.find_all("body") or [pg.root])[0]
        prev_level, navs = 0, []
        for n in body.iter():
            tag = n.tag
            if tag == "img":
                if "alt" not in n.attrs:
                    rep.error("a11y", pg.where(n.line), f"<img> sin alt: {n.get('src')}")
                elif re.search(r"\.(png|jpe?g|webp|svg|gif)$", n.get("alt").strip(), re.I):
                    rep.warn("a11y", pg.where(n.line), f'alt parece un nombre de archivo: "{n.get("alt")}"')
            if tag in ("a", "button", "summary") or n.get("role") in ("button", "link"):
                if tag == "a" and "href" not in n.attrs:
                    pass
                elif not hidden_by_aria(n) and not acc_name(n, pg):
                    rep.error("a11y", pg.where(n.line), f"<{tag}> sin nombre accesible (sin texto, aria-label ni title)")
            if n.get("aria-hidden") == "true":
                for d in n.iter():
                    if is_focusable(d):
                        rep.error("a11y", pg.where(d.line),
                                  f"<{d.tag}> enfocable dentro de aria-hidden=\"true\" (agregar tabindex=\"-1\" o sacar aria-hidden)")
            for attr in ("aria-labelledby", "aria-describedby", "aria-controls", "aria-owns", "for", "headers", "list"):
                if attr in n.attrs and not (attr == "for" and tag not in ("label", "output")):
                    for ref in n.get(attr).split():
                        if ref not in pg.ids:
                            rep.error("a11y", pg.where(n.line), f'{attr}="{ref}" no corresponde a ningún id')
            role = n.get("role")
            if role in ROLE_CHILDREN:
                want = ROLE_CHILDREN[role]
                kids = [d for d in n.iter() if d is not n and (d.get("role") in want or NATIVE_ROLE.get(d.tag) in want)]
                if not kids:
                    rep.error("a11y", pg.where(n.line),
                              f'role="{role}" sin hijos con role {"/".join(sorted(want))} (los lectores de pantalla no lo pueden recorrer)')
            if re.fullmatch(r"h[1-6]", tag):
                level = int(tag[1])
                if prev_level and level > prev_level + 1:
                    rep.warn("a11y", pg.where(n.line), f"salto de nivel de título: <h{prev_level}> → <{tag}>")
                prev_level = level
            if tag == "a" and n.get("target") == "_blank":
                rel = n.get("rel").split()
                if "noopener" not in rel and "noreferrer" not in rel:
                    rep.warn("a11y", pg.where(n.line), 'target="_blank" sin rel="noopener"')
            if n.get("tabindex"):
                try:
                    if int(n.get("tabindex")) > 0:
                        rep.warn("a11y", pg.where(n.line), f'tabindex="{n.get("tabindex")}" positivo altera el orden del teclado')
                except ValueError:
                    rep.error("a11y", pg.where(n.line), f'tabindex inválido "{n.get("tabindex")}"')
            # un <nav> dentro de un <details> cerrado (menú del celular) no está expuesto hasta que se abre
            in_closed = any(a.tag == "details" and "open" not in a.attrs for a in n.ancestors())
            if (tag == "nav" or n.get("role") == "navigation") and not in_closed:
                navs.append(n)
            if tag == "table" and not n.find_all("th"):
                rep.warn("a11y", pg.where(n.line), "<table> sin encabezados <th>")
            if tag == "iframe" and not n.get("title"):
                rep.error("a11y", pg.where(n.line), "<iframe> sin title")
        if len(navs) > 1:
            labels = Counter(n.get("aria-label") or n.get("aria-labelledby") for n in navs)
            for label, k in labels.items():
                if not label or k > 1:
                    rep.warn("a11y", pg.where(navs[0].line),
                             f"{len(navs)} <nav> en la página: cada uno necesita un aria-label distinto")
                    break


# ----------------------------------------------------------------------------------------------- 6. paridad entre idiomas
INLINE = {"b", "strong", "em", "i", "code", "br", "small", "sub", "sup", "abbr", "kbd", "mark", "q", "s", "u", "wbr",
          "time", "cite", "dfn", "var", "samp", "bdi", "bdo"}
TEXT_BLOCKS = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "figcaption", "td", "th", "dt", "dd", "caption",
               "summary", "button", "label", "title", "option", "blockquote", "legend", "div", "section", "article",
               "header", "footer", "nav", "figure", "main", "body", "ul", "ol", "dl", "table", "tr", "aside", "pre"}
SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉", "01234567890123456789")
NUMBER = re.compile(r"\d+(?:[.,\u00a0\u202f]\d+)*")


def numbers(text):
    text = re.sub(r"(\d)\s?k\b", r"\g<1>000", text.translate(SUPERSCRIPT))  # "~5k" = "~5 000"
    return [re.sub(r"[.,\u00a0\u202f]", "", m) for m in NUMBER.findall(text)]


def norm_src(url, code):
    url = url.replace("{{img}}", "{{a}}assets/img/")
    return re.sub(r"assets/img/(?:es|fr|pt)/", "assets/img/", url)


def skeleton(root):
    out = []
    for n in root.iter():
        if n is root or n.tag in INLINE or n.tag in SKIP_TEXT:
            continue
        if n.tag == "span" and not n.get("class"):
            continue
        sig = (n.tag, " ".join(sorted(n.classes())), n.get("id"), n.get("data-fx"), n.get("role"))
        out.append((sig, n))
    return out


def text_blocks(root):
    """Bloques de texto en orden: [(nodo bloque, texto)] para todos los bloques estructurales."""
    blocks = {}
    order = []

    def walk(n, current):
        for c in n.children:
            if isinstance(c, str):
                blocks.setdefault(id(current), [current, []])[1].append(c)
                continue
            if c.tag in SKIP_TEXT or c.tag == "svg":
                continue
            nxt = current
            if c.tag in TEXT_BLOCKS:
                nxt = c
                order.append(c)
                blocks.setdefault(id(c), [c, []])
            if c.tag == "img":
                continue
            walk(c, nxt)

    walk(root, root)
    return [(n, "".join(blocks.get(id(n), [n, []])[1])) for n in order]


def fragment_stats(root):
    s = {}
    s["ids"] = [n.get("id") for n in root.iter() if n.get("id")]
    s["fx"] = [n.get("data-fx") for n in root.iter() if n.get("data-fx")]
    metric_nodes = [n for n in root.iter() if {"metric", "stat"} & set(n.classes())]
    s["metric_nodes"] = metric_nodes
    s["figures"] = root.find_all("figure")
    s["tables"] = root.find_all("table")
    s["imgs"] = root.find_all("img")
    s["links"] = root.find_all("a")
    s["headings"] = [n for n in root.iter() if re.fullmatch(r"h[1-6]", n.tag)]
    return s


def metric_text(n):
    b = [c for c in n.iter() if c.tag in ("b", "strong")]
    # solo espacios ASCII: el espacio insécable es separador de miles en francés ("5 232")
    return re.sub(r"[ \t\r\n]+", " ", text_of(b[0] if b else n)).strip()


def metric_value(n):
    return numbers(metric_text(n))


def table_shape(t):
    return [len([c for c in tr.children if isinstance(c, Node) and c.tag in ("td", "th")]) for tr in t.find_all("tr")]


def check_parity(rep, langs, page_list):
    codes = [c for c, *_ in langs]
    if "en" not in codes:
        return
    for slug, _ in page_list:
        ref_path = ROOT / "src" / "content" / "en" / f"{slug}.html"
        if not ref_path.exists():
            rep.error("parity", f"src/content/en/{slug}.html", "no existe la fuente en inglés")
            continue
        ref_text = ref_path.read_text(encoding="utf-8")
        ref_root, _ = parse_html(ref_text)
        ref = fragment_stats(ref_root)
        ref_meta = dict(re.findall(r"^(\w+):\s*(.*)$", (re.match(r"\s*<!--(.*?)-->", ref_text, re.S) or [None, ""])[1], re.M))
        for code in codes:
            if code == "en":
                continue
            path = ROOT / "src" / "content" / code / f"{slug}.html"
            loc = f"src/content/{code}/{slug}.html"
            if not path.exists():
                rep.error("parity", loc, "falta la traducción")
                continue
            text = path.read_text(encoding="utf-8")
            root, _ = parse_html(text)
            st = fragment_stats(root)
            at = lambda n: f"{loc}:{n.line}"  # noqa: E731
            meta = dict(re.findall(r"^(\w+):\s*(.*)$", (re.match(r"\s*<!--(.*?)-->", text, re.S) or [None, ""])[1], re.M))
            if set(meta) != set(ref_meta):
                rep.error("parity", loc, f"metadatos distintos que en inglés: faltan {sorted(set(ref_meta) - set(meta))}, "
                                         f"sobran {sorted(set(meta) - set(ref_meta))}")
            for key in ("title", "description", "og_title", "og_description"):
                if key in meta and key in ref_meta and Counter(numbers(meta[key])) != Counter(numbers(ref_meta[key])):
                    rep.warn("parity", loc, f"cifras distintas en {key}: en {numbers(ref_meta[key])} vs {code} {numbers(meta[key])}")

            if st["ids"] != ref["ids"]:
                miss = [i for i in ref["ids"] if i not in st["ids"]]
                extra = [i for i in st["ids"] if i not in ref["ids"]]
                detail = []
                if miss:
                    detail.append("faltan " + ", ".join(miss))
                if extra:
                    detail.append("sobran " + ", ".join(extra))
                if not detail:
                    detail.append("mismo conjunto en otro orden")
                rep.error("parity", loc, "ids distintos que en inglés: " + "; ".join(detail))
            if st["fx"] != ref["fx"]:
                rep.error("parity", loc, f"data-fx distintos: en {ref['fx']} vs {code} {st['fx']}")
            if len(st["metric_nodes"]) != len(ref["metric_nodes"]):
                rep.error("parity", loc, f"{len(st['metric_nodes'])} métricas/cifras destacadas vs {len(ref['metric_nodes'])} en inglés")
            else:
                for a, b in zip(ref["metric_nodes"], st["metric_nodes"]):
                    va, vb = metric_value(a), metric_value(b)
                    if va != vb:
                        rep.error("parity", at(b), f"métrica distinta: en {metric_text(a)!r} vs {code} {metric_text(b)!r}")
            for key, label in (("figures", "<figure>"), ("tables", "<table>"), ("imgs", "<img>"), ("links", "links <a>"),
                               ("headings", "títulos")):
                if len(st[key]) != len(ref[key]):
                    rep.error("parity", loc, f"{len(st[key])} {label} vs {len(ref[key])} en inglés")
            if len(st["tables"]) == len(ref["tables"]):
                for a, b in zip(ref["tables"], st["tables"]):
                    if table_shape(a) != table_shape(b):
                        rep.error("parity", at(b), f"tabla con otra forma (celdas por fila): en {table_shape(a)} vs {code} {table_shape(b)}")
            if len(st["imgs"]) == len(ref["imgs"]):
                for a, b in zip(ref["imgs"], st["imgs"]):
                    if norm_src(a.get("src"), "en") != norm_src(b.get("src"), code):
                        rep.error("parity", at(b), f"imagen distinta: en {a.get('src')} vs {code} {b.get('src')}")
                    if bool(a.get("alt").strip()) != bool(b.get("alt").strip()):
                        rep.error("parity", at(b), f"alt vacío en un idioma y no en el otro ({b.get('src')})")
            if len(st["links"]) == len(ref["links"]):
                for a, b in zip(ref["links"], st["links"]):
                    if a.get("href") != b.get("href"):
                        rep.error("parity", at(b), f'link distinto: en "{a.get("href")}" vs {code} "{b.get("href")}"')
            if len(st["headings"]) == len(ref["headings"]):
                ha = [(h.tag, h.get("id")) for h in ref["headings"]]
                hb = [(h.tag, h.get("id")) for h in st["headings"]]
                if ha != hb:
                    rep.error("parity", loc, f"títulos con otro nivel o id: en {ha} vs {code} {hb}")

            # estructura completa (sin etiquetas de formato en línea)
            sa, sb = skeleton(ref_root), skeleton(root)
            sm = difflib.SequenceMatcher(a=[s for s, _ in sa], b=[s for s, _ in sb], autojunk=False)
            shown = 0
            for op, i1, i2, j1, j2 in sm.get_opcodes():
                if op == "equal":
                    continue
                shown += 1
                if shown > 3:
                    rep.warn("parity", loc, "… más diferencias de estructura")
                    break
                desc = lambda seq, i, j: ", ".join(  # noqa: E731
                    f"<{s[0]}{(' class=' + repr(s[1])) if s[1] else ''}{(' id=' + s[2]) if s[2] else ''}"
                    f"{(' data-fx=' + s[3]) if s[3] else ''}{(' role=' + s[4]) if s[4] else ''}> l.{nd.line}"
                    for s, nd in seq[i:j][:3]) + (" …" if j - i > 3 else "")
                line_b = sb[j1][1].line if j1 < len(sb) else (sb[-1][1].line if sb else 1)
                rep.warn("parity", f"{loc}:{line_b}",
                         f"estructura distinta que en inglés ({op}): en [{desc(sa, i1, i2) or '—'}] vs {code} [{desc(sb, j1, j2) or '—'}]")

            # cifras dentro del texto, bloque por bloque (solo si la estructura coincide)
            ba, bb = text_blocks(ref_root), text_blocks(root)
            if [n.tag for n, _ in ba] == [n.tag for n, _ in bb]:
                for (na, ta), (nb, tb) in zip(ba, bb):
                    ca, cb = Counter(numbers(ta)), Counter(numbers(tb))
                    if ca != cb:
                        only_a = sorted((ca - cb).elements())
                        only_b = sorted((cb - ca).elements())
                        rep.warn("parity", f"{loc}:{nb.line}",
                                 f"cifras distintas en <{nb.tag}> (en l.{na.line}): solo en inglés {only_a or '—'}, solo en {code} {only_b or '—'}")


# ----------------------------------------------------------------------------------------------- 7. traducción y tipografía
EN_ONLY = set("""the and of to is with for from that this which when what are was were be been by it its at an we
my our your has have had will can how who they their there these those would should could each every after before
over under between about into than then only also while because through not or if so it's i'm don't doesn't didn't
isn't i'd what's let's here where without more most other some such same just very""".split())
TARGET_SW = {
    "es": set("de la el los las y en que por con para una un del se su es al lo como más sin sobre entre cada este esta".split()),
    "fr": set("le la les de des du et en un une pour avec sur que qui est dans par pas au aux ce cette sans entre chaque".split()),
    "pt": set("de da do das dos e em um uma para com por que não na no os as ao se é sem entre cada este esta".split()),
}
WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ'’]+")
NO_CHECK_TAGS = {"code", "pre", "kbd", "samp", "var", "svg", "script", "style"}
SPACE_RUN = re.compile(r"[ \t\r\n]+")
NBSPS = "\u00a0\u202f"


def words(t):
    return [w.lower().replace("’", "'") for w in WORD.findall(t)]


def segments(root):
    """Texto visible por bloque, con máscara de lo que se puede revisar (no código ni lang distinto)."""
    out = []  # (línea, texto, chequeable[list bool], tipo)
    acc = {}
    order = []

    def walk(n, block, ok):
        for c in n.children:
            if isinstance(c, str):
                if block is None:
                    continue
                acc[id(block)][1].append((c, ok))
                continue
            if c.tag in ("script", "style", "template", "svg"):
                continue
            c_ok = ok and c.tag not in NO_CHECK_TAGS and c.get("translate") != "no" and not (
                c.get("lang") and c.get("lang") != "" and c is not root and c.tag != "html")
            nb = block
            if c.tag in TEXT_BLOCKS or c.tag == "title":
                nb = c
                acc[id(c)] = [c, []]
                order.append(c)
            walk(c, nb, c_ok)

    walk(root, None, True)
    for n in order:
        parts = acc[id(n)][1]
        raw = "".join(p for p, _ in parts)
        if not raw.strip():
            continue
        mask = []
        for p, ok in parts:
            mask.extend([ok] * len(p))
        out.append((n.line, raw, mask, n.tag))
    # atributos con texto visible o leído en voz alta
    for n in root.iter():
        if n.tag in ("script", "style"):
            continue
        skip = n.get("translate") == "no" or any(a.get("translate") == "no" for a in n.ancestors())
        for attr in ("alt", "title", "aria-label", "placeholder", "data-to-dark", "data-to-light"):
            if n.get(attr).strip() and not skip:
                v = n.get(attr)
                out.append((n.line, v, [True] * len(v), f"{attr}"))
        if n.tag == "meta" and (n.get("name") in ("description", "twitter:title", "twitter:description")
                                or n.get("property") in ("og:title", "og:description")):
            v = n.get("content")
            out.append((n.line, v, [True] * len(v), "meta " + (n.get("name") or n.get("property"))))
    return out


def check_translation(rep, pages):
    by_slug = defaultdict(dict)
    for pg in pages.values():
        if pg.code and pg.slug:
            by_slug[pg.slug][pg.code] = pg
    for slug, group in by_slug.items():
        en = group.get("en")
        en_texts = {norm_ws(t) for _, t, _, _ in segments(en.root)} if en else set()
        for code, pg in group.items():
            if code == "en" or code not in TARGET_SW:
                continue
            hits = []
            for line, raw, mask, kind in segments(pg.root):
                t = "".join(ch if ok else " " for ch, ok in zip(raw, mask))
                ws = words(t)
                if len(ws) < 3:
                    continue
                en_n = sum(w in EN_ONLY for w in ws)
                tg_n = sum(w in TARGET_SW[code] for w in ws)
                same = norm_ws(raw) in en_texts
                if same and en_n >= 1 and en_n > tg_n:
                    hits.append((line, kind, "igual que en inglés", norm_ws(raw)))
                elif en_n >= 2 and en_n > tg_n and en_n / len(ws) >= 0.12:
                    hits.append((line, kind, "parece inglés", norm_ws(raw)))
            for line, kind, why, txt in hits:
                snippet = txt if len(txt) <= 90 else txt[:87] + "…"
                rep.warn("i18n", pg.where(line), f'{why} ({kind}): "{snippet}"  — si es a propósito, marcarlo con lang="en"')

        fr = group.get("fr")
        if fr:
            check_french(rep, fr)


def check_french(rep, pg):
    found = []
    for line, raw, mask, kind in segments(pg.root):
        text = SPACE_RUN.sub(" ", raw)
        # la máscara se recalcula sobre el texto colapsado
        m2, j = [], 0
        for i, ch in enumerate(raw):
            if ch in " \t\r\n" and i > 0 and raw[i - 1] in " \t\r\n":
                continue
            m2.append(mask[i])
        mask = m2
        for i, ch in enumerate(text):
            if not mask[i] if i < len(mask) else True:
                continue
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < len(text) else ""
            problem = None
            if ch in ":;!?":
                if prev in NBSPS or prev in ":;!?" or prev == "":
                    continue
                if ch == ":" and (nxt == "/" or (prev.isdigit() and nxt.isdigit())):
                    continue
                if ch in "!?" and nxt == "=":
                    continue
                if ch == "?" and nxt and nxt not in " " + NBSPS + ")»\"'’”.,;:!?":
                    continue
                problem = "espacio común" if prev == " " else "falta espacio"
            elif ch == "«" and nxt not in NBSPS:
                problem = "espacio común" if nxt == " " else "falta espacio"
            elif ch == "»" and prev not in NBSPS and prev != "":
                problem = "espacio común" if prev == " " else "falta espacio"
            if problem:
                ctx = text[max(0, i - 25): i + 15].strip()
                found.append((line, kind, ch, problem, ctx))
    if found:
        groups = defaultdict(list)
        for f in found:
            groups[(f[0], f[1])].append(f)
        for (line, kind), fs in sorted(groups.items()):
            ex = "; ".join(f'«{f[2]}» ({f[3]}): "…{f[4]}…"' for f in fs[:3]) + (" …" if len(fs) > 3 else "")
            rep.warn("i18n", pg.where(line), f"francés sin espacio insécable (U+00A0/U+202F) en {kind}: {ex}")


# ----------------------------------------------------------------------------------------------- 8. CSS y JS
def strip_css_comments(text):
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def check_code(rep, pages):
    node = shutil.which("node")
    js_files = sorted((ROOT / "assets").rglob("*.js"))
    if node:
        for js in js_files:
            res = subprocess.run([node, "--check", str(js)], capture_output=True, text=True, timeout=60)
            if res.returncode != 0:
                lines = [l for l in res.stderr.strip().splitlines() if l.strip()][:4]
                rep.error("code", js.relative_to(ROOT).as_posix(), "error de sintaxis:\n" + "\n".join("      " + l for l in lines))
    else:
        rep.warn("code", "assets/js", "no está node: no se revisó la sintaxis del JS")

    defined, used = set(), defaultdict(list)
    for css in sorted((ROOT / "assets").rglob("*.css")):
        rel = css.relative_to(ROOT).as_posix()
        text = strip_css_comments(css.read_text(encoding="utf-8"))
        depth, in_str = 0, None
        for i, ch in enumerate(text):
            if in_str:
                if ch == in_str and text[i - 1] != "\\":
                    in_str = None
                continue
            if ch in "\"'":
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth < 0:
                    rep.error("code", f"{rel}:{text.count(chr(10), 0, i) + 1}", "llave } de más")
                    depth = 0
        if depth > 0:
            rep.error("code", rel, f"{depth} llave(s) {{ sin cerrar")
        defined |= set(re.findall(r"(--[\w-]+)\s*:", text))
        for m in re.finditer(r"var\(\s*(--[\w-]+)\s*(,)?", text):
            if not m.group(2):
                used[m.group(1)].append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}")
    for pg in pages.values():
        for n in pg.root.iter():
            if "style" in n.attrs:
                defined |= set(re.findall(r"(--[\w-]+)\s*:", n.get("style")))
        for st in pg.root.find_all("style"):
            css = "".join(c for c in st.children if isinstance(c, str))
            defined |= set(re.findall(r"(--[\w-]+)\s*:", css))
    for js in js_files:
        text = js.read_text(encoding="utf-8")
        rel = js.relative_to(ROOT).as_posix()
        defined |= set(re.findall(r"""setProperty\(\s*['"](--[\w-]+)""", text))
        for m in re.finditer(r"var\(\s*(--[\w-]+)\s*(,)?", text):
            if not m.group(2):
                used[m.group(1)].append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}")
        # lista de nombres que el JS convierte en var(--${k}) (paleta que leen los efectos)
        for m in re.finditer(r"\[([^\[\]]{0,400})\]\s*\.map\(\s*\(?\s*(\w+)\s*\)?\s*=>[^;]{0,200}?var\(--\$\{\2\}", text, re.S):
            for name in re.findall(r"""['"]([\w-]+)['"]""", m.group(1)):
                used["--" + name].append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1}")
    for var, locs in sorted(used.items()):
        if var not in defined:
            rep.warn("code", locs[0], f"var({var}) se usa sin fallback y no está definida en ningún CSS"
                     + (f" (y {len(locs) - 1} usos más)" if len(locs) > 1 else ""))


# ----------------------------------------------------------------------------------------------- main
BASE_URL = [FALLBACK_BASE]


def main():
    ap = argparse.ArgumentParser(description="Chequeos estáticos del portfolio (sin dependencias).")
    ap.add_argument("--no-build", action="store_true", help="no correr build.py en una copia temporal")
    ap.add_argument("--errors-only", action="store_true", help="mostrar solo errores")
    ap.add_argument("--strict", action="store_true", help="los avisos también hacen fallar")
    ap.add_argument("--color", choices=("auto", "always", "never"), default="auto")
    args = ap.parse_args()
    use_color = args.color == "always" or (args.color == "auto" and sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
    C = colors(use_color)

    rep = Report()
    base, langs, page_list = load_build_config(rep)
    BASE_URL[0] = base

    expected = {}
    for code, prefix, _, html_lang, og_locale in langs:
        for slug, page_path in page_list:
            expected[prefix + page_path] = (code, prefix, html_lang, og_locale, slug, page_path)
    on_disk = discover_html()
    pages = {}
    for rel in sorted(set(expected) | set(on_disk)):
        if not (ROOT / rel).exists():
            rep.error("build", rel, "build.py debería generar esta página y no está en disco")
            continue
        if rel in expected:
            code, prefix, html_lang, og_locale, slug, page_path = expected[rel]
            pages[rel] = Page(rel, code, prefix, html_lang, og_locale, slug, page_path)
        else:
            pages[rel] = Page(rel)
            if rel != "404.html":
                rep.warn("build", rel, "página HTML que build.py no genera (¿quedó huérfana?)")

    if not args.no_build:
        check_build(rep, langs, page_list)
    check_html(rep, pages)
    referenced = set()
    external = check_links(rep, pages, base, referenced)
    check_assets(rep, pages, referenced)
    check_seo(rep, pages, langs, page_list, base)
    check_a11y(rep, pages)
    check_parity(rep, langs, page_list)
    check_translation(rep, pages)
    check_code(rep, pages)

    # salida
    n_err, n_warn = rep.count("error"), rep.count("aviso")
    print(f"{C['bold']}Chequeo del portfolio{C['off']} · {len(pages)} páginas · {len(langs)} idiomas · "
          f"{len(external)} links externos distintos (no se visitan)")
    for i, (sec, title) in enumerate(SECTIONS, 1):
        items = [it for it in rep.items if it[0] == sec and (not args.errors_only or it[1] == "error")]
        e = sum(1 for it in items if it[1] == "error")
        w = sum(1 for it in items if it[1] == "aviso")
        if args.no_build and sec == "build" and not items:
            status = f"{C['dim']}omitido (--no-build){C['off']}"
        elif not items:
            status = f"{C['green']}OK{C['off']}"
        else:
            parts = []
            if e:
                parts.append(f"{C['red']}{e} error{'es' if e != 1 else ''}{C['off']}")
            if w:
                parts.append(f"{C['yellow']}{w} aviso{'s' if w != 1 else ''}{C['off']}")
            status = ", ".join(parts)
        print(f"\n{C['bold']}[{i}/{len(SECTIONS)}] {title}{C['off']}: {status}")
        for level in ("error", "aviso"):
            for _, lv, where, msg in sorted((it for it in items if it[1] == level), key=lambda it: it[2]):
                tag = f"{C['red']}ERROR{C['off']}" if lv == "error" else f"{C['yellow']}aviso{C['off']}"
                print(f"  {tag} {C['dim']}{where}{C['off']}  {msg}")
    print()
    failed = n_err > 0 or (args.strict and n_warn > 0)
    color = C["red"] if failed else C["green"]
    print(f"{color}{C['bold']}Resumen: {n_err} error{'es' if n_err != 1 else ''}, "
          f"{n_warn} aviso{'s' if n_warn != 1 else ''}{C['off']}"
          + (" (los avisos no hacen fallar; --strict para que sí)" if n_warn and not args.strict else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
