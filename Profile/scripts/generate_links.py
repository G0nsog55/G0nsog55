#!/usr/bin/env python3
"""
Genera los botones de enlace del final (un SVG por botón, oscuro y claro) desde Profile/config/links.json.

links.json:
    "meta":     orden y si aparece. Estos botones no llevan número ("numbered": false).
    "buttons":  en el orden en que salen. Cada botón:
        "id":       nombre de los archivos (minúsculas y guiones), p. ej. "github"
        "name":     texto grande ("GitHub")
        "caption":  texto pequeño, qué gana quien hace clic ("See my code")
        "url":      a dónde lleva
        "icon":     uno de estos:
                      "linkedin" o "globe"             -> íconos dibujados aquí
                      un slug de simpleicons.org         -> p. ej. "github", "upwork", "x"
                      una ruta a un .svg del repo        -> p. ej. "Profile/assets/logo/logo.svg"
                      null                               -> iniciales del nombre
Los botones que quites del JSON desaparecen del README; sus SVG viejos se borran.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cards_meta as M  # noqa: E402
from generate_project_cards import THEMES, ensure_fonts, esc, font_css  # noqa: E402
from generate_stack_card import icon_path, initials  # noqa: E402
from generate_header_card import embed_logo  # noqa: E402

OUT = os.path.join(M.ASSETS, "links")
W, H = 270, 72
WIDTH = "24%"      # ancho de cada botón en el README (4 por fila)

CSS = """.arr{animation:arr 2.4s ease-in-out infinite}@keyframes arr{0%,100%{transform:translateX(0)}50%{transform:translateX(4px)}}
@media (prefers-reduced-motion:reduce){.arr{animation:none}}"""


def icon(kind, name, x, y, s, col, c):
    if kind == "linkedin":
        return (f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="{s*.18:.1f}" fill="{col}"/>'
                f'<text x="{x+s*.5:.1f}" y="{y+s*.78:.1f}" text-anchor="middle" font-family="B" font-size="{s*.72:.1f}" '
                f'letter-spacing="-.5" fill="{c["bg"]}">in</text>')
    if kind == "globe":
        r = s / 2
        cx, cy, sw = x + r, y + r, s * 0.08
        return (f'<g fill="none" stroke="{col}" stroke-width="{sw:.2f}"><circle cx="{cx}" cy="{cy}" r="{r-sw/2:.2f}"/>'
                f'<ellipse cx="{cx}" cy="{cy}" rx="{r*.42:.2f}" ry="{r-sw/2:.2f}"/>'
                f'<line x1="{x+sw/2:.2f}" y1="{cy}" x2="{x+s-sw/2:.2f}" y2="{cy}"/></g>')
    if kind and kind.lower().endswith(".svg"):
        return f'<g transform="translate({x+s/2} {y+s/2})" fill="{col}">{embed_logo(kind, s)}</g>'
    d = icon_path(kind) if kind else None
    if d:
        return f'<path transform="translate({x} {y}) scale({s/24:.4f})" d="{d}" fill="{col}"/>'
    return (f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="5" fill="none" stroke="{col}" stroke-width="1.5"/>'
            f'<text x="{x+s/2}" y="{y+s/2+3.8}" text-anchor="middle" font-family="M" font-size="10.5" fill="{col}">{esc(initials(name))}</text>')


def button(b, c):
    body = (f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="14" fill="{c["surf"]}" stroke="{c["line"]}" stroke-width="1.5"/>'
            f'<rect x="16" y="16" width="40" height="40" rx="10" fill="{c["bg"]}" stroke="{c["line"]}"/>'
            + icon(b.get("icon"), b["name"], 25, 25, 22, c["ink"], c) +
            f'<text x="72" y="33" font-family="S" font-size="18" fill="{c["ink"]}">{esc(b["name"])}</text>'
            f'<text x="72" y="54" font-family="M" font-size="13" fill="{c["muted"]}">{esc(b.get("caption", ""))}</text>'
            f'<g class="arr"><text x="{W-20}" y="44" text-anchor="end" font-family="M" font-size="18" fill="{c["fire"]}">\u2192</text></g>')
    texts = "".join(re.findall(r">([^<]+)<", body))
    label = f'{b["name"]}: {b.get("caption", "")}'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">'
            f'<style>{font_css(texts)}{CSS}</style>{body}</svg>'), label


def main():
    cfg = M.load("links")
    buttons = cfg.get("buttons", [])
    ids = [b.get("id") or re.sub(r"[^a-z0-9]+", "-", b["name"].lower()).strip("-") for b in buttons]
    if len(set(ids)) != len(ids):
        sys.exit("links.json: hay dos botones con el mismo 'id'")
    ensure_fonts()
    os.makedirs(OUT, exist_ok=True)
    keep, pics = set(), []
    for b, bid in zip(buttons, ids):
        label = ""
        for theme, c in THEMES.items():
            svg, label = button(b, c)
            name = f"{bid}-{theme}.svg"
            open(os.path.join(OUT, name), "w", encoding="utf-8").write(svg)
            keep.add(name)
        pics.append(M.picture(os.path.join(OUT, f"{bid}-dark.svg"), os.path.join(OUT, f"{bid}-light.svg"),
                              label, WIDTH, b["url"]))
        print(f"botón {bid}")
    for f in os.listdir(OUT):                 # borra los SVG de botones que ya no están en el JSON
        if f.endswith(".svg") and f not in keep:
            os.remove(os.path.join(OUT, f))
            print(f"borrado {f}")
    M.write_fragment(OUT, '<p align="center">\n  ' + "\n  ".join(pics) + "\n</p>")


if __name__ == "__main__":
    main()
