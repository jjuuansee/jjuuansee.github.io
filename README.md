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
| Node constellation that follows the pointer | home hero background |
| Headings that decode as they appear | home hero and section titles |
| Numbers that count up | key figures and project metrics |
| Live wind-turbine detector (EWMA z-score, alert, location consensus) | wind project card on the home page |
| Forward pass through a small network, and gradient descent vs. momentum vs. Adam | end of the Skills section |
| Step-by-step 3×3 convolution, and a terminal replaying the runs | chest X-ray case study |
| Conway's Game of Life | contact section and the 404 page |

Each effect only runs while it is on screen. With *reduce motion* turned on in the system, the backgrounds are not drawn, text and numbers appear as they are, and the figures stay still on a representative frame.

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

English lives at the root and the other languages under `/es/`, `/fr/` and `/pt/`. Every page links its translations with `hreflang`, and a language picked from the menu is remembered on the next visit to the English pages.
