#!/usr/bin/env python3
"""
Genera la tarjeta SVG del stack (oscuro y claro) a partir de scripts/stack.json.

Uso:
    python scripts/generate_stack_card.py
    python scripts/generate_stack_card.py --readme README.md

stack.json:
    "production": lo que ya usaste en proyectos (fichas sólidas)
    "learning":   lo que estás aprendiendo (van al final de la misma cuadrícula,
                  en azul punteado con un punto que pulsa)
    Cada ficha: {"name": "Spring Boot", "icon": "springboot"}
      icon = slug de Simple Icons (https://simpleicons.org, el slug es el nombre del
             archivo: simpleicons.org/icons/<slug>.svg). null = iniciales en un cuadrito.

Los logos se descargan de jsDelivr y se guardan en scripts/icons/.
Variable opcional SIMPLE_ICONS_DIR: carpeta local con los .svg (para probar sin red).

Escribe:
    assets/stack/stack-dark.svg y stack-light.svg
    README.md (si tiene <!-- STACK:START --> y <!-- STACK:END -->)
"""
import argparse
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_project_cards import (ROOT, THEMES, ensure_fonts, esc, svg_doc,  # noqa: E402
                                    text_width, picture)

ICON_DIR = os.path.join(ROOT, "scripts", "icons")
ICON_URL = "https://cdn.jsdelivr.net/npm/simple-icons@16/icons/{}.svg"

W = 1280
PAD = 64
COLS = 6
GAP = 12
TILE_H = 48
ICON = 24


# ------------------------------------------------------------------ logos
def icon_path(slug):
    """Devuelve el atributo d del logo (viewBox 0 0 24 24) o None."""
    if not slug:
        return None
    local = os.environ.get("SIMPLE_ICONS_DIR")
    cached = os.path.join(ICON_DIR, f"{slug}.svg")
    src = None
    if local and os.path.exists(os.path.join(local, f"{slug}.svg")):
        src = os.path.join(local, f"{slug}.svg")
    elif os.path.exists(cached):
        src = cached
    else:
        os.makedirs(ICON_DIR, exist_ok=True)
        try:
            print(f"descargando logo {slug}…")
            urllib.request.urlretrieve(ICON_URL.format(slug), cached)
            src = cached
        except Exception as e:  # slug mal escrito o sin red: cae a iniciales
            print(f"  no pude bajar '{slug}' ({e}); uso iniciales")
            return None
    m = re.search(r'<path d="([^"]+)"', open(src, encoding="utf-8").read())
    return m.group(1) if m else None


def initials(name):
    parts = re.findall(r"[A-Za-z0-9+#]+", name)
    s = "".join(p[0] for p in parts[:2]) if len(parts) > 1 else name[:2]
    return s.upper()


# ------------------------------------------------------------------ dibujo
def tile(x, y, tw, item, learning, delay, c):
    col = c["blue"] if learning else c["ink"]
    edge = c["blue"] if learning else c["line"]
    dash = ' stroke-dasharray="4 4"' if learning else ""
    ix, iy = x + 14, y + (TILE_H - ICON) / 2
    d = icon_path(item.get("icon"))
    if d:
        ic = f'<path transform="translate({ix:.1f} {iy:.1f}) scale({ICON/24:.4f})" d="{d}" fill="{col}"/>'
    else:
        ic = (f'<rect x="{ix:.1f}" y="{iy:.1f}" width="{ICON}" height="{ICON}" rx="6" fill="none" stroke="{col}" stroke-width="1.5"/>'
              f'<text x="{ix+ICON/2:.1f}" y="{iy+ICON/2+3.8:.1f}" text-anchor="middle" font-family="M" font-size="10.5" fill="{col}">{esc(initials(item["name"]))}</text>')
    tx = ix + ICON + 10
    room = tw - (tx - x) - (24 if learning else 12)
    size = 16
    while size > 12 and text_width(item["name"], "S", size) > room:
        size -= 1
    dot = f'<circle class="pulse" cx="{x+tw-14:.1f}" cy="{y+TILE_H/2}" r="3.5" fill="{c["blue"]}"/>' if learning else ""
    return (f'<g class="in" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{TILE_H}" rx="11" fill="{c["surf"]}" stroke="{edge}"{dash}/>'
            f'{ic}<text x="{tx:.1f}" y="{y+TILE_H/2+5.5}" font-family="S" font-size="{size}" fill="{col}">{esc(item["name"])}</text>{dot}</g>')


def grid(items, y, c):
    """items: lista de (item, learning). Todas en la misma cuadrícula."""
    tw = (W - 2 * PAD - (COLS - 1) * GAP) / COLS
    out = []
    for i, (it, learning) in enumerate(items):
        r, k = divmod(i, COLS)
        out.append(tile(PAD + k * (tw + GAP), y + r * (TILE_H + GAP), tw, it, learning, 0.1 + 0.04 * i, c))
    rows = (len(items) + COLS - 1) // COLS
    return "".join(out), y + rows * (TILE_H + GAP) - GAP


def card(cfg, c):
    prod, learn = cfg.get("production", []), cfg.get("learning", [])
    b = [f'<text x="{PAD}" y="56" font-family="M" font-size="14" letter-spacing="3" fill="{c["fire"]}">{esc(cfg.get("kicker", "04 / STACK"))}</text>',
         f'<text x="{PAD}" y="100" font-family="B" font-size="40" letter-spacing="-1.5" fill="{c["ink"]}">{esc(cfg.get("title", "Stack"))}</text>',
         f'<text class="in" x="{W-PAD}" y="100" text-anchor="end" font-family="M" font-size="15" fill="{c["muted"]}">'
         f'<tspan fill="{c["ink"]}">200</tspan> used in projects'
         + (f'   <tspan fill="{c["blue"]}">102</tspan> learning now' if learn else "") + '</text>']
    g, y = grid([(i, False) for i in prod] + [(i, True) for i in learn], 136, c)
    b.append(g)
    h = int(y + 44)
    label = ("Stack. Used in projects: " + ", ".join(i["name"] for i in prod) +
             (". Learning now: " + ", ".join(i["name"] for i in learn) if learn else "") + ".")
    return svg_doc(W, h, "".join(b), label, c, seed=41), label


# ------------------------------------------------------------------ README
def update_readme(path, block):
    if not os.path.exists(path):
        print(f"no existe {path}; no lo toco")
        return
    s = open(path, encoding="utf-8").read()
    pat = re.compile(r"<!-- STACK:START -->.*?<!-- STACK:END -->", re.S)
    if not pat.search(s):
        print("README sin <!-- STACK:START --> / <!-- STACK:END -->; no lo toco")
        return
    open(path, "w", encoding="utf-8").write(pat.sub(lambda _: block, s))
    print("README actualizado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(ROOT, "scripts", "stack.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "assets", "stack"))
    ap.add_argument("--readme", default=os.path.join(ROOT, "README.md"))
    a = ap.parse_args()

    cfg = json.load(open(a.config, encoding="utf-8"))
    ensure_fonts()
    os.makedirs(a.out, exist_ok=True)
    label = ""
    for theme, c in THEMES.items():
        svg, label = card(cfg, c)
        open(os.path.join(a.out, f"stack-{theme}.svg"), "w", encoding="utf-8").write(svg)
        print(f"stack-{theme}.svg")

    rel = os.path.relpath(a.out, os.path.dirname(os.path.abspath(a.readme))).replace(os.sep, "/")
    block = "\n".join(["<!-- STACK:START -->", '<p align="center">',
                       picture(f"{rel}/stack-dark.svg", f"{rel}/stack-light.svg", label, "100%", None),
                       "</p>", "<!-- STACK:END -->"])
    update_readme(a.readme, block)


if __name__ == "__main__":
    main()
