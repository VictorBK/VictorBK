"""Minimal GitHub GraphQL client shared by the chart scripts."""
import json
import os
import sys
import urllib.request


def graphql(query, **variables):
    token = os.environ.get("METRICS_TOKEN")
    if not token:
        sys.exit("METRICS_TOKEN is not set")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-charts"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors'][0].get('message')}")
    return body["data"]
