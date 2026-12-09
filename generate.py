#!/usr/bin/env python3
"""Profile cards for github.com/AMB-007  (graphite + copper "blueprint" theme)

Writes SVG cards into ./assets and the card block of ./README.md.
Run live:     python generate.py            (needs Pillow; set GH_TOKEN for pinned repos + contribution calendar)
Run offline:  python generate.py --sample   (preview with sample data)
"""
import base64, datetime as dt, html, io, json, math, os, random, re, sys, urllib.request
from pathlib import Path

# ============================== CONFIG: edit these ==============================
USER = os.environ.get("GH_USER", "AMB-007")
LINKEDIN = "https://www.linkedin.com/in/arjun-m-babu/"
PORTFOLIO = "https://arjun-m-babu.vercel.app/"
EMAIL = "arjunmbabu.ds@gmail.com"
GITHUB_URL = f"https://github.com/{USER}"
SHOW_PROFILE_VIEWS = True                      # komarev.com counter badge in the header
MAX_PROJECTS = int(os.environ.get("MAX_PROJECTS", "4"))   # newest commit first
SKILLS = [                                     # (group, colour key, [(name, 2-letter icon text), ...])
    ("PROGRAMMING", "prog", [("Python", "Py"), ("SQL", "SQ")]),
    ("DATA ANALYSIS", "data", [("Pandas", "Pd"), ("NumPy", "Np"), ("EDA", "ED"), ("Data Cleaning", "DC"),
                               ("Statistical Analysis", "St"), ("Data Visualization", "DV")]),
    ("MACHINE LEARNING", "ml", [("Scikit-learn", "Sk"), ("Regression", "Rg"), ("Classification", "Cl"),
                                ("Random Forest", "RF"), ("XGBoost", "XG"), ("K-Means", "Km"),
                                ("Model Evaluation", "ME")]),
    ("DEEP LEARNING & AI", "dl", [("CNN", "CN"), ("NLP", "NL"), ("Computer Vision", "CV"),
                                  ("Generative AI", "GA"), ("LLMs", "LM"), ("RAG", "RG"),
                                  ("Prompt Engineering", "PE")]),
    ("AI DEVELOPMENT", "aidev", [("LangChain", "LC"), ("REST APIs", "AP"), ("JSON", "{}")]),
    ("TOOLS & PLATFORMS", "tools", [("MySQL", "My"), ("Git", "Gt"), ("GitHub", "GH"), ("AWS", "AW"), ("OpenCV", "OC")]),
]
# ================================================================================

OUT = Path(os.environ.get("OUT_DIR", "assets"))
README = Path(os.environ.get("README_PATH", "README.md"))
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
AVATAR_FALLBACK = Path(__file__).with_name("avatar.png")
MONO = "'JetBrains Mono','Fira Code','Cascadia Code',Consolas,'DejaVu Sans Mono',monospace"
UI = "'Inter','Segoe UI',system-ui,-apple-system,'Helvetica Neue',Arial,sans-serif"
COPPER, GOLD, SLATE = "#ff8a3d", "#ffcf85", "#8b94a5"
TXT, TXT2, MUTED, LABEL = "#f3efe9", "#b3aca3", "#7a746c", "#ff9a55"
RING = [COPPER, GOLD, SLATE, "#5b6270"]
GROUP_COL = {
    "prog": COPPER,
    "data": "#38bdf8",
    "ml": GOLD,
    "dl": "#c084fc",
    "aidev": "#34d399",
    "tools": "#94a3b8",
}
LANG_TILE = {"Python": "Py", "Jupyter Notebook": "Jp", "JavaScript": "JS", "HTML": "H5", "CSS": "C3", "C": "C",
             "SQL": "SQ", "PowerShell": ">_", "TypeScript": "TS", "Java": "Jv", "Batchfile": "Bt", "Shell": "Sh"}
W = 780
PAD = 16                                       # transparent space under each card
esc = html.escape


# ------------------------------------------------------------------ data
def http(url, body=None, binary=False):
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "profile-cards"})
    if TOKEN and url.startswith("https://api.github.com"):
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return raw if binary else json.loads(raw)


GQL = """query($login:String!){user(login:$login){
 repositories(first:20,ownerAffiliations:OWNER,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){nodes{
  name url description forkCount pushedAt
  defaultBranchRef{target{... on Commit{committedDate}}}
  languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount}}}}}}"""


def streak(weeks):
    best = run = 0
    for w in weeks:
        for _, c in w:
            run = run + 1 if c > 0 else 0
            best = max(best, run)
    return best


def load():
    u = http(f"https://api.github.com/users/{USER}")
    d = dict(login=u["login"], name=u.get("name") or u["login"], bio=(u.get("bio") or "").strip(),
             location=(u.get("location") or "").strip(), repos=u["public_repos"])
    repos = http(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&sort=pushed")
    chosen, cal = [], None
    try:
        g = http("https://api.github.com/graphql",
                 body=json.dumps({"query": GQL, "variables": {"login": USER}}).encode())["data"]["user"]
        for n in g["repositories"]["nodes"]:
            if n["name"].lower() == USER.lower():
                continue
            target = (n.get("defaultBranchRef") or {}).get("target") or {}
            pushed = target.get("committedDate") or n["pushedAt"]
            chosen.append(dict(name=n["name"], url=n["url"], desc=n["description"] or "", forks=n["forkCount"],
                               pushed=pushed, langs=[(e["node"]["name"], e["size"]) for e in n["languages"]["edges"]]))
        cal = g["contributionsCollection"]["contributionCalendar"]
    except Exception as e:
        print(f"[info] GraphQL unavailable ({e}) - using REST fallback", file=sys.stderr)
    have = {p["name"] for p in chosen}
    for r in sorted(repos, key=lambda r: r["pushed_at"], reverse=True):
        if len(chosen) >= MAX_PROJECTS:
            break
        if r["fork"] or r["name"] in have or r["name"].lower() == USER.lower():
            continue
        try:
            langs = list(http(r["languages_url"]).items())
        except Exception:
            langs = []
        chosen.append(dict(name=r["name"], url=r["html_url"], desc=r["description"] or "", forks=r["forks_count"],
                           pushed=r["pushed_at"], langs=langs))
    chosen.sort(key=lambda p: p["pushed"], reverse=True)          # newest commit first
    d["projects"] = chosen[:MAX_PROJECTS]
    if cal:
        weeks = [[(x["date"], x["contributionCount"]) for x in w["contributionDays"]] for w in cal["weeks"]]
    else:
        print("[warn] contribution calendar unavailable (set GH_TOKEN) - placeholder city", file=sys.stderr)
        return_sample = sample()
        weeks = return_sample["weeks"]
    d["weeks"] = weeks
    try:
        d["avatar"] = http(u["avatar_url"] + "&s=240", binary=True)
    except Exception as e:
        print(f"[info] avatar download failed ({e}); using avatar.png", file=sys.stderr)
        d["avatar"] = AVATAR_FALLBACK.read_bytes()
    d["avatar_crop"] = 0.0
    return finish(d)


def finish(d):
    d["projects"] = d["projects"][:MAX_PROJECTS]
    flat = [c for w in d["weeks"] for _, c in w]
    d["total"] = sum(flat)
    d["active"] = sum(1 for c in flat if c > 0)
    d["busiest"] = max(flat) if flat else 0
    d["streak"] = streak(d["weeks"])
    return d


def sample():
    """Offline preview data (numbers from the gitskins preview / public profile)."""
    now = dt.datetime.now(dt.timezone.utc)
    iso = lambda days: (now - dt.timedelta(days=days)).isoformat()
    rnd = random.Random(11)
    cells = [(c, r) for c in range(53) for r in range(7) if not (c == 52 and r > 3)]
    wgt = lambda c: 0.02 + (c / 52) ** 3.0
    active = set()
    while len(active) < 94:
        active.add(rnd.choices(cells, weights=[wgt(c) for c, _ in cells])[0])
    act = sorted(active)
    vals = {x: max(1, int(min(58, rnd.lognormvariate(1.25, 0.95)))) for x in act}
    peak = max((x for x in act if x[0] > 44), key=lambda x: x[0] * 7 + x[1])
    vals[peak] = 82
    rest = [x for x in act if x != peak]
    for _ in range(600):
        s = sum(vals[x] for x in rest)
        if s == 664:
            break
        x = rnd.choice(rest)
        if s < 664 and vals[x] < 58: vals[x] += 1
        elif s > 664 and vals[x] > 1: vals[x] -= 1
    start = dt.date.today() - dt.timedelta(days=371)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    weeks = []
    for c in range(53):
        wk = []
        for r in range(7):
            day = start + dt.timedelta(days=c * 7 + r)
            if day <= dt.date.today():
                wk.append((day.isoformat(), vals.get((c, r), 0)))
        weeks.append(wk)
    P = lambda n, desc, days, langs, forks=0: dict(name=n, url=f"https://github.com/{USER}/{n}", desc=desc,
                                                   forks=forks, pushed=iso(days), langs=langs)
    d = dict(login="AMB-007", name="Arjun M Babu", location="Kochi", repos=18,
             bio="Computer Science Engineer | Data Science, Analytics & Machine Learning | Deep Learning | Python • SQL",
             weeks=weeks, avatar=AVATAR_FALLBACK.read_bytes(), avatar_crop=0.13,
             projects=[
                 P("Personalized-Career-Recommendation-System-Using-Machine-Learning",
                   "An end-to-end machine learning web application that guides students in choosing suitable career paths.", 9,
                   [("Python", 55), ("HTML", 38), ("CSS", 4), ("JavaScript", 3)]),
                 P("MaCHinE-LeArNinG-AnD-NaTuRAL-LanGuaGE-ProCesSiNg",
                   "Comprehensive Machine Learning repository featuring end-to-end projects in Supervised Learning.", 24,
                   [("Jupyter Notebook", 100)]),
                 P("EDA-EXPLORATORY-DATA-ANALYSIS", "A comprehensive Exploratory Data Analysis (EDA) practice repository.", 41,
                   [("Jupyter Notebook", 100)]),
                 P("Git-Commands", "A comprehensive Git learning repository with practical examples and command references.", 95,
                   [("Python", 100)]),
                 P("PyThOn-CoDiNg", "Daily Python coding challenges organized chronologically. Covers loops, strings, lists.", 125,
                   [("Python", 100)]),
                 P("Python-mysql-connector", "Python and MySQL integration with database creation, SQL query practice, CRUD.", 150,
                   [("Python", 100)])])
    return finish(d)


# ------------------------------------------------------------------ svg helpers
def t(x, y, s, size=10, fill=TXT, font=MONO, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{esc(str(s))}</text>')


def tw(s, size, weight=400, mono=False):
    """Estimated text width in px (used for layout + textLength so text never overflows)."""
    if mono:
        return len(s) * size * 0.602
    w = 0.0
    for ch in s:
        w += (.32 if ch in "iljtf.,;:'|I-()/!1" else .86 if ch in "mwMW@%" else .28 if ch == " "
              else .66 if ch.isupper() else .58 if ch.isdigit() else .56)
    return w * size * (1.04 if weight >= 600 else 1)


def fit(x, y, s, size, fill, font, weight=400, mono=False, anchor="start"):
    w = tw(s, size, weight, mono)
    return t(x, y, s, size, fill, font, weight, anchor, f'textLength="{w:.1f}" lengthAdjust="spacingAndGlyphs"')


def layer(w, h, glow=""):
    grid = "".join(f"M{x} 0V{h}" for x in range(0, w + 1, 24)) + "".join(f"M0 {y}H{w}" for y in range(0, h + 1, 24))
    br = (f"M6 16V6H16M{w-16} 6H{w-6}V16M6 {h-16}V{h-6}H16M{w-16} {h-6}H{w-6}V{h-16}")
    return (f'<defs><linearGradient id="bgg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{h}">'
            f'<stop offset="0" stop-color="#17191f"/><stop offset="1" stop-color="#101216"/></linearGradient>'
            f'<filter id="glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="2.4" result="b"/>'
            f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
            f'<rect width="{w}" height="{h}" rx="6" fill="url(#bgg)"/>{glow}'
            f'<path d="{grid}" stroke="#fff" stroke-opacity=".035" fill="none"/>'
            f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="6" fill="none" stroke="#fff" stroke-opacity=".16"/>'
            f'<path d="{br}" stroke="{COPPER}" stroke-width="2" fill="none"/>')


def piece(cw, ch, body, x0=0, y0=0, pw=None, ph=None, pad=PAD, glow="", label="card"):
    """A (portion of a) card of size cw x ch. Portion = x0,y0,pw,ph (defaults to the whole card)."""
    pw = pw or cw
    ph = ph or ch
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw}" height="{ph + pad}" viewBox="0 0 {pw} {ph + pad}" '
            f'role="img" aria-label="{esc(label)}"><svg width="{pw}" height="{ph}" viewBox="{x0} {y0} {pw} {ph}">'
            f'{layer(cw, ch, glow)}{body}</svg></svg>')


def lab(x, y, s):
    return t(x, y, s, 10, LABEL, MONO, 700, extra='letter-spacing="2.2"')


def icon_arrow(x, y, c=TXT2):
    return f'<path d="M{x} {y+6}L{x+6} {y}M{x+1.5} {y}H{x+6}V{y+4.5}" stroke="{c}" stroke-width="1.2" fill="none"/>'


def avatar_uri(img_bytes, crop=0.0):
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    if crop:
        w, h = im.size
        m = int(min(w, h) * crop)
        im = im.crop((m, m, w - m, h - m))
    side = min(im.size)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2, (im.width + side) // 2, (im.height + side) // 2))
    im = im.resize((200, 200))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def clean(url):
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


# ------------------------------------------------------------------ header (single card + clickable pill row)
HW, HH = W, 160


def hdr_card(d):
    bio, lines, cur = d["bio"], [], ""
    for wd in bio.split():
        if len(cur) + len(wd) + 1 > 60 and cur:
            lines.append(cur); cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    if len(lines) > 2:
        lines = [lines[0], lines[1][:57].rstrip() + "…"]
    cx, cy = 672, 80
    b = t(36, 74, d["name"], 36, TXT, UI, 800, extra='letter-spacing="-.5"')
    for i, ln in enumerate(lines):
        b += t(36, 104 + i * 20, ln, 14, TXT2, UI)
    b += (f'<circle cx="{cx}" cy="{cy}" r="60" fill="none" stroke="#fff" stroke-opacity=".4" stroke-dasharray="3 3"/>'
          f'<path d="M{cx-66} {cy}H{cx+66}M{cx} {cy-66}V{cy+66}" stroke="#fff" stroke-opacity=".3"/>'
          f'<clipPath id="av"><circle cx="{cx}" cy="{cy}" r="47"/></clipPath>'
          f'<circle cx="{cx}" cy="{cy}" r="49" fill="#222"/>'
          f'<image href="{avatar_uri(d["avatar"], d["avatar_crop"])}" x="{cx-47}" y="{cy-47}" width="94" height="94" '
          f'clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>'
          f'<circle cx="{cx}" cy="{cy}" r="49" fill="none" stroke="{COPPER}" stroke-width="3"/>')
    return piece(HW, HH, b, pad=12, label=f"{d['name']} - profile header")


def pill_defs():
    return [("in", clean(LINKEDIN), LINKEDIN, "LinkedIn"), ("web", clean(PORTFOLIO), PORTFOLIO, "Portfolio"),
            ("@", EMAIL, "mailto:" + EMAIL, "Email")]


def pill_svg(ic, text, href, alt):
    link = not href.startswith("mailto:")
    tw_ = tw(text, 11, 400, True)
    w = 34 + tw_ + 8 + (14 if link else 0) + 6
    h = 34
    b = f'<rect x=".5" y=".5" width="{w-1:.1f}" height="{h-1}" rx="4" fill="#17191f" stroke="#fff" stroke-opacity=".24"/>'
    b += f'<rect x="8" y="8" width="18" height="18" rx="3" fill="{COPPER}"/>'
    if ic == "web":
        b += (f'<g stroke="#14100c" stroke-width="1.2" fill="none"><circle cx="17" cy="17" r="5.5"/>'
              f'<ellipse cx="17" cy="17" rx="2.2" ry="5.5"/><path d="M11.5 17H22.5"/></g>')
    else:
        b += t(17, 21, ic, 10, "#14100c", MONO, 800, "middle")
    b += fit(34, 21.5, text, 11, TXT, MONO, 400, True)
    b += f'<path d="M34 25H{34+tw_:.1f}" stroke="{COPPER}" stroke-opacity=".7"/>'
    if link:
        b += icon_arrow(34 + tw_ + 7, 11)
    tot = round(w + 10)                                  # 10px transparent gap on the right
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tot}" height="{h + 10}" viewBox="0 0 {tot} {h + 10}" role="img" '
            f'aria-label="{esc(alt)}: {esc(text)}">{b}</svg>'), tot


def blank(wd, ht):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{wd}" height="{ht}" viewBox="0 0 {wd} {ht}"/>'


def header_pieces(d):
    """Rows of (file, svg, width_px, href|None, alt): header card / clickable pills / caption + views badge."""
    rows = [[("hdr.svg", hdr_card(d), HW, None, d["name"])]]
    row, used = [("pill_pad.svg", blank(36, 44), 36, None, "")], 36
    for i, (ic, text, href, alt) in enumerate(pill_defs()):
        svg, tot = pill_svg(ic, text, href, alt)
        row.append((f"pill_{i+1}.svg", svg, tot, href, f"{alt}: {text}"))
        used += tot
    row.append(("pill_fill.svg", blank(max(HW - used, 1), 44), max(HW - used, 1), None, ""))
    rows.append(row)
    meta = " · ".join(x for x in [d["location"], f'{d["active"]} active days', f'{d["repos"]} repositories'] if x)
    def cap(wd):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{wd}" height="44" viewBox="0 0 {wd} 44" role="img" '
                f'aria-label="{esc(meta)}">{t(36, 19, meta, 11, "#8b949e", MONO)}</svg>')
    if SHOW_PROFILE_VIEWS:
        bw = 160
        rows.append([("hdr_meta.svg", cap(HW - bw), HW - bw, None, meta), ("BADGE", None, bw, None, "Profile views")])
    else:
        rows.append([("hdr_meta.svg", cap(HW), HW, None, meta)])
    return rows


# ------------------------------------------------------------------ city
def city_card(d):
    w_, h_ = W, 440
    weeks = d["weeks"]
    nW = len(weeks)
    a = 8.4 * min(1.0, 53 / max(nW, 1))
    b = a * 0.512
    ox, oy, H = 250, 104, 112
    cnt = {}
    for c, wk in enumerate(weeks):
        for date, n in wk:
            cnt[(c, (dt.date.fromisoformat(date).weekday() + 1) % 7)] = n
    mx = max(cnt.values()) if cnt else 1
    mx = max(mx, 1)
    peak_cell = max((k for k, v in cnt.items() if v == mx), key=lambda k: k[0] * 7 + k[1]) if d["busiest"] else None
    sty = {0: ("rgba(255,255,255,.04)", "rgba(255,255,255,.02)", "rgba(255,255,255,.03)", "#ffffff", .13),
           1: ("rgba(56,189,248,.68)", "rgba(14,165,233,.28)", "rgba(14,165,233,.46)", "#7dd3fc", .85),
           2: ("rgba(52,211,153,.78)", "rgba(16,185,129,.34)", "rgba(16,185,129,.52)", "#6ee7b7", .90),
           3: ("rgba(192,132,252,.85)", "rgba(147,51,234,.38)", "rgba(168,85,247,.58)", "#e9d5ff", .95),
           4: ("#fff3c4", "rgba(255,176,32,.85)", "rgba(255,205,80,.92)", "#fff8dc", 1)}

    def lvl(k, n):
        if n == 0: return 0
        if k == peak_cell: return 4
        q = n / mx
        return 1 if q < .08 else 2 if q < .20 else 3
    polys, pk = [], None
    for s in range(0, nW + 8):
        for (c, r), n in cnt.items():
            if c + r != s: continue
            h = 2.5 if n == 0 else 5 + (n / mx) ** 0.78 * H
            cx, cy = ox + (c - r) * a, oy + (c + r + 1) * b
            L = lvl((c, r), n)
            top, left, right, stroke, so = sty[L]
            P = lambda pts: " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            g = [(cx, cy - b), (cx + a, cy), (cx, cy + b), (cx - a, cy)]
            u = [(x, y - h) for x, y in g]
            st = f'stroke="{stroke}" stroke-opacity="{so}" stroke-width=".7" stroke-linejoin="round"'
            if L == 4: pk = (cx, cy - b - h)
            fl = ' filter="url(#glow)"' if L == 4 else ""
            polys.append(f'<g{fl}><polygon points="{P([g[3], g[2], u[2], u[3]])}" fill="{left}" {st}/>'
                         f'<polygon points="{P([g[2], g[1], u[1], u[2]])}" fill="{right}" {st}/>'
                         f'<polygon points="{P(u)}" fill="{top}" {st}/></g>')
    A = (ox - 7 * a - 14, oy + 7 * b + 14)
    B = (ox + (nW - 7) * a - 14, oy + (nW + 7) * b + 14)
    mxp, myp = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
    ang = math.degrees(math.atan2(b, a))
    rot_extra = f'letter-spacing="2" transform="rotate({ang:.1f} {mxp:.1f} {myp + 15:.1f})"'
    g = (f'<g transform="translate(34,14)">{"".join(polys)}'
         f'<g stroke="{TXT2}" stroke-opacity=".7" fill="none"><line x1="{A[0]:.1f}" y1="{A[1]:.1f}" x2="{B[0]:.1f}" y2="{B[1]:.1f}" stroke-dasharray="4 3"/>'
         f'<path d="M{A[0]-5:.1f} {A[1]-3:.1f}L{A[0]+5:.1f} {A[1]+3:.1f}M{B[0]-5:.1f} {B[1]-3:.1f}L{B[0]+5:.1f} {B[1]+3:.1f}"/></g>'
         f'{t(mxp, myp + 15, "52 WEEKS · 1 YEAR", 9, TXT2, MONO, 400, "middle", rot_extra)}')
    if pk:
        g += (f'<path d="M{pk[0]:.1f} {pk[1]-4:.1f}V{pk[1]-34:.1f}" stroke="#ffd479"/><circle cx="{pk[0]:.1f}" cy="{pk[1]-2:.1f}" r="2.5" fill="#ffd479"/>'
              + t(pk[0], pk[1] - 40, f"PEAK DAY · {d['busiest']}", 10, "#ffd479", MONO, 700, "middle", 'letter-spacing="1.5"'))
    g += "</g>"
    key_x = 744
    items = [("NONE", "rgba(255,255,255,.05)", "rgba(255,255,255,.5)"),
             ("LOW", "rgba(56,189,248,.68)", "#7dd3fc"),
             ("MID", "rgba(52,211,153,.78)", "#6ee7b7"),
             ("HIGH", "rgba(192,132,252,.85)", "#e9d5ff"),
             ("PEAK", "#fff3c4", "#fff8dc")]
    total_w = sum(17 + len(n) * 6 + 14 for n, _, _ in items) - 14
    kx = key_x - total_w
    key = t(kx - 32, 40, "KEY", 9, TXT2, MONO, 400, extra='letter-spacing="1"')
    for name, f, s_ in items:
        key += f'<rect x="{kx}" y="31" width="11" height="11" fill="{f}" stroke="{s_}"/>' + t(kx + 17, 40, name, 9, TXT2, MONO, 400, extra='letter-spacing="1"')
        kx += 17 + len(name) * 6 + 14
    body = (g + lab(36, 44, "CONTRIBUTION CITY") + t(36, 98, d["total"], 46, "#fff", UI, 800)
            + f'<rect x="36" y="106" width="54" height="3" fill="{COPPER}"/>'
            + t(36, 134, "contributions in the last year", 12, TXT2, UI)
            + t(36, 172, f"{d['active']} active days", 12, TXT2, UI) + t(36, 192, f"Busiest day: {d['busiest']}", 12, TXT2, UI)
            + t(36, 396, "@" + d["login"].lower(), 11, TXT2, MONO)
            + t(36, 415, "Every building is a day · taller = more contributions", 11, TXT2, MONO) + key)
    glow = ('<defs><radialGradient id="cg" cx=".8" cy=".95" r=".55"><stop offset="0" stop-color="#a855f7" stop-opacity=".13"/>'
            '<stop offset=".55" stop-color="#38bdf8" stop-opacity=".06"/>'
            '<stop offset="1" stop-color="#101216" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="{w_}" height="{h_}" rx="6" fill="url(#cg)"/>')
    return piece(w_, h_, body, glow=glow, label=f"Contribution city: {d['total']} contributions in the last year")


# ------------------------------------------------------------------ signal tiles
def signal_card(d):
    h_ = 250
    tiles = [("CONTRIBUTIONS", d["total"], "", max(1000, d["total"]), COPPER),
             ("REPOS", d["repos"], "", 50, TXT), ("ACTIVE DAYS", d["active"], "", 365, TXT),
             ("LONGEST STREAK", d["streak"], "days", 30, TXT)]
    b = lab(32, 46, "PROFILE SIGNAL") + t(32, 82, "At a glance", 24, TXT, UI, 800) + t(32, 102, "Live GitHub stats", 12, TXT2, UI)
    tw_, gap = (W - 64 - 3 * 14) / 4, 14
    for i, (k, v, unit, cap, col) in enumerate(tiles):
        x, y = 32 + i * (tw_ + gap), 120
        frac = max(.04, min(1, v / cap))
        b += f'<rect x="{x:.1f}" y="{y}" width="{tw_:.1f}" height="100" rx="4" fill="#000" fill-opacity=".28" stroke="#fff" stroke-opacity=".28" stroke-dasharray="4 3"/>'
        b += t(x + 16, y + 28, k, 10, TXT2, MONO, 700, extra='letter-spacing="1.4"')
        b += t(x + 16, y + 66, v, 34, col, UI, 800)
        if unit:
            b += t(x + 16 + tw(str(v), 34, 800) + 6, y + 66, unit, 12, TXT2, UI)
        bx, bw = x + 16, tw_ - 32
        b += (f'<path d="M{bx} {y+80}v9M{bx+bw} {y+80}v9M{bx} {y+84.5}h{bw}" stroke="#fff" stroke-opacity=".35" fill="none"/>'
              f'<rect x="{bx}" y="{y+83}" width="{bw*frac:.1f}" height="3" fill="{COPPER}" filter="url(#glow)"/>')
    return piece(W, h_, b, label="Profile signal: contributions, repositories, active days, longest streak")


# ------------------------------------------------------------------ landmark cards
def desc_lines(text, w=34):
    text = " ".join(text.split()) or "No description yet."
    if len(text) <= w:
        return [text]
    cut = text.rfind(" ", 0, w + 1)
    cut = cut if cut > 0 else w
    rest = text[cut:].strip()
    return [text[:cut], rest if len(rest) <= 37 else rest[:37].rstrip() + "…"]


def ago(iso):
    days = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    return "today" if days < 1 else f"{days}d ago" if days < 30 else f"{days // 30}mo ago" if days < 365 else f"{days // 365}y ago"


def landmark(p, i, side):
    cw, ch = 384, 158
    langs = sorted(p["langs"], key=lambda l: -l[1])
    tot = sum(l[1] for l in langs) or 1
    top = langs[0][0] if langs else "—"
    segs = [(l[1] / tot, RING[min(k, 3)]) for k, l in enumerate(langs) if l[1] / tot >= .01]
    top_pct = round(100 * langs[0][1] / tot) if langs else 0
    title = p["name"][:23]
    dl = desc_lines(p["desc"])
    cx, cy, r = cw - 50, 82, 21
    C = 2 * math.pi * r
    ring = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#fff" stroke-opacity=".08" stroke-width="6"/>'
    acc = 0.0
    for f, col in segs:
        ring += (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="6" stroke-dasharray="{C*f:.1f} {C*(1-f):.1f}" '
                 f'stroke-dashoffset="{-C*acc:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        acc += f
    ring += t(cx, cy + 3, f"{top_pct}%" if langs else "—", 9, TXT, MONO, 700, "middle")
    tile = GOLD if top.startswith("Jupyter") else COPPER
    ini = LANG_TILE.get(top, top[:2])
    b = f'<rect x=".5" y=".5" width="{cw-1}" height="{ch-1}" rx="6" fill="#16181d" stroke="#fff" stroke-opacity=".16"/>'
    b += f'<path d="M6 16V6H16M{cw-16} 6H{cw-6}V16M6 {ch-16}V{ch-6}H16M{cw-16} {ch-6}H{cw-6}V{ch-16}" stroke="{COPPER}" stroke-width="2" fill="none"/>'
    b += lab(22, 40, f"LANDMARK {i+1:02d}") + t(22, 72, title, 14, "#fff", MONO, 700)
    b += (f'<text x="{22 + len(title) * 8.43 + 5:.1f}" y="72" font-family="{MONO}" font-size="14" font-weight="700" fill="{COPPER}">_'
          f'<animate attributeName="opacity" values="1;0" dur="1s" calcMode="discrete" repeatCount="indefinite"/></text>')
    for j, ln in enumerate(dl):
        b += t(22, 96 + j * 15, ln, 10.5, TXT2, UI)
    b += ring
    fy = 134
    b += (f'<g stroke="#a09a92" stroke-width="1.2" fill="none"><circle cx="24" cy="{fy-8}" r="1.7"/><circle cx="31" cy="{fy-8}" r="1.7"/>'
          f'<circle cx="27.5" cy="{fy+2}" r="1.7"/><path d="M24 {fy-6.3}V{fy-4}Q24 {fy-2} 26 {fy-2}H29Q31 {fy-2} 31 {fy-4}V{fy-6.3}M27.5 {fy-2}V{fy+.3}"/></g>')
    b += t(40, fy, p["forks"], 10, "#a09a92", MONO)
    b += f'<rect x="70" y="{fy-12}" width="15" height="15" rx="3" fill="{tile}"/>' + t(77.5, fy - 1.5, ini, 7, "#14100c", MONO, 800, "middle")
    b += t(92, fy, top, 10, TXT, MONO)
    b += t(cw - 22, fy, f"last commit {ago(p['pushed'])}", 10, MUTED, MONO, 400, "end")
    # transparent 6px gutter on the inner side so two cards sit side by side with a 12px gap
    inner = (f'<svg xmlns="http://www.w3.org/2000/svg" width="390" height="{ch + PAD}" viewBox="0 0 390 {ch + PAD}" role="img" '
             f'aria-label="{esc(p["name"])}"><g transform="translate({0 if side == 0 else 6},0)">{b}</g></svg>')
    return inner


# ------------------------------------------------------------------ skills
def skills_card():
    x_lab, x0, xmax, rh, gap = 36, 196, 744, 28, 8
    y = 62
    body, last_end = "", 0
    for gi, (gname, gk, items) in enumerate(SKILLS):
        col = GROUP_COL[gk]
        cx, row, y_top = x0, 0, y + 14
        chips = ""
        for name, ini in items:
            w = 6 + 18 + 8 + tw(name, 12, 600) + 11
            if cx + w > xmax:
                cx, row = x0, row + 1
            cy = y_top + row * (rh + gap)
            chips += (f'<rect x="{cx}" y="{cy}" width="{w:.1f}" height="{rh}" rx="4" fill="#fff" fill-opacity=".04" stroke="#fff" stroke-opacity=".16"/>'
                      f'<rect x="{cx+6}" y="{cy+5}" width="18" height="18" rx="3" fill="{col}"/>'
                      + t(cx + 15, cy + 17.5, ini, 8.5, "#14100c", MONO, 800, "middle")
                      + fit(cx + 32, cy + 18.5, name, 12, TXT, UI, 600))
            cx += w + 8
        block = (row + 1) * rh + row * gap + 28
        if gi:
            body += f'<path d="M36 {y}H744" stroke="#fff" stroke-opacity=".16" stroke-dasharray="4 3"/>'
        body += t(x_lab, y_top + 18, gname, 10, LABEL, MONO, 700, extra='letter-spacing="1.6"') + chips
        y += block
    h_ = y + 20
    return piece(W, h_, lab(36, 44, "CORE SKILLS") + body, label="Core Skills: " + ", ".join(n for _, _, g in SKILLS for n, _ in g))


def footer_icon(kind, bx, by):
    """Draw a 16x16 copper icon badge inside the footer link pill."""
    out = f'<rect x="{bx:.1f}" y="{by:.1f}" width="16" height="16" rx="3" fill="{COPPER}"/>'
    cx, cy = bx + 8, by + 8
    if kind == "linkedin":
        out += t(cx, by + 11.5, "in", 9.5, "#14100c", UI, 800, "middle")
    elif kind == "portfolio":
        out += (f'<g stroke="#14100c" stroke-width="1.2" fill="none">'
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5"/>'
                f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="2.1" ry="5"/>'
                f'<path d="M{cx-5:.1f} {cy:.1f}H{cx+5:.1f}"/></g>')
    elif kind == "email":
        out += (f'<g stroke="#14100c" stroke-width="1.25" fill="none" stroke-linejoin="round">'
                f'<rect x="{cx-5:.1f}" y="{cy-3.5:.1f}" width="10" height="7" rx="1"/>'
                f'<path d="M{cx-4.5:.1f} {cy-3:.1f}L{cx:.1f} {cy+.6:.1f}L{cx+4.5:.1f} {cy-3:.1f}"/></g>')
    elif kind == "github":
        out += (f'<g transform="translate({bx+2:.1f},{by+2:.1f}) scale(0.5)">'
                f'<path fill="#14100c" fill-rule="evenodd" clip-rule="evenodd" '
                f'd="M12 2C6.48 2 2 6.58 2 12.24c0 4.52 2.87 8.35 6.84 9.7.5.1.68-.22.68-.49 0-.24-.01-.88-.01-1.73-2.78.62-3.37-1.37-3.37-1.37-.45-1.18-1.11-1.5-1.11-1.5-.91-.64.07-.63.07-.63 1 .07 1.53 1.06 1.53 1.06.9 1.56 2.35 1.11 2.92.85.09-.66.35-1.11.63-1.37-2.22-.26-4.55-1.14-4.55-5.06 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.3.1-2.71 0 0 .84-.27 2.75 1.05A9.4 9.4 0 0 1 12 6.84c.85 0 1.71.12 2.51.34 1.91-1.32 2.75-1.05 2.75-1.05.55 1.41.2 2.45.1 2.71.64.72 1.03 1.63 1.03 2.75 0 3.93-2.34 4.8-4.57 5.05.36.32.68.94.68 1.9 0 1.37-.01 2.48-.01 2.82 0 .27.18.6.69.49A10.22 10.22 0 0 0 22 12.24C22 6.58 17.52 2 12 2z"/></g>')
    return out


def footer_pieces():
    """Single-row footer card sliced into static edges + individually clickable logo links."""
    fh = 62
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    now_ist = dt.datetime.now(ist)
    date_str = now_ist.strftime("%Y-%m-%d")
    time_str = now_ist.strftime("%I:%M %p IST").lstrip("0")

    links = [
        ("linkedin", "LinkedIn", LINKEDIN),
        ("portfolio", "Portfolio", PORTFOLIO),
        ("email", "Email", "mailto:" + EMAIL),
        ("github", "GitHub", GITHUB_URL),
    ]
    gap = 8
    specs = []
    for kind, label, href in links:
        lw = tw(label, 10.5, 600)
        pw = round(7 + 16 + 7 + lw + 9)
        specs.append((kind, label, href, pw))
    total_pills_w = sum(p[3] for p in specs) + gap * (len(specs) - 1)
    start_x = round((W - total_pills_w) / 2)

    body = t(26, 34, f"GITHUB.COM/{USER.upper()}", 9.5, MUTED, MONO, 400, extra='letter-spacing="1"')
    body += t(754, 27, f"UPDATED {date_str}", 8, MUTED, MONO, 400, "end", 'letter-spacing="0.8"')
    body += t(754, 40, time_str, 8, TXT2, MONO, 400, "end", 'letter-spacing="0.8"')

    slices = [("footer_l.svg", start_x, 0, None, f"GITHUB.COM/{USER.upper()}")]
    cur_x = start_x
    for i, (kind, label, href, pw) in enumerate(specs):
        by = (fh - 28) / 2
        body += (f'<rect x="{cur_x}" y="{by:.1f}" width="{pw}" height="28" rx="4" fill="#fff" fill-opacity=".04" '
                 f'stroke="#fff" stroke-opacity=".2"/>')
        body += footer_icon(kind, cur_x + 7, by + 6)
        body += fit(cur_x + 30, by + 18, label, 10.5, TXT, UI, 600)
        slice_w = pw + (gap if i < len(specs) - 1 else 0)
        slices.append((f"footer_{i+1}.svg", slice_w, cur_x, href, f"{label} ({clean(href)})"))
        cur_x += slice_w
    slices.append(("footer_r.svg", W - cur_x, cur_x, None, f"Updated {date_str} {time_str}"))

    return [(fname, piece(W, fh, body, x0=x0, y0=0, pw=sw, ph=fh, pad=PAD, label=alt), sw, href, alt)
            for fname, sw, x0, href, alt in slices]


# ------------------------------------------------------------------ README
START, END = "<!--CARDS:START-->", "<!--CARDS:END-->"
pct = lambda w: f"{w / W * 99.9:.3f}%"


def readme_block(rows, lm_files, footer_row, d):
    out = ['<div align="center">']
    for row in rows:
        line = ""
        for fname, svg, w, href, alt in row:
            if fname == "BADGE":
                src = (f"https://komarev.com/ghpvc/?username={USER}&label=PROFILE+VIEWS&color=e8702a&style=for-the-badge&base=0")
                line += f'<img src="{src}" alt="Profile views" width="{pct(w)}" align="top">'
                continue
            img = f'<img src="assets/{fname}" alt="{esc(alt)}" width="{pct(w)}" align="top">'
            line += f'<a href="{esc(href)}">{img}</a>' if href else img
        out.append(line + "<br>")
    out.append('<img src="assets/city.svg" alt="Contribution city" width="100%" align="top"><br>')
    out.append('<img src="assets/signal.svg" alt="Profile signal" width="100%" align="top"><br>')
    for i in range(0, len(lm_files), 2):
        line = ""
        for (fname, p) in lm_files[i:i + 2]:
            line += f'<a href="{esc(p["url"])}"><img src="assets/{fname}" alt="{esc(p["name"])}" width="49.95%" align="top"></a>'
        out.append(line + "<br>")
    out.append('<img src="assets/skills.svg" alt="Core Skills" width="100%" align="top"><br>')
    fline = ""
    for fname, svg, w, href, alt in footer_row:
        img = f'<img src="assets/{fname}" alt="{esc(alt)}" width="{pct(w)}" align="top">'
        fline += f'<a href="{esc(href)}">{img}</a>' if href else img
    out.append(fline)
    out.append("</div>")
    return "\n".join(out)


def write_readme(block):
    wrapped = f"{START}\n{block}\n{END}"
    if README.exists() and START in README.read_text(encoding="utf-8"):
        txt = README.read_text(encoding="utf-8")
        txt = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: wrapped, txt, flags=re.S)
    else:
        txt = wrapped + "\n"
    README.write_text(txt, encoding="utf-8")


def main():
    d = sample() if "--sample" in sys.argv else load()
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.svg"):
        f.unlink()
    rows = header_pieces(d)
    for row in rows:
        for fname, svg, *_ in row:
            if svg:
                (OUT / fname).write_text(svg, encoding="utf-8")
    (OUT / "city.svg").write_text(city_card(d), encoding="utf-8")
    (OUT / "signal.svg").write_text(signal_card(d), encoding="utf-8")
    lm = []
    for i, p in enumerate(d["projects"]):
        fname = f"landmark_{i+1}.svg"
        (OUT / fname).write_text(landmark(p, i, i % 2), encoding="utf-8")
        lm.append((fname, p))
    (OUT / "skills.svg").write_text(skills_card(), encoding="utf-8")
    footer_row = footer_pieces()
    for fname, svg, *_ in footer_row:
        (OUT / fname).write_text(svg, encoding="utf-8")
    write_readme(readme_block(rows, lm, footer_row, d))
    print(f"wrote {len(list(OUT.glob('*.svg')))} svgs + README.md  ({len(lm)} projects, newest commit first)")


if __name__ == "__main__":
    main()
