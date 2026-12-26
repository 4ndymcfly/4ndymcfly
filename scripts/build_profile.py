#!/usr/bin/env python3
"""Render the profile's SVG cards from public GitHub data. Standard library only.

Everything is fetched and rendered in memory first, so a failed request leaves
the last good assets untouched.
"""
import json
import os
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

USER = "4ndymcfly"
ASSETS = Path(__file__).resolve().parent.parent / "assets"

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

THEMES = {
    "dark": dict(card="#10151c", line="#2b3440", ink="#f1f4f7", mute="#9ba7b4",
                 accent="#f7c566", chip="#1b232d",
                 ai=("#f7c566", "#2a1d04", "#ffe9b8"), led="#f7c566",
                 series=["#338ced", "#e76624", "#00a888"], other="#6b7682"),
    "light": dict(card="#faf8f5", line="#ddd7cd", ink="#1b1f24", mute="#5b6470",
                  accent="#bd5010", chip="#efebe4",
                  ai=("#ffad75", "#2c1507", "#ffdcc3"), led="#ffa062",
                  series=["#257de0", "#f47230", "#00b894"], other="#8a9099"),
}

# Colour follows the language, never its rank.
LANGUAGE_SLOT = {"Python": 0, "Shell": 1, "C": 2}

FLAGSHIP = "macupdate"  # gets the full-width card

PROJECTS = {
    "macupdate": ("One dashboard to update and clean your Mac:", "Homebrew, App Store, AI tools and macOS.", "TUI + console"),
    "linux-mole": ("Safe maintenance for Linux", "servers running Docker.", "142 tests"),
    "macos-ssd-monitor": ("SMART health, temperature and", "history for Apple Silicon Macs.", "multi-disk"),
    "42env": ("One script to set up the whole", "dev environment for 42 students.", "Neovim + Kitty"),
    "addd": ("Manage /etc/hosts in seconds", "during pentests and CTFs.", "Bash 5+"),
}

TILE, GUTTER = 406, 4

FONT = {
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "A": "01110 10001 10001 11111 10001 10001 10001",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


# ---------- data ----------

def fetch_repos():
    request = urllib.request.Request(
        f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-builder"},
    )
    if token := os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def summarize(repos):
    own = [r for r in repos
           if not r["fork"] and not r["private"] and r["name"] != USER and r["language"]]
    by_name = {r["name"]: r for r in own}
    missing = PROJECTS.keys() - by_name.keys()
    if missing:
        raise SystemExit(f"Featured repositories not found: {sorted(missing)}")
    return dict(
        repos=len(own),
        stars=sum(r["stargazers_count"] for r in own),
        languages=Counter(r["language"] for r in own),
        projects={n: (by_name[n]["language"], by_name[n]["stargazers_count"]) for n in PROJECTS},
    )


# ---------- drawing helpers ----------

def svg(width, height, title, body, css="", gutter=0):
    """Wrap a card. The transparent gutter spaces tiles, as READMEs cannot set margins."""
    w, h, g = width + 2 * gutter, height + 2 * gutter, -gutter if gutter else 0
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{g} {g} {w} {h}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>
text{{font-family:{SANS}}}.m{{font-family:{MONO}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.motion{{display:none}}}}
</style>
{body}
</svg>
'''


def text(x, y, content, size, fill, weight=400, cls="", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}"'
            f'{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} {extra}>{escape(content)}</text>')


def panel(width, height, t):
    return (f'<rect x=".75" y=".75" width="{width - 1.5}" height="{height - 1.5}" rx="14" '
            f'fill="{t["card"]}" stroke="{t["line"]}" stroke-width="1.5"/>')


def chips(x, y, labels, max_width, fill, ink, size=13):
    """Lay out monospace labels, wrapping when a row is full."""
    out, cx, height = [], x, size + 15
    for label in labels:
        w = round(len(label) * size * 0.61 + 20)
        if cx > x and cx + w > x + max_width:
            cx, y = x, y + height + 8
        out.append(f'<rect x="{cx}" y="{y}" width="{w}" height="{height}" rx="7" fill="{fill}"/>')
        out.append(text(cx + w / 2, y + height / 2 + size * 0.35, label, size, ink, 500, "m",
                        'text-anchor="middle"'))
        cx += w + 8
    return "".join(out)


def led_row(x, y, word, color, row, pitch=6, cells=8):
    """One dot-matrix line: unlit dots in one path, one lit path per letter."""
    def dots(points):
        return "".join(f"M{px} {py}h.01" for px, py in points)

    word = word.ljust(cells)
    unlit, letters = [], []
    for index, letter in enumerate(word):
        lit = []
        for r, bits in enumerate(FONT[letter].split()):
            for c, bit in enumerate(bits):
                point = (x + (index * 6 + c) * pitch, y + r * pitch)
                (lit if bit == "1" else unlit).append(point)
        if lit:
            delay = 0.25 + row * 0.45 + index * 0.06
            letters.append(f'<path class="led" style="animation-delay:{delay:.2f}s" '
                           f'd="{dots(lit)}" stroke="{color}"/>')
    return (f'<g fill="none" stroke-width="4.4" stroke-linecap="round">'
            f'<path d="{dots(unlit)}" stroke="{color}" opacity=".13"/>{"".join(letters)}</g>')


# ---------- cards ----------

CIRCUITS = [("SYSTEMS", "20+ YEARS", "#ff6257"),
            ("SECURITY", "OSCP / eJPTv2", "#5ee38b"),
            ("AI", "CLAUDE CODE / CODEX", None)]  # uses the theme's own LED colour


def circuits(t, x, y):
    out = [f'<rect x="{x}" y="{y}" width="320" height="252" rx="12" fill="#0a0d11" '
           f'stroke="#2b3440" stroke-width="1.5"/>']
    for row, (word, label, color) in enumerate(CIRCUITS):
        top = y + 21 + row * 78
        out.append(led_row(x + 20, top, word, color or t["led"], row))
        out.append(text(x + 18, top + 54, label, 11.5, "#a9b4bf", 600, "m", 'letter-spacing="1"'))
    return "".join(out)


HERO_CSS = """
.led{animation:led .5s steps(3) both}
@keyframes led{from{opacity:0}to{opacity:1}}
.rise{animation:rise .6s cubic-bezier(.2,.8,.2,1) both}
@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.cur{animation:cur 1.1s steps(1) infinite}
@keyframes cur{50%{opacity:0}}
"""
HERO_TITLE = ("Andrés Lorente, senior sysadmin and IT support at APLITOP in Málaga, Spain. "
              "Systems: 20+ years. Security: OSCP and eJPTv2. AI: Claude Code and Codex.")


def hero(t, mobile=False):
    def prompt(x, y, command=""):
        return (f'<text x="{x}" y="{y}" font-size="16" class="m" fill="{t["mute"]}">~ '
                f'<tspan fill="{t["accent"]}" font-weight="700">❯</tspan> {command}</text>')

    def rise(delay, content):
        return f'<g class="rise" style="animation-delay:{delay}s">{content}</g>'

    if mobile:
        w, h, x, name = 400, 500, 28, 41
        led = circuits(t, 40, 224)
    else:
        w, h, x, name = 824, 300, 40, 46
        led = circuits(t, 480, 24)
    y = 48 if mobile else 66
    body = [panel(w, h, t), prompt(x, y, "whoami"),
            rise(.1, text(x, y + 56, "Andrés Lorente", name, t["ink"], 750, extra='letter-spacing="-1"')),
            rise(.2, text(x, y + 91, "Senior SysAdmin · IT Support · Security · AI", 17 if mobile else 20, t["ink"], 500)),
            rise(.3, text(x, y + 119, "APLITOP, Málaga, Spain", 17, t["mute"]))]
    if not mobile:
        body.append(prompt(x, y + 172))
        body.append(f'<rect class="cur" x="{x + 40}" y="{y + 158}" width="10" height="18" fill="{t["accent"]}"/>')
    return svg(w, h, HERO_TITLE, "".join(body) + led, HERO_CSS)


STEPS = ["Plan", "Build", "Verify", "Ship"]
AI_TITLE = ("AI-powered engineering with Claude Code, Codex, MCP servers and self-hosted agents. "
            "Workflow: plan, build, verify, ship.")


def ai(t, mobile=False):
    bg, ink, chip_ink = t["ai"]
    w, h, x = (400, 322, 28) if mobile else (824, 206, 40)
    body = [f'<rect width="{w}" height="{h}" rx="14" fill="{bg}"/>',
            text(x, 50, "AI-powered engineering", 28 if mobile else 30, ink, 750, extra='letter-spacing="-.6"')]
    if mobile:
        body += [text(x, 80, "Agents do the typing. I set the direction", 16.5, ink),
                 text(x, 102, "and check the result.", 16.5, ink)]
        left, right, cy, r = 60, 340, 154, 13
    else:
        body.append(text(x, 82, "Agents do the typing.", 18, ink))
        body.append(text(x, 106, "I set the direction and check the result.", 18, ink))
        left, right, cy, r = 484, 756, 72, 15
    gap = (right - left) / 3
    body.append(f'<path d="M{left} {cy}H{right}" stroke="{ink}" stroke-width="2.5"/>')
    # Verify feeds back into Build until the result holds.
    bx, vx = left + gap, left + 2 * gap
    body.append(f'<path d="M{vx} {cy - r}C{vx} {cy - 44} {bx} {cy - 44} {bx} {cy - r - 3}" fill="none" '
                f'stroke="{ink}" stroke-width="2" stroke-dasharray="4 4" class="loop"/>')
    for i, step in enumerate(STEPS):
        cx = left + i * gap
        body.append(f'<circle cx="{cx:.1f}" cy="{cy}" r="{r}" fill="{bg}" stroke="{ink}" stroke-width="2.5"/>')
        body.append(f'<circle class="on" style="animation-delay:{i - 4}s" cx="{cx:.1f}" cy="{cy}" r="{r - 6}" fill="{ink}"/>')
        body.append(text(f"{cx:.1f}", cy + r + 23, step, 15, ink, 650, extra='text-anchor="middle"'))
    labels = ["Claude Code", "Codex", "MCP servers", "Self-hosted agents"]
    body.append(chips(x, 224 if mobile else 146, labels, w - 2 * x, ink, chip_ink, 14))
    css = """
.on{animation:on 4s linear infinite}
@keyframes on{0%,24%{opacity:1}30%,94%{opacity:.18}100%{opacity:1}}
.loop{animation:loop 1.2s linear infinite}
@keyframes loop{to{stroke-dashoffset:-8}}
"""
    return svg(w, h, AI_TITLE, "".join(body), css)


def pillar(t, title, line, labels):
    w, h = TILE, 208
    body = panel(w, h, t) + text(26, 44, title, 22, t["ink"], 700, extra='letter-spacing="-.3"') \
        + text(26, 70, line, 15.5, t["mute"]) + chips(26, 92, labels, w - 44, t["chip"], t["ink"])
    return svg(w, h, f"{title}: {', '.join(labels)}", body, gutter=GUTTER)


def language_color(t, language):
    slot = LANGUAGE_SLOT.get(language)
    return t["other"] if slot is None else t["series"][slot]


def project(t, name, language, stars):
    w, h = TILE, 150
    line1, line2, tag = PROJECTS[name]
    meta = f"{language}  ·  {tag}"
    body = [panel(w, h, t),
            text(26, 42, name, 19, t["ink"], 700, "m"),
            text(w - 26, 42, "↗", 20, t["accent"], 700, extra='text-anchor="end"'),
            text(26, 70, line1, 15.5, t["mute"]), text(26, 91, line2, 15.5, t["mute"]),
            f'<circle cx="31" cy="120" r="5" fill="{language_color(t, language)}"/>',
            text(44, 125, meta, 13, t["ink"], 500, "m")]
    if stars:
        body.append(text(w - 26, 125, f"★ {stars}", 13, t["ink"], 600, "m", 'text-anchor="end"'))
    return svg(w, h, f"{name}: {line1} {line2}", "".join(body), gutter=GUTTER)


FLAGSHIP_CSS = """
.bar{transform-box:fill-box;transform-origin:left;animation:bar 6s cubic-bezier(.3,.1,.3,1) infinite}
@keyframes bar{0%{transform:scaleX(0)}45%,100%{transform:scaleX(1)}}
.done{animation:done 6s steps(1) infinite}
@keyframes done{0%{opacity:0}48%,100%{opacity:1}}
"""


def dashboard(x, y, width):
    """A miniature of the macupdate dashboard. Always dark, like the hero's panel."""
    out = [f'<rect x="{x}" y="{y}" width="{width}" height="158" rx="12" fill="#14121f" stroke="#3a3654" stroke-width="1.5"/>',
           text(x + 18, y + 27, "macupdate", 13, "#a78bfa", 700, "m"),
           text(x + width - 18, y + 27, "up to date at a glance", 11.5, "#a9b4bf", 500, "m", 'text-anchor="end"')]
    left, bar = x + 108, width - 150
    for i, name in enumerate(("Homebrew", "App Store", "AI tools", "macOS")):
        cy, delay = y + 55 + i * 27, f'style="animation-delay:{i * .35:.2f}s"'
        out += [text(x + 18, cy + 4, name, 13, "#e5e7eb", 500, "m"),
                f'<rect x="{left}" y="{cy - 5}" width="{bar}" height="10" rx="3" fill="#2a2740"/>',
                f'<rect class="bar" {delay} x="{left}" y="{cy - 5}" width="{bar}" height="10" rx="3" fill="url(#mu)"/>',
                f'<path class="done" {delay} d="M{x + width - 31} {cy}l4 4 8-9" fill="none" stroke="#4ade80" '
                f'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>']
    return "".join(out)


def flagship(t, name, language, stars, mobile=False):
    w, h, x = (400, 366, 28) if mobile else (824, 206, 40)
    line1, line2, tag = PROJECTS[name]
    # Logo of the project, drawn on a 256 grid
    logo = (f'<g transform="translate({x} 26) scale(.1875)"><rect x="4" y="4" width="248" height="248" rx="58" '
            'fill="#14121f" stroke="url(#mu)" stroke-width="8"/><g fill="none" stroke-width="17" stroke-linecap="round" '
            'stroke-linejoin="round"><path d="M62 112A68 68 0 0 1 183 88M187 55V91H151M194 144A68 68 0 0 1 73 168M69 201V165H105" '
            'stroke="url(#mu)"/><path d="M101 129L121 149L157 109" stroke="#4ade80"/></g></g>')
    body = ['<defs><linearGradient id="mu" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a78bfa"/>'
            '<stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>',
            panel(w, h, t), logo, text(x + 62, 58, name, 25, t["ink"], 700, "m"),
            text(w - 26, 40, "↗", 20, t["accent"], 700, extra='text-anchor="end"'),
            text(x, 104, line1, 16.5, t["mute"]), text(x, 127, line2, 16.5, t["mute"]),
            f'<circle cx="{x + 5}" cy="160" r="5" fill="{language_color(t, language)}"/>',
            text(x + 18, 165, f"{language}  ·  {tag}" + (f"  ·  ★ {stars}" if stars else ""), 13, t["ink"], 500, "m"),
            dashboard(x, 184, w - 2 * x) if mobile else dashboard(424, 24, 340)]
    return svg(w, h, f"{name}: {line1} {line2}", "".join(body), FLAGSHIP_CSS)


def guide(t, mobile=False):
    """The Apple Watch guide. Not a project of mine: the card credits the module's author."""
    w, h, x = (400, 110, 24) if mobile else (824, 92, 26)
    title, credit = "sudo with your Apple Watch", "module by mostpinkest"
    # Logo of the guide, drawn on a 256 grid
    logo = (f'<g transform="translate({x - 6} 18) scale(.21875)"><path d="M88 58L96 14H160L168 58M88 198L96 242H160L168 198" '
            'fill="#2c3242" stroke="#566074" stroke-width="5" stroke-linejoin="round"/>'
            '<rect x="203" y="98" width="13" height="36" rx="6" fill="#566074"/>'
            '<rect x="52" y="50" width="152" height="156" rx="44" fill="#14121f" stroke="url(#aw)" stroke-width="10"/>'
            '<g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M82 92L98 106L82 120M108 121H132" '
            'stroke="#e5e7eb" stroke-width="10"/><path class="tick" pathLength="1" d="M100 157L121 177L163 134" '
            'stroke="url(#aw)" stroke-width="16"/></g></g>')
    body = ['<defs><linearGradient id="aw" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4ade80"/>'
            '<stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>', panel(w, h, t), logo,
            text(w - 26, 40, "↗", 20, t["accent"], 700, extra='text-anchor="end"')]
    tx = x + 58
    body.append(text(tx, 41, title, 17 if mobile else 19, t["ink"], 700))
    if mobile:
        body += [text(tx, 66, "My step-by-step guide", 15, t["mute"]), text(tx, 87, credit, 15, t["mute"])]
    else:
        body += [text(tx, 66, f"My step-by-step guide  ·  {credit}", 15.5, t["mute"]),
                 chips(w - 122, 20, ["guide"], 80, t["chip"], t["ink"])]
    css = """
.tick{stroke-dasharray:1;animation:tick 5s ease-out infinite}
@keyframes tick{0%{stroke-dashoffset:1}16%,100%{stroke-dashoffset:0}}
"""
    return svg(w, h, f"{title}: my step-by-step guide, {credit}", "".join(body), css, GUTTER)


def languages(t, counts):
    w, h, x, width = TILE, 150, 26, TILE - 52
    groups = [(n, counts[n]) for n in LANGUAGE_SLOT if counts.get(n)]
    groups.sort(key=lambda item: -item[1])
    if other := sum(c for n, c in counts.items() if n not in LANGUAGE_SLOT):
        groups.append(("Other", other))
    total, usable = sum(c for _, c in groups), width - 2 * (len(groups) - 1)
    body, cx = [panel(w, h, t), text(x, 42, "Main language, by repo", 17, t["ink"], 700)], float(x)
    legend = x
    for name, count in groups:
        seg, color = usable * count / total, language_color(t, name)
        body.append(f'<rect x="{cx:.1f}" y="62" width="{seg:.1f}" height="16" rx="3" fill="{color}"/>')
        cx += seg + 2
        body.append(f'<circle cx="{legend + 5}" cy="113" r="5" fill="{color}"/>')
        label = f"{name} {count}"
        body.append(text(legend + 16, 118, label, 13, t["ink"], 500, "m"))
        legend += round(len(label) * 13 * 0.61) + 32
    title = "Main language of public repositories: " + ", ".join(f"{n} {c}" for n, c in groups)
    return svg(w, h, title, "".join(body), gutter=GUTTER)


def numbers(t, repos, stars):
    w, h = TILE, 150
    body = [panel(w, h, t), text(26, 42, "Open source", 17, t["ink"], 700)]
    for x, value, label in ((26, repos, "original repos"), (166, stars, "stars"), (266, 2017, "joined GitHub")):
        body.append(text(x, 95, str(value), 38, t["ink"], 750, extra='letter-spacing="-1"'))
        body.append(text(x, 119, label, 14, t["mute"]))
    return svg(w, h, f"{repos} original public repositories, {stars} stars, on GitHub since 2017", "".join(body), gutter=GUTTER)


def link(t, label):
    w, h = 266, 54
    bg, ink, _ = t["ai"]
    return svg(w, h, label, f'<rect width="{w}" height="{h}" rx="14" fill="{bg}"/>'
               + text(22, 33, label, 16, ink, 650)
               + text(w - 22, 34, "↗", 18, ink, 700, extra='text-anchor="end"'), gutter=GUTTER)


def render(data):
    cards = {}
    for theme, t in THEMES.items():
        def add(name, content, theme=theme):
            cards[f"{name}-{theme}.svg"] = content
        add("hero", hero(t))
        add("hero-mobile", hero(t, mobile=True))
        add("ai", ai(t))
        add("ai-mobile", ai(t, mobile=True))
        add("systems", pillar(t, "Systems & Cloud", "Servers kept running, networks locked down.",
                              ["Linux", "Windows Server", "Docker", "AWS", "Oracle Cloud",
                               "M365", "Entra", "Copilot Studio"]))
        add("automation", pillar(t, "macOS & Automation", "If I do it twice, I script it.",
                                 ["Bash", "Python", "Go", "PowerShell", "Apple Silicon"]))
        for name, (language, stars) in data["projects"].items():
            if name == FLAGSHIP:
                add(name, flagship(t, name, language, stars))
                add(f"{name}-mobile", flagship(t, name, language, stars, mobile=True))
            else:
                add(name, project(t, name, language, stars))
        add("apple-watch", guide(t))
        add("apple-watch-mobile", guide(t, mobile=True))
        add("languages", languages(t, data["languages"]))
        add("numbers", numbers(t, data["repos"], data["stars"]))
        for slug, label in (("blog", "hackingepico.com"), ("linkedin", "LinkedIn"), ("hackthebox", "Hack The Box")):
            add(slug, link(t, label))
    return cards


def main():
    cards = render(summarize(fetch_repos()))
    ASSETS.mkdir(exist_ok=True)
    for name, content in cards.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
    print(f"{len(cards)} cards written to {ASSETS}")


if __name__ == "__main__":
    main()
