"""Logos de marcas, librerías e instituciones para build.py.

Los pone solos según el texto, así los textos de src/content pueden cambiar sin tocar nada acá:
  - chips de habilidades (.skill li) y etiquetas de proyectos (.tags li): el texto entero del chip;
  - organizaciones de la línea de tiempo (.timeline .org) y datos de "Sobre mí" (.facts b): el nombre de la institución;
  - Stack de cada caso de estudio (.meta-grid dd con una lista "A · B · C"): cada elemento.
En párrafos de texto corrido no se pone nada.

Datos: src/logos/logos.json (texto -> id; id -> título, tipo, color, fuente y licencia) y un src/logos/<id>.svg por id.
Cada página lleva un sprite <svg> oculto con un <symbol id="logo-<id>"> por logo que usa (solo esos), y en cada
lugar <svg class="logo" width height aria-hidden="true"><use href="#logo-<id>"/></svg>: sin requests extra, sin JS,
tamaño fijo en el HTML. El sprite va al final de <body>, antes de los scripts: pesa ~9 KB gzip en la portada y al
principio demoraba el contenido visible (el hero empezaba en el byte ~12,4 KB gzip en vez del ~2,5 KB, casi al límite
de la primera ventana TCP de ~14 KB). En la portada los logos quedan debajo del pliegue y los casos de estudio entran
enteros en esa primera ventana; como el tamaño ya está fijado, no hay saltos. Un texto sin logo se muestra igual,
sin ícono; un id que no existe hace fallar el build con un mensaje claro.

El color de marca se ajusta acá para cada tema (--brand y --brand-dark) hasta tener contraste >= 3:1 (WCAG 1.4.11)
contra todos los fondos posibles del chip, leídos de assets/css/theme.css.
"""
import colorsys
import json
import re
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "src" / "logos"
THEME_CSS = ROOT / "assets" / "css" / "theme.css"
MIN_CONTRAST = 3.0
# alto en px de cada lugar (el ancho sale del viewBox); fijo en el HTML para que no haya saltos de layout
SIZES = {"skill": 16, "tag": 14, "org": 18, "fact": 16, "stack": 16}
# atributos de presentación del <svg> fuente que pasan al <symbol> (los pictogramas de trazo los necesitan)
CARRY = ("fill", "fill-rule", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin")
# paleta por si theme.css no se puede leer (valores del 2026-12-15)
FALLBACK_THEME = {
    "light": {"--card": "#ffffff", "--bg": "#f6f7fb", "--bg-2": "#eceff7", "--accent": "#2350f0", "--c1": "#2350f0",
              "--c2": "#7a35ea", "--c3": "#0b7a99", "--c4": "#d01f6d", "--c5": "#c2410c", "--c6": "#04805a"},
    "dark": {"--card": "#0f1325", "--bg": "#080a14", "--bg-2": "#0e1222", "--accent": "#6f95ff", "--c1": "#5f8dff",
             "--c2": "#b08cff", "--c3": "#2fd4f0", "--c4": "#ff6bb0", "--c5": "#ffc233", "--c6": "#3ddc9b"},
}


def fail(msg):
    raise SystemExit(f"logos: {msg}")


# ---------------------------------------------------------------------------------------------- color
def rgb(hexcolor):
    h = hexcolor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(c):
    return "#" + "".join(f"{round(max(0, min(1, v)) * 255):02x}" for v in c)


def luminance(c):
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a, b, p):
    """color-mix(in srgb, a p, b): mezcla en sRGB con gamma, como el navegador."""
    return tuple(p * x + (1 - p) * y for x, y in zip(a, b))


def theme_backgrounds():
    """Fondos sobre los que puede caer un logo, por tema: tarjeta, página y los chips (--k al 11-14 % sobre --card)."""
    palettes = {k: dict(v) for k, v in FALLBACK_THEME.items()}
    try:
        css = re.sub(r"/\*.*?\*/", "", THEME_CSS.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"(:root(?:\[data-theme=\"dark\"\])?)\s*\{([^}]*)\}", css):
            theme = "dark" if "dark" in sel else "light"
            for name, value in re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)\s*;", body):
                if name in palettes[theme]:
                    palettes[theme][name] = value
    except OSError as e:
        print(f"logos: no se pudo leer {THEME_CSS.name} ({e}); uso la paleta de respaldo")
    out = {}
    for theme, pal in palettes.items():
        card, bg = rgb(pal["--card"]), rgb(pal["--bg"])
        bgs = [card, bg, rgb(pal["--bg-2"])]
        for k in ("--accent", "--c1", "--c2", "--c3", "--c4", "--c5", "--c6"):
            for p in (0.11, 0.12, 0.14):
                bgs.append(mix(rgb(pal[k]), card, p))
            bgs.append(mix(rgb(pal[k]), bg, 0.14))
        out[theme] = bgs
    return out


def fit(hexcolor, bgs, darker, target=MIN_CONTRAST):
    """El color de marca, oscurecido (tema claro) o aclarado (tema oscuro) lo justo para contraste >= target con todos."""
    h, l, s = colorsys.rgb_to_hls(*rgb(hexcolor))
    for step in range(0, 101):
        light = max(0.0, l - step / 100) if darker else min(1.0, l + step / 100)
        c = to_hex(colorsys.hls_to_rgb(h, light, s))
        if min(contrast(rgb(c), b) for b in bgs) >= target:
            return c if step else hexcolor.lower()
    return "#000000" if darker else "#ffffff"


# ---------------------------------------------------------------------------------------------- datos
def norm(text):
    text = unescape(re.sub(r"<[^>]+>", "", text)).replace("\u2019", "'").replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip().casefold()


class Logos:
    def __init__(self):
        path = DIR / "logos.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            fail(f"no se pudo leer {path.relative_to(ROOT)}: {e}")
        self.logos = data.get("logos", {})
        self.match = {norm(k): v for k, v in data.get("match", {}).items()}
        self.no_logo = {norm(k) for k in data.get("sin_logo", {})}
        self.patterns = []
        for item in data.get("patterns", []):
            try:
                self.patterns.append((re.compile(item[0], re.I), item[1]))
            except (re.error, IndexError, TypeError) as e:
                fail(f"logos.json: patrón inválido {item!r} ({e})")
        for text, ident in list(self.match.items()) + [(p.pattern, i) for p, i in self.patterns]:
            if ident not in self.logos:
                fail(f'logos.json: "{text}" pide el logo "{ident}", que no está en "logos" (agregalo o corregí el id)')
        bgs = theme_backgrounds()
        self.symbols, self.attrs = {}, {}
        for ident, info in self.logos.items():
            if not re.fullmatch(r"[a-z0-9-]+", ident):
                fail(f'logos.json: id "{ident}" inválido (solo minúsculas, números y guiones)')
            svg_path = DIR / f"{ident}.svg"
            if not svg_path.is_file():
                fail(f'falta src/logos/{ident}.svg para el logo "{ident}" de logos.json')
            m = re.fullmatch(r"\s*(?:<\?xml[^>]*\?>\s*)?<svg\b([^>]*)>(.*)</svg>\s*", svg_path.read_text(encoding="utf-8"), re.S)
            vb = m and re.search(r'viewBox="([^"]+)"', m.group(1))
            if not vb:
                fail(f"src/logos/{ident}.svg: tiene que ser un <svg> con viewBox")
            nums = [float(x) for x in re.split(r"[\s,]+", vb.group(1).strip())]
            carry = "".join(f' {a}="{v}"' for a, v in re.findall(r'\s([\w-]+)="([^"]*)"', m.group(1)) if a in CARRY)
            self.symbols[ident] = f'<symbol id="logo-{ident}" viewBox="{vb.group(1)}"{carry}>{m.group(2).strip()}</symbol>'
            kind = info.get("kind")
            if kind not in ("brand", "org", "generic"):
                fail(f'logos.json: "{ident}" necesita kind brand, org o generic')
            style = ""
            if kind != "generic" and not info.get("multicolor"):
                color = info.get("color", "")
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                    fail(f'logos.json: "{ident}" necesita "color" en #rrggbb (o "multicolor": true)')
                # "contrast" en logos.json sube el mínimo para logos de trazo fino (se ven más claros de lo que miden)
                target = float(info.get("contrast", MIN_CONTRAST))
                light, dark = fit(color, bgs["light"], True, target), fit(color, bgs["dark"], False, target)
                style = f' style="--brand:{light}' + (f';--brand-dark:{dark}"' if dark != light else '"')
            cls = "logo g" if kind == "generic" else "logo"
            self.attrs[ident] = (cls, nums[2] / nums[3], style)
        self.unmapped = {}

    def find(self, text):
        key = norm(text)
        if key in self.match:
            return self.match[key]
        for rx, ident in self.patterns:
            if rx.search(key):
                return ident
        return None

    def find_org(self, text):
        """Primera institución nombrada dentro de un texto: (inicio, fin, id) o None."""
        best = None
        plain = unescape(text)
        for name, ident in self.match.items():
            if self.logos[ident]["kind"] != "org":
                continue
            m = re.search(r"(?<![\w])" + re.escape(name) + r"(?![\w])", plain, re.I)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), m.end(), ident)
        return best

    def icon(self, ident, where, used):
        used.add(ident)
        cls, ratio, style = self.attrs[ident]
        h = SIZES[where]
        w = h if abs(ratio - 1) < 0.02 else round(h * max(0.5, min(1.6, ratio)), 1)
        w = int(w) if w == int(w) else w
        return (f'<svg class="{cls}" width="{w}" height="{h}"{style} aria-hidden="true" focusable="false">'
                f'<use href="#logo-{ident}"/></svg>')

    def note(self, text, page):
        key = norm(text)
        if key and key not in self.no_logo:
            self.unmapped.setdefault(unescape(re.sub(r"<[^>]+>", "", text)).strip(), set()).add(page)

    # ------------------------------------------------------------------------------------------ inserción
    def apply(self, content, page):
        """Devuelve (contenido con logos, sprite con los símbolos que usa la página)."""
        used = set()

        def chips(block, where):
            def li(m):
                ident = self.find(m.group(2))
                if not ident:
                    self.note(m.group(2), page)
                    return m.group(0)
                return f"<li{m.group(1) or ''}>{self.icon(ident, where, used)}{m.group(2)}</li>"
            return re.sub(r"<li(\s[^>]*)?>((?:(?!</li>).)*?)</li>", li, block.group(0), flags=re.S)

        content = re.sub(r'<div class="skill\b[^>]*>(?:(?!</div>).)*</div>', lambda b: chips(b, "skill"), content, flags=re.S)
        content = re.sub(r'<ul class="tags\b[^>]*>.*?</ul>', lambda b: chips(b, "tag"), content, flags=re.S)

        def org(m):
            ident = self.find(m.group(2))
            if not ident or self.logos[ident]["kind"] != "org":
                found = self.find_org(m.group(2))
                ident = found and found[2]
            if not ident:
                self.note(m.group(2), page)
                return m.group(0)
            return f"{m.group(1)}{self.icon(ident, 'org', used)}{m.group(2)}</span>"
        content = re.sub(r'(<span class="org\b[^>]*>)((?:(?!</span>).)*?)</span>', org, content, flags=re.S)

        def facts(block):
            def b(m):
                inner = m.group(2)
                if "<" in inner:  # con marcado adentro no se toca (las posiciones del texto no coinciden)
                    return m.group(0)
                found = self.find_org(inner)
                if not found:
                    return m.group(0)
                # find_org mide sobre el texto sin entidades: se vuelve a ubicar el nombre en el HTML
                name = unescape(inner)[found[0]:found[1]]
                pos = inner.find(name)
                if pos < 0:
                    return m.group(0)
                icon = self.icon(found[2], "fact", used)
                return (f"{m.group(1)}{inner[:pos]}<span class=\"logo-i\">{icon}{name}</span>"
                        f"{inner[pos + len(name):]}</b>")
            return re.sub(r"(<b\b[^>]*>)((?:(?!</b>).)*?)</b>", b, block.group(0), flags=re.S)
        content = re.sub(r'<ul class="facts\b[^>]*>.*?</ul>', facts, content, flags=re.S)

        def stack(block):
            def dd(m):
                parts = re.split(r"(\s+·\s+)", m.group(2))
                items = parts[0::2]
                found = [self.find(t) if "<" not in t else None for t in items]
                if len(items) < 2 or sum(1 for f in found if f) < 2:
                    return m.group(0)  # no es una lista de herramientas
                out = []
                for i, part in enumerate(parts):
                    if i % 2:  # el "·" queda pegado al elemento anterior: la línea se corta después, nunca antes
                        out.append("\u00a0· ")
                        continue
                    ident = found[i // 2]
                    if ident:  # el ícono va pegado a la primera palabra; el resto del nombre puede cortarse
                        first, rest = re.match(r"(\S*)(.*)", part, re.S).groups()
                        out.append(f'<span class="logo-i">{self.icon(ident, "stack", used)}{first}</span>{rest}')
                    else:
                        self.note(part, page)
                        out.append(part)
                return f"{m.group(1)}{''.join(out)}</dd>"
            return re.sub(r"(<dd\b[^>]*>)((?:(?!</dd>).)*?)</dd>", dd, block.group(0), flags=re.S)
        content = re.sub(r'<dl class="meta-grid\b[^>]*>.*?</dl>', stack, content, flags=re.S)

        if not used:
            return content, ""
        symbols = "".join(self.symbols[i] for i in sorted(used))
        sprite = (f'<svg xmlns="http://www.w3.org/2000/svg" hidden style="display:none" aria-hidden="true" '
                  f'focusable="false">{symbols}</svg>\n')
        return content, sprite

    def report(self):
        if self.unmapped:
            items = ", ".join(f"{t} ({len(p)} pág.)" for t, p in sorted(self.unmapped.items(), key=lambda kv: kv[0].lower()))
            print(f"logos: sin logo (agregalos a src/logos/logos.json en 'match' o en 'sin_logo'): {items}")


_LOGOS = None


def get():
    global _LOGOS
    if _LOGOS is None:
        _LOGOS = Logos()
    return _LOGOS
