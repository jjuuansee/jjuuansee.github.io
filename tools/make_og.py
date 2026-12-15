"""Genera las imágenes de vista previa para redes (1200×630) en los cuatro idiomas con Chromium headless.

    python3 tools/make_og.py      # assets/img/og.png, og-es.png, og-fr.png, og-pt.png
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = {
    "en": ("Portfolio · jjuuansee.github.io", "Data Analyst · ML",
           "End-to-end machine-learning projects, evaluated honestly and explained clearly.",
           ["Encrypted face recognition", "Wind-turbine early warning", "Chest X-ray CNN"]),
    "es": ("Portfolio · jjuuansee.github.io/es", "Analista de Datos · ML",
           "Proyectos de machine learning de punta a punta, evaluados con honestidad y explicados con claridad.",
           ["Reconocimiento facial cifrado", "Alerta temprana eólica", "CNN de radiografías"]),
    "fr": ("Portfolio · jjuuansee.github.io/fr", "Analyste de données · ML",
           "Des projets de machine learning de bout en bout, évalués honnêtement et expliqués clairement.",
           ["Reconnaissance faciale chiffrée", "Alerte précoce éolienne", "CNN radiographies"]),
    "pt": ("Portfólio · jjuuansee.github.io/pt", "Analista de Dados · ML",
           "Projetos de machine learning de ponta a ponta, avaliados com honestidade e explicados com clareza.",
           ["Reconhecimento facial cifrado", "Alerta precoce eólico", "CNN de radiografias"]),
}
PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:Inter;src:url("{root}/assets/fonts/inter-var.woff2");font-weight:100 900}}
@font-face{{font-family:JB;src:url("{root}/assets/fonts/jbmono-var.woff2");font-weight:100 800}}
html,body{{margin:0;width:1200px;height:630px;background:#0b0e14;color:#e7eaf0;font-family:Inter}}
.w{{padding:72px 80px;display:grid;grid-template-columns:1fr auto;gap:48px;align-items:center;height:100%;box-sizing:border-box;
background:radial-gradient(900px 500px at 100% 0%,#15233a 0%,transparent 60%)}}
.e{{font:500 20px JB;color:#8ab8ff;letter-spacing:.06em;text-transform:uppercase;margin-bottom:22px}}
h1{{font-size:68px;line-height:1.03;letter-spacing:-.035em;margin:0 0 22px;font-weight:750}}
h1 span{{color:#6f7787;font-weight:600;font-size:54px;white-space:nowrap}}
p{{font-size:26px;color:#a0a7b5;margin:0 0 34px;line-height:1.45;max-width:700px}}
.t{{display:flex;gap:12px;flex-wrap:wrap}}.t b{{font:500 19px JB;padding:10px 16px;border-radius:999px;background:#15233a;color:#8ab8ff}}
img{{width:250px;height:250px;border-radius:50%;object-fit:cover;border:6px solid #121722}}
</style></head><body><div class="w"><div>
<div class="e">{eyebrow}</div>
<h1>Juan Sebastián Paroli<br><span>{role}</span></h1>
<p>{lede}</p>
<div class="t">{tags}</div>
</div><img src="{root}/assets/img/juan-paroli.webp"></div></body></html>"""


def main():
    chrome = shutil.which("chromium") or shutil.which("google-chrome-stable")
    with tempfile.TemporaryDirectory() as tmp:
        for lang, (eyebrow, role, lede, tags) in TEXT.items():
            page = Path(tmp) / f"og-{lang}.html"
            page.write_text(PAGE.format(root=ROOT.as_uri(), eyebrow=eyebrow, role=role, lede=lede,
                                        tags="".join(f"<b>{t}</b>" for t in tags)), encoding="utf-8")
            out = ROOT / "assets/img" / ("og.png" if lang == "en" else f"og-{lang}.png")
            subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp}/profile",
                            "--hide-scrollbars", "--allow-file-access-from-files", f"--screenshot={out}",
                            "--window-size=1200,630", page.as_uri()], check=True, capture_output=True)
            print("ok", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
