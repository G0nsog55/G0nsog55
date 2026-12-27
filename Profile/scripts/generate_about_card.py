#!/usr/bin/env python3
"""
Genera la tarjeta About (oscuro y claro) a partir de Profile/config/about.json.

Uso:
    python Profile/scripts/generate_about_card.py

about.json:
    "meta":     orden, título y si aparece (ver cards_meta.py). El número 0N sale solo.
    "request":  método y ruta que aparecen arriba a la derecha (GET /api/v1/alejandro)
    "response": código HTTP que quieras (100-599). "text" es opcional: si no lo pones,
                se usa el nombre oficial del código (200 -> OK, 418 -> I'm a Teapot...).
                El color sale de la familia del código:
                1xx azul · 2xx cian · 3xx oro · 4xx llama · 5xx brasa
    "body":     el JSON que se muestra. Valores permitidos: texto, número, true/false,
                o una lista de textos. El orden de las claves es el orden en la tarjeta.

Escribe assets/about/about-dark.svg y about-light.svg.
"""
import argparse
import http
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cards_meta as M  # noqa: E402
from generate_project_cards import THEMES, ensure_fonts, esc, svg_doc, text_width  # noqa: E402

W = 1280
PAD = 64
SIZE = 18          # tamaño de la letra del JSON
STEP = 29          # alto de cada línea
MAXW = W - 96 - PAD

# color del código según su familia (oscuro, claro)
CODE_COLORS = {1: ("#1AB8FF", "#0B6AAE"), 2: ("#5EF2FF", "#0B6AAE"), 3: ("#FFC46B", "#B4500F"),
               4: ("#F2782F", "#B4500F"), 5: ("#E0533F", "#9E1F1A")}

EXTRA_CSS = """<style>
.blink{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
.code{animation:code 18s infinite}@keyframes code{0%,3.5%{opacity:0}5%,93%{opacity:1}97%,100%{opacity:0}}
@media (prefers-reduced-motion:reduce){.blink{animation:none}.code{animation:none;opacity:1}}
</style>"""


def jval(v):
    """Valor de Python -> texto JSON (con · y tildes tal cual)."""
    return json.dumps(v, ensure_ascii=False)


def lines_for(key, value, last):
    """Devuelve las líneas (sangría, partes) de una clave. Las listas largas se parten en varias líneas."""
    comma = "" if last else ","
    one = f'"{key}": {jval(value)}{comma}'
    if text_width(one, "M", SIZE) <= MAXW:
        return [(1, [("key", f'"{key}"'), ("punct", ": "), ("val", jval(value) + comma)])]
    if isinstance(value, list):
        out = [(1, [("key", f'"{key}"'), ("punct", ": [")])]
        for i, item in enumerate(value):
            out.append((2, [("val", jval(item) + ("," if i < len(value) - 1 else ""))]))
        out.append((1, [("punct", "]" + comma)]))
        return out
    sys.exit(f'about.json: el valor de "{key}" es demasiado largo para una línea. '
             "Acórtalo o conviértelo en una lista.")


def code_line(cfg, c, theme):
    req, res = cfg.get("request", {}), cfg.get("response", {})
    method = req.get("method", "GET")
    path = req.get("path", "/api/v1/alejandro")
    code = int(res.get("status", 200))
    if not 100 <= code <= 599:
        sys.exit("about.json: response.status debe estar entre 100 y 599")
    try:
        default = http.HTTPStatus(code).phrase
    except ValueError:
        default = ""
    text = res.get("text") or default
    color = CODE_COLORS[code // 100][0 if theme == "dark" else 1]
    label = f"{code} {text}".strip()
    svg = (f'<g class="in"><text x="{W-PAD}" y="100" text-anchor="end" font-family="M" font-size="{SIZE}">'
           f'<tspan fill="{c["fire"]}">{esc(method)}</tspan><tspan fill="{c["ink"]}"> {esc(path)}</tspan>'
           f'<tspan fill="{c["muted"]}">   \u2192  </tspan><tspan class="code" fill="{color}">{esc(label)}</tspan></text></g>')
    return svg, f"{method} {path} -> {label}"


def card(cfg, theme, c):
    body = cfg.get("body", {})
    b = [f'<text x="{PAD}" y="56" font-family="M" font-size="14" letter-spacing="3" fill="{c["fire"]}">{esc(M.kicker("about"))}</text>',
         f'<text x="{PAD}" y="100" font-family="B" font-size="40" letter-spacing="-1.5" fill="{c["ink"]}">{esc(cfg["meta"]["title"])}</text>']
    head, head_label = code_line(cfg, c, theme)
    b.append(head)

    colors = {"key": c["blue"], "punct": c["muted"], "val": c["ink"]}
    rows = [(0, [("punct", "{")])]
    keys = list(body)
    for i, k in enumerate(keys):
        rows += lines_for(k, body[k], i == len(keys) - 1)
    rows.append((0, [("punct", "}")]))

    y = 150
    for i, (indent, parts) in enumerate(rows):
        d = 0.25 + 0.15 * i
        spans = "".join(f'<tspan fill="{colors[kind]}">{esc(t)}</tspan>' for kind, t in parts)
        b.append(f'<text class="in" style="animation-delay:{d:.2f}s" x="{PAD + 32*indent}" y="{y}" '
                 f'font-family="M" font-size="{SIZE}" xml:space="preserve">{spans}</text>')
        y += STEP
    b.append(f'<rect class="blink" x="80" y="{y-46}" width="10" height="20" fill="{c["fire"]}"/>')
    h = y + 12

    # resplandor de fuego arriba a la derecha (el foco de esta sección)
    glow = (f'<defs><radialGradient id="glow" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#F2782F"/>'
            f'<stop offset=".55" stop-color="#9E1F1A" stop-opacity=".35"/><stop offset="1" stop-color="#9E1F1A" stop-opacity="0"/>'
            f'</radialGradient></defs><g clip-path="url(#cl)"><ellipse cx="1150" cy="40" rx="260" ry="200" fill="url(#glow)" '
            f'opacity="{.35 if theme == "dark" else .18}"/></g>')

    flat = "; ".join(f"{k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in body.items())
    label = f'{cfg["meta"]["title"]} ({head_label}). {flat}'
    return svg_doc(W, h, glow + "".join(b) + EXTRA_CSS, label, c, seed=5), label


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(M.ASSETS, "about"))
    a = ap.parse_args()
    cfg = M.load("about")
    ensure_fonts()
    os.makedirs(a.out, exist_ok=True)
    label = ""
    for theme, c in THEMES.items():
        svg, label = card(cfg, theme, c)
        open(os.path.join(a.out, f"about-{theme}.svg"), "w", encoding="utf-8").write(svg)
        print(f"about-{theme}.svg")
    M.write_fragment(a.out, '<p align="center">\n' + M.picture(os.path.join(a.out, "about-dark.svg"),
                     os.path.join(a.out, "about-light.svg"), label) + "\n</p>")


if __name__ == "__main__":
    main()
