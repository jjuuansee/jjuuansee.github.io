"""Arma el sitio estático en los cuatro idiomas.

Fuente: src/content/<idioma>/<página>.html (el contenido de <main>, con un encabezado de metadatos).
Salida: index.html y projects/*.html (inglés, en la raíz) y es/, fr/, pt/ con la misma estructura.
La página 404 se copia tal cual desde src/404.html.

    python3 tools/build.py
"""
import json
import re
import sys
from html import unescape
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logos  # noqa: E402  logos de marcas e instituciones: tools/logos.py, datos en src/logos/

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "content"
BASE = "https://jjuuansee.github.io/"

# código, carpeta, nombre, atributo lang, og:locale
LANGS = [
    ("en", "", "English", "en", "en_US"),
    ("es", "es/", "Español", "es", "es_LA"),
    ("fr", "fr/", "Français", "fr", "fr_FR"),
    ("pt", "pt/", "Português", "pt-BR", "pt_BR"),
]
PAGES = [
    ("index", "index.html"),
    ("privacy-first-face-recognition", "projects/privacy-first-face-recognition.html"),
    ("wind-turbine-anomaly-detection", "projects/wind-turbine-anomaly-detection.html"),
    ("chest-xray-pneumonia-detection", "projects/chest-xray-pneumonia-detection.html"),
]

UI = {
    "en": dict(skip="Skip to content", home="Juan Paroli, home", lang="Language", menu="Menu", sections="Sections",
               to_dark="Switch to dark theme", to_light="Switch to light theme",
               nav=["Work", "Experience", "Skills", "About", "Contact"],
               footer="Hand-built HTML &amp; CSS · Hosted on GitHub Pages", touch="Get in touch",
               job="Data Analyst"),
    "es": dict(skip="Saltar al contenido", home="Juan Paroli, inicio", lang="Idioma", menu="Menú", sections="Secciones",
               to_dark="Cambiar a tema oscuro", to_light="Cambiar a tema claro",
               nav=["Proyectos", "Experiencia", "Habilidades", "Sobre mí", "Contacto"],
               footer="HTML y CSS hechos a mano · Publicado en GitHub Pages", touch="Contacto",
               job="Analista de Datos"),
    "fr": dict(skip="Aller au contenu", home="Juan Paroli, accueil", lang="Langue", menu="Menu", sections="Sections",
               to_dark="Passer au thème sombre", to_light="Passer au thème clair",
               nav=["Projets", "Parcours", "Compétences", "À propos", "Contact"],
               footer="HTML et CSS écrits à la main · Hébergé sur GitHub Pages", touch="Me contacter",
               job="Analyste de données"),
    "pt": dict(skip="Pular para o conteúdo", home="Juan Paroli, início", lang="Idioma", menu="Menu", sections="Seções",
               to_dark="Mudar para o tema escuro", to_light="Mudar para o tema claro",
               nav=["Projetos", "Experiência", "Habilidades", "Sobre", "Contato"],
               footer="HTML e CSS feitos à mão · Hospedado no GitHub Pages", touch="Entre em contato",
               job="Analista de Dados"),
}
ANCHORS = ["work", "experience", "skills", "about", "contact"]

ICON_GLOBE = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
              'aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>')
ICON_CHEVRON = ('<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                'stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>')
ICON_MENU = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
             'aria-hidden="true"><path class="bars" d="M4 7h16M4 12h16M4 17h16"/><path class="x" d="M6 6l12 12M18 6 6 18"/></svg>')
ICON_MOON = ('<svg class="theme-icon-light" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
             'stroke-linecap="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>')
ICON_SUN = ('<svg class="theme-icon-dark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4'
            'M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>')

HEAD_SCRIPT = """(function () {
    var d = document.documentElement, t = null, l = null;
    d.classList.add("js");
    try { t = localStorage.getItem("theme"); l = localStorage.getItem("lang"); } catch (e) {}
    if (!t) t = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    d.dataset.theme = t;
    var alt = %s;
    if (l && l !== "%s" && alt[l]) location.replace(alt[l] + location.hash);
  })();"""

LAYOUT = """<!DOCTYPE html>
<html lang="{{html_lang}}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{title}}</title>
<meta name="description" content="{{description}}">
<meta name="author" content="Juan Sebastián Paroli Costa">
<link rel="canonical" href="{{canonical}}">
{{alternates}}
<meta property="og:type" content="{{og_type}}">
<meta property="og:locale" content="{{og_locale}}">
<meta property="og:title" content="{{og_title}}">
<meta property="og:description" content="{{og_description}}">
<meta property="og:url" content="{{canonical}}">
<meta property="og:image" content="{{og_image}}">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{{og_image_alt}}">
<meta property="og:site_name" content="Juan Paroli">
{{og_locale_alternates}}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{{og_title}}">
<meta name="twitter:description" content="{{og_description}}">
<meta name="twitter:image" content="{{og_image}}">
<meta name="twitter:image:alt" content="{{og_image_alt}}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="theme-color" content="#1d4ed8">
<link rel="icon" href="{{a}}assets/img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{{a}}assets/fonts/inter-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{{a}}assets/css/style.css">
<link rel="stylesheet" href="{{a}}assets/css/theme.css">
<script>
  {{head_script}}
</script>
{{jsonld}}</head>
<body>
<a class="skip" href="#main">{{skip}}</a>

<header class="nav">
  <div class="wrap">
    <a class="brand" href="{{brand_href}}" aria-label="{{home_label}}"><span class="dot" aria-hidden="true">JP</span><span class="name">Juan Paroli</span></a>
    <nav class="nav-main" aria-label="{{sections_label}}">
    <ul class="nav-links">
{{nav_links}}
    </ul>
    </nav>
    <div class="nav-tools">
      <details class="menu">
        <summary class="icon-btn" aria-label="{{menu_label}}" title="{{menu_label}}">{{burger}}</summary>
        <nav aria-label="{{sections_label}}">
        <ul class="menu-list">
{{menu_links}}
        </ul>
        </nav>
      </details>
      <details class="lang">
        <summary title="{{lang_label}}: {{lang_name}}"><span class="sr-only">{{lang_label}}: {{lang_name}}, </span>{{globe}}<span>{{lang_short}}</span>{{chevron}}</summary>
        <ul class="lang-menu">
{{lang_menu}}
        </ul>
      </details>
      <button class="icon-btn" type="button" data-theme-toggle data-to-dark="{{to_dark}}" data-to-light="{{to_light}}" aria-label="{{to_dark}}" title="{{to_dark}}">
        {{moon}}
        {{sun}}
      </button>
    </div>
  </div>
</header>

<main id="main">{{content}}</main>

<footer>
  <div class="wrap">
    <span>© <span id="year">2026</span> Juan Sebastián Paroli Costa</span>
    <span>{{footer_right}}</span>
  </div>
</footer>
{{logo_sprite}}<script src="{{a}}assets/js/main.js" defer></script>
<script src="{{a}}assets/js/effects.js" defer></script>
</body>
</html>
"""


def read_fragment(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"\s*<!--(.*?)-->\n?(.*)", text, re.S)
    if not m:
        raise SystemExit(f"{path}: falta el encabezado de metadatos")
    meta = {}
    for line in m.group(1).strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    for key in ("title", "description", "og_title", "og_description"):
        if key not in meta:
            raise SystemExit(f"{path}: falta '{key}'")
    return meta, m.group(2)


def url_of(prefix, page_path):
    return BASE + prefix + ("" if page_path == "index.html" else page_path)


# ---------- buscadores y redes: textos que no se ven en la página, JSON-LD, sitemap y robots ----------
SEO = {
    "en": dict(og_alt="Juan Sebastián Paroli, Data Analyst · ML: portfolio card with his photo and his three "
                      "machine-learning projects"),
    "es": dict(og_alt="Juan Sebastián Paroli, Analista de Datos · ML: tarjeta del portfolio con su foto y sus tres "
                      "proyectos de machine learning"),
    "fr": dict(og_alt="Juan Sebastián Paroli, analyste de données · ML : carte du portfolio avec sa photo et ses "
                      "trois projets de machine learning"),
    "pt": dict(og_alt="Juan Sebastián Paroli, Analista de Dados · ML: cartão do portfólio com sua foto e seus três "
                      "projetos de machine learning"),
}
PERSON_ID = BASE + "#person"
WEBSITE_ID = BASE + "#website"


def attr(text):
    """Escapa un texto para un atributo entre comillas dobles, sin duplicar las entidades que ya trae."""
    return re.sub(r"&(?!#?\w+;)", "&amp;", text).replace("<", "&lt;").replace('"', "&quot;")


def og_image_of(code):
    return BASE + ("assets/img/og.png" if code == "en" else f"assets/img/og-{code}.png")


def structured_data(code, html_lang, prefix, slug, page_path, meta, content):
    """JSON-LD: sitio y persona en cada portada; artículo y migas de pan en cada caso de estudio.
    La persona y el sitio llevan el mismo @id en todos los idiomas, así los buscadores los juntan."""
    url = url_of(prefix, page_path)
    website = {"@type": "WebSite", "@id": WEBSITE_ID, "url": BASE, "name": "Juan Paroli",
               "alternateName": "Juan Sebastián Paroli Costa", "inLanguage": [l for _, _, _, l, _ in LANGS],
               "publisher": {"@id": PERSON_ID}}
    if slug == "index":
        person = {"@type": "Person", "@id": PERSON_ID, "name": "Juan Sebastián Paroli Costa", "alternateName": "Juan Paroli",
                  "jobTitle": UI[code]["job"], "url": BASE, "image": BASE + "assets/img/juan-paroli.webp",
                  "address": {"@type": "PostalAddress", "addressLocality": "Montevideo", "addressCountry": "UY"},
                  "alumniOf": {"@type": "CollegeOrUniversity", "name": "Universidad Católica del Uruguay"},
                  "knowsAbout": ["Data analysis", "Machine learning", "Deep learning", "Computer vision",
                                 "Anomaly detection", "Homomorphic encryption", "Python", "SQL", "Power BI"],
                  "knowsLanguage": ["es", "en"],
                  "sameAs": ["https://www.linkedin.com/in/juan-sebastian-paroli-costa", "https://github.com/jjuuansee"]}
        page = {"@type": "ProfilePage", "@id": url + "#webpage", "url": url, "name": unescape(meta["title"]),
                "description": unescape(meta["description"]), "inLanguage": html_lang,
                "isPartOf": {"@id": WEBSITE_ID}, "mainEntity": {"@id": PERSON_ID}}
        graph = [website, person, page]
    else:
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.S)
        headline = unescape(re.sub(r"<[^>]+>", "", h1.group(1)).strip()) if h1 else unescape(meta["og_title"])
        article = {"@type": "Article", "@id": url + "#article", "headline": headline,
                   "description": unescape(meta["description"]), "url": url, "mainEntityOfPage": url,
                   "inLanguage": html_lang, "image": og_image_of(code),
                   "author": {"@type": "Person", "@id": PERSON_ID, "name": "Juan Sebastián Paroli Costa", "url": BASE},
                   "isPartOf": {"@id": WEBSITE_ID}}
        crumbs = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Juan Paroli", "item": url_of(prefix, "index.html")},
            {"@type": "ListItem", "position": 2, "name": headline, "item": url}]}
        graph = [website, article, crumbs]
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return '<script type="application/ld+json">\n' + data.replace("</", "<\\/") + "\n</script>\n"


def write_sitemap():
    """sitemap.xml con todas las páginas y sus versiones en cada idioma (hreflang), y robots.txt que lo anuncia.
    Sin lastmod: no hay una fecha confiable (git no conserva la de los archivos)."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for _, page_path in PAGES:
        alts = [f'    <xhtml:link rel="alternate" hreflang="{l}" href="{url_of(p, page_path)}"/>' for _, p, _, l, _ in LANGS]
        alts.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{url_of("", page_path)}"/>')
        for _, prefix, _, _, _ in LANGS:
            lines += ["  <url>", f"    <loc>{url_of(prefix, page_path)}</loc>", *alts, "  </url>"]
    lines.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    return ["sitemap.xml", "robots.txt"]


def render(code, prefix, name, html_lang, og_locale, slug, page_path):
    ui = UI[code]
    out_path = prefix + page_path
    depth = out_path.count("/")
    a = "../" * depth
    h = "../" * (depth - prefix.count("/"))
    is_index = slug == "index"
    meta, content = read_fragment(SRC / code / f"{slug}.html")
    content, logo_sprite = logos.get().apply(content, out_path)

    alternates = []
    alt_rel = {}
    menu = []
    for c2, p2, n2, l2, _ in LANGS:
        alternates.append(f'<link rel="alternate" hreflang="{l2}" href="{url_of(p2, page_path)}">')
        rel = a + p2 + page_path
        alt_rel[c2] = rel
        current = ' aria-current="page"' if c2 == code else ""
        menu.append(f'          <li><a href="{rel}" hreflang="{l2}" lang="{l2}" data-lang="{c2}"{current}>'
                    f'<span class="code">{c2.upper()}</span>{n2}</a></li>')
    alternates.append(f'<link rel="alternate" hreflang="x-default" href="{url_of("", page_path)}">')

    if is_index:
        nav = [(f"#{anchor}", label) for anchor, label in zip(ANCHORS, ui["nav"])]
    else:
        nav = [(f"{h}index.html#{anchor}", label) for anchor, label in zip(ANCHORS, ui["nav"]) if anchor in ("work", "experience", "contact")]
    nav_links = "\n".join(f'      <li><a href="{href}">{label}</a></li>' for href, label in nav)
    menu_links = "\n".join(f'          <li><a href="{href}">{label}</a></li>' for href, label in nav)

    jsonld = structured_data(code, html_lang, prefix, slug, page_path, meta, content)

    values = {
        "html_lang": html_lang, "title": attr(meta["title"]), "description": attr(meta["description"]),
        "canonical": url_of(prefix, page_path), "alternates": "\n".join(alternates),
        "og_type": "website" if is_index else "article", "og_locale": og_locale,
        "og_locale_alternates": "\n".join(f'<meta property="og:locale:alternate" content="{loc}">'
                                          for c2, _, _, _, loc in LANGS if c2 != code),
        "og_title": attr(meta["og_title"]), "og_description": attr(meta["og_description"]),
        "og_image": og_image_of(code), "og_image_alt": attr(SEO[code]["og_alt"]),
        # la preferencia guardada solo redirige desde la versión por defecto (inglés, sin prefijo):
        # un link directo a /es/, /fr/ o /pt/ se respeta siempre
        "head_script": HEAD_SCRIPT % (json.dumps(alt_rel if code == "en" else {}), code), "jsonld": jsonld,
        "skip": ui["skip"], "brand_href": "#top" if is_index else f"{h}index.html", "home_label": ui["home"],
        "nav_links": nav_links, "lang_label": ui["lang"] + ("\u00a0" if code == "fr" else ""), "lang_name": name, "lang_short": code.upper(),
        "lang_menu": "\n".join(menu), "menu_links": menu_links, "menu_label": ui["menu"], "sections_label": ui["sections"], "burger": ICON_MENU, "globe": ICON_GLOBE, "chevron": ICON_CHEVRON, "moon": ICON_MOON, "sun": ICON_SUN,
        "to_dark": ui["to_dark"], "to_light": ui["to_light"],
        "footer_right": ui["footer"] if is_index else f'<a href="{h}index.html#contact">{ui["touch"]}</a>',
        "logo_sprite": logo_sprite, "content": content,
    }
    html = LAYOUT
    for key, value in values.items():
        html = html.replace("{{" + key + "}}", value)
    # marcadores que usa el contenido: a = raíz del sitio, h = raíz del idioma, img = figuras traducidas
    html = (html.replace("{{a}}", a).replace("{{h}}", h)
                .replace("{{img}}", a + "assets/img/" + ("" if code == "en" else f"{code}/")))
    leftover = re.findall(r"\{\{\w+\}\}", html)
    if leftover:
        raise SystemExit(f"{code}/{slug}: marcadores sin reemplazar {sorted(set(leftover))}")
    target = ROOT / out_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    return out_path


def main():
    written = [render(*lang, slug, path) for lang in LANGS for slug, path in PAGES]
    # la página 404 es una sola para todos los idiomas (usa rutas absolutas y elige el texto en el navegador)
    (ROOT / "404.html").write_text((SRC.parent / "404.html").read_text(encoding="utf-8"), encoding="utf-8")
    written.append("404.html")
    print(f"{len(written)} páginas:", ", ".join(written))
    print("además:", ", ".join(write_sitemap()))
    logos.get().report()


if __name__ == "__main__":
    main()
