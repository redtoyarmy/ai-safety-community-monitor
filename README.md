# AI Safety Community Monitor — offline design prototype

**Status: pre-implementation / synthetic-data only.** This is a demonstration for an individual Reddit Data API access request. It contains no Reddit client credentials, makes no network requests, does not scrape Reddit, and does not query any live Reddit endpoint.

## Proposed purpose

A single-user, noncommercial, read-only technical-discussion reading aid for a narrowly defined set of publicly accessible communities (initially r/netsec, r/cybersecurity, r/MachineLearning and r/LocalLLaMA), subject to Reddit's express authorization.

## What the demonstration does

- Loads wholly invented example items from `sample_data.json`.
- Ranks items for relevance to predefined AI safety/cybersecurity keywords.
- Emits a short source-link list with citations and timestamps.
- Uses only Python's standard library, and no external AI/LLM provider.

## Run the offline demonstration

Run these commands from the Git repository root. Python 3 is required; there
are no dependencies to install.

```sh
python3 -m src.monitor sample_data.json
python3 -m unittest discover -s tests -v
```

Input must be a JSON array of objects with a string `subreddit`. Items outside
the allowed communities are ignored. In-scope items require non-empty string
`title`, `url`, and `created_utc` fields; `body` is an optional string. Use
consistent UTC ISO 8601 timestamps as shown in the sample: ties are sorted by
timestamp text in ascending order. Each keyword scores once when it appears
anywhere in the title or body, ignoring case. Invalid input produces an error
on stderr and a nonzero exit status.

## Proposed live integration: NOT IMPLEMENTED

1. Obtain written Reddit Data API authorization for the exact Stage A scope.
2. Register an appropriate OAuth client; use a truthful Reddit-compliant User-Agent.
3. Retrieve fixed, bounded public post/comment listings only, limited to authorized subreddits and endpoints.
4. Process and filter content locally, retaining the minimum permitted information for the shortest feasible period.
5. Do not enable third-party ChatGPT/MCP processing of Reddit-derived data without separate explicit permission from Reddit and a vetted data-retention arrangement.

## Limits requested in draft application

- Four public subreddits.
- Once-daily run, plus at most four narrowly scoped on-demand queries.
- Up to 10 recent submissions per subreddit/day, at most eight threads and ten selected comments per thread.
- Target 20 API requests/day, hard limit of 25 including retries, or stricter if Reddit requires.
- No write actions, user profiling, DMs, ads, data resale, academic research publication, or model training.
- Content cache: planned 24-hour maximum (subject to approval) and deletion/retention compliance.

## Source and permission clarity

The demo is not a deployed app. It cannot demonstrate access to real Reddit content and does not claim any Reddit permission. Formal research or third-party AI processing may require a different program or written agreement. The accompanying PDFs ask Reddit to determine the appropriate route.

## References

- https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy
- https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data
- https://redditinc.com/policies/developer-terms
- https://redditinc.com/policies/data-api-terms
