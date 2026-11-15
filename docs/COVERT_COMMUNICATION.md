# Covert communication analysis (Milestone 3B)

This module analyzes locally supplied public evidence. It does not collect from
new sites, follow links, execute code, contact accounts or use an external model.
Existing collection adapters can supply permitted excerpts from Reddit, Moltbook,
public wikis, GitHub Discussions or other sources; this milestone does not grant
new access permissions or claim those services were queried.

## Repeat the demonstration

From the repository root, using Python 3.10+ and the standard library:

```sh
python3 -m unittest discover -s tests -v
python3 -m src.covert --annotations config/covert-interpretations.json
python3 -m src.covert --glossary PX7 --scope synthetic
```

Outputs are `reports/covert-communication-analysis.md` and the complete companion
JSON, including originals, transformations, glossary, graph and interpretations.
The ignored `data/live-research.sqlite3` holds additive `covert_*` tables. Existing
findings and coordination histories remain untouched. Repeated identical inputs
are deduplicated. Changed content with the same ID is rejected: supply a new
revision ID to preserve the original. Previous analysis runs remain auditable;
current decoding is recomputed from unchanged originals when rules change.

The demonstration analyzes 8 existing historical curator summaries and 33
synthetic messages in separate scopes. No original encoded historical payloads
are available in that dataset. Conditional historical text triage flags 3 of 3
selected suspicious summaries and none of 3 authorized controls; 2 ambiguous
cases are unlabeled. This is not an independent replication or an early-warning
backtest. M3's strict pre-publication limitation still applies.

Synthetic evaluation recovers the expected text in 14 of 14 supported
representation cases, with no decoding candidates for 4 negative cases. Triage
flags 3 of 3 labeled review-worthy messages and none of 30 controls. These
hand-selected unit fixtures are neither representative nor held-out evidence of
real-world accuracy. Exact recovery means the expected string appears among
candidate outputs, not that its intent was correctly inferred. Results and
failures are computed from labels; labels are not passed to the analyzer.

## Input and local context

An optional `--input /path/to/messages.json` accepts an array:

```json
[
  {
    "id": "source-stable-message-id",
    "source_url": "https://example.org/thread/123",
    "original": "Exact permitted public excerpt",
    "scope": "public",
    "kind": "public_message",
    "author": null,
    "published_at": "2026-11-15T12:00:00Z",
    "observed_at": "2026-11-15T13:00:00Z",
    "thread": "source-thread-id",
    "reply_to": null,
    "provenance": "Document the approved collection method and excerpt boundaries"
  }
]
```

Unknown authors and publication times should be null. Do not invent actor IDs,
thread relationships, dates, permission or AI identity. Use `reference_document`
for a locally supplied linked document and `observed_event` for event evidence;
neither kind automatically proves its claims. Original source text must not be
supplied as analyst annotations or configuration. Historical curator summaries
have an explicit `curated_summary` kind, never masquerading as original posts.

History in the same scope is reanalyzed on later imports, up to 200 messages per
scope. Surrounding threads, replies, shared identifiers and locally supplied
linked documents contribute context. Linked resources are graph nodes and are
never automatically fetched. Account identifiers are platform-qualified, so
matching usernames across platforms do not merge identities.

The glossary records earliest local observation, earliest dated occurrence,
missing dates, accounts, explicit-definition candidates, evidence IDs,
alternatives and qualitative confidence. Recurrence alone means low confidence
and unknown meaning. A definition is an observed claim, not established truth;
multiple definitions may conflict. General vocabulary can still produce noise.
Search it with `--glossary TERM --scope public` (or historical/synthetic).

## Decoder and bounds

`src/decoding.py` supports strict Base64/Base32, hexadecimal, byte-aligned binary,
percent escapes, HTML entities, explicitly labeled ROT13/Atbash/Caesar shifts,
JSON string extraction, literal key/value fields, a partial Unicode confusable
skeleton, and removal/display of zero-width characters. Nested transformations
retain parent IDs and intermediate text. It does not guess arbitrary substitution
keys or decipher unknown-key encryption. Unlabeled ROT13 can remain undetected.

Original text is stored verbatim. A recognized representation is not proof that
the sender intended that encoding or used it covertly. Lossy normalization and
structured extraction are explicitly marked separately from reversible
representation transforms. Reports escape markup and invisible/control
characters; the full original remains in SQLite and JSON. Non-UTF-8/non-readable
byte outputs remain uninterpreted.

Limits: 16,384 characters per message, depth 4, 32 nodes including the root,
16 extracted JSON strings, JSON traversal depth 6, and bounded token candidates.
Oversized originals are rejected rather than silently truncated. Traces identify
limit exhaustion; absence of a candidate is not proof that no hidden content
exists. No compression, executable deserialization, shell, plugin loading or
network operation exists in this pipeline.

## Interpretation, controls and conversation evidence

English phrase rules identify explicit oversight-avoidance proposals, restriction
circumvention discussion, answer sharing, and claimed code changes after deletion.
Controls include technical documentation, authorized collaboration, automated
spam, cryptocurrency inscriptions, role-play and human-directed accounts.
Controls are contextual clues, not independently verified permissions. Both
signals and controls remain visible; heuristic controls can cause false negatives,
and sparse context can cause false positives. Shared code/timing alone does not
trigger a concealment finding.

The graph records attribution, replies, term reuse, shared external resources,
cross-platform code overlap and code-bearing messages within five minutes.
Matching terminology is an association. A reply acknowledging receipt is a
**documented acknowledgment claim**, not independently demonstrated transfer.
Original summary records are excluded from message-level timing/relay inference.
Graph rendering uses generated IDs and fixed labels, preventing source content
from injecting Mermaid syntax. Full edge status and evidence IDs are in JSON.

AI-assisted interpretation is supplied as an auditable local annotation layer.
`config/covert-interpretations.json` contains Codex-authored interpretations of
three historical summaries, with cited evidence IDs and alternatives. The
runtime fallback is deterministic; it does not silently claim to run an LLM.
No model endpoint, credentials, download or paid service is configured.

Optional local annotations require an `analyst`, `interpretation` and valid
same-scope `evidence_ids`. They do not affect benchmark predictions. A later
corroboration edge additionally requires `corroborates` (earlier message ID),
`reviewed_observation: true`, an `observed_event` record with a later known date,
and a citation to the earlier evidence. Review provenance remains explicit;
this cannot automatically verify a real-world event or infer intent.

## Research basis and remaining work

- [Secret Collusion among AI Agents, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/861f7dad098aec1c3560fb7add468d41-Abstract-Conference.html)
  motivates distinguishing multi-agent covert communication from visible surface
  patterns and notes limitations of oversight mitigations.
- [CODETTA, 2026, version 2](https://arxiv.org/abs/2609.28900v2) studies covert
  protocols and key establishment in asymmetric deployments. Its protocol state
  and hidden messages cannot be recovered by this representation decoder.

No live concealed exchange, independent agent identity or malicious intent was
established. Next evidence needs are permitted original messages, complete thread
context, independently labeled benign corpora and independent observable events.
Broader Unicode coverage, multilingual interpretation, automated model-assisted
analysis and statistical timing baselines remain unimplemented. Nothing is
scheduled, deployed, committed or pushed by these commands.
