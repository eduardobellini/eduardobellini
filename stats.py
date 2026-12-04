"""Gera stats.svg e langs.svg no tema do perfil (roda no GitHub Actions)."""
import json
import os
import urllib.request

USER = os.environ.get("GH_USER", "eduardobellini")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

NAVY0, NAVY1, LINE = "#0b1026", "#16254f", "#2e3f66"
CORAL, AMBER, CREAM, MUTED = "#ff7a59", "#ffb347", "#fff5e6", "#8fb3c9"
MONO = "font-family=\"'Courier New', Consolas, 'Liberation Mono', monospace\""
SANS = "font-family=\"'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif\""
LANG_COLORS = [CORAL, AMBER, "#4fb3bf", "#e9944e", "#8fb3c9", "#c98a3a"]


def api(url, data=None):
    headers = {"User-Agent": "profile-stats", "Accept": "application/vnd.github+json"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def collect():
    user = api(f"https://api.github.com/users/{USER}")
    repos, page = [], 1
    while True:
        batch = api(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&type=owner")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r.get("fork")]
    stars = sum(r["stargazers_count"] for r in own)
    langs = {}
    for r in own:
        try:
            for k, v in api(r["languages_url"]).items():
                langs[k] = langs.get(k, 0) + v
        except Exception:
            pass
    contrib = None
    if TOKEN:
        try:
            q = {"query": "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions} totalCommitContributions totalPullRequestContributions}}}",
                 "variables": {"l": USER}}
            cc = api("https://api.github.com/graphql", q)["data"]["user"]["contributionsCollection"]
            contrib = {"total": cc["contributionCalendar"]["totalContributions"],
                       "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"]}
        except Exception:
            contrib = None
    return {"repos": len(own), "stars": stars, "followers": user.get("followers", 0),
            "langs": langs, "contrib": contrib}


def frame(w, h):
    out = [f'<rect width="{w}" height="{h}" fill="{NAVY0}"/>']
    for (x, y, ww, hh) in [(8, 0, w - 16, 4), (8, h - 4, w - 16, 4), (0, 8, 4, h - 16), (w - 4, 8, 4, h - 16),
                           (4, 4, 4, 4), (w - 8, 4, 4, 4), (4, h - 8, 4, 4), (w - 8, h - 8, 4, 4)]:
        out.append(f'<rect x="{x}" y="{y}" width="{ww}" height="{hh}" fill="{CORAL}"/>')
    return "".join(out)


def header(w, title):
    return (f'<rect x="24" y="22" width="{len(title) * 9 + 20}" height="24" fill="{NAVY0}" stroke="{AMBER}" stroke-width="2"/>'
            f'<text x="34" y="39" {MONO} font-size="13" font-weight="700" fill="{AMBER}">{title}</text>'
            f'<rect x="24" y="58" width="{w - 48}" height="2" fill="{LINE}"/>')


def stats_svg(d):
    w, h = 460, 200
    rows = [("Repositórios", d["repos"]), ("Estrelas", d["stars"]), ("Seguidores", d["followers"])]
    if d["contrib"]:
        rows = [("Contribuições (12 meses)", d["contrib"]["total"]), ("Commits (12 meses)", d["contrib"]["commits"])] + rows
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" shape-rendering="crispEdges">',
             frame(w, h), header(w, "GITHUB / STATS")]
    y = 84
    step = (h - 96) / len(rows)
    for i, (label, val) in enumerate(rows):
        yy = y + i * step
        parts.append(f'<rect x="30" y="{yy - 9}" width="8" height="8" fill="{CORAL if i % 2 == 0 else AMBER}"/>')
        parts.append(f'<text x="48" y="{yy}" {SANS} font-size="14" fill="{MUTED}">{label}</text>')
        parts.append(f'<text x="{w - 30}" y="{yy}" text-anchor="end" {MONO} font-size="15" font-weight="700" fill="{CREAM}">{val}</text>')
    parts.append("</svg>")
    return "".join(parts)


def langs_svg(d):
    w, h = 460, 200
    items = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    total = sum(v for _, v in items) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" shape-rendering="crispEdges">',
             frame(w, h), header(w, "TOP / LINGUAGENS")]
    # barra segmentada
    x, bw = 30, w - 60
    for i, (name, v) in enumerate(items):
        seg = bw * v / total
        parts.append(f'<rect x="{x:.1f}" y="76" width="{max(seg, 2):.1f}" height="12" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
        x += seg
    for i, (name, v) in enumerate(items):
        col, row = i % 2, i // 2
        xx, yy = 30 + col * 210, 120 + row * 26
        pct = 100 * v / total
        parts.append(f'<rect x="{xx}" y="{yy - 10}" width="10" height="10" fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
        parts.append(f'<text x="{xx + 18}" y="{yy}" {SANS} font-size="14" fill="{CREAM}">{name}</text>')
        parts.append(f'<text x="{xx + 190}" y="{yy}" text-anchor="end" {MONO} font-size="13" fill="{MUTED}">{pct:.1f}%</text>')
    parts.append("</svg>")
    return "".join(parts)


if __name__ == "__main__":
    data = collect()
    with open("stats.svg", "w", encoding="utf-8") as f:
        f.write(stats_svg(data))
    with open("langs.svg", "w", encoding="utf-8") as f:
        f.write(langs_svg(data))
    print(json.dumps({k: v for k, v in data.items() if k != "langs"}))
