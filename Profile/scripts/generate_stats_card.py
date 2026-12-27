#!/usr/bin/env python3
"""
Genera la tarjeta SVG de actividad (oscuro y claro) con datos de la API GraphQL de GitHub.

Uso:
    python scripts/generate_stats_card.py --readme README.md
    python scripts/generate_stats_card.py --user G0nsog55 --save-cache stats-cache.json
    python scripts/generate_stats_card.py --offline stats-cache.json   (sin red)

Token: usa STATS_TOKEN si existe; si no, GITHUB_TOKEN.
    Con GITHUB_TOKEN solo se ve la actividad pública. Si tu perfil muestra más
    contribuciones que la tarjeta, crea un token personal y guárdalo como secreto
    STATS_TOKEN (ver la guía que acompaña este script).

Escribe:
    assets/stats/stats-dark.svg y stats-light.svg
    README.md (si tiene <!-- STATS:START --> y <!-- STATS:END -->)
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_project_cards import (ROOT, THEMES, MONTHS, ensure_fonts, esc,  # noqa: E402
                                    svg_doc, picture)

W = 1280
SEP = "  \u00b7  "
HEAT = {"dark": ["#1C1F25", "#4A1714", "#9E1F1A", "#F2782F", "#FFC46B"],
        "light": ["#E8EAEE", "#F8DEDA", "#F0A27C", "#F2782F", "#9E1F1A"]}
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
      commitContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
      pullRequestContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
      issueContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
      pullRequestReviewContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
    }
  }
}"""


# ------------------------------------------------------------------ datos
def fetch(login):
    token = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("Falta STATS_TOKEN o GITHUB_TOKEN")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)
    if res.get("errors"):
        sys.exit(f"Error de la API: {res['errors']}")
    return res["data"]["user"]["contributionsCollection"]


def summarize(cc):
    """Pasa la respuesta cruda a lo que dibuja la tarjeta."""
    cal = cc["contributionCalendar"]
    weeks = [[(d["date"], d["contributionCount"], LEVEL.get(d["contributionLevel"], 0))
              for d in w["contributionDays"]] for w in cal["weeks"]]
    repos = set()
    for k in ("commit", "pullRequest", "issue", "pullRequestReview"):
        for item in cc[f"{k}ContributionsByRepository"]:
            repos.add(item["repository"]["nameWithOwner"])
    mix = [("Commits", cc["totalCommitContributions"]), ("PRs", cc["totalPullRequestContributions"]),
           ("Issues", cc["totalIssueContributions"]), ("Reviews", cc["totalPullRequestReviewContributions"])]
    mix = [(n, v) for n, v in mix if v > 0]
    days = [d for w in weeks for d in w]
    today = dt.date.fromisoformat(days[-1][0])
    recent = [d for d in days if (today - dt.date.fromisoformat(d[0])).days < 30]
    active = sum(1 for d in recent if d[1] > 0)
    last = next((d[0] for d in reversed(days) if d[1] > 0), None)
    return {"total": cal["totalContributions"], "repos": len(repos), "mix": mix,
            "active30": active, "last": last, "weeks": weeks}


# ------------------------------------------------------------------ dibujo
def card(s, theme, c, kicker, title):
    heat = HEAT[theme]
    b = [f'<text x="64" y="56" font-family="M" font-size="14" letter-spacing="3" fill="{c["fire"]}">{esc(kicker)}</text>',
         f'<text x="64" y="100" font-family="B" font-size="40" letter-spacing="-1.5" fill="{c["ink"]}">{esc(title)}</text>']

    # --- columna izquierda
    b.append(f'<g class="in" style="animation-delay:.15s"><text x="64" y="178" font-family="B" font-size="64" letter-spacing="-2" fill="url(#fire)">{s["total"]:,}</text>'
             f'<text x="64" y="204" font-family="M" font-size="14" fill="{c["muted"]}">contributions \u00b7 last 12 months</text></g>')
    if s["repos"]:
        word = "repository" if s["repos"] == 1 else "repositories"
        b.append(f'<g class="in" style="animation-delay:.3s"><text x="64" y="252" font-family="S" font-size="26" fill="{c["ink"]}">{s["repos"]}'
                 f'<tspan font-family="R" font-size="18" fill="{c["muted"]}"> {word} contributed to</tspan></text></g>')
    tot = sum(v for _, v in s["mix"])
    if tot:
        x, bw, y = 64.0, 300.0, 280
        cols = [c["fire"], "#FFC46B", c["blue"], "#AEB4BE"]
        parts, labels = [], []
        for (name, v), col in zip(s["mix"], cols):
            ww = bw * v / tot
            parts.append(f'<rect class="growx" x="{x:.1f}" y="{y}" width="{max(ww - 3, 2):.1f}" height="8" rx="4" fill="{col}"/>')
            labels.append(f"{name} {round(v / tot * 100)}%")
            x += ww
        b.append(f'<g class="in" style="animation-delay:.45s">{"".join(parts)}'
                 f'<text x="64" y="306" font-family="M" font-size="13" fill="{c["muted"]}">{esc(SEP.join(labels))}</text></g>')

    # --- mapa de calor
    weeks = s["weeks"]
    gx, gy = 452, 150
    n = len(weeks)
    pitch = (W - 64 - gx) / n
    cell = pitch - 3.2
    panel = c["surf"] if theme == "light" else c["bg"]
    b.append(f'<rect x="{gx-62}" y="{gy-40}" width="{W-64-gx+78:.1f}" height="{7*pitch+86:.1f}" rx="16" fill="{panel}" stroke="{c["line"]}"/>')
    for r, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        b.append(f'<text x="{gx-10}" y="{gy + r*pitch + cell - 2:.1f}" text-anchor="end" font-family="M" font-size="11" fill="{c["muted"]}">{lab}</text>')
    seen, last_cell = None, None
    for i, days in enumerate(weeks):
        x = gx + i * pitch
        first = dt.date.fromisoformat(days[0][0])
        if first.month != seen and first.day <= 7 and i < n - 2:
            b.append(f'<text x="{x:.1f}" y="{gy-12}" font-family="M" font-size="11" fill="{c["muted"]}">{MONTHS[first.month-1]}</text>')
            seen = first.month
        g = [f'<g class="col" style="animation-delay:{0.25 + i*0.018:.3f}s">']
        for date, _, lv in days:
            r = (dt.date.fromisoformat(date).weekday() + 1) % 7      # domingo arriba, como GitHub
            g.append(f'<rect x="{x:.1f}" y="{gy + r*pitch:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2.6" fill="{heat[lv]}"/>')
            last_cell = (x, gy + r * pitch)
        g.append("</g>")
        b.append("".join(g))
    if last_cell:
        b.append(f'<rect class="today" x="{last_cell[0]-2:.1f}" y="{last_cell[1]-2:.1f}" width="{cell+4:.1f}" height="{cell+4:.1f}" rx="4" fill="none" stroke="{c["fire"]}" stroke-width="1.5"/>')

    ly = gy + 7 * pitch + 22
    lx = W - 64 - 5 * (cell + 4) - 40
    b.append(f'<text x="{lx-8:.1f}" y="{ly+cell-2:.1f}" text-anchor="end" font-family="M" font-size="11" fill="{c["muted"]}">Less</text>')
    for k in range(5):
        b.append(f'<rect x="{lx + k*(cell+4):.1f}" y="{ly:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2.6" fill="{heat[k]}"/>')
    b.append(f'<text x="{lx + 5*(cell+4) + 4:.1f}" y="{ly+cell-2:.1f}" font-family="M" font-size="11" fill="{c["muted"]}">More</text>')
    if s["active30"]:
        note = f'active on {s["active30"]} of the last 30 days'
    elif s["last"]:
        d = dt.date.fromisoformat(s["last"])
        note = f"last contribution: {MONTHS[d.month-1]} {d.day}, {d.year}"
    else:
        note = ""
    b.append(f'<text x="{gx}" y="{ly+cell-2:.1f}" font-family="M" font-size="11" fill="{c["muted"]}">{esc(note)}</text>')
    b.append("""<style>.col{opacity:0;animation:col 18s ease-out infinite}
@keyframes col{0%{opacity:0}2%{opacity:1}93%{opacity:1}97%{opacity:0}100%{opacity:0}}
.today{animation:today 1.8s ease-in-out infinite}@keyframes today{0%,100%{opacity:1}50%{opacity:.25}}
@media (prefers-reduced-motion:reduce){.col{animation:none;opacity:1}.today{animation:none}}</style>""")

    h = int(ly + 56)
    label = f'Activity: {s["total"]} contributions in the last 12 months'
    if s["repos"]:
        label += f' across {s["repos"]} repositories'
    if note:
        label += f"; {note}"
    return svg_doc(W, h, "".join(b), label + ".", c, seed=57), label + "."


# ------------------------------------------------------------------ README
def update_readme(path, block):
    if not os.path.exists(path):
        print(f"no existe {path}; no lo toco")
        return
    s = open(path, encoding="utf-8").read()
    pat = re.compile(r"<!-- STATS:START -->.*?<!-- STATS:END -->", re.S)
    if not pat.search(s):
        print("README sin <!-- STATS:START --> / <!-- STATS:END -->; no lo toco")
        return
    open(path, "w", encoding="utf-8").write(pat.sub(lambda _: block, s))
    print("README actualizado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "G0nsog55"))
    ap.add_argument("--out", default=os.path.join(ROOT, "assets", "stats"))
    ap.add_argument("--readme", default=os.path.join(ROOT, "README.md"))
    ap.add_argument("--kicker", default="05 / ACTIVITY")
    ap.add_argument("--title", default="Activity")
    ap.add_argument("--offline", help="usar un JSON guardado en vez de la API")
    ap.add_argument("--save-cache", help="guardar la respuesta de la API en este JSON")
    a = ap.parse_args()

    if a.offline:
        cc = json.load(open(a.offline, encoding="utf-8"))
    else:
        cc = fetch(a.user)
        if a.save_cache:
            json.dump(cc, open(a.save_cache, "w", encoding="utf-8"))
    s = summarize(cc)
    print(f"{a.user}: {s['total']} contribuciones, {s['repos']} repos, activo {s['active30']}/30 días")
    if cc.get("restrictedContributionsCount"):
        print(f"  (incluye {cc['restrictedContributionsCount']} contribuciones privadas sin detalle)")

    ensure_fonts()
    os.makedirs(a.out, exist_ok=True)
    label = ""
    for theme, c in THEMES.items():
        svg, label = card(s, theme, c, a.kicker, a.title)
        open(os.path.join(a.out, f"stats-{theme}.svg"), "w", encoding="utf-8").write(svg)
        print(f"stats-{theme}.svg")

    rel = os.path.relpath(a.out, os.path.dirname(os.path.abspath(a.readme))).replace(os.sep, "/")
    block = "\n".join(["<!-- STATS:START -->", '<p align="center">',
                       picture(f"{rel}/stats-dark.svg", f"{rel}/stats-light.svg", label, "100%", None),
                       "</p>", "<!-- STATS:END -->"])
    update_readme(a.readme, block)


if __name__ == "__main__":
    main()
