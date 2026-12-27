#!/usr/bin/env python3
"""
Genera las tarjetas SVG de proyectos del README (oscuro y claro) a partir de
Profile/config/projects.json + datos que trae de la API de GitHub de cada repositorio.

Uso:
    python scripts/generate_project_cards.py                 # trae datos de GitHub
    python scripts/generate_project_cards.py --offline cache.json   # sin red (datos guardados)

Variables de entorno:
    GITHUB_TOKEN  opcional en local, recomendado (sube el límite de la API). En Actions ya existe.

Escribe:
    assets/projects/*.svg       una tarjeta por proyecto + la tarjeta de sección, en dark y light
    assets/projects/readme.html el trozo de README; build_readme.py lo pone en su lugar
"""
import argparse
import base64
import datetime as dt
import io
import json
import math
import os
import random
import re
import sys
import urllib.error
import urllib.request
import zlib

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "scripts", "fonts")
FONT_URLS = {
    "Archivo.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/archivo/Archivo%5Bwdth,wght%5D.ttf",
    "JBM.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
}

# ------------------------------------------------------------------ paleta
THEMES = {
    "dark": dict(bg="#121418", surf="#1C1F25", line="rgba(244,245,247,0.10)", ink="#F4F5F7",
                 muted="#A3A9B3", fire="#F2782F", blue="#1AB8FF", vein="#DDE1E7", vop=0.16),
    "light": dict(bg="#F4F5F7", surf="#FFFFFF", line="rgba(18,20,24,0.10)", ink="#121418",
                  muted="#5E646E", fire="#B4500F", blue="#0B6AAE", vein="#5E646E", vop=0.30),
}
CODE_INK_LIGHT = {200: "#9E1F1A", 207: "#B4500F", 102: "#0B6AAE"}
LANG_COLORS = ["#F2782F", "#9E1F1A", "#FFC46B", "#1AB8FF", "#2442CE", "#AEB4BE"]
STATUS = {
    200: dict(word="OK", tag="SHIPPED", detail="shipped", human="Shipped", meaning="finished and working", grad=("#9E1F1A", "#F2782F", "#FFC46B")),
    207: dict(word="Multi-Status", tag="TEAM PROJECT", detail="team project", human="Team project", meaning="built by several people", grad=("#F2782F", "#FFC46B", "#FFE2B0")),
    102: dict(word="Processing", tag="IN PROGRESS", detail="in progress", human="In progress", meaning="still being built", grad=("#2442CE", "#1AB8FF", "#5EF2FF")),
}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# ------------------------------------------------------------------ fuentes
_FONTS = {}


def ensure_fonts():
    os.makedirs(FONT_DIR, exist_ok=True)
    for name, url in FONT_URLS.items():
        p = os.path.join(FONT_DIR, name)
        if not os.path.exists(p):
            print(f"descargando {name}…")
            urllib.request.urlretrieve(url, p)
    if not _FONTS:
        a = os.path.join(FONT_DIR, "Archivo.ttf")
        _FONTS["B"] = instancer.instantiateVariableFont(TTFont(a), {"wght": 900, "wdth": 100})
        _FONTS["S"] = instancer.instantiateVariableFont(TTFont(a), {"wght": 600, "wdth": 100})
        _FONTS["R"] = instancer.instantiateVariableFont(TTFont(a), {"wght": 400, "wdth": 100})
        _FONTS["M"] = instancer.instantiateVariableFont(TTFont(os.path.join(FONT_DIR, "JBM.ttf")), {"wght": 500})


def _bytes(font):
    b = io.BytesIO()
    font.save(b)
    return b.getvalue()


def font_css(text):
    css = []
    for key, f in _FONTS.items():
        f2 = TTFont(io.BytesIO(_bytes(f)))
        o = subset.Options()
        o.flavor = "woff2"
        s = subset.Subsetter(o)
        s.populate(text=text + "0123456789 ")
        s.subset(f2)
        f2.flavor = "woff2"
        css.append(f"@font-face{{font-family:{key};src:url(data:font/woff2;base64,"
                   f"{base64.b64encode(_bytes(f2)).decode()}) format('woff2')}}")
    return "".join(css)


def text_width(text, key, size):
    f = _FONTS[key]
    cmap = f.getBestCmap()
    hm = f["hmtx"]
    upm = f["head"].unitsPerEm
    return sum(hm[cmap.get(ord(c), cmap[32])][0] for c in text) * size / upm


def wrap(text, key, size, maxw, max_lines):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if text_width(t, key, size) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while text_width(last + "…", key, size) > maxw and " " in last:
            last = last.rsplit(" ", 1)[0]
        lines[-1] = last.rstrip(",.;:") + "…"
    return lines


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ------------------------------------------------------------------ vetas de cuarzo
def _walk(rnd, x, y, heading, steps, width, depth, out, w, h):
    pts, base = [(x, y, width)], heading
    phase, freq = rnd.random() * 6.28, rnd.uniform(0.08, 0.2)
    for i in range(steps):
        heading += rnd.gauss(0, 0.05)
        if rnd.random() < 0.06:
            heading += rnd.choice((-1, 1)) * rnd.uniform(0.3, 0.7)
        if rnd.random() < 0.06:
            heading = heading * 0.6 + base * 0.4
        step, jit = rnd.uniform(4, 9), rnd.gauss(0, 1.1)
        x += math.cos(heading) * step - math.sin(heading) * jit
        y += math.sin(heading) * step + math.cos(heading) * jit
        taper = 1 - (i / steps) ** 2 * 0.7
        wv = width * taper * (0.25 + 0.75 * abs(math.sin(i * freq + phase)) ** 1.6) + rnd.uniform(-0.2, 0.2)
        pts.append((x, y, max(0.25, wv)))
        if depth < 1 and rnd.random() < 0.025:
            _walk(rnd, x, y, heading + rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.1),
                  int(steps * rnd.uniform(0.08, 0.22)), width * 0.5, depth + 1, out, w, h)
        if rnd.random() < 0.05:
            a, L = heading + rnd.choice((-1, 1)) * rnd.uniform(0.9, 1.6), rnd.uniform(4, 14)
            out["hair"].append((x, y, x + math.cos(a) * L, y + math.sin(a) * L))
        if x < -60 or x > w + 60 or y < -60 or y > h + 60:
            break
    out["veins"].append((pts, depth))


def quartz_veins(w, h, seed, color, op, count=3, soft=False):
    """soft=True (modo oscuro): veta lechosa y difusa; sin esto, en fondo oscuro parece un rayo."""
    rnd = random.Random(seed)
    out = {"veins": [], "hair": []}
    for k in range(count):
        if k % 2 == 0:
            x, y, hd = -20, rnd.uniform(0.15, 0.85) * h, rnd.uniform(-0.35, 0.35)
        else:
            x, y, hd = rnd.uniform(0.2, 0.9) * w, -20, rnd.uniform(1.9, 2.5)
        _walk(rnd, x, y, hd, int((w + h) / 5), rnd.uniform(1.6, 2.6) if k == 0 else rnd.uniform(0.6, 1.3), 0, out, w, h)
    parts = []
    core = op * (0.6 if soft else 1)
    for pts, depth in out["veins"]:
        if depth == 0:
            d = "M" + " L".join(f"{p[0]:.1f} {p[1]:.1f}" for p in pts)
            parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="{op*(0.36 if soft else 0.22):.3f}" '
                         f'stroke-width="{12 if soft else 9}" stroke-linecap="round" stroke-linejoin="round" filter="url(#vblur)"/>')
    for pts, _ in out["veins"]:
        run, cur = [], None
        for a, b in zip(pts, pts[1:]):
            q = round((a[2] + b[2]) / 2 * 4) / 4
            if q != cur and run:
                parts.append(_seg(run, cur, color, core, soft))
                run = [a[:2]]
            if not run:
                run = [a[:2]]
            run.append(b[:2])
            cur = q
        if run:
            parts.append(_seg(run, cur, color, core, soft))
    if out["hair"]:
        d = " ".join(f"M{a:.1f} {b:.1f}L{c:.1f} {e:.1f}" for a, b, c, e in out["hair"])
        parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="{op*(0.4 if soft else 0.6):.3f}" stroke-width=".4"/>')
    defs = (f'<filter id="vblur" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="{6 if soft else 4}"/></filter>'
            '<filter id="vsoft" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation=".7"/></filter>')
    return defs, "".join(parts)


def _seg(run, wd, color, op, soft=False):
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in run)
    blur = ' filter="url(#vsoft)"' if soft else ""
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-opacity="{op:.3f}" stroke-width="{wd:.2f}" '
            f'stroke-linecap="round" stroke-linejoin="round"{blur}/>')


# ------------------------------------------------------------------ animación (ciclo de 18 s)
CSS = """
.in{opacity:0;animation:in 18s ease-out infinite;transform-box:fill-box}
@keyframes in{0%{opacity:0;transform:translateY(12px)}3.5%{opacity:1;transform:translateY(0)}93%{opacity:1;transform:translateY(0)}97%{opacity:0;transform:translateY(-8px)}100%{opacity:0}}
.grow{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:grow 18s cubic-bezier(.2,.7,.2,1) infinite}
@keyframes grow{0%{transform:scaleX(0)}8%{transform:scaleX(1)}93%{transform:scaleX(1)}97%{transform:scaleX(0)}100%{transform:scaleX(0)}}
.barv{transform-box:fill-box;transform-origin:top;transform:scaleY(0);animation:barv 18s cubic-bezier(.2,.7,.2,1) infinite}
@keyframes barv{0%{transform:scaleY(0)}6%{transform:scaleY(1)}93%{transform:scaleY(1)}97%{transform:scaleY(0)}100%{transform:scaleY(0)}}
.pulse{animation:pulse 1.6s ease-in-out infinite}@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}
@media (prefers-reduced-motion:reduce){.in,.grow,.barv{animation:none;opacity:1;transform:none}.pulse{animation:none}}
"""


def svg_doc(w, h, body, label, c, seed):
    vdefs, veins = quartz_veins(w, h, seed, c["vein"], c["vop"], soft=c["bg"] == "#121418")
    texts = "".join(re.findall(r">([^<]+)<", body))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">
<style>{font_css(texts)}{CSS}</style>
<defs>{vdefs}<clipPath id="cl"><rect width="{w}" height="{h}" rx="24"/></clipPath>
<linearGradient id="fire" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#9E1F1A"/><stop offset=".6" stop-color="#F2782F"/><stop offset="1" stop-color="#FFC46B"/></linearGradient></defs>
<g clip-path="url(#cl)"><rect width="{w}" height="{h}" fill="{c['bg']}"/>{veins}</g>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="23.5" fill="none" stroke="{c['line']}"/>
{body}</svg>"""


# ------------------------------------------------------------------ datos de GitHub
def gh_get(path, token):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={
        "Accept": "application/vnd.github+json", "User-Agent": "project-cards"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_repo(repo, token):
    info = gh_get(f"repos/{repo}", token)
    langs = gh_get(f"repos/{repo}/languages", token)
    return dict(description=info.get("description") or "", homepage=info.get("homepage") or "",
                html_url=info["html_url"], stars=info.get("stargazers_count", 0),
                pushed_at=info.get("pushed_at"), languages=langs)


def lang_split(langs, top):
    total = sum(langs.values()) or 1
    items = sorted(langs.items(), key=lambda kv: -kv[1])
    out = [(k, v / total * 100) for k, v in items[:top]]
    rest = 100 - sum(p for _, p in out)
    if rest >= 0.5:
        out.append(("Other", rest))
    return out


def updated(pushed_at):
    if not pushed_at:
        return ""
    d = dt.datetime.fromisoformat(pushed_at.replace("Z", "+00:00"))
    return f"updated {MONTHS[d.month-1]} {d.year}"


# ------------------------------------------------------------------ piezas comunes
def status_pill(x, y, code, c, anchor_right=True):
    st = STATUS[code]
    label = f"{code} · {st['tag']}"
    tw = text_width(label, "M", 15) + 30 + (15 if code == 102 else 0)
    x0 = x - tw if anchor_right else x
    dot = ""
    tx = x0 + 15
    if code == 102:
        dot = f'<circle class="pulse" cx="{x0+19}" cy="{y-8}" r="4.5" fill="{st["grad"][1]}"/>'
        tx += 15
    return (f'<rect x="{x0}" y="{y-24}" width="{tw}" height="32" rx="16" fill="none" stroke="{st["grad"][1]}" stroke-opacity=".7"/>'
            f'{dot}<text x="{tx}" y="{y-3}" font-family="M" font-size="15" fill="{c["ink"]}">{esc(label)}</text>')


def status_bar(code, h, gid):
    a, b, cc = STATUS[code]["grad"]
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{cc}"/>'
            f'<stop offset=".5" stop-color="{b}"/><stop offset="1" stop-color="{a}"/></linearGradient>'
            f'<rect class="barv" x="0" y="0" width="6" height="{h}" fill="url(#{gid})" clip-path="url(#cl)"/>')


def lang_bar(x, y, w, split, delay):
    out, cx = [], x
    for i, (name, pct) in enumerate(split):
        sw = w * pct / 100
        out.append(f'<rect x="{cx:.1f}" y="{y}" width="{max(sw-2,1):.1f}" height="8" rx="4" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
        cx += sw
    return f'<g class="grow" style="animation-delay:{delay}s">{"".join(out)}</g>'


# ------------------------------------------------------------------ tarjetas
def fit_labels(langs, room, size=15):
    """Texto de lenguajes que cabe en `room` px: junta en Other lo que redondea a 0 % o no cabe."""
    for top in range(3, -1, -1):
        parts = [(n, pct) for n, pct in lang_split(langs, top)]
        main = [(n, pct) for n, pct in parts if n != "Other" and round(pct) >= 1]
        other = 100 - sum(pct for _, pct in main)
        items = [f"{n} {pct:.0f}%" for n, pct in main] + ([f"Other {other:.0f}%"] if round(other) >= 1 else [])
        txt = " \u00b7 ".join(items)
        if text_width(txt, "M", size) <= room or top == 0:
            return txt


def card_small(p, d, c):
    w, h = 640, 340
    code = p["status"]
    split = lang_split(d["languages"], 3)
    desc = wrap(p.get("description") or d["description"], "R", 20, 560, 2)
    part = wrap("My part: " + p["my_part"], "R", 19, 560, 2)
    b = [status_bar(code, h, f"sb{p['slug']}"),
         f'<g class="in"><text x="40" y="50" font-family="M" font-size="16" fill="{c["muted"]}">/projects/{esc(p["slug"])}</text>',
         status_pill(w - 32, 52, code, c), "</g>",
         f'<text class="in" style="animation-delay:.12s" x="40" y="104" font-family="B" font-size="40" letter-spacing="-1.5" fill="{c["ink"]}">{esc(p["name"])}</text>',
         '<g class="in" style="animation-delay:.24s">']
    b += [f'<text x="40" y="{142+i*27}" font-family="R" font-size="20" fill="{c["ink"]}">{esc(t)}</text>' for i, t in enumerate(desc)]
    b.append('</g><g class="in" style="animation-delay:.36s">')
    yp = 142 + len(desc) * 27 + 10
    for i, t in enumerate(part):
        if i == 0 and t.startswith("My part:"):
            b.append(f'<text x="40" y="{yp}" font-family="R" font-size="19" fill="{c["muted"]}"><tspan font-family="S" fill="{c["ink"]}">My part:</tspan>{esc(t[8:])}</text>')
        else:
            b.append(f'<text x="40" y="{yp+i*26}" font-family="R" font-size="19" fill="{c["muted"]}">{esc(t)}</text>')
    b.append("</g>")
    b.append(lang_bar(40, h - 70, w - 80, split, 0.5))
    meta = " \u00b7 ".join(x for x in [updated(d["pushed_at"]), f'\u2605 {d["stars"]}' if d["stars"] else ""] if x)
    room = (w - 40) - text_width(meta, "M", 15) - 40 - 28
    labels = fit_labels(d["languages"], room)
    b.append(f'<g class="in" style="animation-delay:.6s"><text x="40" y="{h-34}" font-family="M" font-size="15" fill="{c["blue"]}">{esc(labels)}</text>'
             f'<text x="{w-40}" y="{h-34}" text-anchor="end" font-family="M" font-size="15" fill="{c["muted"]}">{esc(meta)}</text></g>')
    label = f'{p["name"]} \u2014 {STATUS[code]["detail"]}. {p.get("description") or d["description"]} My part: {p["my_part"]}'
    return svg_doc(w, h, "".join(b), label, c, seed=zlib.crc32(p["slug"].encode()) % 1000)


def card_featured(p, d, c):
    w, h = 1280, 340
    code = p["status"]
    st = STATUS[code]
    split = lang_split(d["languages"], 3)
    rx = 850                      # columna derecha; el separador va en rx-36
    maxw = rx - 36 - 52 - 32      # ancho del texto izquierdo sin tocar el separador
    desc = wrap(p.get("description") or d["description"], "R", 22, maxw, 2)
    # se envuelve CON el prefijo (y un margen porque "My part:" va en semibold)
    part = wrap("My part: " + p["my_part"], "R", 20, maxw - 10, 3)
    ink_code = st["grad"][1] if c["bg"] == "#121418" else CODE_INK_LIGHT[code]
    b = [status_bar(code, h, f"sb{p['slug']}"),
         f'<g class="in"><text x="52" y="54" font-family="M" font-size="16" fill="{c["fire"]}">\u2605 FEATURED</text>'
         f'<text x="186" y="54" font-family="M" font-size="16" fill="{c["muted"]}">/projects/{esc(p["slug"])}</text></g>',
         f'<text class="in" style="animation-delay:.12s" x="50" y="114" font-family="B" font-size="52" letter-spacing="-2" fill="{c["ink"]}">{esc(p["name"])}</text>',
         '<g class="in" style="animation-delay:.24s">']
    b += [f'<text x="52" y="{156+i*30}" font-family="R" font-size="22" fill="{c["ink"]}">{esc(t)}</text>' for i, t in enumerate(desc)]
    yp = 156 + len(desc) * 30 + 14
    b.append(f'</g><g class="in" style="animation-delay:.36s">')
    for i, t in enumerate(part):
        if i == 0 and t.startswith("My part:"):
            pre, t = f'<tspan font-family="S" fill="{c["ink"]}">My part:</tspan>', t[8:]
        else:
            pre = ""
        b.append(f'<text x="52" y="{yp+i*27}" font-family="R" font-size="20" fill="{c["muted"]}">{pre}{esc(t)}</text>')
    b.append("</g>")
    b.append(f'<line x1="{rx-36}" y1="40" x2="{rx-36}" y2="{h-40}" stroke="{c["line"]}"/>')
    dot = f'<circle class="pulse" cx="{rx+text_width(str(code), "B", 54)+6}" cy="{72}" r="6" fill="{st["grad"][1]}"/>' if code == 102 else ""
    tx = rx + (8 if code == 102 else 0)
    cw = text_width(str(code), "B", 54)
    b.append(f'<g class="in" style="animation-delay:.2s"><text x="{rx}" y="54" font-family="M" font-size="14" letter-spacing="2" fill="{c["muted"]}">HTTP STATUS</text>'
             f'<text x="{rx-2}" y="114" font-family="B" font-size="54" letter-spacing="-1" fill="{ink_code}">{code}</text>{dot}'
             f'<text x="{tx+cw+16}" y="104" font-family="S" font-size="26" fill="{c["ink"]}">{esc(st["human"])}</text>'
             f'<text x="{rx}" y="142" font-family="M" font-size="14" fill="{c["muted"]}">{esc(st["word"])} \u00b7 {esc(st["meaning"])}</text></g>')
    b.append(lang_bar(rx, 166, w - rx - 52, split, 0.5))
    for i, (n, pct) in enumerate(split):
        y = 204 + i * 26
        b.append(f'<g class="in" style="animation-delay:{.6+i*.08:.2f}s"><circle cx="{rx+6}" cy="{y-5}" r="5.5" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>'
                 f'<text x="{rx+20}" y="{y}" font-family="M" font-size="16" fill="{c["ink"]}">{esc(n)}</text>'
                 f'<text x="{w-52}" y="{y}" text-anchor="end" font-family="M" font-size="16" fill="{c["muted"]}">{pct:.1f}%</text></g>')
    meta = " \u00b7 ".join(x for x in [updated(d["pushed_at"]), f'\u2605 {d["stars"]}' if d["stars"] else ""] if x)
    b.append(f'<text class="in" style="animation-delay:.8s" x="{rx}" y="{h-22}" font-family="M" font-size="15" fill="{c["muted"]}">{esc(meta)}</text>')
    label = f'Featured project: {p["name"]} \u2014 {st["detail"]}. {p.get("description") or d["description"]} My part: {p["my_part"]}'
    return svg_doc(w, h, "".join(b), label, c, seed=zlib.crc32(p["slug"].encode()) % 1000)


def card_section(n, c, cfg):
    import cards_meta as M
    w, h = 1280, 150
    req = cfg.get("request", {})
    method, path = req.get("method", "GET"), req.get("path", "/api/v1/alejandro/projects")
    title = cfg["meta"]["title"]
    b = [f'<text x="64" y="56" font-family="M" font-size="14" letter-spacing="3" fill="{c["fire"]}">{esc(M.kicker("projects"))}</text>',
         f'<text x="64" y="100" font-family="B" font-size="40" letter-spacing="-1.5" fill="{c["ink"]}">{esc(title)}</text>',
         f'<text class="in" x="{w-64}" y="100" text-anchor="end" font-family="M" font-size="18"><tspan fill="{c["fire"]}">{esc(method)}</tspan>'
         f'<tspan fill="{c["ink"]}"> {esc(path)}</tspan><tspan fill="{c["muted"]}">  \u2192  </tspan>'
         f'<tspan fill="{c["blue"]}">200 OK \u00b7 {n} item{"s" if n != 1 else ""}</tspan></text>']
    return svg_doc(w, h, "".join(b), f"{title} \u2014 {n} items", c, seed=21)


# ------------------------------------------------------------------ README
def picture(path_dark, path_light, alt, width, href):
    pic = (f'<picture><source media="(prefers-color-scheme: light)" srcset="{path_light}">'
           f'<img src="{path_dark}" alt="{esc(alt)}" width="{width}"></picture>')
    return f'<a href="{href}">{pic}</a>' if href else pic


def readme_block(cfg, entries, outdir_rel):
    lines = ["<!-- PROJECTS:START -->", '<p align="center">',
             picture(f"{outdir_rel}/projects-dark.svg", f"{outdir_rel}/projects-light.svg", "Projects", "100%", None),
             "</p>"]
    featured = [e for e in entries if cfg.get("layout") == "featured" and e[0].get("featured")]
    rest = [e for e in entries if e not in featured]
    for p, d in featured[:1]:
        lines += ['<p align="center">', picture(f"{outdir_rel}/{p['slug']}-featured-dark.svg", f"{outdir_rel}/{p['slug']}-featured-light.svg",
                                                f"{p['name']}: {p.get('description') or d['description']}", "100%", d["html_url"]), "</p>"]
    if rest:
        lines.append('<p align="center">')
        lines.append(" ".join(picture(f"{outdir_rel}/{p['slug']}-dark.svg", f"{outdir_rel}/{p['slug']}-light.svg",
                                      f"{p['name']}: {p.get('description') or d['description']}", "49%", d["html_url"]) for p, d in rest))
        lines.append("</p>")
    lines.append("<!-- PROJECTS:END -->")
    return "\n".join(lines)


def update_readme(path, block):
    if not os.path.exists(path):
        print(f"no existe {path}; no lo toco")
        return
    s = open(path, encoding="utf-8").read()
    pat = re.compile(r"<!-- PROJECTS:START -->.*?<!-- PROJECTS:END -->", re.S)
    if not pat.search(s):
        print("README sin marcadores <!-- PROJECTS:START --> / <!-- PROJECTS:END -->; no lo toco")
        return
    open(path, "w", encoding="utf-8").write(pat.sub(lambda _: block, s))
    print("README actualizado")


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(ROOT, "config", "projects.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "assets", "projects"))
    ap.add_argument("--offline", help="JSON con los datos ya guardados (no usa la red)")
    ap.add_argument("--save-cache", help="guarda los datos traídos de GitHub en este JSON")
    a = ap.parse_args()

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import cards_meta as M
    cfg = json.load(open(a.config, encoding="utf-8"))
    cfg["meta"] = M.load("projects")["meta"]
    ensure_fonts()
    # STATS_TOKEN (token personal) ve repos privados y de otras cuentas donde eres colaborador;
    # GITHUB_TOKEN solo ve repos públicos y este mismo repo.
    token = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    cache = json.load(open(a.offline, encoding="utf-8")) if a.offline else {}
    entries = []
    for p in cfg["projects"]:
        p.setdefault("slug", p["repo"].split("/")[1].lower())
        p.setdefault("name", p["repo"].split("/")[1])
        if p["status"] not in STATUS:
            sys.exit(f"{p['name']}: status debe ser uno de {list(STATUS)}")
        try:
            d = cache[p["repo"]] if a.offline else fetch_repo(p["repo"], token)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                sys.exit(f"No encuentro el repo '{p['repo']}' (404). O el nombre está mal escrito "
                         "(revisa mayúsculas y guiones), o es privado y el token no tiene acceso: "
                         "agrega el secreto STATS_TOKEN y asegúrate de ser colaborador de ese repo.")
            raise
        cache[p["repo"]] = d
        entries.append((p, d))
    if a.save_cache:
        json.dump(cache, open(a.save_cache, "w", encoding="utf-8"), indent=2)

    os.makedirs(a.out, exist_ok=True)
    for theme, c in THEMES.items():
        open(os.path.join(a.out, f"projects-{theme}.svg"), "w", encoding="utf-8").write(card_section(len(entries), c, cfg))
        for p, d in entries:
            if cfg.get("layout") == "featured" and p.get("featured"):
                open(os.path.join(a.out, f"{p['slug']}-featured-{theme}.svg"), "w", encoding="utf-8").write(card_featured(p, d, c))
            else:
                open(os.path.join(a.out, f"{p['slug']}-{theme}.svg"), "w", encoding="utf-8").write(card_small(p, d, c))
    print(f"{len(entries)} proyectos → {a.out}")
    block = readme_block(cfg, entries, M.rel(a.out)).splitlines()
    M.write_fragment(a.out, "\n".join(l for l in block if "PROJECTS:" not in l))


if __name__ == "__main__":
    main()
