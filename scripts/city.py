"""Build an animated isometric city from the last 12 months of GitHub contributions."""
import datetime as dt
import html
import json
import math
import os
import sys
import urllib.request

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    login
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount weekday date } }
      }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def fetch(login, token):
    end = dt.datetime.now(dt.timezone.utc)
    start = end - dt.timedelta(days=365)
    variables = {"login": login, "from": start.isoformat().replace("+00:00", "Z"),
                 "to": end.isoformat().replace("+00:00", "Z")}
    body = json.dumps({"query": QUERY, "variables": variables}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json",
        "User-Agent": "github-profile-city"})
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "GraphQL error") for e in result["errors"]))
    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user not found: {login}")
    cc, calendar, repositories = user["contributionsCollection"], user["contributionsCollection"]["contributionCalendar"], user["repositories"]
    nodes = repositories.get("nodes", [])
    languages = {}
    for repo in nodes:
        for edge in repo.get("languages", {}).get("edges", []):
            name, size = edge["node"]["name"], edge["size"]
            item = languages.setdefault(name, {"size": 0, "color": edge["node"].get("color") or "#91a4c8"})
            item["size"] += size
    days = sorted((day for week in calendar["weeks"] for day in week["contributionDays"]), key=lambda d: d["date"])
    streak = longest = 0
    prev = None
    for day in days:
        date = dt.date.fromisoformat(day["date"])
        if day["contributionCount"]:
            streak = streak + 1 if prev and (date - prev).days == 1 else 1
            longest = max(longest, streak)
        else:
            streak = 0
        prev = date
    return {
        "login": user["login"], "total": calendar["totalContributions"],
        "active": sum(bool(d["contributionCount"]) for d in days),
        "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
        "issues": cc["totalIssueContributions"], "stars": sum(r["stargazerCount"] for r in nodes),
        "forks": sum(r["forkCount"] for r in nodes), "repos": repositories["totalCount"],
        "streak": longest, "weeks": calendar["weeks"], "days": days,
        "langs": sorted(languages.items(), key=lambda x: x[1]["size"], reverse=True),
        "peak": max(days, key=lambda d: d["contributionCount"], default={"date": "", "contributionCount": 0})
    }


def esc(value):
    return html.escape(str(value), quote=True)


def render(data, accent="#d7ff3c"):
    W, H = 1480, 720
    ox, oy, wx, wy, dx, dy = 330, 570, 12, 3, -12, -10
    maximum = max((d["contributionCount"] for d in data["days"]), default=1) or 1
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Animated 3D GitHub contribution city for {esc(data["login"])}">',
    """<defs>
      <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#171d4c"/><stop offset=".6" stop-color="#0b1029"/><stop offset="1" stop-color="#050914"/></linearGradient>
      <radialGradient id="glow"><stop stop-color="#d7ff3c" stop-opacity=".18"/><stop offset="1" stop-color="#d7ff3c" stop-opacity="0"/></radialGradient>
      <clipPath id="frame"><rect width="1480" height="720" rx="20"/></clipPath>
    </defs><g clip-path="url(#frame)"><rect width="1480" height="720" fill="url(#sky)"/><circle cx="620" cy="390" r="330" fill="url(#glow)"/>"""]
    for i in range(34):
        out.append(f'<circle cx="{(i*211+37)%W}" cy="{(i*97+19)%250}" r="{.8+i%3*.3}" fill="#fff" opacity=".3"><animate attributeName="opacity" values=".15;.8;.15" dur="{2+i%5}s" repeatCount="indefinite"/></circle>')
    out += [f'<text x="44" y="58" font-family="monospace" font-size="15" fill="{accent}">~/year-in-code</text>',
            f'<text x="44" y="120" font-family="Arial" font-size="48" font-weight="800" fill="#fff">{data["total"]:,}</text>',
            f'<text x="46" y="151" font-family="Arial" font-size="16" fill="#aeb8d4">contributions in the last 12 months · {data["active"]} active days</text>',
            '<text x="46" y="184" font-family="monospace" font-size="12" fill="#7280a7">one building per day · taller buildings mean more contributions</text>']
    tiles = [("COMMITS", data["commits"]), ("PULL REQUESTS", data["prs"]),
             ("STARS", data["stars"]), ("FORKS", data["forks"]),
             ("PUBLIC REPOS", data["repos"]), ("BEST STREAK", f'{data["streak"]} days')]
    for i, (label, value) in enumerate(tiles):
        x, y = 1040 + i % 2 * 188, 70 + i // 2 * 92
        out.append(f'<rect x="{x}" y="{y}" width="174" height="72" rx="12" fill="#fff" fill-opacity=".05" stroke="#fff" stroke-opacity=".13"/>'
                   f'<text x="{x+13}" y="{y+23}" font-family="Arial" font-size="10" fill="#9da9c9">{label}</text>'
                   f'<text x="{x+13}" y="{y+54}" font-family="monospace" font-size="24" font-weight="700" fill="{accent if i < 2 else "#fff"}">{esc(value)}</text>')
    out.append('<text x="1040" y="370" font-family="Arial" font-size="16" font-weight="700" fill="#fff">Top languages</text>')
    total_size = sum(v["size"] for _, v in data["langs"]) or 1
    for i, (name, info) in enumerate(data["langs"][:5]):
        y = 403 + i * 34
        out.append(f'<circle cx="1048" cy="{y-4}" r="5" fill="{esc(info["color"])}"/>'
                   f'<text x="1062" y="{y}" font-family="Arial" font-size="13" fill="#dce4f5">{esc(name)}</text>'
                   f'<text x="1405" y="{y}" text-anchor="end" font-family="monospace" font-size="12" fill="#9da9c9">{info["size"]/total_size*100:.1f}%</text>')
    for col, week in enumerate(data["weeks"]):
        for day in week["contributionDays"]:
            row, count = day["weekday"], day["contributionCount"]
            x, y = ox + col * wx + row * dx, oy + col * wy + row * dy
            h = 2 if count == 0 else 7 + 55 * math.sqrt(count / maximum)
            shade = min(4, 1 + int(count / maximum * 4)) if count else 0
            hue = 92 - min(col / max(len(data["weeks"])-1, 1), 1) * 42
            top = "#27324a" if not count else f"hsl({hue:.0f},82%,{40+shade*7}%)"
            side = "#1a263c" if not count else f"hsl({hue:.0f},70%,{19+shade*5}%)"
            def p(c, r, lift=0):
                return (ox+c*wx+r*dx, oy+c*wy+r*dy-lift)
            a,b,c,d = p(col,row),p(col+1,row),p(col+1,row+1),p(col,row+1)
            ah,bh,ch,dh = p(col,row,h),p(col+1,row,h),p(col+1,row+1,h),p(col,row+1,h)
            fmt = lambda q: f"{q[0]:.1f},{q[1]:.1f}"
            pts = lambda q: " ".join(map(fmt,q))
            delay = .2 + col*.018 + row*.02
            out.append(f'<polygon points="{pts((b,c,c,b))}" fill="{side}"><animate attributeName="points" from="{pts((b,c,c,b))}" to="{pts((b,c,ch,bh))}" begin="{delay:.2f}s" dur=".6s" fill="freeze"/></polygon>'
                       f'<polygon points="{pts((d,c,c,d))}" fill="{side}"><animate attributeName="points" from="{pts((d,c,c,d))}" to="{pts((d,c,ch,dh))}" begin="{delay:.2f}s" dur=".6s" fill="freeze"/></polygon>'
                       f'<polygon points="{pts((a,b,c,d))}" fill="{top}" stroke="#d7ff3c" stroke-opacity=".1" stroke-width=".4"><animate attributeName="points" from="{pts((a,b,c,d))}" to="{pts((ah,bh,ch,dh))}" begin="{delay:.2f}s" dur=".6s" fill="freeze"/></polygon>')
    peak = data["peak"]
    out += [f'<text x="44" y="686" font-family="monospace" font-size="12" fill="#8491b7">best day · {esc(peak["date"])} · {peak["contributionCount"]} contributions</text>',
            f'<text x="1435" y="686" text-anchor="end" font-family="monospace" font-size="11" fill="#657297">updated {dt.date.today():%d %b %Y} · @{esc(data["login"])}</text>',
            '</g><rect x=".75" y=".75" width="1478.5" height="718.5" rx="20" fill="none" stroke="#fff" stroke-opacity=".14"/></svg>']
    return "".join(out)


def main():
    args = sys.argv[1:]
    accent = "#d7ff3c"
    if "--accent" in args:
        i = args.index("--accent")
        accent = args[i+1]
        del args[i:i+2]
    if len(args) != 2:
        raise SystemExit("Usage: python3 scripts/city.py USERNAME OUTPUT.svg [--accent #hex]")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required")
    data = fetch(args[0], token)
    os.makedirs(os.path.dirname(args[1]) or ".", exist_ok=True)
    with open(args[1], "w", encoding="utf-8") as f:
        f.write(render(data, accent))
    print(f'Generated {args[1]} ({data["total"]} contributions)')


if __name__ == "__main__":
    main()
