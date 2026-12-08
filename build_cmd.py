import json
import os
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape

USERNAME = "bo7med-x"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
# ANIMATE=0 gives a static SVG (handy for debugging / screenshots)
ANIMATE = os.environ.get("ANIMATE", "1") != "0"

FONT = "Consolas, 'Cascadia Mono', 'Lucida Console', 'Courier New', monospace"
PROMPT = "C:\\Users\\BO7MEDX&gt; "
PROMPT_LEN = len("C:\\Users\\BO7MEDX> ")

GREEN, CYAN, BLUE = "#16c60c", "#61d6d6", "#3a96dd"
YELLOW, WHITE, GRAY, RED = "#f9f1a5", "#f2f2f2", "#767676", "#e74856"

LANG_COLORS = {
    "Python": "#3b78ff",
    "C": "#61d6d6",
    "C++": "#b4009e",
    "JavaScript": "#f9f1a5",
    "TypeScript": "#3b78ff",
    "HTML": "#e74856",
    "CSS": "#881798",
    "Shell": "#16c60c",
    "PowerShell": "#3a96dd",
    "PHP": "#881798",
    "Batchfile": "#c19c00",
}
FALLBACK_COLORS = ["#16c60c", "#61d6d6", "#f9f1a5", "#b4009e", "#e74856", "#3a96dd"]

PALETTE = [
    "#0c0c0c", "#c50f1f", "#13a10e", "#c19c00", "#0037da", "#881798", "#3a96dd", "#cccccc",
    "#767676", "#e74856", "#16c60c", "#f9f1a5", "#3b78ff", "#b4009e", "#61d6d6", "#f2f2f2",
]


# ----------------------------------------------------------------- GitHub API
def api_get(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USERNAME}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_repos():
    """Public, non-fork repos only."""
    repos, page = [], 1
    while True:
        batch = api_get(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner&page={page}"
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return [r for r in repos if not r.get("fork") and not r.get("private")]


def get_lang_summary(repos):
    totals = {}
    for r in repos:
        if r.get("name", "").lower() == USERNAME.lower():
            continue
        url = r.get("languages_url")
        if not url:
            continue
        try:
            for k, v in api_get(url).items():
                totals[k] = totals.get(k, 0) + v
        except Exception:
            continue
    total_bytes = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda x: x[1], reverse=True)[:6]
    result = []
    for idx, (lang, val) in enumerate(ranked):
        pct = round((val / total_bytes) * 100, 1)
        color = LANG_COLORS.get(lang, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
        result.append((lang, pct, color))
    return result


def get_recent_commits(repos, limit=4):
    """Latest real commit from the most recently pushed public repos."""
    found = []
    cands = sorted(
        [r for r in repos if r["name"].lower() != USERNAME.lower()],
        key=lambda r: r.get("pushed_at") or "",
        reverse=True,
    )[:8]
    for r in cands:
        try:
            commits = api_get(
                f"https://api.github.com/repos/{r['full_name']}/commits?per_page=5"
            )
        except Exception:
            continue
        for c in commits:
            msg = ((c.get("commit") or {}).get("message") or "").split("\n")[0]
            if not msg or msg.lower().startswith("update cmd.svg"):
                continue
            date = ((c.get("commit") or {}).get("author") or {}).get("date") or ""
            found.append({"sha": (c.get("sha") or "")[:7], "repo": r["name"], "msg": msg, "date": date})
            break
    found.sort(key=lambda x: x["date"], reverse=True)
    return found[:limit]


# ------------------------------------------------------------------- helpers
def parse_iso(iso):
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except Exception:
        return None


def ago(iso):
    dt = parse_iso(iso or "")
    if not dt:
        return "n/a"
    s = int((datetime.now(timezone.utc) - dt).total_seconds())
    if s < 3600:
        return f"{max(s // 60, 1)}m ago"
    if s < 86400:
        return f"{s // 3600}h ago"
    if s < 86400 * 30:
        return f"{s // 86400}d ago"
    if s < 86400 * 365:
        return f"{s // (86400 * 30)}mo ago"
    return f"{s // (86400 * 365)}y ago"


def account_age(iso):
    dt = parse_iso(iso or "")
    if not dt:
        return "n/a"
    days = (datetime.now(timezone.utc) - dt).days
    years, rem = divmod(days, 365)
    months = rem // 30
    return f"{years}y {months}m" if years else f"{months}m {rem % 30}d"


def appear(inner, begin):
    """Group that becomes visible at `begin` seconds (instantly visible if static)."""
    if not ANIMATE:
        return f"<g>{inner}</g>"
    return (
        f'<g opacity="0">{inner}'
        f'<animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur="0.05s" fill="freeze" />'
        f"</g>"
    )


def sep(y, begin):
    return appear(f'<line x1="24" y1="{y}" x2="876" y2="{y}" stroke="#222222" stroke-width="1" />', begin)


def typed_prompt(y, cmd, begin, uid):
    """A prompt line whose command is 'typed' character by character."""
    attr = f' clip-path="url(#tc{uid})"' if ANIMATE else ""
    text = (
        f'<text x="24" y="{y}" fill="{GREEN}" font-family="{FONT}" font-size="14" font-weight="bold"{attr}>'
        f'{PROMPT}<tspan fill="{WHITE}" font-weight="normal">{escape(cmd)}</tspan></text>'
    )
    if not ANIMATE:
        return f"<g>{text}</g>", begin
    n, step, cw = len(cmd), 0.04, 8.4
    start_w = 24 + PROMPT_LEN * cw
    widths = [start_w + i * cw for i in range(n + 1)] + [900]
    values = ";".join(f"{w:.1f}" for w in widths)
    keytimes = ";".join(f"{i / (len(widths) - 1):.4f}" for i in range(len(widths)))
    clip = (
        f'<clipPath id="tc{uid}"><rect x="0" y="{y - 18}" width="{start_w:.1f}" height="26">'
        f'<animate attributeName="width" values="{values}" keyTimes="{keytimes}" calcMode="discrete" '
        f'begin="{begin:.2f}s" dur="{n * step:.2f}s" fill="freeze" /></rect></clipPath>'
    )
    return appear(clip + text, begin), begin + n * step + 0.25


def info_row(y, label, val, color, begin):
    inner = (
        f'<text y="{y}" font-family="{FONT}" font-size="13">'
        f'<tspan x="436" fill="{BLUE}" font-weight="bold">{label}</tspan>'
        f'<tspan x="508" fill="#555555">:</tspan>'
        f'<tspan x="524" fill="{color}">{escape(val)}</tspan></text>'
    )
    return appear(inner, begin)


# -------------------------------------------------------------------- render
def render_svg(user, repos, langs, commits):
    followers = user.get("followers", 0)
    repo_count = user.get("public_repos", len(repos))
    stars = sum(r.get("stargazers_count", 0) for r in repos)
    forks = sum(r.get("forks_count", 0) for r in repos)
    synced = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    uptime = account_age(user.get("created_at"))

    shown = [r for r in repos if r["name"].lower() != USERNAME.lower()]
    top_repos = sorted(
        shown,
        key=lambda r: (r.get("stargazers_count", 0), r.get("pushed_at") or ""),
        reverse=True,
    )[:6]

    ascii_logo = [
        " ____   ___ _____ __  __ _____ ____  __  __",
        "| __ ) / _ \\___  |  \\/  | ____|  _ \\ \\ \\/ /",
        "|  _ \\| | | | / /| |\\/| |  _| | | | | \\  / ",
        "| |_) | |_| |/ / | |  | | |___| |_| | /  \\ ",
        "|____/ \\___//_/  |_|  |_|_____|____/ /_/\\_\\",
        "                                           ",
        "   [ COD MODDING // GSC // SERVERS ]       ",
    ]

    info_rows = [
        ("USER", f"desktop-bo7medx\\{USERNAME}", GREEN),
        ("ROLE", "CoD Modder, Mapper & Server Admin", WHITE),
        ("WORK", "CoD Mods, Custom Maps & Game Servers", CYAN),
        ("STACK", "GSC, Python, Basic C++, CoD Radiant", YELLOW),
        ("REPOS", f"{repo_count} Public Repositories", WHITE),
        ("STATS", f"{stars} Stars  |  {forks} Forks  |  {followers} Followers", WHITE),
        ("UPTIME", f"{uptime} on GitHub", WHITE),
        ("SYNCED", synced, GRAY),
    ]

    parts = []
    t = 0.3

    # ---- header + winfetch
    parts.append(appear(
        f'<text x="24" y="62" fill="{GRAY}" font-family="{FONT}" font-size="13">'
        f"Microsoft Windows [Version 10.0.19045.5011] - Windows Terminal Runtime</text>", t))
    t += 0.4
    block, t = typed_prompt(88, "winfetch --telemetry", t, 1)
    parts.append(block)

    logo = "".join(
        f'<text x="24" y="{118 + i * 19}" fill="{CYAN if i < 5 else BLUE}" font-family="{FONT}" '
        f'font-size="13" xml:space="preserve">{escape(a)}</text>'
        for i, a in enumerate(ascii_logo)
    )
    parts.append(appear(f'<g filter="url(#glow)">{logo}</g>', t))
    parts.append(appear('<line x1="418" y1="104" x2="418" y2="278" stroke="#2d2d2d" stroke-width="1" />', t))
    for i, (label, val, col) in enumerate(info_rows):
        parts.append(info_row(118 + i * 19, label, val, col, t + 0.12 * i))

    pal_y = 118 + len(info_rows) * 19 - 4
    squares = "".join(
        f'<rect x="{436 + i * 16}" y="{pal_y}" width="14" height="10" rx="2" fill="{c}" stroke="#333333" stroke-width="0.6" />'
        for i, c in enumerate(PALETTE)
    )
    parts.append(appear(squares, t + 0.12 * len(info_rows)))
    t += 0.12 * (len(info_rows) + 1) + 0.5

    # ---- langstat
    y = 306
    parts.append(sep(y - 24, t))
    block, t = typed_prompt(y, "langstat --distribution", t, 2)
    parts.append(block)

    bar_x, bar_y, bar_w = 24, y + 14, 852
    parts.append(appear(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="10" rx="3" fill="#1f1f1f" />', t))
    if langs:
        total_pct = sum(x[1] for x in langs) or 100
        segs, cx = [], bar_x
        for idx, (lang, pct, color) in enumerate(langs):
            w = round((pct / total_pct) * bar_w)
            if idx == len(langs) - 1:
                w = (bar_x + bar_w) - cx
            if w > 0:
                segs.append(f'<rect x="{cx}" y="{bar_y}" width="{w}" height="10" fill="{color}" />')
                cx += w
        if ANIMATE:
            parts.append(
                f'<clipPath id="barclip"><rect x="{bar_x}" y="{bar_y - 2}" width="0" height="14">'
                f'<animate attributeName="width" from="0" to="{bar_w}" begin="{t:.2f}s" dur="0.9s" fill="freeze" />'
                f"</rect></clipPath>"
                f'<g clip-path="url(#barclip)">{"".join(segs)}</g>'
            )
        else:
            parts.append("".join(segs))

        legend, lx = [], 24
        for lang, pct, color in langs:
            label = f"{lang} {pct:.1f}%"
            legend.append(f'<rect x="{lx}" y="{bar_y + 20}" width="9" height="9" rx="2" fill="{color}" />')
            legend.append(
                f'<text x="{lx + 15}" y="{bar_y + 29}" fill="#cccccc" font-family="{FONT}" font-size="12">{escape(label)}</text>'
            )
            lx += max(135, len(label) * 8 + 30)
        parts.append(appear("".join(legend), t + 0.9))
    else:
        parts.append(appear(
            f'<text x="24" y="{bar_y + 29}" fill="{GRAY}" font-family="{FONT}" font-size="12">No language metrics indexed yet.</text>', t))
    t += 1.3

    # ---- tasklist
    y = bar_y + 29 + 42
    parts.append(sep(y - 24, t))
    block, t = typed_prompt(y, 'tasklist /v /fi "STATUS eq active"', t, 3)
    parts.append(block)

    hy = y + 26
    header = (
        f'<text y="{hy}" fill="{CYAN}" font-family="{FONT}" font-size="13" font-weight="bold">'
        f'<tspan x="24">IMAGE NAME</tspan><tspan x="345">PID</tspan><tspan x="430">LANGUAGE</tspan>'
        f'<tspan x="595">STARS</tspan><tspan x="685">SIZE</tspan><tspan x="780">UPDATED</tspan></text>'
        f'<line x1="24" y1="{hy + 8}" x2="876" y2="{hy + 8}" stroke="#333333" stroke-width="1" />'
    )
    parts.append(appear(header, t))
    t += 0.2

    row_y = hy + 28
    for idx, r in enumerate(top_repos):
        name = f"{r['name']}.exe"[:34]
        lang = (r.get("language") or "Mixed")[:14]
        lang_col = LANG_COLORS.get(lang, "#cccccc")
        row = (
            f'<text y="{row_y}" font-family="{FONT}" font-size="13">'
            f'<tspan x="24" fill="{WHITE}">{escape(name)}</tspan>'
            f'<tspan x="345" fill="{GRAY}">{1040 + idx * 16}</tspan>'
            f'<tspan x="446" fill="{lang_col}">{escape(lang)}</tspan>'
            f'<tspan x="595" fill="{YELLOW}">{r.get("stargazers_count", 0)}</tspan>'
            f'<tspan x="685" fill="#cccccc">{r.get("size", 0)} KB</tspan>'
            f'<tspan x="780" fill="#888888">{(r.get("pushed_at") or "")[:10]}</tspan></text>'
        )
        dot = f'<circle cx="436" cy="{row_y - 4}" r="3.5" fill="{lang_col}" />'
        parts.append(appear(row + dot, t + 0.15 * idx))
        row_y += 22
    t += 0.15 * len(top_repos) + 0.4

    # ---- git log
    y = row_y + 14
    parts.append(sep(y - 24, t))
    block, t = typed_prompt(y, "git log --oneline -n 4", t, 4)
    parts.append(block)

    log_y = y + 24
    if commits:
        for idx, c in enumerate(commits):
            msg = c["msg"] if len(c["msg"]) <= 46 else c["msg"][:45] + "\u2026"
            row = (
                f'<text y="{log_y}" font-family="{FONT}" font-size="13">'
                f'<tspan x="24" fill="{GREEN}">*</tspan>'
                f'<tspan x="44" fill="{YELLOW}">{escape(c["sha"])}</tspan>'
                f'<tspan x="116" fill="{CYAN}">({escape(c["repo"][:20])})</tspan>'
                f'<tspan x="350" fill="{WHITE}">{escape(msg)}</tspan></text>'
                f'<text x="876" y="{log_y}" text-anchor="end" fill="{GRAY}" font-family="{FONT}" font-size="12">{ago(c["date"])}</text>'
            )
            parts.append(appear(row, t + 0.2 * idx))
            log_y += 20
        t += 0.2 * len(commits) + 0.4
    else:
        parts.append(appear(
            f'<text x="24" y="{log_y}" fill="{GRAY}" font-family="{FONT}" font-size="13">fatal: no recent public activity.</text>', t))
        log_y += 20
        t += 0.6

    # ---- final prompt with blinking cursor
    final_y = log_y + 22
    parts.append(sep(final_y - 24, t))
    blink = (
        '<animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite" />'
        if ANIMATE else ""
    )
    parts.append(appear(
        f'<text x="24" y="{final_y}" fill="{GREEN}" font-family="{FONT}" font-size="14" font-weight="bold">{PROMPT}'
        f'<tspan fill="{WHITE}">&#9608;{blink}</tspan></text>'
        f'<text x="876" y="{final_y}" text-anchor="end" fill="{CYAN}" font-family="{FONT}" font-size="12">'
        f"[ CLICK ANYWHERE TO LAUNCH INTERACTIVE CMD SESSION ]</text>", t))

    height = final_y + 24
    body = "".join(parts)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}">
  <defs>
    <filter id="glow" x="-5%" y="-20%" width="110%" height="140%">
      <feGaussianBlur stdDeviation="1.6" result="b" />
      <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
    </filter>
    <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="#ffffff" opacity="0.03" />
    </pattern>
  </defs>
  <rect x="0.5" y="0.5" width="899" height="{height - 1}" rx="8" fill="#0c0c0c" stroke="#30363d" />
  <path d="M 1 8 Q 1 1 8 1 L 892 1 Q 899 1 899 8 L 899 36 L 1 36 Z" fill="#181818" />
  <line x1="1" y1="36" x2="899" y2="36" stroke="#2d2d2d" />
  <path d="M 14 36 L 14 12 Q 14 7 19 7 L 285 7 Q 290 7 290 12 L 290 36 Z" fill="#0c0c0c" />
  <rect x="24" y="15" width="16" height="12" rx="1" fill="#0c0c0c" stroke="#61d6d6" stroke-width="1.2" />
  <rect x="24" y="15" width="16" height="3" fill="#61d6d6" />
  <text x="48" y="25" fill="#f2f2f2" font-family="'Segoe UI', Tahoma, sans-serif" font-size="12">Command Prompt - C:\\Users\\BO7MEDX</text>
  <text x="272" y="25" fill="#888888" font-family="Consolas, monospace" font-size="12">&#10005;</text>
  <text x="306" y="25" fill="#888888" font-family="Consolas, monospace" font-size="15">+</text>
  <text x="802" y="24" fill="#cccccc" font-family="Consolas, monospace" font-size="13">&#9472;</text>
  <text x="838" y="24" fill="#cccccc" font-family="Consolas, monospace" font-size="13">&#9744;</text>
  <text x="872" y="24" fill="#e74856" font-family="Consolas, monospace" font-size="14">&#10005;</text>
  {body}
  <rect x="1" y="37" width="898" height="{height - 38}" fill="url(#scan)" pointer-events="none" />
</svg>
"""
    with open("cmd.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    user = api_get(f"https://api.github.com/users/{USERNAME}")
    repos = get_repos()
    langs = get_lang_summary(repos)
    commits = get_recent_commits(repos)
    render_svg(user, repos, langs, commits)


if __name__ == "__main__":
    main()
