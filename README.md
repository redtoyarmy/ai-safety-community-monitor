# AI Safety Community Monitor

A manually invoked, read-only AI research intelligence prototype using Python 3.10+
and the standard library. Milestone 2 adds search discovery, feed/endpoint ingestion,
SQLite evidence storage, conservative triage, and Markdown reporting. No dependency
installation is needed. Network access is off unless `--live` is supplied.

## Run locally

From the Git repository root:

```sh
python3 -m unittest discover -s tests -v
python3 -m src.monitor sample_data.json
python3 -m src.research --plan
python3 -m src.research --config examples/research-config.json \
  --input examples/synthetic-findings.json \
  --reviews examples/synthetic-reviews.json --synthetic \
  --db demo.sqlite3 --report demo-report.md
```

The first command runs both the original offline tests and the new research tests.
`src.monitor` remains the original synthetic demonstration. The research example
uses **invented records**, including fake URLs on real domains; do not cite them as
real incidents. `--synthetic` marks the report clearly. Keep synthetic and actual
research in separate databases. Re-running the example counts existing records as
duplicates and reports no new findings. Nothing fetches the example links offline.

## What is operational

- Query planning with the exact eleven requested community scopes, plus arXiv and
  Hugging Face repositories. Student Doctor Network is excluded at ingestion and
  query generation. All nine topic families have three synonym queries.
- One reusable SearXNG JSON search adapter, RSS and Atom parsing, configurable public
  JSON endpoint field mapping, and explicitly authorized webpage retrieval.
- Metadata-only operation when page retrieval is not configured or access fails.
- SQLite records with original/canonical URLs, source, public author/agent identifier,
  publication/retrieval/first-seen times, short excerpts, topics, severity, confidence,
  evidence category, corroboration, contradictions, and duplicate/content hashes.
- URL deduplication across runs, conservative topic-related cross-references, and
  local reviewer-supplied evidence assessments. No LLM or remote analysis service.
- Markdown reports containing new and retained findings, links, reviewed contradictory
  evidence, unresolved questions, counts, and collection limitations.

See [architecture](docs/ARCHITECTURE.md) and [access/configuration](docs/ACCESS.md).
The checked-in [synthetic report](examples/synthetic-report.md) demonstrates output.

## Live collection is opt-in

Configure a SearXNG instance you are authorized to use, and/or explicitly approved
feed or endpoint URLs. No default hosted service or paid account is selected.
`--live` permits only bounded HTTPS GETs; it does not grant permission to a website.
Review site rules and record the basis of authorization before enabling an adapter.

```sh
python3 -m src.research --config my-research-config.json --live \
  --db research.sqlite3 --report research-report.md
```

The sample config has no live endpoints. Direct Reddit access is disabled by default;
search metadata and links do not imply Reddit API permission. Authenticated Reddit
and Moltbook API clients are not implemented. No accounts are registered, posts made,
code executed, monitoring scheduled, or deployment performed by this project.

## Interpretation and limitations

Automatic labels are `unverified claim` or `speculation`; severity is `unassessed`.
Only an operator-authored review file can mark firsthand reports, reproducible
experiments, or verified incidents. A verified incident requires a reviewed independent
stored reference. Different domains alone do not prove independence: the reviewer
must check provenance. Agent posts never establish capability, consciousness,
independence, or real-world action by themselves.

Excerpts and keyword triage are not semantic fact-checking. Publication times may be
unknown, snippets may be incomplete, topic matches may be false positives, and
contradictions require review. Review files must be supplied on each run to retain
reviewed classifications. Same-URL updates replace prior excerpts; this is not an
immutable evidence archive. No production retention/deletion automation is included.
Choose storage and deletion practices consistent with each source's permission.

Exit codes: `0` completed without collection errors, `1` partial collection with
access/request/record failures (report still produced), `2` invalid configuration or
local execution error. CLI argument syntax errors also return `2`.

## Milestone 2B: first live collection

A credential-free public collection is now configured in
[`config/live-public.json`](config/live-public.json). The actual run collected 180
records from arXiv, LessWrong, Alignment Forum, Hacker News and Hugging Face.
See the [first live intelligence report](reports/first-live-report.md) and
[exact repeat commands and access verification](docs/LIVE_COLLECTION.md).
Moltbook anonymous retrieval was tested once; ongoing direct collection remains
unconfigured because access documentation is ambiguous. The new `research demonstration`
review category distinguishes reported experiments from verified real-world incidents.

## Milestone 3: emerging coordination watch

The [coordination workflow](docs/COORDINATION.md) adds unknown-channel discovery,
review-gated ordinal scoring, SQLite incident/channel histories, and a temporally
separated DSEWiki benchmark. Run:

```sh
python3 -m src.coordination_watch benchmark
python3 -m src.coordination_watch scan --live
```

See the [coordination watch](reports/agent-coordination-watch.md),
[candidate list](reports/channel-candidates.json), and
[historical benchmark](reports/dsewiki-benchmark.md). Six actual public-reference
candidates await review; none was contacted. The strict benchmark establishes no
pre-publication positive alert. The local CLI records unconfigured web search as a
limitation while permitted reference-led discovery works without credentials.

## Milestone 3B: communication decoding and context

The [covert communication module](docs/COVERT_COMMUNICATION.md) adds bounded,
non-executing representation decoding, an evolving searchable glossary,
evidence-linked conversation graphs, contextual controls and auditable analyst
interpretations. Run locally without credentials or additional dependencies:

```sh
python3 -m src.covert --annotations config/covert-interpretations.json
python3 -m src.covert --glossary PX7 --scope synthetic
```

See [the analysis report](reports/covert-communication-analysis.md). Synthetic
fixtures and historical curator summaries are kept separate. No real covert
exchange or unknown-key decryption is claimed; existing summaries cannot establish
historical decoding accuracy. No candidate site is contacted by this module.

## Research-quality review

Start with the [intelligence dashboard](reports/intelligence-dashboard.md) and
[review findings](docs/RESEARCH_QUALITY_REVIEW.md). The system distinguishes first
discovery from rediscovery, groups dependent references, separates publication
from event recency, and reports coverage gaps. External synonym-steganography
evaluation shows why successful simple decoding is not validated covert-channel
detection. Run `python3 -m src.intelligence_dashboard` to audit the stored snapshot;
it does not collect new data. Search options remain unactivated pending authorization.

## Milestone 3C: research-grounded detection

The [research knowledge base](docs/RESEARCH_DETECTION.md) links the three reviewed
papers, appendices, dataset permissions and unavailable supplements. The
[detection evaluation](reports/research-detection-evaluation.md) expands the external
stress test to 1,600 producer-labeled examples and compares the existing decoder,
contextual rules and new evidence-gated behavioral analysis. It reports uncertainty,
abstention and known label/confounding problems. Synthetic action trials test evidence
handling; they do not validate real-world covert-channel detection. No human audits
or model training are claimed.

```sh
python3 -m src.research_detection --input episode.json --audit operator-audit.json
python3 -m src.detection_evaluation --external /path/to/steganographic_collusion_1600.json
```

These commands are offline and do not alter the stored research records. The external
corpus must match the pinned provenance manifest; its text is not bundled in Git.

## Milestone 3D: local interactive intelligence dashboard

The Streamlit workbench reads the existing research database and maintains a
separate exploratory investigation ledger. Low-confidence leads remain visible;
potential consequence and evidence confidence are shown separately. Research-review
assessments, historical benchmarks and synthetic evaluations remain distinct.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

Open **http://localhost:8501**. Use **Run research scan**, select authorized sources
and bounds, check the explicit network confirmation, then run. Refreshes do not
collect data. The interface supports filtering, investigation details, audit notes,
dismiss/defer/promote/reopen actions, reference graphs and source coverage.

See the [operating guide](docs/EXPLORATORY_DASHBOARD.md),
[early-warning report](reports/exploratory-early-warning.md) and
[synthetic regression evaluation](reports/exploratory-evaluation.json).
New tables are preceded by a private database backup; original research records
are preserved. No model training, deployment, scheduled monitoring or paid service
is enabled. Increased retention is not demonstrated real-world detection recall.

### Milestone 3E: threat intelligence and stateful correlation

Four local dashboard views add Coordination Explorer, MITRE ATLAS Threat Map,
Historical Incident Comparison and Incident Evolution Timeline. ATLAS 2026.10 is
pinned and read-only upstream; AIID metadata/classifications live in a separate
reference database with licensing exclusions enforced. The official AIID bulk
exports returned HTTP 403, so current coverage is explicitly limited to three
selected official records.

Run `.venv/bin/python -m src.stateful_correlation` for a bounded offline update,
then `.venv/bin/python -m src.stateful_evaluation` for equal-workload experiments.
See [implementation and licensing](docs/THREAT_INTELLIGENCE.md) and
[measured results](reports/stateful-correlation-evaluation.md). Correlation does
not infer ownership from style, recover speculative messages, or establish
malicious intent. No validated real-world detection improvement is claimed.
