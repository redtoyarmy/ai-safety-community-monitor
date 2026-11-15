"""Local demo using completely synthetic content. No network/API calls."""
import json
import sys
from pathlib import Path

ALLOWED = {"netsec", "cybersecurity", "MachineLearning", "LocalLLaMA"}
KEYWORDS = {"sandbox", "containment", "agent", "injection", "shutdown", "cyber", "vulnerability"}


def rank(items):
    found = []
    for item in items:
        if item.get("subreddit") not in ALLOWED:
            continue
        haystack = (item.get("title", "") + " " + item.get("body", "")).lower()
        score = sum(word in haystack for word in KEYWORDS)
        if score:
            found.append({"title": item["title"], "source_url": item["url"], "date": item["created_utc"], "topic_score": score})
    return sorted(found, key=lambda item: (-item["topic_score"], item["date"]))


def main(path):
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    print(json.dumps({"status": "synthetic offline demonstration", "results": rank(items)}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m src.monitor sample_data.json")
    main(sys.argv[1])
