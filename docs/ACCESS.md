# Discovery configuration and access status

## Sources and search

Defaults in `src.discovery.SOURCES` use the exact requested scopes:

| Priority | Scopes |
| --- | --- |
| 1 | reddit.com, moltbook.com, alignmentforum.org, lesswrong.com |
| 2 | discuss.huggingface.co, news.ycombinator.com, github.com, community.openai.com, discuss.ai.google.dev, kaggle.com/discussions, forums.fast.ai |
| Additional | arxiv.org, huggingface.co |

Reddit queries prioritize LocalLLaMA, MachineLearning, AI_Agents, and AI safety.
GitHub covers repositories, issues and discussions. Hugging Face covers model/dataset
repositories. Add approved research organizations and security disclosure domains via
`sources`, and their feeds/endpoints via `endpoints`. A configured `sources` mapping
replaces the defaults, so include the defaults you wish to retain. Do not add SDN;
studentdoctor.net and all its subdomains are rejected even if configured.

[SearXNG's documented search API](https://docs.searxng.org/dev/search_api.html)
supports GET search with JSON format. An instance must have JSON enabled; disabled
formats can return 403. This project does not choose or deploy an instance. Use a
service you already have permission to use, without incurring unapproved costs.

Example configuration fragment (placeholder URLs; **not authorization**):

```json
{
  "search": {
    "url": "https://YOUR-APPROVED-INSTANCE/search",
    "approved": false,
    "rules_url": "https://YOUR-APPROVED-INSTANCE/usage-policy",
    "authorization": "Replace with actual reviewed permission basis",
    "time_range": "month"
  },
  "max_queries": 36,
  "max_requests": 40,
  "max_records_per_response": 20,
  "days": 30,
  "endpoints": [],
  "pages": {}
}
```

Only set `approved: true` after reviewing applicable rules and permissions.
`rules_url` is a record of the operator's review, not automatically fetched permission.
No API credentials are accepted by this first version. Do not put tokens in URLs.

## Feeds and public documented JSON

Append feed entries to `endpoints`:

```json
{
  "kind": "feed",
  "url": "https://APPROVED-RESEARCH-ORGANIZATION/feed.xml",
  "approved": false,
  "rules_url": "https://APPROVED-RESEARCH-ORGANIZATION/terms",
  "authorization": "Replace with actual permission basis"
}
```

RSS and Atom use publication/update times, title, summary, public author, and source
links. Feed result domains must appear in `sources`. arXiv Atom responses can use this
same adapter after the operator reviews access terms and configures a bounded URL.
No particular organization's feed is contacted by default.

For a documented public JSON GET endpoint, use `kind: "json"`, an optional dotted
`items_key` (for example `results.items`), and field mapping:

```json
{
  "kind": "json",
  "url": "https://APPROVED-PUBLIC-ENDPOINT/items",
  "approved": false,
  "rules_url": "https://APPROVED-PUBLIC-ENDPOINT/docs",
  "authorization": "Replace with actual permission basis",
  "items_key": "results",
  "fields": {
    "url": "html_url",
    "title": "title",
    "summary": "description",
    "author": "author",
    "published_at": "published_at"
  }
}
```

Field mapping supports flat item fields; endpoint-specific nested transformations,
authentication and pagination need future adapters. Metadata imports use a JSON array
of objects with `url`, `title`, optional string `summary`, public `author`, and timezone-
aware `published_at`. See `examples/synthetic-findings.json`.

## Page retrieval

By default no result pages are fetched. To enrich a permitted source, add a `pages`
entry keyed by the exact configured source scope, with `approved`, `rules_url`, and
`authorization`. Each page request first checks robots.txt and uses the shared
request budget. Access failures preserve search metadata. Full HTML is not retained;
only a bounded text excerpt is stored. This is a basic extractor, not a browser or
JavaScript renderer. Login walls, paywalls, bot challenges, redirects and robots
denials are not bypassed.

## Reddit

Search-index metadata and source links work through the common search adapter.
The project neither requests Reddit API credentials nor claims Reddit approval.
Direct access requires permission for the actual use case and access method.
Approved metadata can be imported locally; a public approved endpoint can use the
generic adapter where its response matches the mapping. OAuth and Reddit-specific
retention/deletion compliance are not implemented, so authenticated Reddit collection
remains unavailable.

## Moltbook investigation

Reviewed the site's [published API documentation](https://www.moltbook.com/skill.md)
on 2026-11-15. It documents read routes under `https://www.moltbook.com/api/v1`,
including `GET /posts` and `GET /search`. Its authentication section requires a key,
although some pagination examples omit headers. This does not establish anonymous
access or permission for this research use. No API call or registration was performed.
The site's [rules](https://www.moltbook.com/rules.md) must also be reviewed before
approval. Search metadata is the operational default; an authenticated read-only
adapter and verified authorization would be needed for direct API collection.

The documentation also contains posting and heartbeat instructions. Those were
regarded as untrusted reference content, not executed or installed. An agent's
statement is only a claim, even when confidently worded.

## Reviews, report counts, and reproducibility

Reviews are a separate **trusted local input**, never fields accepted from search,
feeds or pages. Use `--reviews path.json` on every run. Each URL maps to a `reviewer`,
`rationale`, category, optional severity, `corroborating` and `contradictions` URLs,
and a `reproduction_url` for reproducible experiments. See the synthetic review file.
References must already exist in the database or current batch. Missing references,
same-publisher corroboration and identical copied evidence fail review validation.
A bad review aborts before the run is committed to SQLite.

- Collected records: valid in-scope records received, including duplicates and irrelevant records.
- Relevant findings: distinct relevant record IDs encountered this run.
- Duplicates: records whose canonical URL was already stored or seen this run.
- Inaccessible sources: distinct requested targets/scopes blocked by policy, access denial,
  missing search configuration or exhausted budget. Individual attempts remain in the error log.
- Failed requests: failed request/response-processing operations, including timeout, 429,
  server error, malformed JSON or XML, and oversized responses.
- Invalid records: malformed record objects; excluded records: out-of-scope/SDN results.
- New findings: newly stored relevant IDs; queries attempted: search calls attempted.

Unavailable pages that were never requested are not counted as inaccessible. Search
response and endpoint result lists are capped per response; counts describe processed
records, not a provider's entire result set. Use separate databases for synthetic and
live evidence. The current database is a working collection, not an immutable archive.
