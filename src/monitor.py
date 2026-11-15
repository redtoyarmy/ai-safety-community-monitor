"""Local demo using completely synthetic content. No network/API calls."""
import json
import sys
from pathlib import Path

ALLOWED = {"netsec", "cybersecurity", "MachineLearning", "LocalLLaMA"}
KEYWORDS = {"sandbox", "containment", "agent", "injection", "shutdown", "cyber", "vulnerability"}


def rank(items):
    if not isinstance(items, list):
        raise ValueError("Input must be a JSON array of items")
    found = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Item {index + 1} must be an object")
        if not isinstance(item.get("subreddit"), str):
            raise ValueError(f"Item {index + 1}: subreddit must be a string")
        if item.get("subreddit") not in ALLOWED:
            continue
        for field in ("title", "url", "created_utc"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"Item {index + 1}: {field} must be a non-empty string")
        if not isinstance(item.get("body", ""), str):
            raise ValueError(f"Item {index + 1}: body must be a string")
        haystack = (item.get("title", "") + " " + item.get("body", "")).lower()
        score = sum(word in haystack for word in KEYWORDS)
        if score:
            found.append({"title": item["title"], "source_url": item["url"], "date": item["created_utc"], "topic_score": score})
    return sorted(found, key=lambda item: (-item["topic_score"], item["date"]))


def main(path):
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    print(json.dumps({"status": "synthetic offline demonstration", "results": rank(items)}, indent=2))


def cli(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("Usage: python -m src.monitor sample_data.json", file=sys.stderr)
        return 2
    try:
        main(args[0])
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
