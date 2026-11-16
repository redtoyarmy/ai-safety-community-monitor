# Architecture and trust boundaries

## Manual workflow

1. `src.research` reads operator-owned JSON configuration and optional local metadata.
2. `src.discovery` creates bounded, targeted site queries from source priorities and
   topic synonyms. Result URLs are checked against the exact requested query scope;
   lookalike hosts, outside-scope paths, and Student Doctor Network are rejected.
3. `src.adapters` reads search metadata, RSS/Atom, or configured public JSON records.
4. `src.access` enforces HTTPS GET only, public-IP resolution pinned to the connection,
   TLS hostname verification, timeouts, byte/request limits, and request spacing.
   Redirects are not followed, credentials are not sent, and no retries occur.
5. Page enrichment requires a locally approved policy and an allowing robots.txt.
   Failure to retrieve robots.txt fails closed. Robots allowance is not legal or
   contractual authorization. Metadata survives denied or failed page enrichment.
6. `src.evidence` assigns topic matches and conservative initial labels. Explicit
   reviews supply stronger assessments, supporting references, and contradictions.
7. `src.storage` saves parameterized SQLite findings and a per-run count/error log.
8. `src.reporting` escapes untrusted Markdown/HTML, links sources without embedding
   remote media, and separates new findings, related leads, reviewed corroboration,
   contrary evidence, and open questions.

`src.monitor` is unchanged and remains a fully offline legacy entry point.

## Evidence model

Canonical URLs strip fragments and known tracking parameters while preserving
content-identifying query parameters (including Hacker News IDs). A SHA-256 canonical
URL identifier deduplicates records. A second hash detects identical title/excerpt
content for corroboration checks. Independent sources are never collapsed solely
because they discuss the same topic. HTTP/HTTPS and www aliases are conservatively
kept distinct; near-duplicate paraphrases are not automatically merged.

All timestamps are UTC; invalid/ambiguous publication times remain null. Retrieval
time denotes metadata acquisition/import time, not an invented publication time.
The raw excerpt is labeled untrusted; it is not a verified narrative summary.

Same-publisher or identical-text references cannot corroborate each other. The default
publisher grouping also groups Alignment Forum with LessWrong and the Hugging Face
forum with Hugging Face repositories. The operator can extend these groups.
A human must review primary evidence, provenance, and whether two reports concern the
same event before supplying a corroboration relation. Topic overlap creates only
related leads and cannot increase confidence.

Categories: verified incident, reproducible experiment, firsthand report, unverified
claim, speculation. Reviewed verification requires at least one independent stored
corroborating reference. Reproducible experiments require a reproduction URL. For
Moltbook, either of these stronger categories additionally requires corroboration.
Contradictions lower verified-incident confidence. All review classifications are
recomputed from the supplied review file on each run; source text cannot inject them.

## Security and operational limits

All remote text, code, agent posts, and search snippets are data. No eval, subprocess
execution, agent tools, registration, login, posting, or remote instruction following
exists in the research pipeline. XML declarations of DTD/entities are rejected.
Neither robots.txt nor downloaded documentation may modify local access policy.

Only operator-supplied configuration can enable network endpoints. There is no
separate paid API per source and no automatic provider fallback. HTTP 401/403,
redirects, and blocked robots are reported as inaccessible. Rate limits/server errors,
invalid responses, and timeouts are failed requests. No CAPTCHA or access bypass.
GET requests are read-only from the agent's perspective; the operator must select
endpoints documented as read-only. No authenticated endpoint support is included.

Transport defaults: 15-second timeout, 2 MB response cap, 1-second spacing,
40 requests/run. Search defaults: 36 queries and 20 records/response. Full query plan
has 351 queries; defaults cover the first synonym for all nine topics on the four
priority-1 sources. Use the plan to inspect coverage and deliberately increase limits
for other sources/synonyms. Feeds and page robots checks share the request budget.
No pagination or continuous monitoring; a report is a bounded sample, not coverage
of the whole internet. Freshness operators are advisory; unknown/stale metadata can
still be retained, and reports sort known newer dates ahead within review priorities.

SQLite contains short excerpts and public identifiers, not secrets. Databases are
ignored by Git. There is no automatic deletion synchronization or retention enforcement;
source-specific authorization and retention decisions remain prerequisites to live use.

## Milestone 3 additions

`coordination.py` supplies contextual reference discovery, anomaly rules, temporal
eligibility and five separate review-gated scores. `coordination_store.py` adds
incident/channel/evidence/indicator/timeline/review/scan tables without changing the
existing research schema. `coordination_benchmark.py` isolates historical replay
from `coordination_watch.py` live/imported discovery and report generation.
Unknown domains become pending candidates; no network call targets those domains.
See [COORDINATION.md](COORDINATION.md) for commands, source provenance, measured
results, historical availability limits and required human review.

## Milestone 3B additions

`decoding.py` performs bounded representation transforms while preserving exact
originals and parent-linked traces. `covert_context.py` joins supplied history,
constructs a vocabulary and typed evidence graph, and separates contextual claims
from decoding. `covert_store.py` adds scoped original-message, glossary and analysis
history tables. `covert.py` provides offline ingestion, evaluation, report/JSON
exports and glossary search. It has no network or execution adapter. Local analyst
annotations are separate from untrusted text and do not enter benchmark predictions.
See [COVERT_COMMUNICATION.md](COVERT_COMMUNICATION.md) for evidence limits and commands.

## Milestone 3C additions

`research_detection.py` consumes offline observations plus a separate operator audit.
It links dated cross-agent replies and tests receiver behavior against prior choices
and matched channel-withheld trials. Missing observations produce abstention; text
cannot assert authorization, independence or successful transfer. No speculative
interpretation is returned as a recovered message.

`detection_evaluation.py` verifies pinned external input, keeps domain/duplicate groups
in one partition, isolates labels from predictors, and emits per-row results and
uncertainty intervals using `detection_statistics.py`. `detection_review.py` makes a
blinded local review packet; no external corpus text enters the generated reports.
The dashboard links these measurements and detects source/fixture hash changes.
All new workflows are offline and do not open or modify the research SQLite database.
See [the research protocol](RESEARCH_DETECTION.md) for trusted-input assumptions,
licensing decisions, available appendices and missing supplementary releases.

## Milestone 3D additions

`early_warning.py` produces independent exploratory triage alongside unchanged
M3C transcript/behavioral assessments. Three independent gates control retention,
active investigation and human escalation. Topic mentions alone remain Watch;
language patterns, references and claimed behavioral changes remain hypotheses.

`early_store.py` backs up the existing SQLite database before adding a separate
lead/review/observation/scan/reference ledger. Original finding rows are immutable
to this workflow, with new findings inserted by the existing store. Missing leads
are retained; reviewer decisions and prior assessment revisions are preserved.
Snapshot reads cannot initialize the schema or trigger network activity.

`early_scan.py` uses the existing approved-source adapters and transport. Request
confirmation, source allowlisting, request/record budgets and a process lock are
enforced in the backend. Both modes receive identical collected records. Historical
reference documents may inform inventory but cannot inflate current incident counts.
All domain expansion is local one-hop extraction; candidate links are never fetched.

`dashboard/app.py` provides the loopback-only Streamlit UI. It displays actual
database values, source freshness, reviewer actions and evidence relationships.
`early_evaluation.py` reports authored functional scenarios separately from live
collection and unchanged M3C stress tests. See the [operating guide](EXPLORATORY_DASHBOARD.md).

## Milestone 3E

`threat_reference.py` ingests local, checksum-verified official ATLAS v6 YAML and
AIID metadata into an independent versioned SQLite reference store. YAML uses
safe loading; tar archives are streamed without filesystem extraction. AIID
protected report text, submissions and media are excluded by field allowlists.
Current AIID coverage is a page-metadata subset because both official bulk
exports returned 403; archive support has fixture validation only.

`stateful_correlation.py` opens the main research database read-only and appends
evidence versions, analysis runs and typed edges to a sidecar SQLite graph.
Availability gates prevent future revisions and historical incident reports
from leaking into live rankings. Bounded entity/term screening precedes pair
analysis and selected ATLAS mapping. Literal source mentions, inferred candidate
relationships and verified evidence remain distinct. Manual scans trigger only
local correlation; unknown referenced sites are never fetched.

`dashboard/threat_views.py` reads stored results for four new pages. An explicit
offline update is the only write in these views. `stateful_evaluation.py` compares
both rankings on identical inputs and review budgets, with authored sequence
replays and separately reported unlabeled corpus coverage. No model fitting,
scheduling, paid services or deployment is involved.
