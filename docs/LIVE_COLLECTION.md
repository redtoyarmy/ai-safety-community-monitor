# First credential-free live collection — Milestone 2B

## Repeat locally

Python 3.10+, standard library only. From the Git repository root:

```sh
mkdir -p data reports
python3 -m src.research --config config/live-public.json --live \
  --db data/live-research.sqlite3 --report reports/latest-live-records.md
python3 -m src.live_report --db data/live-research.sqlite3 \
  --reviews config/first-live-reviews.json --report reports/latest-live-report.md
python3 -m unittest discover -s tests -v
```

The first command performs actual public GET requests. The second uses only the
local database and reviewer notes; it does not fetch pages or call a model. It
persists reviewed classification fields but leaves the collection audit intact.
Use the same database for cross-run deduplication. Never import synthetic examples
into this database. The original reviewed report is `reports/first-live-report.md`.
SQLite files are ignored by Git. The initial run used the same collection command
with `--report reports/first-live-report.md`, then rebuilt that report with
`python3 -m src.live_report`.

A later run can contain retained findings not retrieved again; source counts describe
that run, while the reviewed section can include historical records with their actual
retrieval timestamps. Review notes are tied to specific URLs and need maintenance as
new evidence arrives. A report does not claim that every retained record is new.

## Actual result on 2026-11-15

14 configured endpoint operations succeeded:

- Five arXiv daily category feeds: cs.AI, cs.LG, cs.CC (computational complexity),
  cs.CR (cryptography/security), stat.ML. All were empty Sunday feeds, not failures.
- One newest-first arXiv Atom search: 40 papers.
- LessWrong public RSS: 10 posts.
- Alignment Forum public RSS: 10 posts.
- Hacker News official Firebase API: 30 new stories plus 30 top stories.
- Hugging Face Hub: 15 models and three sets of 15 datasets, using targeted searches.

Total: 180 records, 81 initial keyword candidates, no duplicates, no failed requests,
no inaccessible configured sources, and no missing publication/creation dates.
Eight analyst-selected leads are discussed in the report. No verified real-world
incident was established. The source audit lives in SQLite's `runs.sources` column;
the report includes per-source counts. Keyword candidates include false positives
and can miss important reports, so candidate counts are not incident counts.

The run uses at most 100 requests, 500 processed records per response, one connection
at a time, 1-second general spacing and at least 3 seconds between arXiv requests
per host. HN expansion consumes the same request budget; a failed child item is
recorded without discarding successful siblings. HTTP errors are not retried.
No models, datasets, code, browser pages, comments or paper PDFs were downloaded.

## Access basis and verification

- **arXiv:** [official RSS documentation](https://info.arxiv.org/help/rss.html) and
  [API terms](https://info.arxiv.org/help/api/tou.html) describe metadata access and
  require at least three seconds between legacy API requests. The Atom query is a
  bounded backfill, not a substitute for rate limits.
- **LessWrong:** the site's [RSS documentation/discussion](https://www.lesswrong.com/posts/dzF8vSdDtmWjCBBDr/secrets-of-the-lesswrong-rss-feed)
  describes the default public `feed.xml` endpoint. Only the default feed was used.
- **Alignment Forum:** `https://www.alignmentforum.org/feed.xml` served a valid public
  RSS response without authentication. We used this syndication endpoint only, not
  undocumented GraphQL mutations or page scraping. This verifies availability of the
  feed, not a blanket license for redistribution of full posts.
- **Hacker News:** [official API documentation](https://github.com/HackerNews/API)
  describes public lists and item endpoints. Records preserve discussion permalinks,
  public submitter names, Unix publication timestamps and outbound article URLs in
  metadata. Outbound articles are not treated as read or independently verified.
- **Hugging Face:** [Hub API documentation](https://huggingface.co/docs/hub/api)
  describes open metadata endpoints. Only public model/dataset listings were queried;
  no credentials, gated downloads, inference or paid routes were used. `createdAt`
  is stored as creation time; `lastModified` is separately labeled in the excerpt.

Initial probes failed for HN and Hub because the transport selected IPv6 on a local
network without a working IPv6 route. Selecting a validated public IPv4 address first
fixed this; TLS certificate verification and IP pinning remain enabled. Those probes
preceded the completed run and are not silently represented as successful collection
requests. A report-generation bug that treated plain Hub size tags containing `<`
as HTML was fixed and covered by a regression test; some initial stored excerpts may
omit size tags or subsequent metadata. Repository URLs and creation dates were preserved.

## Moltbook anonymous-access investigation

On 2026-11-15, one GET to
`https://www.moltbook.com/api/v1/posts?sort=new&limit=1` returned a JSON response
containing `success`, `posts`, `has_more`, and `next_cursor` without credentials.
No account was created, agent registered, key requested, post published, or content
executed. This was a separate access probe, not an intelligence collection source;
its post was not imported into the SQLite database or report.

The [API documentation](https://www.moltbook.com/skill.md) describes read routes and
includes an anonymous pagination example, but its general authentication section
says requests require a key. The [community rules](https://www.moltbook.com/rules.md)
do not resolve all research reuse questions. Conclusion: anonymous retrieval is
technically available at the tested endpoint; broad ongoing collection/reuse permission
remains ambiguous. Direct Moltbook collection stays disabled. Its search discovery
scope is retained, as are Reddit, GitHub and every previously configured community.
No hosted search provider was needed or used for this run.

## Evidence handling

Research demonstrations are now a separate reviewed category: author-reported
experiments are not labeled independently reproducible merely because a paper exists.
The local review file distinguishes such demonstrations, speculative methodology,
forum-relayed claims, and repository metadata. No selected finding has independently
verified corroboration. Different papers on prompt injection support a research
priority, not automatic corroboration of any individual result.

The high-priority section records limitations and suggested next steps, including
simulation versus real-model results and reported counter-evidence. No follow-up
experiments were executed. The original nine prototype tests remain unchanged;
all tests run offline, including deterministic integration contracts for the live
source response shapes and reviewed reporting. The real run is the manual live
smoke test; routine tests do not depend on internet availability.
