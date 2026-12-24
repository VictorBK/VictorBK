"""Minimal GitHub GraphQL client shared by the chart scripts."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

ATTEMPTS = 4


def graphql(query, **variables):
    token = os.environ.get("METRICS_TOKEN")
    if not token:
        sys.exit("METRICS_TOKEN is not set")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-charts"},
    )
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.load(response)
            break
        except (urllib.error.URLError, TimeoutError) as error:
            # Server errors and timeouts usually pass; a rejected token does not.
            if attempt == ATTEMPTS or getattr(error, "code", 500) < 500:
                raise
            time.sleep(5 * attempt)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors'][0].get('message')}")
    return body["data"]
