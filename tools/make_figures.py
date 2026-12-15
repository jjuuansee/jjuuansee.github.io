"""Genera las figuras SVG del portfolio (fondo propio, se ven igual en tema claro y oscuro)."""
import math
import random
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

BG = "#0e1726"
PANEL = "#152238"
LINE = "#2c3d58"
TEXT = "#e6edf7"
MUTED = "#8fa3bf"
BLUE = "#6aa8ff"
CYAN = "#4fd1c5"
AMBER = "#f6ad55"
RED = "#fc8181"
GREEN = "#68d391"
FONT = "Inter, 'Segoe UI', system-ui, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, monospace"


def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{title}">'
            f'<title>{title}</title><rect width="{w}" height="{h}" rx="18" fill="{BG}"/>{body}</svg>\n')


def text(x, y, s, size=14, fill=TEXT, weight=400, anchor="start", family=FONT, extra=""):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


def box(x, y, w, h, title, sub="", stroke=LINE, fill=PANEL, num=None, tcol=TEXT):
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
    cy = y + (h / 2 if not sub else h / 2 - 7)
    tx = x + w / 2
    if num is not None:
        r, fs = (9, 11) if num < 10 else (11, 10)
        out += f'<circle cx="{x + 17}" cy="{y + 17}" r="{r}" fill="{stroke}"/>' + text(x + 17, y + 20.5, str(num), fs, BG, 700, "middle", MONO)
    out += text(tx, cy + 5, title, 14, tcol, 600, "middle")
    if sub:
        for i, line in enumerate(sub.split("\n")):
            out += text(tx, cy + 24 + i * 16, line, 11.5, MUTED, 400, "middle")
    return out


def arrow(x1, y1, x2, y2, color=MUTED, dashed=False):
    dash = ' stroke-dasharray="5 5"' if dashed else ""
    ang = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2 - 9 * math.cos(ang), y2 - 9 * math.sin(ang)
    p1 = (hx + 5 * math.sin(ang), hy - 5 * math.cos(ang))
    p2 = (hx - 5 * math.sin(ang), hy + 5 * math.cos(ang))
    return (f'<line x1="{x1}" y1="{y1}" x2="{hx}" y2="{hy}" stroke="{color}" stroke-width="1.8"{dash}/>'
            f'<polygon points="{x2},{y2} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{color}"/>')


# ---------------------------------------------------------------- 1. caras: miniatura
def face_thumb():
    rnd = random.Random(7)
    w, h = 800, 500
    b = text(40, 58, "PRIVACY-FIRST FACE RECOGNITION", 13, MUTED, 600, family=MONO, extra='letter-spacing="2"')
    # embedding 16x32
    x0, y0, cell = 48, 110, 9.5
    b += text(x0, y0 - 16, "face embedding · 512-d", 13, TEXT, 600, family=MONO)
    for r in range(16):
        for c in range(32):
            v = math.tanh(rnd.gauss(0, 0.9))
            col = BLUE if v > 0 else AMBER
            b += f'<rect x="{x0 + c * cell:.1f}" y="{y0 + r * cell:.1f}" width="{cell - 1.6:.1f}" height="{cell - 1.6:.1f}" rx="1.5" fill="{col}" fill-opacity="{0.15 + 0.85 * abs(v):.2f}"/>'
    # flecha CKKS
    ax = x0 + 32 * cell + 18
    b += arrow(ax, y0 + 76, ax + 92, y0 + 76, CYAN)
    b += text(ax + 46, y0 + 64, "CKKS", 13, CYAN, 700, "middle", MONO)
    # ciphertext
    cx = ax + 110
    b += text(cx, y0 - 16, "what is stored", 13, TEXT, 600, family=MONO)
    b += f'<rect x="{cx}" y="{y0 - 2}" width="{w - cx - 40}" height="{16 * cell + 4}" rx="8" fill="{PANEL}" stroke="{LINE}"/>'
    hexchars = "0123456789abcdef"
    for i in range(9):
        line = " ".join("".join(rnd.choice(hexchars) for _ in range(4)) for _ in range(4))
        b += text(cx + 14, y0 + 20 + i * 16.5, line, 12.5, MUTED, 400, family=MONO)
    # pie
    y1 = 330
    b += f'<line x1="40" y1="{y1}" x2="{w - 40}" y2="{y1}" stroke="{LINE}"/>'
    chips = [("matched without decrypting", CYAN), ("128-bit security", BLUE), ("runs on-device", GREEN)]
    x = 40
    for label, col in chips:
        tw = 9.2 * len(label) + 28
        b += f'<rect x="{x}" y="{y1 + 26}" width="{tw}" height="34" rx="17" fill="none" stroke="{col}" stroke-opacity=".6"/>'
        b += f'<circle cx="{x + 16}" cy="{y1 + 43}" r="4" fill="{col}"/>' + text(x + 28, y1 + 48, label, 13.5, TEXT, 500)
        x += tw + 12
    b += text(40, y1 + 110, "cos(a, b) = a · b   →   computed on ciphertexts, decrypted only by the client", 14, MUTED, 400, family=MONO)
    return svg(w, h, b, "A face embedding as a 16 by 32 heatmap, encrypted with CKKS into unreadable ciphertext")


# ---------------------------------------------------------------- 2. caras: pipeline
def face_pipeline():
    w, h = 1120, 470
    b = text(32, 44, "Live recognition loop", 15, TEXT, 700) + text(230, 44, "every camera frame · runs on CPU", 13, MUTED)
    steps = [("Detect", "SCRFD-10G\nbox + 5 landmarks"), ("Track", "IoU tracker\n+ optical flow"),
             ("Align", "Umeyama warp\n112 × 112 crop"), ("Quality gate", "focus · light\nsize · pose"),
             ("Embed", "ArcFace r50\n512-d unit vector")]
    x, y, bw, bh, gap = 32, 70, 192, 96, 24
    for i, (t, s) in enumerate(steps):
        b += box(x + i * (bw + gap), y, bw, bh, t, s, BLUE, num=i + 1)
        if i:
            b += arrow(x + i * (bw + gap) - gap + 2, y + bh / 2, x + i * (bw + gap) - 2, y + bh / 2)
    # bajada a cifrado
    ex = x + 4 * (bw + gap) + bw / 2
    b += arrow(ex, y + bh + 2, ex, 238)
    # carriles
    b += f'<rect x="32" y="238" width="{w - 64}" height="200" rx="14" fill="none" stroke="{CYAN}" stroke-opacity=".45" stroke-dasharray="6 6"/>'
    b += text(52, 266, "ENCRYPTED MATCHING", 12, CYAN, 700, family=MONO, extra='letter-spacing="1.5"')
    b += text(250, 266, "the gallery side only ever sees ciphertexts", 12.5, MUTED)
    lower = [("Encrypt query", "client · CKKS\n(TenSEAL / SEAL)", CYAN), ("Dot product × N", "server · on ciphertexts\n~20 ms per identity", CYAN),
             ("Decrypt scores", "client · only it\nholds the secret key", CYAN), ("Threshold + margin", "FAR-first calibration\ntarget FAR ≤ 0.001", AMBER),
             ("Vote + name", "majority per track\nname AES-256-GCM", GREEN)]
    y2 = 300
    for i, (t, s, col) in enumerate(reversed(lower)):
        xi = x + i * (bw + gap)
        b += box(xi, y2, bw, bh, t, s, col, num=5 - i + 5)
    for i in range(4):
        xi = x + (i + 1) * (bw + gap)
        b += arrow(xi - 2, y2 + bh / 2, xi - gap + 2, y2 + bh / 2)
    return svg(w, h, b, "Pipeline: detect, track, align, quality gate, embed, then encrypt, encrypted dot product, decrypt, threshold and vote")


# ---------------------------------------------------------------- 3. turbinas: miniatura (sintética)
def wind_thumb():
    rnd = random.Random(11)
    w, h = 800, 500
    b = text(40, 58, "WIND-TURBINE EARLY WARNING", 13, MUTED, 600, family=MONO, extra='letter-spacing="2"')
    b += text(w - 40, 58, "illustrative · synthetic data", 12, MUTED, 400, "end", MONO)
    L, R, T, B = 70, w - 40, 90, 370
    zmin, zmax = -3, 9

    def Y(z):
        return B - (z - zmin) / (zmax - zmin) * (B - T)
    n = 260
    for z in (0, 2.5, 5):
        col = RED if z == 5 else (AMBER if z == 2.5 else LINE)
        dash = "" if z == 0 else ' stroke-dasharray="6 5"'
        b += f'<line x1="{L}" y1="{Y(z):.1f}" x2="{R}" y2="{Y(z):.1f}" stroke="{col}" stroke-opacity=".8"{dash}/>'
        b += text(L - 10, Y(z) + 4, f"z={z:g}", 11.5, MUTED, 400, "end", MONO)
    b += text(L + 8, Y(5) - 8, "open: z > 5 in 15 of 30 samples", 12, RED, 500, "start", MONO)
    b += text(L + 8, Y(2.5) - 8, "close: z < 2.5 sustained for 6 h", 12, AMBER, 500, "start", MONO)
    # serie: ruido + rampa de degradación
    vals, ew = [], 0.0
    start = 150
    for i in range(n):
        x = rnd.gauss(0, 1.0) + 7.2 * (1 - math.exp(-max(0, i - start) / 38))
        ew = ew + (x - ew) * (2 / 31)  # EWMA span 30
        vals.append(ew if i > 5 else x * 0.3)
    pts = " ".join(f"{L + i / (n - 1) * (R - L):.1f},{Y(min(v, zmax - 0.2)):.1f}" for i, v in enumerate(vals))
    open_i = next(i for i, v in enumerate(vals) if v > 5)
    xo = L + open_i / (n - 1) * (R - L)
    b += f'<rect x="{xo:.1f}" y="{T}" width="{R - xo:.1f}" height="{B - T}" fill="{RED}" fill-opacity=".08"/>'
    b += f'<polyline points="{pts}" fill="none" stroke="{BLUE}" stroke-width="2.2" stroke-linejoin="round"/>'
    b += f'<line x1="{xo:.1f}" y1="{T}" x2="{xo:.1f}" y2="{B}" stroke="{RED}" stroke-width="1.5"/>'
    b += text(xo - 8, T + 16, "alert opens", 12.5, RED, 600, "end", MONO)
    b += text(L, B + 26, "EWMA-smoothed z-score of one vibration channel vs. its own healthy baseline (same wind bin)", 12, MUTED, 400, family=MONO)
    # consenso
    y = 438
    b += text(40, y + 5, "location consensus", 13, TEXT, 600, family=MONO)
    states = [1, 1, 1, 0, 1, 0, 0, 0]
    for i, s in enumerate(states):
        b += f'<circle cx="{232 + i * 26}" cy="{y}" r="8" fill="{RED if s else PANEL}" stroke="{RED if s else LINE}" stroke-width="1.5"/>'
    b += text(232 + 8 * 26 + 6, y + 5, "4/8 in alert ≥ max(3, 30%) → notice", 13, TEXT, 500, family=MONO)
    return svg(w, h, b, "Illustration with synthetic data: a smoothed z-score crosses the alert threshold, and several sensors at the same location agree")


# ---------------------------------------------------------------- 4. turbinas: pipeline
def wind_pipeline():
    w, h = 1120, 400
    bw, bh, gap, x = 243, 100, 28, 32
    b = text(32, 44, "Fit once per turbine", 15, TEXT, 700) + text(205, 44, "on a verified-healthy window, far from any alarm", 13, MUTED)
    top = [("Monitoring API", "trend product · 28 turbines\n1 sample every ~113 s"), ("Cleaning", "UTC · duplicates · physical\nranges · checksums"),
           ("Signal selection", "83 vibration channels\n+ 3 operational signals"), ("Healthy baseline", "mean & std per\n(channel, wind bin)")]
    for i, (t, s) in enumerate(top):
        b += box(x + i * (bw + gap), 66, bw, bh, t, s, MUTED, num=i + 1)
        if i:
            b += arrow(x + i * (bw + gap) - gap + 2, 66 + bh / 2, x + i * (bw + gap) - 2, 66 + bh / 2)
    lx = x + 3 * (bw + gap) + bw / 2
    b += arrow(lx, 66 + bh + 2, lx, 232)
    b += text(lx + 10, 206, "initial state", 12, MUTED, 400, family=MONO)
    b += text(32, 222, "Online inference", 15, TEXT, 700) + text(180, 222, "one chronological pass, sample by sample · no labels", 13, MUTED)
    bot = [("Turbine notice", "which sector, which\nchannels, since when", RED), ("Location consensus", "≥ 3 channels and ≥ 30%\nof live ones agree", AMBER),
           ("Channel alert", "z > 5 in 15 of 30\nbaseline frozen while open", AMBER), ("Score", "z vs. own baseline\nEWMA span 30 (~1 h)", BLUE)]
    for i, (t, s, col) in enumerate(bot):
        b += box(x + i * (bw + gap), 240, bw, bh, t, s, col, num=8 - i)
        if i < 3:
            b += arrow(x + (i + 1) * (bw + gap) - 2, 240 + bh / 2, x + (i + 1) * (bw + gap) - gap + 2, 240 + bh / 2)
    return svg(w, h, b, "Pipeline: monitoring API, cleaning, signal selection, healthy baseline; then score, channel alert, location consensus and turbine notice")


# ---------------------------------------------------------------- 5. rayos X: pipeline
def xray_pipeline():
    w, h = 1120, 250
    bw, bh, gap, x = 196, 104, 22, 32
    b = text(32, 44, "Training and evaluation protocol", 15, TEXT, 700) + text(300, 44, "the internal test set is touched exactly once", 13, MUTED)
    steps = [("Split by patient", "StratifiedGroupKFold\n70 / 20 / 10", CYAN), ("4 aug. recipes", "CLAHE · elastic ·\ncoarse dropout", BLUE),
             ("EfficientNet-B2", "transfer learning\ntwo-stage · cosine LR", BLUE), ("Top-5 ensemble", "aug × loss × sampler\nsoft voting", BLUE),
             ("Threshold on val", "then a single\nevaluation on test", GREEN)]
    for i, (t, s, col) in enumerate(steps):
        b += box(x + i * (bw + gap), 76, bw, bh, t, s, col, num=i + 1)
        if i:
            b += arrow(x + i * (bw + gap) - gap + 2, 76 + bh / 2, x + i * (bw + gap) - 2, 76 + bh / 2)
    b += text(32, 222, "Imbalance handled with weighted cross-entropy and a weighted random sampler · experiments tracked in MLflow", 12.5, MUTED, 400, family=MONO)
    return svg(w, h, b, "Protocol: patient-grouped split, augmentation recipes, EfficientNet-B2, top-5 soft-voting ensemble, threshold chosen on validation")


for name, fn in [("face-thumb", face_thumb), ("face-pipeline", face_pipeline), ("wind-thumb", wind_thumb),
                 ("wind-pipeline", wind_pipeline), ("xray-pipeline", xray_pipeline)]:
    (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
    print("ok", name)
