#!/usr/bin/env python3
"""
Genera la tarjeta "How I work" (oscuro y claro) desde Profile/config/how-i-work.json.

how-i-work.json:
    "meta":   orden, título y si aparece (ver cards_meta.py). El número 0N sale solo.
    "items":  una columna por valor: {"title": "...", "text": "..."}.
              Funciona bien con 2, 3 o 4 columnas. Con más, el texto queda muy angosto.

Escribe assets/how-i-work/how-i-work-dark.svg y -light.svg, y su trozo de README.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cards_meta as M  # noqa: E402
from generate_project_cards import THEMES, ensure_fonts, esc, svg_doc, text_width  # noqa: E402

W = 1280
OUT = os.path.join(M.ASSETS, "how-i-work")
NUM_OPACITY = {"dark": 0.5, "light": 0.45}

EXTRA = """<defs><linearGradient id="fireV" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFC46B"/>
<stop offset=".4" stop-color="#F2782F"/><stop offset="1" stop-color="#9E1F1A"/></linearGradient></defs>
<style>
.draw{stroke-dasharray:420;stroke-dashoffset:420;animation:draw 18s ease-in-out infinite}
@keyframes draw{0%{stroke-dashoffset:420}9%{stroke-dashoffset:0}93%{stroke-dashoffset:0}97%{stroke-dashoffset:420}100%{stroke-dashoffset:420}}
.spot{opacity:0;animation:spot 18s ease-in-out infinite}
@keyframes spot{0%,1%{opacity:0}4%,21%{opacity:1}25%,100%{opacity:0}}
.growx{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:growx 18s cubic-bezier(.2,.7,.2,1) infinite}
@keyframes growx{0%{transform:scaleX(0)}8%{transform:scaleX(1)}93%{transform:scaleX(1)}97%{transform:scaleX(0)}100%{transform:scaleX(0)}}
@media (prefers-reduced-motion:reduce){.draw,.growx{animation:none;stroke-dashoffset:0;transform:none}.spot{animation:none;opacity:0}}
</style>"""


def wrap_all(text, size, maxw):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if text_width(t, "R", size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


def card(cfg, theme, c):
    items = cfg.get("items", [])
    if not items:
        sys.exit("how-i-work.json: 'items' está vacío")
    n = len(items)
    gap = 40
    cw = (W - 128 - (n - 1) * gap) / n
    top, LH = 150, 29
    every = 4.5 if n <= 3 else 13.5 / n          # cada cuánto pasa el foco a la siguiente columna
    b = [f'<text x="64" y="56" font-family="M" font-size="14" letter-spacing="3" fill="{c["fire"]}">{esc(M.kicker("how-i-work"))}</text>',
         f'<text x="64" y="100" font-family="B" font-size="40" letter-spacing="-1.5" fill="{c["ink"]}">{esc(cfg["meta"]["title"])}</text>']
    cols = [(i, it["title"], wrap_all(it["text"], 21, cw - 4)) for i, it in enumerate(items)]
    maxl = max(len(l) for _, _, l in cols)
    for i, title, lines in cols:
        x = 64 + i * (cw + gap)
        d = 0.3 * i
        num = f"{i+1:02d}"
        tsize = 24
        while tsize > 16 and text_width(title, "S", tsize) > cw - 100:
            tsize -= 1
        b.append(f'<g class="in" style="animation-delay:{d:.2f}s">'
                 f'<rect class="growx" style="animation-delay:{d+0.2:.2f}s" x="{x:.1f}" y="{top}" width="{cw:.1f}" height="3" rx="1.5" fill="{c["line"]}"/>'
                 f'<rect class="spot" style="animation-delay:{1.2+i*every:.2f}s" x="{x:.1f}" y="{top}" width="{cw:.1f}" height="3" rx="1.5" fill="url(#fire)"/>'
                 f'<text class="draw" style="animation-delay:{d:.2f}s" x="{x-2:.1f}" y="{top+70}" font-family="B" font-size="64" fill="none" '
                 f'stroke="{c["muted"]}" stroke-opacity="{NUM_OPACITY[theme]}" stroke-width="1.2">{num}</text>'
                 f'<text class="spot" style="animation-delay:{1.2+i*every:.2f}s" x="{x-2:.1f}" y="{top+70}" font-family="B" font-size="64" fill="none" '
                 f'stroke="url(#fireV)" stroke-width="1.6">{num}</text>'
                 f'<text x="{x+96:.1f}" y="{top+62}" font-family="S" font-size="{tsize}" fill="{c["ink"]}">{esc(title)}</text>')
        b += [f'<text x="{x:.1f}" y="{top+108+j*LH}" font-family="R" font-size="21" fill="{c["muted"]}">{esc(l)}</text>'
              for j, l in enumerate(lines)]
        b.append("</g>")
    h = top + 88 + maxl * LH + 30
    label = f'{cfg["meta"]["title"]}: ' + ", ".join(f"{i+1:02d} {it['title']}" for i, it in enumerate(items)) + "."
    return svg_doc(W, h, EXTRA + "".join(b), label, c, seed=9), label


def main():
    cfg = M.load("how-i-work")
    ensure_fonts()
    os.makedirs(OUT, exist_ok=True)
    label = ""
    for theme, c in THEMES.items():
        svg, label = card(cfg, theme, c)
        open(os.path.join(OUT, f"how-i-work-{theme}.svg"), "w", encoding="utf-8").write(svg)
        print(f"how-i-work-{theme}.svg")
    M.write_fragment(OUT, '<p align="center">\n' + M.picture(os.path.join(OUT, "how-i-work-dark.svg"),
                     os.path.join(OUT, "how-i-work-light.svg"), label) + "\n</p>")


if __name__ == "__main__":
    main()
