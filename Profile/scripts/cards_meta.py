"""
Utilidades compartidas: leer los JSON de Profile/config, calcular el número de cada sección
y escribir el fragmento de README de cada tarjeta.

Cada JSON de config tiene un bloque "meta":
    "meta": {
        "order": 3,          # posición en el README (de menor a mayor)
        "enabled": true,     # false = no aparece en el README
        "numbered": true,    # true = lleva número "0N / ..." (header y botones: false)
        "title": "Stack",    # título grande de la tarjeta
        "label": "STACK"     # texto del kicker; si falta, se usa el título en mayúsculas
    }
El número (01, 02...) NO se escribe a mano: sale del orden entre las secciones numeradas activas.
"""
import json
import os

PROFILE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../Profile
REPO = os.path.dirname(PROFILE)                                          # raíz del repo
CONFIG_DIR = os.path.join(PROFILE, "config")
ASSETS = os.path.join(PROFILE, "assets")
FRAGMENT = "readme.html"   # cada tarjeta deja aquí su trozo de README

DEFAULT_META = {"order": 50, "enabled": True, "numbered": True}


def load(name):
    """Lee Profile/config/<name>.json y completa el meta con valores por defecto."""
    path = os.path.join(CONFIG_DIR, f"{name}.json")
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    meta = {**DEFAULT_META, **cfg.get("meta", {})}
    meta.setdefault("title", name.replace("-", " ").title())
    meta.setdefault("label", meta["title"].upper())
    cfg["meta"] = meta
    return cfg


def all_configs():
    """[(name, cfg)] de todos los JSON de config, ordenados por meta.order."""
    out = []
    for f in sorted(os.listdir(CONFIG_DIR)):
        if f.endswith(".json"):
            name = f[:-5]
            out.append((name, load(name)))
    return sorted(out, key=lambda x: (x[1]["meta"]["order"], x[0]))


def kicker(name):
    """'03 / STACK' según el lugar de la sección entre las numeradas y activas."""
    numbered = [n for n, c in all_configs() if c["meta"]["enabled"] and c["meta"]["numbered"]]
    cfg = load(name)
    if name not in numbered:
        return cfg["meta"]["label"]
    return f"{numbered.index(name) + 1:02d} / {cfg['meta']['label']}"


def rel(path):
    """Ruta relativa a la raíz del repo (la que usa el README)."""
    return os.path.relpath(path, REPO).replace(os.sep, "/")


def picture(dark, light, alt, width="100%", href=None):
    esc = lambda s: s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    img = (f'<picture><source media="(prefers-color-scheme: light)" srcset="{rel(light)}">'
           f'<img src="{rel(dark)}" alt="{esc(alt)}" width="{width}"></picture>')
    return f'<a href="{href}">{img}</a>' if href else img


def write_fragment(outdir, html):
    """Guarda el trozo de README de esta tarjeta; build_readme.py los junta en orden."""
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, FRAGMENT), "w", encoding="utf-8") as fh:
        fh.write(html.strip() + "\n")


# carpeta de assets de cada config (donde su generador deja los SVG y el readme.html)
ASSET_DIR = {"header": "header", "about": "about", "projects": "projects", "stack": "stack",
             "activity": "stats", "how-i-work": "how-i-work", "links": "links"}
# script que genera cada config
GENERATOR = {"header": "generate_header_card.py", "about": "generate_about_card.py",
             "projects": "generate_project_cards.py", "stack": "generate_stack_card.py",
             "activity": "generate_stats_card.py", "how-i-work": "generate_work_card.py",
             "links": "generate_links.py"}
