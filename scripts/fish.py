"""Draw an animated fish tank; its food dots exist only on zero-contribution days."""
import html
import math
import os
import sys
from city import fetch

PITCH, CELL, GX, GY = 18, 13, 34, 72
SPEED = 95.0


def esc(value):
    return html.escape(str(value), quote=True)


def render(data):
    weeks = data["weeks"]
    columns = len(weeks)
    width, height = GX * 2 + columns * PITCH, 260
    days = []
    for col, week in enumerate(weeks):
        for day in week["contributionDays"]:
            days.append((col, day["weekday"], day["contributionCount"]))
    empty = [(c, r) for c, r, n in days if n == 0]
    active = len(days) - len(empty)

    def center(point):
        c, r = point
        return GX + c * PITCH + CELL / 2, GY + r * PITCH + CELL / 2

    points = [(-35.0, GY + 3 * PITCH + CELL / 2)] + [center(p) for p in empty]
    points.append((width + 35.0, points[-1][1]))
    cumulative = [0.0]
    for a, b in zip(points, points[1:]):
        cumulative.append(cumulative[-1] + math.dist(a, b))
    total = cumulative[-1] or 1
    duration = max(35, total / SPEED)
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    foods = {point: min(.95, cumulative[i + 1] / total) for i, point in enumerate(empty)}
    maximum = max((d["contributionCount"] for d in data["days"]), default=1) or 1

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Animated fish eats empty days in {esc(data["login"])} GitHub contribution graph">',
    """<defs>
      <linearGradient id="tank" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#121a46"/><stop offset="1" stop-color="#05141c"/></linearGradient>
      <linearGradient id="fishbody" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ffd078"/><stop offset="1" stop-color="#ff713c"/></linearGradient>
      <clipPath id="clip"><rect width="100%" height="100%" rx="18"/></clipPath>
    </defs><g clip-path="url(#clip)"><rect width="100%" height="100%" fill="url(#tank)"/>"""]
    for i in range(8):
        x = 25 + (i * 127) % (width - 40)
        out.append(f'<circle cx="{x}" cy="270" r="{1.5+i%3*.5}" fill="none" stroke="#bfefff" stroke-opacity=".42"><animate attributeName="cy" values="270;-10" dur="{7+i%4}s" begin="{i*.8}s" repeatCount="indefinite"/></circle>')
    for col, row, count in days:
        x, y = GX + col * PITCH, GY + row * PITCH
        shade = ["#27324a", "#426511", "#679719", "#9ecb28", "#d7ff3c"][min(4, 1 + int(count / maximum * 4))] if count else "#fff"
        opacity = ".95" if count else ".09"
        out.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{shade}" fill-opacity="{opacity}"/>')
    for point, arrival in foods.items():
        x, y = center(point)
        gone = min(arrival + .012, .98)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="#a8f0ff"><animate attributeName="opacity" values="1;1;0;0;1" keyTimes="0;{arrival:.4f};{gone:.4f};.99;1" dur="{duration:.2f}s" repeatCount="indefinite"/></circle>')

    fish = ('<polygon points="-15,0 -31,-12 -28,0 -31,12" fill="#ff8b42">'
            '<animateTransform attributeName="transform" type="rotate" values="-12 -15 0;12 -15 0;-12 -15 0" dur=".65s" repeatCount="indefinite"/></polygon>'
            '<ellipse cx="-1" cy="0" rx="17" ry="10" fill="url(#fishbody)"/>'
            '<path d="M-8 -8 Q-4 0 -8 8" fill="none" stroke="#fff" stroke-opacity=".5"/>'
            '<circle cx="9" cy="-3" r="2.5" fill="#fff"/><circle cx="9.8" cy="-3" r="1.2" fill="#11172b"/>')
    out.append(f'<g>{fish}<animateMotion path="{path}" rotate="auto" dur="{duration:.2f}s" repeatCount="indefinite"/></g>')
    out += [f'<text x="{GX}" y="34" font-family="monospace" font-size="13" font-weight="700" fill="#d7ff3c">~/fish-tank</text>',
            f'<text x="{width-GX}" y="34" text-anchor="end" font-family="monospace" font-size="11" fill="#9aa8ce">the fish snacks only on empty days · commits stay untouched</text>',
            f'<text x="{GX}" y="244" font-family="monospace" font-size="11" fill="#9aa8ce">{active} active days · {data["total"]:,} contributions · {len(empty)} empty days</text>',
            f'<text x="{width-GX}" y="244" text-anchor="end" font-family="monospace" font-size="10" fill="#68779f">updated daily · @{esc(data["login"])}</text>',
            f'</g><rect x=".75" y=".75" width="{width-1.5}" height="{height-1.5}" rx="18" fill="none" stroke="#fff" stroke-opacity=".14"/></svg>']
    return "".join(out)


def main():
    args = sys.argv[1:]
    if "--accent" in args:
        i = args.index("--accent")
        del args[i:i+2]
    if len(args) != 2:
        raise SystemExit("Usage: python3 scripts/fish.py USERNAME OUTPUT.svg [--accent #hex]")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required")
    data = fetch(args[0], token)
    os.makedirs(os.path.dirname(args[1]) or ".", exist_ok=True)
    with open(args[1], "w", encoding="utf-8") as f:
        f.write(render(data))
    print(f'Generated {args[1]} ({len(data["days"])-sum(1 for d in data["days"] if d["contributionCount"])} empty days)')


if __name__ == "__main__":
    main()
