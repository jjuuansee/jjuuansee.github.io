# jjuuansee.github.io

Personal portfolio of **Juan Sebastián Paroli Costa**: Data Analyst and AI & Data Science Engineering student at Universidad Católica del Uruguay.

Live at **https://jjuuansee.github.io/** in four languages: [English](https://jjuuansee.github.io/), [Español](https://jjuuansee.github.io/es/), [Français](https://jjuuansee.github.io/fr/) and [Português](https://jjuuansee.github.io/pt/). Light and dark themes follow the system setting and can be switched from the navigation bar.

## Case studies

- [Privacy-first face recognition](https://jjuuansee.github.io/projects/privacy-first-face-recognition.html): on-device recognition against a CKKS-encrypted gallery.
- [Wind-turbine vibration anomaly detection](https://jjuuansee.github.io/projects/wind-turbine-anomaly-detection.html): label-free early warning for a 28-turbine fleet.
- [Chest X-ray pneumonia detection](https://jjuuansee.github.io/projects/chest-xray-pneumonia-detection.html): EfficientNet-B2 ensemble and a post-mortem on distribution shift.

## Stack

Plain HTML, CSS and a little JavaScript, with no trackers and nothing to install on the server. Fonts (Inter, JetBrains Mono) are self-hosted. Diagrams are hand-made SVG. The wind-turbine chart uses synthetic data because the real data is confidential.

## Animations

All of them live in `assets/js/effects.js` (canvas, no libraries) and are placed with `data-fx` attributes in the content:

| Effect | Where |
|---|---|
| Node constellation that follows the pointer | background of the whole home page (fades out behind the contact section) |
| Headings that decode as they appear | home hero and section titles |
| Numbers that count up | key figures and project metrics |
| Live wind-turbine detector (EWMA z-score, alert, location consensus) | wind project card on the home page |
| Step-by-step 3×3 convolution, and a terminal replaying the runs | chest X-ray case study |
| Conway's Game of Life | contact section and the 404 page |

Performance: the constellation is drawn in a Web Worker (`assets/js/constellation-worker.js`, OffscreenCanvas), so the page itself stays free for scrolling and input. The decorative canvases render at density 1 and at 24–30 frames per second, and the constellation lowers its own detail if the device can't keep up. Each effect only runs while it is on screen. With *reduce motion* turned on in the system, the backgrounds are not drawn, text and numbers appear as they are, and the figures stay still on a representative frame.

## Editing

The published pages are generated, so edit the sources and rebuild:

| What | Where | Rebuild |
|---|---|---|
| Page content, per language | `src/content/<en\|es\|fr\|pt>/*.html` | `python3 tools/build.py` |
| Navigation, footer, language menu, `<head>` | `tools/build.py` | `python3 tools/build.py` |
| Diagrams and their translations | `tools/make_figures.py` | `python3 tools/make_figures.py assets/img` |
| Social preview images | `tools/make_og.py` | `python3 tools/make_og.py` (needs Chromium) |
| Animations and their labels in each language | `assets/js/effects.js` | none |
| Not-found page (one for every language) | `src/404.html` | `python3 tools/build.py` |
| Logos of tools and institutions | `src/logos/` (`logos.json` + one SVG per logo) | `python3 tools/build.py` |

English lives at the root and the other languages under `/es/`, `/fr/` and `/pt/`. Every page links its translations with `hreflang`, and a language picked from the menu is remembered on the next visit to the English pages.

## Logos

`tools/build.py` (through `tools/logos.py`) adds a logo to skill chips, project tags, the organizations in the timeline, the institution in the About facts and each item of a case study's Stack, matching their text against `src/logos/logos.json`, so the content never names a logo and the texts can change freely. Running text gets no logos. Each page carries a hidden inline SVG sprite with only the logos it uses at the end of `<body>` (no extra requests, no JavaScript; about 10 KB gzip more on the home page and 1.5–2.7 KB on a case study), and each logo is an `<svg><use href="#logo-…"/></svg>` with a fixed size, hidden from screen readers. The brand color is adjusted at build time so it keeps a 3:1 contrast with the chip background in both themes.

- **Add a logo**: save its optimized SVG (with a `viewBox`, no `fill` for single-color logos) as `src/logos/<id>.svg`, add `<id>` under `logos` in `logos.json` with `title`, `kind` (`brand`, `org` or `generic`), `color`, `source` and `license`, and map the text to it under `match` (lowercase) or `patterns`. A text with no logo is simply shown without one, and a mapping to an id that does not exist stops the build.
- **Sources**: brand logos from [Simple Icons](https://simpleicons.org/) 16.41.0 (CC0), except the Git logo by Jason Long (CC BY 3.0), the R logo by The R Foundation (CC BY-SA 4.0) and Apache Parquet (Apache 2.0). Official files for Matplotlib (Matplotlib license), Albumentations, Universidad Católica del Uruguay and Ceibal (emblem only, used to name the institution). Neutral pictograms for concepts and tools with no logo of their own come from [Lucide](https://lucide.dev/) (ISC, see `src/logos/LICENSE-lucide.txt`). All trademarks belong to their owners and are used only to identify the tools.
- **Without a logo on purpose**: Power BI and Tableau (their owners do not allow this use), Seaborn and ggplot2 (the official logos do not work at 16 px) and InsightFace (raster only). The reasons are listed under `sin_logo` in `logos.json`.

## Checks

Run both before committing. Each exits with 1 when it finds errors; warnings never fail.

| Command | What it checks |
|---|---|
| `python3 tools/check.py` | Standard library only, about a second, also runs in CI (`.github/workflows/check.yml`). Rebuilds in a temporary copy and fails if the published pages are out of date with `src/`. Also checks internal links and `#anchors`, missing files (including `url()` in CSS and files loaded from JS), duplicate ids, leftover `{{markers}}`, logos without their `<symbol>`, canonical, reciprocal `hreflang` with `x-default`, `<html lang>`, one `<h1>`, `alt` text and accessible names, the same ids, `data-fx`, metrics, figures, tables and links in every language, English left in translations, French non-breaking spaces before `: ; ? !` (warning), and JS syntax and undefined CSS variables. Options: `--no-build`, `--errors-only`, `--strict`. |
| `node tools/check_browser.mjs` | Headless Chromium through `playwright-core`, about a minute, local only. Opens every page at 360, 768 and 1440 px, in the light and dark themes, with reduced motion and with animations. Reports console errors, failed requests, horizontal scrolling with the element that causes it, content cut off at the edges, text overflowing its box, menus that open off-screen, the 404 page in each language, and text contrast below WCAG AA measured on the rendered background (warning). It serves the site itself on `127.0.0.1:8812`. Options: `--quick`, `--shots <dir>` (full-page screenshots), `--widths`, `--themes`, `--pages`, `--port`, `--base <url>`, `--json <file>`. |
