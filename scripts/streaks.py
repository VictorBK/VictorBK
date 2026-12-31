"""Draw metrics/streaks.svg: all-time streaks and contributions by year.

Also writes the numbers for the README badges, which shields.io reads as JSON.

Counts private contributions, but only daily totals are fetched. A streak is a
run of days with at least one contribution of any kind.
"""
import json
import os
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from github_api import graphql

OUTPUT = "metrics/streaks.svg"
BADGES = "metrics/badge-{}.json"
TOP = 5
# GitHub dates commits in their own timezone, so "today" must be local, not UTC.
TIMEZONE = ZoneInfo("Africa/Nairobi")
QUERY = """
query($from: DateTime!, $to: DateTime!) {
  viewer {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def collect(today):
    created = graphql("{ viewer { createdAt } }")["viewer"]["createdAt"]
    joined = date.fromisoformat(created[:10])
    days = {}
    for year in range(joined.year, today.year + 1):
        data = graphql(QUERY, **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
        calendar = data["viewer"]["contributionsCollection"]["contributionCalendar"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                when = date.fromisoformat(day["date"])
                if when.year == year and joined <= when <= today:
                    days[when] = day["contributionCount"]
    return days


def find_streaks(days):
    """Return [(first day, last day)] in date order."""
    streaks = []
    for day in sorted(d for d, count in days.items() if count):
        if streaks and day - streaks[-1][1] == timedelta(days=1):
            streaks[-1] = (streaks[-1][0], day)
        else:
            streaks.append((day, day))
    return streaks


def length(streak):
    return (streak[1] - streak[0]).days + 1


def fmt(day):
    return f"{day.day} {day:%b %Y}"


def plural(count):
    return f"{count:,} day{'' if count == 1 else 's'}"


def render(days, today):
    streaks = find_streaks(days)
    ranked = sorted(streaks, key=length, reverse=True)
    best = ranked[0]
    # A day without contributions yet does not end the streak until it is over.
    current = streaks[-1] if streaks[-1][1] >= today - timedelta(days=1) else None
    busiest = max(days, key=days.get)
    years = {}
    for day, count in days.items():
        years[day.year] = years.get(day.year, 0) + count

    total = sum(years.values())
    out = []
    tiles = [
        ("Longest streak", plural(length(best)), f"{fmt(best[0])} – {fmt(best[1])}"),
        ("Current streak", plural(length(current) if current else 0),
         f"since {fmt(current[0])}" if current else ""),
        ("Busiest day", f"{days[busiest]:,}", f"contributions, {fmt(busiest)}"),
    ]
    for x, (label, value, note) in zip((16, 188, 336), tiles):
        out.append(f'<text x="{x}" y="58">{label}</text>'
                   f'<text class="value" x="{x}" y="86">{value}</text>'
                   f'<text class="note" x="{x}" y="105">{note}</text>')

    out.append(f'<text class="head" x="16" y="142">Contributions by year ({total:,} in total, {total / len(days):.1f} a day)</text>')
    slot, base, tall = 448 / len(years), 264, 90
    width = min(40, slot * 0.6)
    peak = max(years.values())
    for i, (year, count) in enumerate(sorted(years.items())):
        mid = 16 + slot * (i + 0.5)
        h = max(count / peak * tall, 1)
        r = min(4, h)
        out.append(f'<path class="bar" d="M{mid - width / 2:.1f} {base}v{-(h - r):.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}'
                   f'h{width - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{h - r:.1f}z"/>'
                   f'<text class="strong" x="{mid:.1f}" y="{base - h - 6:.1f}" text-anchor="middle">{count:,}</text>'
                   f'<text x="{mid:.1f}" y="{base + 18}" text-anchor="middle">{year}{" so far" if year == today.year else ""}</text>')
    out.append(f'<path class="axis" d="M16 {base + .5}h448"/>')

    out.append('<text class="head" x="16" y="320">Longest streaks</text>')
    top = ranked[:TOP]
    for i, streak in enumerate(top):
        y, n = 346 + i * 24, length(streak)
        w = max(n / length(best) * 200, 2)
        r = min(4, w / 2)
        dates = f"{fmt(streak[0])} – {'now' if streak == current else fmt(streak[1])}"
        out.append(f'<text class="small" x="16" y="{y}">{dates}</text>'
                   f'<path class="bar" d="M194 {y - 10}h{w - r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{12 - 2 * r:.1f}q0 {r:.1f} {-r:.1f} {r:.1f}H194z"/>'
                   f'<text class="strong" x="{194 + w + 8:.1f}" y="{y}">{plural(n)}</text>')
    height = 346 + (len(top) - 1) * 24 + 20
    label = f"All-time activity: longest streak {plural(length(best))}, {total:,} contributions"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="{height}" viewBox="0 0 480 {height}" role="img" aria-label="{label}">
<style>
text{{font:13px -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;fill:#59636e}}
.title{{font-size:16px;fill:#0366d6}}.value{{font-size:24px;font-weight:600;fill:#1f2328}}.note{{font-size:11px}}.small{{font-size:12px}}
.head,.strong{{font-weight:600;fill:#1f2328}}.bar{{fill:#0969da}}.axis{{stroke:#d1d9e0}}
@media(prefers-color-scheme:dark){{text{{fill:#9198a1}}.title{{fill:#58a6ff}}.value,.head,.strong{{fill:#f0f6fc}}.bar{{fill:#4493f8}}.axis{{stroke:#3d444d}}}}
</style>
<text class="title" x="16" y="26">All-time activity</text>
{chr(10).join(out)}
</svg>
"""


def badges(days):
    """Return {name: shields.io endpoint badge}."""
    longest = max(length(streak) for streak in find_streaks(days))
    return {
        "contributions": {"schemaVersion": 1, "label": "contributions (all time)",
                          "message": f"{sum(days.values()):,}", "color": "0e75b6"},
        "streak": {"schemaVersion": 1, "label": "longest streak",
                   "message": plural(longest), "color": "d73a49"},
    }


def main():
    today = datetime.now(TIMEZONE).date()
    days = collect(today)
    if not any(days.values()):
        raise SystemExit("No contribution data returned; keeping the existing chart")
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as file:
        file.write(render(days, today))
    for name, badge in badges(days).items():
        with open(BADGES.format(name), "w", encoding="utf-8") as file:
            json.dump(badge, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    main()
