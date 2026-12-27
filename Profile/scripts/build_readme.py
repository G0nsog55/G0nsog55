#!/usr/bin/env python3
"""
Arma el README a partir de los trozos (readme.html) que deja cada tarjeta, en el orden de
"meta.order" de los JSON de Profile/config. Las tarjetas con "enabled": false no aparecen.

Uso:
    python Profile/scripts/build_readme.py               # solo reordena el README
    python Profile/scripts/build_readme.py --generate    # regenera TODAS las tarjetas y luego arma el README

El README debe tener estos dos comentarios; todo lo que hay entre ellos se reemplaza:
    <!-- CARDS:START -->
    <!-- CARDS:END -->
Lo que escribas por fuera de ellos (arriba o abajo) se respeta.
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cards_meta as M  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def generate(names):
    """Corre el generador de cada tarjeta. Si uno falla, sigue con los demás y lo reporta al final."""
    failed = []
    for name in names:
        script = M.GENERATOR.get(name)
        if not script:
            continue
        print(f"\n=== {name} ({script}) ===", flush=True)
        r = subprocess.run([sys.executable, os.path.join(HERE, script)])
        if r.returncode != 0:
            failed.append(name)
    return failed


def assemble(readme):
    blocks = []
    for name, cfg in M.all_configs():
        if not cfg["meta"]["enabled"]:
            print(f"- {name}: desactivada")
            continue
        folder = M.ASSET_DIR.get(name)
        if not folder:
            print(f"- {name}: no sé qué tarjeta es (agrégala a ASSET_DIR en cards_meta.py); la salto")
            continue
        frag = os.path.join(M.ASSETS, folder, M.FRAGMENT)
        if not os.path.exists(frag):
            print(f"- {name}: todavía no tiene {M.rel(frag)}; corre su generador. La salto")
            continue
        html = open(frag, encoding="utf-8").read().strip()
        blocks.append(f"<!-- card: {name} -->\n{html}")
        print(f"- {name}: orden {cfg['meta']['order']}")
    block = "<!-- CARDS:START -->\n" + "\n\n".join(blocks) + "\n<!-- CARDS:END -->"

    s = open(readme, encoding="utf-8").read()
    pat = re.compile(r"<!-- CARDS:START -->.*?<!-- CARDS:END -->", re.S)
    if not pat.search(s):
        sys.exit(f"{readme} no tiene <!-- CARDS:START --> y <!-- CARDS:END -->. Agrégalos donde quieras las tarjetas.")
    new = pat.sub(lambda _: block, s)
    if new != s:
        open(readme, "w", encoding="utf-8").write(new)
        print("README actualizado")
    else:
        print("README sin cambios")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--readme", default=os.path.join(M.REPO, "README.md"))
    ap.add_argument("--generate", action="store_true", help="regenera todas las tarjetas antes de armar el README")
    ap.add_argument("--only", nargs="*", help="con --generate: solo estas tarjetas (p. ej. --only activity)")
    a = ap.parse_args()

    failed = []
    if a.generate:
        names = a.only or [n for n, c in M.all_configs() if c["meta"]["enabled"]]
        failed = generate(names)
    print("\n=== README ===")
    assemble(a.readme)
    if failed:
        sys.exit(f"\nFallaron: {', '.join(failed)}. El resto se actualizó; revisa el error de arriba.")


if __name__ == "__main__":
    main()
