#!/usr/bin/env python3
"""
Genera el header (oscuro y claro) desde Profile/config/header.json.

header.json:
    "location":  texto pequeño de arriba (BOGOTÁ, COLOMBIA)
    "name":      el nombre grande
    "phrases":   frases que rotan cada 4 s. "highlight": true = color fuego con punto que pulsa
    "career":    línea de abajo
    "logo":      {"path": "Profile/assets/logo/logo.svg"}  -> un SVG del repo dentro del círculo
                 {"path_light": "..."}                      -> (opcional) otra versión para modo claro
                 {"path": null, "monogram": "AG"}           -> sin archivo: iniciales
    "alt":       texto alternativo de la imagen

Sobre el SVG del logo:
    - Se escala para caber en el círculo (120 x 120) respetando su proporción (usa su viewBox).
    - Si tiene texto, conviértelo a trazos (en Inkscape: Ruta > Objeto a ruta); si no, sale
      con otra fuente, porque las fuentes del logo no se incrustan.
    - Sin scripts ni imágenes externas: GitHub las bloquea.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cards_meta as M  # noqa: E402
from generate_project_cards import ensure_fonts, esc, font_css, quartz_veins  # noqa: E402

W, H = 1280, 420
OUT = os.path.join(M.ASSETS, "header")
THEMES = {
    "dark": dict(bg="#121418", line="rgba(244,245,247,0.10)", ink="#F4F5F7", muted="#A3A9B3",
                 vein="#DDE1E7", vop=0.16, glow=0.55, fire_txt="#F2782F", mark_in="#1C1F25"),
    "light": dict(bg="#F4F5F7", line="rgba(18,20,24,0.10)", ink="#121418", muted="#5E646E",
                  vein="#5E646E", vop=0.30, glow=0.32, fire_txt="#B4500F", mark_in="#FFFFFF"),
}
LOGO_BOX = 120   # lado del cuadrado donde cabe el logo, dentro del círculo de radio 86


def embed_logo(path, box):
    """Devuelve el SVG del logo como <svg> anidado, centrado en (0,0) y con ids prefijados."""
    full = path if os.path.isabs(path) else os.path.join(M.REPO, path)
    if not os.path.exists(full):
        sys.exit(f"header.json: no encuentro el logo '{path}'. La ruta es relativa a la raíz del repo.")
    src = open(full, encoding="utf-8").read()
    src = re.sub(r"<\?xml.*?\?>|<!DOCTYPE.*?>|<!--.*?-->", "", src, flags=re.S)
    m = re.search(r"<svg\b([^>]*)>(.*)</svg>", src, re.S)
    if not m:
        sys.exit(f"header.json: '{path}' no parece un SVG")
    attrs, inner = m.groups()
    if re.search(r"<script|<image|<foreignObject", inner, re.I):
        sys.exit(f"header.json: '{path}' tiene <script>, <image> o <foreignObject>; GitHub no los muestra")
    vb = re.search(r'viewBox="([^"]+)"', attrs)
    if vb:
        viewbox = vb.group(1)
    else:
        w = re.search(r'\bwidth="([\d.]+)', attrs)
        h = re.search(r'\bheight="([\d.]+)', attrs)
        if not (w and h):
            sys.exit(f"header.json: '{path}' no tiene viewBox ni width/height")
        viewbox = f"0 0 {w.group(1)} {h.group(1)}"
    # prefijo a los id para que no choquen con los del header (gradientes, clipPath...)
    inner = re.sub(r'\bid="([^"]+)"', r'id="logo-\1"', inner)
    inner = re.sub(r'url\(#([^)]+)\)', r'url(#logo-\1)', inner)
    inner = re.sub(r'href="#([^"]+)"', r'href="#logo-\1"', inner)
    # conserva estilo de raíz útil (fill/stroke) del <svg> original
    keep = " ".join(re.findall(r'\b(?:fill|stroke|stroke-width|stroke-linecap|stroke-linejoin)="[^"]*"', attrs))
    return (f'<svg x="{-box/2}" y="{-box/2}" width="{box}" height="{box}" viewBox="{viewbox}" '
            f'preserveAspectRatio="xMidYMid meet" overflow="visible" {keep}>{inner}</svg>')


def build(cfg, theme):
    c = THEMES[theme]
    phrases = cfg.get("phrases", [])
    step = 4
    total = step * max(len(phrases), 1)
    show = 100 / max(len(phrases), 1)          # % del ciclo que se ve cada frase
    out = []
    for i, p in enumerate(phrases):
        hl = p.get("highlight")
        color = c["fire_txt"] if hl else c["ink"]
        dot = '<circle class="pulse" cx="84" cy="266" r="7" fill="#F2782F"/>' if hl else ""
        x = 104 if hl else 72
        out.append(f'<g class="p{" p0" if i == 0 else ""}" style="animation-delay:{i*step}s">{dot}'
                   f'<text x="{x}" y="276" font-family="M" font-size="30" fill="{color}">{esc(p["text"])}</text></g>')

    logo = cfg.get("logo") or {}
    path = logo.get("path_light") if theme == "light" and logo.get("path_light") else logo.get("path")
    if path:
        mark = embed_logo(path, LOGO_BOX)
    else:
        mark = (f'<text x="0" y="22" text-anchor="middle" font-family="B" font-size="64" letter-spacing="-2" '
                f'fill="{c["ink"]}">{esc(logo.get("monogram", "AG"))}</text>')

    texts = cfg.get("location", "") + cfg.get("name", "") + cfg.get("career", "") + "".join(p["text"] for p in phrases) + logo.get("monogram", "")
    style = font_css(texts) + f"""
.p{{opacity:0;animation:cyc {total}s infinite;transform-box:fill-box}}
@keyframes cyc{{0%{{opacity:0;transform:translateY(14px)}}{show*0.12:.2f}%{{opacity:1;transform:translateY(0)}}{show*0.88:.2f}%{{opacity:1;transform:translateY(0)}}{show:.2f}%{{opacity:0;transform:translateY(-14px)}}100%{{opacity:0}}}}
.pulse{{animation:pulse 1.6s ease-in-out infinite}}@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}
.glow{{animation:breathe 6s ease-in-out infinite}}
@keyframes breathe{{0%,100%{{opacity:{c['glow']}}}50%{{opacity:{c['glow']*0.65:.2f}}}}}
.ring{{animation:spin 24s linear infinite;transform-box:fill-box;transform-origin:center}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
@media (prefers-reduced-motion:reduce){{.p,.pulse,.glow,.ring{{animation:none}}.p0{{opacity:1}}}}"""
    vdefs, veins = quartz_veins(W, H, 11, c["vein"], c["vop"], soft=theme == "dark")
    alt = cfg.get("alt") or f'{cfg.get("name", "")}: {" · ".join(p["text"] for p in phrases)}. {cfg.get("career", "")}'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(alt)}">
<style>{style}</style>
<defs>
<linearGradient id="fire" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#9E1F1A"/><stop offset=".6" stop-color="#F2782F"/><stop offset="1" stop-color="#FFC46B"/></linearGradient>
<linearGradient id="fireD" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#9E1F1A"/><stop offset=".6" stop-color="#F2782F"/><stop offset="1" stop-color="#FFC46B"/></linearGradient>
<linearGradient id="blue" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2442CE"/><stop offset=".6" stop-color="#1AB8FF"/><stop offset="1" stop-color="#5EF2FF"/></linearGradient>
<radialGradient id="g" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#F2782F"/><stop offset=".55" stop-color="#9E1F1A" stop-opacity=".35"/><stop offset="1" stop-color="#9E1F1A" stop-opacity="0"/></radialGradient>
{vdefs}<clipPath id="card"><rect width="{W}" height="{H}" rx="28"/></clipPath>
<clipPath id="markclip"><circle r="86"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="{c['bg']}"/>
{veins}
<ellipse class="glow" cx="1070" cy="200" rx="330" ry="260" fill="url(#g)" opacity="{c['glow']}"/>
<rect x="0" y="414" width="{W}" height="6" fill="url(#fire)"/>
</g>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="27.5" fill="none" stroke="{c['line']}"/>
<text x="72" y="92" font-family="M" font-size="16" letter-spacing="3" fill="{c['muted']}">{esc(cfg.get("location", ""))}</text>
<text x="68" y="196" font-family="B" font-size="88" letter-spacing="-3" fill="{c['ink']}">{esc(cfg.get("name", ""))}</text>
{''.join(out)}
<text x="72" y="346" font-family="R" font-size="22" fill="{c['muted']}">{esc(cfg.get("career", ""))}</text>
<g transform="translate(1070 200)">
<circle r="104" fill="none" stroke="url(#fireD)" stroke-width="3" stroke-opacity=".35"/>
<g class="ring"><circle r="104" fill="none" stroke="url(#fireD)" stroke-width="6" stroke-linecap="round" stroke-dasharray="230 424"/></g>
<circle r="86" fill="{c['mark_in']}"/>
<circle r="86" fill="none" stroke="{c['line']}"/>
<g clip-path="url(#markclip)">{mark}</g>
<circle cx="44" cy="-46" r="7" fill="url(#blue)"/>
</g>
</svg>
""", alt


def main():
    cfg = M.load("header")
    ensure_fonts()
    os.makedirs(OUT, exist_ok=True)
    alt = ""
    for theme in THEMES:
        svg, alt = build(cfg, theme)
        open(os.path.join(OUT, f"header-{theme}.svg"), "w", encoding="utf-8").write(svg)
        print(f"header-{theme}.svg")
    M.write_fragment(OUT, '<p align="center">\n' + M.picture(os.path.join(OUT, "header-dark.svg"),
                     os.path.join(OUT, "header-light.svg"), alt) + "\n</p>")


if __name__ == "__main__":
    main()
