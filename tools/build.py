"""Arma el sitio estático en los cuatro idiomas.

Fuente: src/content/<idioma>/<página>.html (el contenido de <main>, con un encabezado de metadatos).
Salida: index.html y projects/*.html (inglés, en la raíz) y es/, fr/, pt/ con la misma estructura.
La página 404 se copia tal cual desde src/404.html.

    python3 tools/build.py
"""
import json
import re
from pathlib import Path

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
    "en": dict(skip="Skip to content", home="Juan Paroli, home", lang="Language",
               to_dark="Switch to dark theme", to_light="Switch to light theme",
               nav=["Work", "Experience", "Skills", "About", "Contact"],
               footer="Hand-built HTML &amp; CSS · Hosted on GitHub Pages", touch="Get in touch",
               job="Data Analyst"),
    "es": dict(skip="Saltar al contenido", home="Juan Paroli, inicio", lang="Idioma",
               to_dark="Cambiar a tema oscuro", to_light="Cambiar a tema claro",
               nav=["Proyectos", "Experiencia", "Habilidades", "Sobre mí", "Contacto"],
               footer="HTML y CSS hechos a mano · Publicado en GitHub Pages", touch="Contacto",
               job="Analista de Datos"),
    "fr": dict(skip="Aller au contenu", home="Juan Paroli, accueil", lang="Langue",
               to_dark="Passer au thème sombre", to_light="Passer au thème clair",
               nav=["Projets", "Parcours", "Compétences", "À propos", "Contact"],
               footer="HTML et CSS écrits à la main · Hébergé sur GitHub Pages", touch="Me contacter",
               job="Analyste de données"),
    "pt": dict(skip="Pular para o conteúdo", home="Juan Paroli, início", lang="Idioma",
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
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#1d4ed8">
<link rel="icon" href="{{a}}assets/img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{{a}}assets/fonts/inter-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{{a}}assets/css/style.css">
<script>
  {{head_script}}
</script>
{{jsonld}}</head>
<body>
<a class="skip" href="#main">{{skip}}</a>

<header class="nav">
  <div class="wrap">
    <a class="brand" href="{{brand_href}}" aria-label="{{home_label}}"><span class="dot">JP</span> Juan Paroli</a>
    <ul class="nav-links">
{{nav_links}}
    </ul>
    <div class="nav-tools">
      <details class="lang">
        <summary title="{{lang_label}}" aria-label="{{lang_label}}: {{lang_name}}">{{globe}}<span>{{lang_short}}</span>{{chevron}}</summary>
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
<script src="{{a}}assets/js/main.js" defer></script>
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


def render(code, prefix, name, html_lang, og_locale, slug, page_path):
    ui = UI[code]
    out_path = prefix + page_path
    depth = out_path.count("/")
    a = "../" * depth
    h = "../" * (depth - prefix.count("/"))
    is_index = slug == "index"
    meta, content = read_fragment(SRC / code / f"{slug}.html")

    alternates = []
    alt_rel = {}
    menu = []
    for c2, p2, n2, l2, _ in LANGS:
        alternates.append(f'<link rel="alternate" hreflang="{l2}" href="{url_of(p2, page_path)}">')
        rel = a + p2 + page_path
        alt_rel[c2] = rel
        current = ' aria-current="true"' if c2 == code else ""
        menu.append(f'          <li><a href="{rel}" hreflang="{l2}" lang="{l2}" data-lang="{c2}"{current}>'
                    f'<span class="code">{c2.upper()}</span>{n2}</a></li>')
    alternates.append(f'<link rel="alternate" hreflang="x-default" href="{url_of("", page_path)}">')

    if is_index:
        nav = [(f"#{anchor}", label) for anchor, label in zip(ANCHORS, ui["nav"])]
    else:
        nav = [(f"{h}index.html#{anchor}", label) for anchor, label in zip(ANCHORS, ui["nav"]) if anchor in ("work", "experience", "contact")]
    nav_links = "\n".join(f'      <li><a href="{href}">{label}</a></li>' for href, label in nav)

    jsonld = ""
    if is_index:
        person = {"@context": "https://schema.org", "@type": "Person", "name": "Juan Sebastián Paroli Costa",
                  "jobTitle": ui["job"], "url": url_of(prefix, page_path),
                  "address": {"@type": "PostalAddress", "addressLocality": "Montevideo", "addressCountry": "UY"},
                  "alumniOf": "Universidad Católica del Uruguay",
                  "sameAs": ["https://www.linkedin.com/in/juan-sebastian-paroli-costa", "https://github.com/jjuuansee"]}
        jsonld = '<script type="application/ld+json">\n' + json.dumps(person, ensure_ascii=False) + "\n</script>\n"

    values = {
        "html_lang": html_lang, "title": meta["title"], "description": meta["description"],
        "canonical": url_of(prefix, page_path), "alternates": "\n".join(alternates),
        "og_type": "website" if is_index else "article", "og_locale": og_locale,
        "og_title": meta["og_title"], "og_description": meta["og_description"],
        "og_image": BASE + ("assets/img/og.png" if code == "en" else f"assets/img/og-{code}.png"),
        # la preferencia guardada solo redirige desde la versión por defecto (inglés, sin prefijo):
        # un link directo a /es/, /fr/ o /pt/ se respeta siempre
        "head_script": HEAD_SCRIPT % (json.dumps(alt_rel if code == "en" else {}), code), "jsonld": jsonld,
        "skip": ui["skip"], "brand_href": "#top" if is_index else f"{h}index.html", "home_label": ui["home"],
        "nav_links": nav_links, "lang_label": ui["lang"], "lang_name": name, "lang_short": code.upper(),
        "lang_menu": "\n".join(menu), "globe": ICON_GLOBE, "chevron": ICON_CHEVRON, "moon": ICON_MOON, "sun": ICON_SUN,
        "to_dark": ui["to_dark"], "to_light": ui["to_light"],
        "footer_right": ui["footer"] if is_index else f'<a href="{h}index.html#contact">{ui["touch"]}</a>',
        "content": content,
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


if __name__ == "__main__":
    main()
