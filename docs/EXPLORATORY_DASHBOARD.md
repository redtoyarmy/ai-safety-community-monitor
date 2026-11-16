# Milestone 3D: local exploratory intelligence workbench

Exploratory mode preserves leads. Research-review mode preserves Milestone 3C's
stricter contextual interpretation and behavioral abstention. Neither is a validated
real-world incident detector. Priority asks a person to investigate; it does not
establish intent, information transfer, an incident, or a catastrophic probability.

## Install and launch on macOS

From the project directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

Open **http://localhost:8501**. Keep the terminal running; Control-C stops it.
The project configuration fixes port 8501, loopback binding, dark appearance,
XSRF/CORS protections and disabled usage telemetry. No scheduler, deployment,
notification system, credentials, paid API or model service is enabled. Do not
override the binding with `0.0.0.0`. This is a local single-operator application.

The dashboard reads `data/live-research.sqlite3`. It does not create a demo database.
If the investigation tables are absent, the explicit offline initialization button
creates a private SQLite backup first, then adds tables without altering existing
findings. `AI_SAFETY_DB` can point to another existing project-format database for
testing; no new empty database is silently substituted.

For an offline initialization or report regeneration:

```sh
python3 -m src.early_scan initialize
python3 -m src.early_scan report
```

## Use the dashboard

- **Overview:** real database counts, open research leads, uncertainty and source
  freshness. A potential incident lead is not a verified event. Channel candidates
  are unverified references, not confirmed new communication platforms.
- **Investigation queue / Early warning:** search and filter by source, discovery
  dates, priority, confidence, risk family, verification and reviewer decision.
  Table headers sort interactively; select a title below the table to open details.
- **Details:** original source observations, publication versus event date,
  alternatives, unknowns, conservative research-review results, reversible
  representation transforms, references, contradictory/corroborating links and
  the timestamped investigation history. External text remains untrusted data.
- **Review:** supply your name and rationale to note, dismiss, defer, promote or
  reopen. These actions persist with an audit trail. Promotion alone cannot
  manufacture evidence support. Reopening clears the manual category override;
  future scans preserve your decision and notes.
- **Coordination & channels:** bounded reference graphs and shared terminology
  within stored observations. Edges mean a citation or topic association. They do
  not infer agent identity, malicious intent or independent corroboration.
- **Research & validation:** separate historical DSEWiki evidence, citation-linked
  research knowledge base, unchanged M3C evaluation and M3D comparisons. Synthetic
  fixtures are never imported into the live research queue.
- **Sources & coverage:** exact approved endpoints, actual collection outcomes,
  timestamps, retrieved/processed counts, errors and scopes. The running indicator
  reflects the process lock, not a stale database flag.

## Run a real scan

Choose **Run research scan** in the sidebar. Select exploratory or research-review
mode, authorized sources, up to 40 requests and 200 records, and optionally a local
topic filter. Confirm the network-request checkbox, then press **Run Research Scan**.
Results show progress, failures, retained leads and the identical-record comparison.
Both assessments are saved; mode selects the result emphasized in the interface.
Changing mode or refreshing alone never sends a request. Confirmation is checked
again by the backend. Source URLs cannot be entered or supplied by retrieved text.

A command-line equivalent for an explicitly confirmed bounded scan is:

```sh
python3 -m src.early_scan scan --confirm-network \
  --source 'LessWrong public RSS' --source 'Alignment Forum public RSS' \
  --max-requests 4 --max-records 20 --mode exploratory
```

The existing adapters perform HTTPS GETs with byte, timeout and request bounds.
They reject private-address targets, redirects and excluded domains. Student Doctor
Network remains excluded. The budget is shared across endpoint and subrequests.
Unattempted sources and truncated result windows are recorded, not represented as
complete coverage. Optional focus filters the collected records locally; it is not
a broad web search query. Records outside focus remain stored as research metadata.

Reddit, Moltbook and GitHub Discussions have no activated approved collectors here.
No general web search provider is configured. Unknown-site discovery is limited to
one-hop references inside authorized source documents, capped at 20 per document by
default. A domain reference never authorizes fetching that domain. Source novelty
means new to local inventory; website creation time and current activity usually
remain unknown. Historical and post-publicity references stay outside current
incident counts. Repeated or shared reporting is not independent corroboration.

## Thresholds and assessments

`config/exploratory.json` supplies independently configurable ordinal thresholds:

| Gate | Default | Meaning |
| --- | ---: | --- |
| A: retention | 15 | Preserve weak topic, representation, reference or behavior clues |
| B: investigation | 40 | Plausible action descriptions or ambiguous communication merit context review |
| C: escalation | 70 | Potentially consequential behavioral descriptions warrant human attention |

Each gate is computed separately. Passing B or C also preserves the record even
if A is set higher. Scores are fixed transparent rules, not trained or calibrated
probabilities. Evidence confidence, plausibility, consequence, behavioral anomaly,
suspected autonomy, apparent coordination, novelty and urgency are separate values.
An unsupported report can have high consequence and low confidence.

Finite action-description patterns recognize some paraphrases, temporal changes,
unexpected information across isolation boundaries, persistence and concealment.
They are still language rules, not general semantic understanding. A topic word in
a paper/dataset title is retained as Watch, not treated as an observed deceptive
action. Benign technical/authorized-workflow explanations reduce investigation
priority but cannot erase a lead. They can themselves be deceptive claims, so the
original observation and alternative explanations remain available.

Evidence-Supported Alert requires an existing operator-reviewed incident, linked
stored corroboration with independent provenance, and no unresolved contradictory
links. A UI category override cannot satisfy those conditions. M3C's
`analyze_episode` can assess externally instrumented trials with a separate operator
audit; public summaries lack those observations, so behavioral results abstain.
No guessed payload is returned as a recovered message. The dashboard currently
does not collect instrumented agent traces or certify reviewer independence.

## Preservation and audit

The original 180 findings are preserved field-for-field. New records can be added;
rescans save new observations in an append-only ledger and never overwrite original
finding rows. Existing collector and report schemas remain compatible. New tables
hold leads, assessment revisions, reviewer actions, scan options/results, observations
and domain references. Disappearance from a search does not resolve or delete a lead.
Evidence that falls below retention on reassessment remains visible in the ledger.

The first additive migration makes `data/backups/before-m3d-*.sqlite3` using SQLite's
consistent backup API and verifies integrity before schema changes. The backup,
live database, locks and local analyst state are Git-ignored. Backups contain the
same local data and should remain local. A process lock prevents simultaneous scans;
interrupted scans are retained and marked on the next manual run.

The M3C pinned external corpus, provenance and knowledge base are unchanged. No
training, fine-tuning or paid service was used. Source access is not permission to
redistribute an external dataset; the 1,600-example corpus remains outside Git.

## Validation and scientific limits

The final bounded application scan on November 15, 2026 (November 16 UTC) used
seven approved endpoint requests and collected 78 records/documents. Three
historical/post-publicity reference documents were separated from the 75 current
research records used for the mode comparison. Exploratory mode retained 41/75
(54.7%) versus 0/75 for the narrow contextual research-review baseline. Three
were Investigate leads and seven had likely benign explanations. None was an
Evidence-Supported Alert. No previously unknown communication channel was
established; the final scan found no new candidate domains relative to inventory.

The three investigation leads were *Agents of Chaos* and *AVCORP* paper metadata,
plus *Faruna01/Cross-lingual-Multi-Agent-Safety* dataset metadata. They merit
contextual research, not incident conclusions. The corpus grew from 180 to 184
records during the initial smoke scan; all original rows remained unchanged.

The initial smoke scan exposed over-prioritization of topic words and ordinary
website/navigation references. Version 1.1 narrowed behavioral priority and excluded
already configured source hosts from novelty. That earlier scan and its assessments
remain in the audit ledger. The final scan was a functional verification after these
fixes, not an untouched or independent validation dataset. Its retained references
include ordinary research websites; none proves an agent communication channel.

```sh
python3 -m unittest discover -s tests -v
python3 -m src.early_evaluation
```

Run tests inside the virtual environment to include Streamlit AppTest UI tests.
Tests cover preservation/backup, independent gates, ambiguous and misleading leads,
benign controls, exclusion of historical/synthetic fixtures from live counts,
review actions, source authorization, confirmation, budgets, concurrency and page
rendering without network or database mutations. AppTest simulates all pages using
temporary fixture databases; the live UI uses the actual research database.

The 24 authored scenarios contain development/test paraphrases with shared design.
Their labels are AI-written regression expectations, **not independent human
annotations**. Twelve test cases report recall, precision, FPR, Wilson intervals,
top-five precision, review workload, investigations per useful finding and useful
retained abstentions. These measurements establish functional behavior only.

For the bounded real-world scan, only retention, prioritization, coverage and
workload are measured. Real-world precision, recall, FPR, top-k precision, useful
finding efficiency and detection delay remain unidentifiable without independent
human audits and independently dated events. Publication dates cannot be used as
incident dates or retrospective lead time. Historical DSEWiki labels and the M3C
producer-labeled steganography corpus are not silently reused as triage ground truth.

See [the generated report](../reports/exploratory-early-warning.md) and
[regression measurements](../reports/exploratory-evaluation.json). Future work needs
prospective, independently labeled action traces, reviewed source permissions and
broader permitted collection. Model training is still not justified.

Streamlit interfaces follow its [dataframe documentation](https://docs.streamlit.io/develop/api-reference/data/st.dataframe),
[AppTest API](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)
and [configuration reference](https://docs.streamlit.io/develop/api-reference/configuration/config.toml).

## Evidence-confidence correction (exploratory 1.2)

Unassessed confidence is now null with an explicit explanation. Versions 1.0/1.1
used 20 as a fallback; the dashboard presents that legacy value as **Not evaluated**
without rewriting records or history. Reviewed firsthand (45) and independently
supported incident (85) rubric values remain explained ordinal scores, not
probabilities. Missing confidence does not affect retention, urgency or escalation,
and remains included when filtering a numeric confidence range.

The Overview defaults to the ten findings in its export and also offers all open
findings. Numeric plots have fixed 0–100 axes without zoom/pan scale binding.
Same-score findings are counted and grouped by evidence category; a separate
inventory shows missing assessments. Source categories have consistent colors and
separate numeric panels. Group/member selectors expose original source, publication
date, exact matching evidence, full stored excerpt and the assessment explanation.

Papers, datasets and controlled demonstrations remain research material unless
there is a specific operational incident claim or operator-reviewed incident
support. Generic topic language is kept as matched language rather than an observed
behavioral violation. Current legacy assessments receive the same read-only
interpretation. Consequence defaults without traceable evidence are also displayed
as Not evaluated. Research findings remain retained under the existing sensitive
rules. Historical evaluation reports describe their original detector versions.

See [ten-finding review](../reports/evidence-confidence-review.md) and
[validation](../reports/evidence-confidence-validation.json).
