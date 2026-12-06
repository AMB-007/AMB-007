#!/usr/bin/env python3
"""Generate the five profile-card SVGs (green terminal theme) from live GitHub data.

Outputs (in ./assets):  hero.svg  terminal.svg  projects.svg  stack.svg  activity.svg
Needs: Python 3.9+, Pillow.  Optional: GH_TOKEN (lets it read pinned repos + contribution calendar).
"""
import base64, datetime as dt, html, io, json, math, os, random, sys, urllib.request
from pathlib import Path

USER = os.environ.get("GH_USER", "AMB-007")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
OUT = Path(os.environ.get("OUT_DIR", "assets"))
STATUS = os.environ.get("PROFILE_STATUS", "Building | Learning | Shipping")
AVATAR_FALLBACK = Path(__file__).with_name("avatar.png")

MONO = "'JetBrains Mono','Fira Code','Cascadia Code',Consolas,'DejaVu Sans Mono',monospace"
UI = "'Segoe UI','Inter',system-ui,-apple-system,'Helvetica Neue',Arial,sans-serif"
GREEN, NAME_GREEN, MINT, MUTED = "#2bff6a", "#22e05a", "#8fe3ae", "#5fa77d"
LANG_COLORS = {
    "Jupyter Notebook": "#DA5B0B", "Python": "#3572A5", "JavaScript": "#f1e05a",
    "HTML": "#e34c26", "CSS": "#8a4fd0", "C": "#8a8a8a", "PowerShell": "#2a5aa8",
    "Batchfile": "#C1F12E", "TypeScript": "#3178c6", "Java": "#b07219",
    "SQL": "#e38c00", "Shell": "#89e051",
}
esc = html.escape


# --------------------------------------------------------------------------- data
def http(url, body=None, binary=False):
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "profile-cards"})
    if TOKEN and url.startswith("https://api.github.com"):
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return raw if binary else json.loads(raw)


GQL = """query($login:String!){user(login:$login){
 pinnedItems(first:6,types:REPOSITORY){nodes{... on Repository{name description stargazerCount pushedAt
  languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount}}}}}}"""


def load():
    u = http(f"https://api.github.com/users/{USER}")
    d = dict(login=u["login"], name=u.get("name") or u["login"], bio=(u.get("bio") or "").strip(),
             followers=u["followers"], repo_count=u["public_repos"], avatar_url=u["avatar_url"])
    repos = http(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&sort=pushed")
    d["stars"] = sum(r["stargazers_count"] for r in repos)

    totals, per_repo = {}, {}
    for r in repos:
        if r["fork"]:
            continue
        try:
            langs = http(r["languages_url"])
        except Exception:
            langs = {}
        per_repo[r["name"]] = langs
        for k, v in langs.items():
            totals[k] = totals.get(k, 0) + v
    all_bytes = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:5]
    d["langs"] = [(k, max(1, round(v * 100 / all_bytes))) for k, v in top]

    projects, cal = [], None
    try:
        g = http("https://api.github.com/graphql",
                 body=json.dumps({"query": GQL, "variables": {"login": USER}}).encode())["data"]["user"]
        for n in g["pinnedItems"]["nodes"][:4]:
            projects.append(dict(
                name=n["name"], desc=n["description"] or "", stars=n["stargazerCount"], pushed=n["pushedAt"],
                langs=[(e["node"]["name"], e["size"], e["node"]["color"]) for e in n["languages"]["edges"]]))
        cal = g["contributionsCollection"]["contributionCalendar"]
    except Exception as e:  # no token / offline: fall back to REST data
        print(f"[info] GraphQL unavailable ({e}); using REST fallback", file=sys.stderr)

    if len(projects) < 4:
        have = {p["name"] for p in projects}
        for r in sorted(repos, key=lambda r: (r["stargazers_count"], r["pushed_at"]), reverse=True):
            if r["fork"] or r["name"] in have or len(projects) >= 4:
                continue
            projects.append(dict(name=r["name"], desc=r["description"] or "", stars=r["stargazers_count"],
                                 pushed=r["pushed_at"],
                                 langs=[(k, v, None) for k, v in per_repo.get(r["name"], {}).items()]))
    d["projects"] = projects

    if cal:
        weeks = [[(x["date"], x["contributionCount"]) for x in w["contributionDays"]] for w in cal["weeks"]]
        d["total"] = cal["totalContributions"]
    else:
        print("[warn] contribution calendar unavailable (set GH_TOKEN) - drawing placeholder grid", file=sys.stderr)
        rnd = random.Random(7)
        start = dt.date.today() - dt.timedelta(days=371)
        start -= dt.timedelta(days=(start.weekday() + 1) % 7)
        weeks, day = [], start
        for _ in range(53):
            wk = []
            for _ in range(7):
                if day <= dt.date.today():
                    wk.append((day.isoformat(), rnd.choice([0, 0, 0, 1, 2, 3, 5, 8]) if rnd.random() < .5 else 0))
                day += dt.timedelta(days=1)
            weeks.append(wk)
        d["total"] = sum(c for w in weeks for _, c in w)
    d["weeks"] = weeks
    d["active"] = sum(1 for w in weeks for _, c in w if c > 0)

    try:
        av = http(d["avatar_url"] + "&s=200", binary=True)
    except Exception as e:
        print(f"[info] avatar download failed ({e}); using avatar.png", file=sys.stderr)
        av = AVATAR_FALLBACK.read_bytes()
    d["avatar"] = av
    return d


def sample():
    """Offline preview data (values taken from the gitskins preview / public profile). Use: python generate.py --sample"""
    now = dt.datetime.now(dt.timezone.utc)
    iso = lambda days: (now - dt.timedelta(days=days)).isoformat()
    rnd = random.Random(3)
    start = dt.date.today() - dt.timedelta(days=371)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    weeks, day = [], start
    for wi in range(53):
        wk = []
        for _ in range(7):
            if day <= dt.date.today():
                hot = 22 <= wi <= 50 and rnd.random() < .45
                wk.append((day.isoformat(), rnd.choice([1, 2, 3, 5, 8, 13]) if hot else (1 if rnd.random() < .05 else 0)))
            day += dt.timedelta(days=1)
        weeks.append(wk)
    return dict(
        login="AMB-007", name="Arjun M Babu", followers=2, repo_count=18, stars=15,
        bio="Computer Science Engineer | Data Science, Analytics & Machine Learning | Deep Learning | Python \u2022 SQL",
        langs=[("Jupyter Notebook", 84), ("Python", 6), ("JavaScript", 6), ("HTML", 2), ("CSS", 1)],
        projects=[
            dict(name="MaCHinE-LeArNinG-AnD-NaTuRAL-LanGuaGE-ProCesSiNg", stars=1, pushed=iso(24),
                 desc="Comprehensive Machine Learning repository featuring end-to-end projects in Supervised Learning.",
                 langs=[("Jupyter Notebook", 100, None)]),
            dict(name="Personalized-Career-Recommendation-System-Using-Machine-Learning", stars=1, pushed=iso(9),
                 desc="An end-to-end machine learning web application that guides students in choosing suitable career paths.",
                 langs=[("Python", 55, None), ("HTML", 38, None), ("CSS", 4, None), ("JavaScript", 3, None)]),
            dict(name="Git-Commands", stars=1, pushed=iso(95),
                 desc="A comprehensive Git learning repository with practical examples and command references.",
                 langs=[("Python", 100, None)]),
            dict(name="PyThOn-CoDiNg", stars=1, pushed=iso(125),
                 desc="Daily Python coding challenges organized chronologically. Covers loops, strings, lists, math.",
                 langs=[("Python", 100, None)])],
        weeks=weeks, total=672, active=92, avatar=AVATAR_FALLBACK.read_bytes())


# --------------------------------------------------------------------------- helpers
def t(x, y, s, size=10, fill=MINT, font=MONO, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{esc(str(s))}</text>')


def lang_color(name, given=None):
    return LANG_COLORS.get(name) or given or "#8b949e"


def ago(iso):
    then = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    days = (dt.datetime.now(dt.timezone.utc) - then).days
    if days < 1:
        return "today"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def blink(x, y, size=13, fill=GREEN, s="_"):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" font-weight="700" fill="{fill}">{s}'
            f'<animate attributeName="opacity" values="1;0" dur="1s" calcMode="discrete" repeatCount="indefinite"/></text>')


def wrap(w, h, body, r=22, inner=False):
    inner_rect = (f'<rect x="22" y="22" width="{w - 44}" height="{h - 44}" rx="20" fill="#02100a" '
                  f'fill-opacity=".55" stroke="{GREEN}" stroke-opacity=".5"/>') if inner else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<defs>
<linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3dff7a" stop-opacity=".8"/><stop offset=".55" stop-color="#22c55e" stop-opacity=".35"/><stop offset="1" stop-color="#7c6cff" stop-opacity=".7"/></linearGradient>
<radialGradient id="g1" cx=".4" cy="0" r=".6"><stop offset="0" stop-color="#19d14f" stop-opacity=".5"/><stop offset="1" stop-color="#19d14f" stop-opacity="0"/></radialGradient>
<radialGradient id="g2" cx=".5" cy="1" r=".5"><stop offset="0" stop-color="#b6e61c" stop-opacity=".32"/><stop offset="1" stop-color="#b6e61c" stop-opacity="0"/></radialGradient>
<radialGradient id="g3" cx="1" cy="1" r=".45"><stop offset="0" stop-color="#4f46e5" stop-opacity=".6"/><stop offset="1" stop-color="#4f46e5" stop-opacity="0"/></radialGradient>
<linearGradient id="hl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset=".5" stop-color="{GREEN}" stop-opacity=".7"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></linearGradient>
<filter id="glow" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<clipPath id="cc"><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r}"/></clipPath>
</defs>
<g clip-path="url(#cc)"><rect width="{w}" height="{h}" fill="#050a07"/>
<rect width="{w}" height="{h}" fill="url(#g1)"/><rect width="{w}" height="{h}" fill="url(#g2)"/><rect width="{w}" height="{h}" fill="url(#g3)"/></g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{r}" fill="none" stroke="url(#bd)"/>
{inner_rect}
{body}
</svg>'''


def ascii_art(img_bytes, cols=70, rows=44):
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(img_bytes)).convert("L")
    w, h = im.size
    m = int(min(w, h) * .09)
    im = im.crop((m, m, w - m, h - m)).resize((cols, rows), Image.LANCZOS)
    im = ImageOps.autocontrast(im, cutoff=2)
    px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    if sum(px) / len(px) > 127:      # dark-on-light logo -> invert so the logo is the dense part
        px = [255 - p for p in px]
    ramp = " .:-=+*#%@"
    lines = []
    for y in range(rows):
        row = px[y * cols:(y + 1) * cols]
        lines.append("".join(ramp[min(9, int((p / 255) ** 1.5 * 10))] for p in row).rstrip())
    return lines


def avatar_uri(img_bytes):
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize((160, 160))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


# --------------------------------------------------------------------------- cards
def hero(d):
    w, h = 700, 193
    login = d["login"].lower()
    bio = d["bio"]
    bio = bio if len(bio) <= 92 else bio[:91].rstrip() + "…"
    b = f'''<clipPath id="av"><circle cx="79" cy="75" r="37"/></clipPath>
<clipPath id="tx"><rect x="130" y="0" width="535" height="{h}"/></clipPath>
<path d="M140 40 Q 250 28 345 52" fill="none" stroke="{GREEN}" stroke-opacity=".55" stroke-width="1"/>
<circle cx="79" cy="75" r="41" fill="#031207" stroke="{GREEN}" stroke-width="2.5" filter="url(#glow)"/>
<image href="{avatar_uri(d['avatar'])}" x="42" y="38" width="74" height="74" clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>
{t(137, 54, "@" + login, 11, GREEN, MONO, 700, extra='letter-spacing="1.5"')}
{t(137, 100, d["name"], 34, NAME_GREEN, UI, 800, extra='filter="url(#glow)" letter-spacing="-.5"')}
<g clip-path="url(#tx)">{t(137, 121, bio, 10.5, MINT, UI, 500)}</g>
{t(600, 84, d["stars"], 32, NAME_GREEN, UI, 800, "middle", 'filter="url(#glow)"')}
{t(600, 102, "TOTAL STARS", 9, MINT, MONO, 700, "middle", 'letter-spacing="2.5"')}'''
    for i, (name, _) in enumerate(d["langs"][:4]):
        label = name if len(name) <= 14 else name[:13] + "…"
        x = 38 + i * 102
        b += (f'<rect x="{x}" y="134" width="90" height="23" rx="11.5" fill="{GREEN}" fill-opacity=".08" '
              f'stroke="{GREEN}" stroke-opacity=".55"/>' + t(x + 45, 149, label, 9.5, GREEN, MONO, 500, "middle"))
    return wrap(w, h, b, inner=True)


def terminal(d):
    w, h = 700, 362
    login = d["login"].lower()
    rows = [("Subject", d["name"]), ("Handle", "@" + login), ("Role", d["bio"]), ("Status", STATUS),
            ("Languages", ", ".join(n for n, _ in d["langs"])), ("Repositories", d["repo_count"]),
            ("Contributions", d["total"]), ("Stars", d["stars"]), ("Followers", d["followers"]),
            ("Active Days", d["active"]), ("Contact", f"github.com/{login}")]
    art = ascii_art(d["avatar"])
    b = f'''<defs>
<clipPath id="lp"><rect x="17" y="38" width="287" height="307" rx="10"/></clipPath>
<clipPath id="win"><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12"/></clipPath>
<pattern id="grid" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M8 0H0V8" fill="none" stroke="{GREEN}" stroke-opacity=".07"/></pattern>
<linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset=".5" stop-color="{GREEN}" stop-opacity=".6"/><stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></linearGradient>
<linearGradient id="pf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GREEN}" stop-opacity="0"/><stop offset="1" stop-color="{GREEN}" stop-opacity=".28"/></linearGradient>
</defs>
<circle cx="13" cy="14" r="3.5" fill="#ff5f57"/><circle cx="24" cy="14" r="3.5" fill="#febc2e"/><circle cx="35" cy="14" r="3.5" fill="#28c840"/>
{t(350, 17, f"{login}@github ~ $ ./profile-scan --live", 8.5, MINT, MONO, 500, "middle")}
<circle cx="654" cy="14" r="2.8" fill="{GREEN}"><animate attributeName="opacity" values="1;.25;1" dur="1.6s" repeatCount="indefinite"/></circle>
{t(680, 17, "LIVE", 7.5, GREEN, MONO, 700, "end", 'letter-spacing="1"')}
<line x1="0" y1="28.5" x2="{w}" y2="28.5" stroke="{GREEN}" stroke-opacity=".25"/>
<rect x="17" y="38" width="287" height="307" rx="10" fill="#020b05" fill-opacity=".7" stroke="{GREEN}" stroke-opacity=".6"/>
<rect x="17" y="38" width="287" height="307" rx="10" fill="url(#grid)"/>
<rect x="17" y="305" width="287" height="40" rx="10" fill="url(#pf)"/>
<rect x="313" y="38" width="376" height="307" rx="10" fill="#020b05" fill-opacity=".7" stroke="{GREEN}" stroke-opacity=".6"/>
<rect x="313" y="305" width="376" height="40" rx="10" fill="url(#pf)"/>
{t(26, 51, "VISUAL.MAP", 7, MINT, MONO, 700, extra='letter-spacing="1.5"')}
{t(322, 51, "SYSTEM.INFO", 7, MINT, MONO, 700, extra='letter-spacing="1.5"')}'''
    ax, ay = 160 - 70 * 3.36 / 2, 72
    b += f'<g font-family="{MONO}" font-size="5.6" fill="{GREEN}" xml:space="preserve" style="white-space:pre" clip-path="url(#lp)">'
    for i, line in enumerate(art):
        b += f'<text x="{ax:.1f}" y="{ay + i * 5.4:.1f}" opacity="{.55 + .45 * (i % 3 == 0):.2f}">{esc(line)}</text>'
    b += '</g>'
    b += (f'<g clip-path="url(#lp)"><rect x="17" y="38" width="287" height="22" fill="url(#scan)" opacity=".8">'
          f'<animate attributeName="y" values="30;330;30" dur="4.5s" repeatCount="indefinite"/></rect></g>')
    for i, (k, v) in enumerate(rows):
        y = 70 + i * 23.2
        v = str(v)[:37]
        b += f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{i * .12:.2f}s" dur=".4s" fill="freeze"/>'
        b += t(326, y, k, 8, GREEN, MONO, 700)
        b += (f'<line x1="398" y1="{y - 2.5}" x2="492" y2="{y - 2.5}" stroke="{GREEN}" stroke-opacity=".4" '
              f'stroke-width="1.4" stroke-linecap="round" stroke-dasharray="0.1 4.2"/>')
        b += t(501, y, v, 8, MINT, MONO, 400) + '</g>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<defs>
<linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3dff7a" stop-opacity=".8"/><stop offset=".55" stop-color="#22c55e" stop-opacity=".35"/><stop offset="1" stop-color="#7c6cff" stop-opacity=".7"/></linearGradient>
<radialGradient id="g1" cx=".4" cy="0" r=".6"><stop offset="0" stop-color="#19d14f" stop-opacity=".35"/><stop offset="1" stop-color="#19d14f" stop-opacity="0"/></radialGradient>
<radialGradient id="g3" cx="1" cy="1" r=".45"><stop offset="0" stop-color="#4f46e5" stop-opacity=".4"/><stop offset="1" stop-color="#4f46e5" stop-opacity="0"/></radialGradient>
<clipPath id="cc"><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12"/></clipPath>
</defs>
<g clip-path="url(#cc)"><rect width="{w}" height="{h}" fill="#040906"/><rect width="{w}" height="{h}" fill="url(#g1)"/><rect width="{w}" height="{h}" fill="url(#g3)"/></g>
<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="none" stroke="url(#bd)"/>
{b}
</svg>'''


def ring(cx, cy, r, segs, label):
    c = 2 * math.pi * r
    out = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#ffffff" stroke-opacity=".08" stroke-width="6"/>'
    acc = 0.0
    for frac, color in segs:
        out += (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="6" '
                f'stroke-dasharray="{c * frac:.2f} {c * (1 - frac):.2f}" stroke-dashoffset="{-c * acc:.2f}" '
                f'transform="rotate(-90 {cx} {cy})"/>')
        acc += frac
    return out + t(cx, cy + 3, label, 8.5, MINT, MONO, 700, "middle")


def desc_lines(text, w=34):
    text = " ".join(text.split())
    if len(text) <= w:
        return [text]
    cut = text.rfind(" ", 0, w + 1)
    cut = cut if cut > 0 else w
    rest = text[cut:].strip()
    return [text[:cut], rest if len(rest) <= 37 else rest[:37].rstrip() + "…"]


def projects(d):
    w, h = 700, 375
    ps = d["projects"][:4]
    b = f'''{t(24, 34, "PROJECTS.LIST", 10, GREEN, MONO, 700, extra='letter-spacing="2"')}
{t(148, 34, "./projects.sh --all", 9, MUTED, MONO)}
{t(676, 34, f"{len(ps)} projects", 9, MUTED, MONO, 400, "end")}
<rect x="24" y="46" width="652" height="1.2" fill="url(#hl)"/>'''
    for i, p in enumerate(ps):
        x, y = (23, 358)[i % 2], 71 + (i // 2) * 145
        cw, ch = 321, 135
        name = p["name"]
        langs = sorted(p["langs"], key=lambda l: -l[1])
        tot = sum(l[1] for l in langs) or 1
        top_name = langs[0][0] if langs else "—"
        segs = [(l[1] / tot, lang_color(l[0], l[2])) for l in langs if l[1] / tot >= .01]
        top_pct = round(100 * langs[0][1] / tot) if langs else 0
        head = name if len(name) <= 39 else name[:39] + "…"
        title = name[:23]
        dl = desc_lines(p["desc"] or "No description yet.")
        b += f'<g transform="translate({x},{y})">'
        b += f'<rect width="{cw}" height="{ch}" rx="12" fill="#02100a" fill-opacity=".6" stroke="{GREEN}" stroke-opacity=".45"/>'
        b += f'<line x1="0" y1="24" x2="{cw}" y2="24" stroke="{GREEN}" stroke-opacity=".25"/>'
        b += t(12, 16, "● " + head, 8, MUTED, MONO)
        b += (f'<circle cx="{cw - 14}" cy="12" r="3" fill="{GREEN}"><animate attributeName="opacity" '
              f'values="1;.35;1" dur="2.4s" repeatCount="indefinite"/></circle>')
        b += t(14, 52, title, 14, GREEN, MONO, 700)
        b += blink(14 + len(title) * 8.4 + 6, 52, 14)
        for j, line in enumerate(dl):
            b += t(14, 72 + j * 12, line, 8.6, MINT, MONO)
        b += ring(cw - 46, 70, 21, segs, f"{top_pct}%")
        pw = 22 + len(top_name) * 6
        b += f'<rect x="14" y="94" width="{pw}" height="17" rx="8.5" fill="{GREEN}" fill-opacity=".1" stroke="{GREEN}" stroke-opacity=".5"/>'
        b += t(14 + pw / 2, 105.5, top_name, 8.5, GREEN, MONO, 500, "middle")
        b += t(14, 127, "★", 9, "#f5a524") + t(26, 127, p["stars"], 8.5, MINT) + t(44, 127, "updated " + ago(p["pushed"]), 8.5, MUTED)
        b += '</g>'
    return wrap(w, h, b)


def stack(d):
    w, h = 700, 252
    b = f'''{t(46, 62, "Language Stack", 24, NAME_GREEN, UI, 800, extra='filter="url(#glow)"')}
{t(46, 84, "Repository-weighted technologies", 12, "#d9f7e4", UI, 700)}
{t(654, 60, "> stack.scan", 11, GREEN, MONO, 700, "end")}{blink(660, 60, 11)}'''
    for i, (name, pct) in enumerate(d["langs"][:5]):
        y = 118 + i * 23
        col = lang_color(name)
        bw = max(8, 428 * pct / 100)
        b += f'<circle cx="54" cy="{y - 4}" r="4" fill="{col}"/>'
        b += t(68, y, name, 12, "#e8fff0", UI, 700)
        b += t(212, y, f"{pct}%", 11.5, col, UI, 800, "end")
        b += f'<rect x="224" y="{y - 8}" width="428" height="8" rx="4" fill="#ffffff" fill-opacity=".07"/>'
        b += (f'<rect x="224" y="{y - 8}" width="{bw:.1f}" height="8" rx="4" fill="{col}">'
              f'<animate attributeName="width" from="0" to="{bw:.1f}" begin="{.05 + i * .15:.2f}s" dur=".9s" fill="freeze"/></rect>')
    return wrap(w, h, b, inner=True)


def activity(d):
    w, h = 700, 225
    weeks = d["weeks"][-53:]
    mx = max([c for wk in weeks for _, c in wk] or [1]) or 1
    shades = ["#0b2314", "#0e4429", "#067a37", "#22b457", "#3dff7a"]

    def level(c):
        if c == 0:
            return 0
        r = c / mx
        return 1 if r <= .25 else 2 if r <= .5 else 3 if r <= .75 else 4

    b = f'''{t(46, 62, "Contribution Activity", 24, NAME_GREEN, UI, 800, extra='filter="url(#glow)"')}
{t(46, 84, f"{d['total']} contributions in the last year", 12, "#d9f7e4", UI, 700)}
{t(520, 58, "Less", 9, MUTED, UI)}'''
    for k in range(5):
        b += f'<rect x="{550 + k * 13}" y="50" width="9" height="9" rx="2" fill="{shades[k]}"/>'
    b += t(622, 58, "More", 9, MUTED, UI)
    pitch, cell = 11.4, 9.2
    x0, y0 = (w - (53 * pitch - 2.2)) / 2, 104
    for wi, wk in enumerate(weeks):
        for date, c in wk:
            row = (dt.date.fromisoformat(date).weekday() + 1) % 7
            lv = level(c)
            x, y = x0 + wi * pitch, y0 + row * pitch
            anim = ""
            if lv == 4 and (wi * 7 + row) % 3 == 0:
                anim = (f'<animate attributeName="opacity" values="1;.55;1" dur="{2 + (wi % 4) * .5}s" '
                        f'repeatCount="indefinite"/>')
            b += f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="2" fill="{shades[lv]}">{anim}</rect>'
    return wrap(w, h, b, inner=True)


def main():
    d = sample() if "--sample" in sys.argv else load()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("hero", hero), ("terminal", terminal), ("projects", projects),
                     ("stack", stack), ("activity", activity)]:
        (OUT / f"{name}.svg").write_text(fn(d), encoding="utf-8")
    print("wrote", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))


if __name__ == "__main__":
    main()
