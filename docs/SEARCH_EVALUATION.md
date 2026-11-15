# Practical broad-search discovery assessment

Reviewed November 15, 2026. No account, paid request, deployment or scheduled run
was created. The local CLI still has no configured search provider. Interactive
web searches used during this audit do not establish autonomous CLI coverage.

## Recommendation

Use a small, **manually invoked official search API** once the user authorizes an
account and any costs. Brave's Search plan currently lists **$5 per 1,000 requests**
and **$5 monthly credits**; credentials and account terms must be verified before
activation. The landing page also advertises a larger cross-product promotional
allowance, so do not assume that applies to this Search plan. Twenty requests per
manual run, four runs, would be $0.40 gross before credits; no such runs are
scheduled or authorized here. Source: [official Search pricing](https://brave.com/search/api/).

An official index provides a more predictable operational path than scraping
search-result HTML or hopping between unaffiliated public metasearch instances.
A Brave adapter is not implemented or activated in this review. Implementation
would require an environment-only key, documented read-only endpoint, hard local
request cap, no automatic retry, spend accounting, and a disabled-by-default
configuration. Search metadata would never authorize collection from a new site.

## Existing zero-new-credential option

The repository already supports SearXNG JSON search. Use it only when an instance
operator explicitly permits the intended automated API usage and its configured
engines comply with upstream terms. Public availability alone is not permission.
The [official API documentation](https://docs.searxng.org/dev/search_api.html)
warns that many public instances disable JSON and return 403 for disabled formats.
The [server documentation](https://docs.searxng.org/admin/settings/settings_server)
also documents request limiting. Do not spoof a browser, bypass a challenge or
rotate through instances after denial. Self-hosting adds operations and upstream
access questions; it is not approved or deployed here.

Until an endpoint is authorized, manual search-result metadata import is the
working no-new-account fallback. Existing CLI `--input` supports actual search
metadata. It is intermittent analyst coverage, not a continuous web index.

## Search protocol and implementation improvements

Keep six unscoped queries aimed at communication, wiki reuse, answer sharing and
moderation response; retain known-community queries as a comparison. Do not
restrict discovery solely to known domains. A recent publication filter narrows
results but does not establish recent underlying activity. Store query, retrieval
time, source URL, publication claim and event date separately; unknown dates stay
unknown. Search snippets and repeated articles must share dependency provenance.

The scan now records planned, attempted, successful and budget-skipped queries.
It reserves at least one request per configured source before running search:
with the existing 12-request cap and five configured one-request sources, at most
7 search queries can run. This fixes search exhausting the shared budget before
feeds are read. Multi-request sources require a larger explicit budget. Search
publication dates are now retained instead of dropped.

Measure a preregistered sequence of manual runs: yield of genuinely unseen
candidate domains, reviewed relevance/false positives, origin-group diversity,
latency from independently verified publication, failed/denied requests and
requests per reviewed useful lead. Keep a held-out query/event set. Count newly
indexed historical investigations and post-publicity boards separately from
contemporaneous activity. Do not call a newly found domain an early warning
without dated primary observations.
