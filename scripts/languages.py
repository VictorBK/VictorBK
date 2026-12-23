"""Draw metrics/languages.svg from the language totals of all my repositories.

Private repositories count towards the totals, but no repository name is
fetched or written. Needs METRICS_TOKEN (classic token: repo, read:user).
"""
import json
import os
import sys
import urllib.request
from collections import Counter
from html import escape

OUTPUT = "metrics/languages.svg"
LIMIT = 8
# Markup, styling and config, which would drown out the programming languages.
IGNORED = {"html", "css", "scss", "blade", "dockerfile", "makefile", "shell"}
QUERY = """
query($after: String) {
  viewer {
    repositories(first: 50, after: $after, isFork: false,
                 ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]) {
      pageInfo { hasNextPage endCursor }
      nodes {
        languages(first: 100) { edges { size node { name color } } }
        sitePackages: object(expression: "HEAD:Lib/site-packages") { __typename }
        rootEnv: object(expression: "HEAD:pyvenv.cfg") { __typename }
        venv: object(expression: "HEAD:venv/pyvenv.cfg") { __typename }
        dotVenv: object(expression: "HEAD:.venv/pyvenv.cfg") { __typename }
        env: object(expression: "HEAD:env/pyvenv.cfg") { __typename }
      }
    }
  }
}"""


def fetch_page(token, after):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"after": after}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-languages"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors'][0].get('message')}")
    return body["data"]["viewer"]["repositories"]


def collect(token):
    sizes, colors, after = Counter(), {}, None
    while True:
        page = fetch_page(token, after)
        for repo in page["nodes"]:
            # A committed virtualenv makes pip and friends count as my Python.
            has_virtualenv = any(
                repo[key] for key in ("sitePackages", "rootEnv", "venv", "dotVenv", "env")
            )
            for edge in repo["languages"]["edges"]:
                name = edge["node"]["name"]
                if name == "Python" and has_virtualenv:
                    continue
                if name.lower() not in IGNORED:
                    sizes[name] += edge["size"]
                    colors[name] = edge["node"]["color"] or "#8b949e"
        if not page["pageInfo"]["hasNextPage"]:
            return sizes, colors
        after = page["pageInfo"]["endCursor"]


def render(sizes, colors):
    total = sum(sizes.values())
    rows = [(n, s / total, colors[n]) for n, s in sizes.most_common(LIMIT)]
    other = 1 - sum(share for _, share, _ in rows)
    if other >= 0.0005:
        rows.append(("Other", other, "#8b949e"))

    bar, legend, x = [], [], 0.0
    for i, (name, share, color) in enumerate(rows):
        width = share * 448
        bar.append(f'<rect x="{x:.2f}" width="{width:.2f}" height="10" fill="{color}"/>')
        x += width
        left, top = 16 + (i % 2) * 232, 84 + (i // 2) * 24
        legend.append(
            f'<circle cx="{left + 5}" cy="{top - 5}" r="5" fill="{color}"/>'
            f'<text x="{left + 18}" y="{top}">{escape(name)}</text>'
            f'<text x="{left + 208}" y="{top}" text-anchor="end">{share:.1%}</text>'
        )
    height = 84 + ((len(rows) - 1) // 2) * 24 + 20
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="{height}" viewBox="0 0 480 {height}" role="img" aria-label="Most used languages">
<style>text{{font:14px -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;fill:#777}}.title{{font-size:16px;fill:#0366d6}}@media(prefers-color-scheme:dark){{text{{fill:#9198a1}}.title{{fill:#58a6ff}}}}</style>
<text class="title" x="16" y="26">Most used languages</text>
<clipPath id="bar"><rect width="448" height="10" rx="5"/></clipPath>
<g transform="translate(16 42)" clip-path="url(#bar)">{"".join(bar)}</g>
{chr(10).join(legend)}
</svg>
"""


def main():
    token = os.environ.get("METRICS_TOKEN")
    if not token:
        sys.exit("METRICS_TOKEN is not set")
    sizes, colors = collect(token)
    if not sizes:
        sys.exit("No language data returned; keeping the existing chart")
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as file:
        file.write(render(sizes, colors))


if __name__ == "__main__":
    main()
