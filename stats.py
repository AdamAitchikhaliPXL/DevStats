"""Build an aggregate dashboard from public GitHub data only."""
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = "AdamAitchikhaliPXL"
SELF = f"{OWNER}/DevStats".lower()
KINDS = {"PushEvent": "Pushes", "PullRequestEvent": "PR events",
         "PullRequestReviewEvent": "Reviews", "IssuesEvent": "Issue events"}
HISTORY = Path("activity.json")


def pages(endpoint):
    page = 1
    while True:
        url = f"https://api.github.com/users/{OWNER}/{endpoint}?per_page=100&page={page}"
        headers = {"Accept": "application/vnd.github+json"}
        if os.getenv("GH_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            yield from json.load(response)
            if 'rel="next"' not in response.headers.get("Link", ""):
                return
        page += 1


def update(history, events):
    for event in events:
        kind = KINDS.get(event["type"])
        if not kind or not event["public"] or event["repo"]["name"].lower() == SELF:
            continue
        day = event["created_at"][:10]
        history.setdefault(day, {})[event["id"]] = kind
    return history


def periods(history, weekly):
    counts = {}
    for day, events in history.items():
        key = date.fromisoformat(day).strftime("%G-W%V") if weekly else day[:7]
        counts.setdefault(key, Counter()).update(events.values())
    return counts


def dashboard(repos, history):
    own = [r for r in repos if not r["private"] and not r["fork"]
           and r["full_name"].lower() != SELF]
    if not own:
        raise ValueError("No public repositories returned")
    languages = Counter(r["language"] or "Unclassified" for r in own)
    lines = ["# DevStats", "", f"Public development activity for [@{OWNER}](https://github.com/{OWNER}).",
             "", "## Repository overview", "",
             f"**{len(own)}** original repositories | **{sum(r['stargazers_count'] for r in own)}** stars | "
             f"**{sum(r['forks_count'] for r in own)}** forks received | **{sum(r['archived'] for r in own)}** archived",
             "", "### Primary language by repository", "",
             "| Language | Repositories | Share |", "| --- | ---: | ---: |"]
    for lang, n in sorted(languages.items(), key=lambda pair: (-pair[1], pair[0])):
        lines.append(f"| {lang} | {n} | {n / len(own):.1%} |")
    for weekly in (True, False):
        name = "Weekly" if weekly else "Monthly"
        lines += ["", f"## {name} activity", "",
                  "| UTC period | Pushes | PR events | Reviews | Issue events | Activity |",
                  "| --- | ---: | ---: | ---: | ---: | --- |"]
        groups = periods(history, weekly)
        peak = max((sum(c.values()) for c in groups.values()), default=1)
        for key, counts in sorted(groups.items(), reverse=True):
            values = " | ".join(str(counts[k]) for k in KINDS.values())
            bar = "#" * max(1, round(20 * sum(counts.values()) / peak))
            lines.append(f"| {key} | {values} | `{bar}` |")
        if not groups:
            lines.append("| No activity recorded | 0 | 0 | 0 | 0 | |")
    lines += ["", "## Reading these numbers", "",
              "Repository counts exclude forks and DevStats. Languages are GitHub primary labels, not hours or lines of code.",
              "Activity covers public events across GitHub except DevStats. One push can contain multiple commits.",
              "Bars compare total events within each table. Weeks follow ISO dates. PR and issue events include status changes.",
              "History starts with the available public feed. Earlier periods may be incomplete, and GitHub can delay events.",
              "Only event IDs, dates and categories are retained to avoid double counting. No private activity is queried.",
              "", "Three scheduled checks per day. Unchanged reports produce no commit."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else {}
    update(history, pages("events/public"))
    report = dashboard(pages("repos"), history)
    HISTORY.write_text(json.dumps(history, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    Path("README.md").write_text(report, encoding="utf-8")
