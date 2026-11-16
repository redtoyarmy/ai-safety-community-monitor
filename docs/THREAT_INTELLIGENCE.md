# Milestone 3E: local threat references and stateful correlation

This extension supports evidence inspection and experimental triage. It does not establish covert messages, account ownership, malicious intent, or independent AI objectives. No model is fitted or trained.

## Reference knowledge and licenses

| Official source | Retrieved coverage | License / exclusions | Use |
|---|---|---|---|
| [MITRE ATLAS data](https://github.com/mitre-atlas/atlas-data), [pinned data](https://raw.githubusercontent.com/mitre-atlas/atlas-data/f56c1468731d6428e5bf875263b4643b46d67437/dist/v6/ATLAS-2026.10.yaml) | 2026.10, format 6.1.0; 221 techniques, 16 tactics | [Apache 2.0 notice](https://github.com/mitre-atlas/atlas-data/blob/f56c1468731d6428e5bf875263b4643b46d67437/LICENSE), Copyright 2021–2026 MITRE. Original references and version retained. | Project-authored pattern rules produce uncertain mappings to official technique IDs and their tactic relationships. |
| [AIID snapshots](https://incidentdatabase.ai/research/snapshots/) | Official 2026-11-09 archive and Excel export returned HTTP 403. No complete snapshot imported. | [Terms](https://incidentdatabase.ai/terms-of-use/): CC BY-SA 4.0 for named collections; report text, submissions and external media excluded. | Offline snapshot adapter implemented; production bulk format validation remains pending. |
| [DSEWiki / AIID 1668](https://incidentdatabase.ai/cite/1668/) | Official page metadata; no classifications supplied. Incident date May 24; earliest imported report September 4, 2026. | Responsible AI Collaborative and AIID contributors, CC BY-SA 4.0 for incident metadata. | Historical candidate, not live alert or independent corroboration of its underlying reports. |
| [AIID 1828](https://incidentdatabase.ai/cite/1828/) | Official page metadata; no classifications supplied. Incident date October 20; earliest imported report November 13, 2026. | Same; report text is not imported. | Separate Trajectory Labs/Epoch AI historical comparison. |
| [AIID 1](https://incidentdatabase.ai/cite/1/) | Metadata and five publisher classification records; selected categorical attributes only. | Same; narrative classification attributes and unknown fields excluded. | Historical classification/control reference, not an agent incident detection. |

Attribution: McGregor, S. (2021), *Preventing Repeated Real World AI Failures by Cataloging Incidents: The AI Incident Database*, IAAI-21. Per-incident editors and report submitters/authors are preserved where supplied. Accessed November 16, 2026 UTC (November 15 local time). See `reports/threat-reference-provenance.json` for exact input SHA256 values, pinned source URLs, versions and attribution.

The local reference metadata is an adaptation: selected fields, normalized dates, added provenance, protected fields removed. Redistributed AIID-derived metadata must retain attribution, modifications and CC BY-SA 4.0 obligations; it must not be silently relicensed as project code. ATLAS names/descriptions retain Apache 2.0 attribution. No raw downloaded material or reference SQLite file is intended for Git. Access to cited papers, reports or archives confers no additional training or dataset redistribution permission. No training use is authorized here.

## Storage and preservation

- `data/live-research.sqlite3`: existing findings and reviewer ledger. Correlation opens it read-only. Existing manual research collection retains its normal writes.
- `data/threat-reference.sqlite3`: immutable versioned reference imports and sanitized items. Reimporting the same version/hash is a no-op; conflicting content at the same version fails. New imports back up an existing reference database first.
- `data/live-research-correlation.sqlite3`: append-only evidence revisions, analysis runs and evidence-linked graph edges. Old run snapshots remain available even when a later inference changes. Repeated identical evidence does not duplicate observation versions.
- Private SQLite backups in `data/backups/` precede installation; original records are not deleted. All SQLite files/backups remain ignored by Git.

Each edge preserves source-record IDs, URLs and, for literal mentions, the matched excerpt. The main database remains the source of complete observations. Reference imports are never inserted into live findings or counted as new detections.

## Offline import

Install free local dependencies with `.venv/bin/pip install -r requirements.txt`. Importers never fetch URLs, run source code, follow citations, or modify upstream data. Supply a locally retrieved official file and its independently recorded SHA256:

```sh
.venv/bin/python -m src.threat_reference atlas /path/to/ATLAS-2026.10.yaml \
  --sha256 EXPECTED_SHA256 \
  --version f56c1468731d6428e5bf875263b4643b46d67437 \
  --source-url https://raw.githubusercontent.com/mitre-atlas/atlas-data/f56c1468731d6428e5bf875263b4643b46d67437/dist/v6/ATLAS-2026.10.yaml

.venv/bin/python -m src.threat_reference aiid-page /path/to/page-data.json \
  --sha256 EXPECTED_SHA256 --version RETRIEVAL_VERSION \
  --source-url https://incidentdatabase.ai/page-data/cite/1828/page-data.json

.venv/bin/python -m src.threat_reference aiid-snapshot /path/to/backup.tar.bz2 \
  --sha256 EXPECTED_SHA256 --version SNAPSHOT_VERSION \
  --source-url https://pub-72b2b2fc36ec423189843747af98f80e.r2.dev/backup-SNAPSHOT_VERSION.tar.bz2
```

These are templates; do not substitute a guessed checksum. The archive adapter reads bounded JSON collections without filesystem extraction. Unknown collections are ignored; missing required collections, duplicate exports or unsupported schema shapes fail before database mutation. Production snapshot ingestion is not claimed successful while the official download remains unavailable. Page metadata is a documented fallback, not a substitute claim of full database coverage.

## Correlation and adaptive investigation

Run `.venv/bin/python -m src.stateful_correlation` to update locally; the dashboard has an explicit offline-update control. Completed manual public-source scans also attempt bounded local correlation. A correlation failure is recorded without discarding collected observations. Dashboard refreshes only read stored results.

Default budgets: 500 eligible records, 5,000 candidate pair comparisons, 50 detailed analyses and 10 human-review slots. The scorer performs no retrieval, paid calls, agent interaction or website probes. Existing network scans retain their explicitly confirmed source registry and global request cap. Discovered domains are evidence strings, never new collection permissions.

Stage one extracts explicitly labeled public account/agent IDs, task IDs, URL artifacts, domains and shared terms from stored text. Account identifiers are scoped to their cited source domain. No style-based ownership inference exists. A domain mention does not establish that a platform was used for communication.

Stage two prioritizes exact task/artifact anchors, then bounded term-overlap candidates. Generic high-frequency terms are omitted from pair generation. Jaccard similarity and connected components identify candidate relationships only. Weak terminology associations remain visible but do not increase priority. Large components may reflect shared jargon, not coordinated actors.

A capped priority increment requires an exact task/artifact match, observations within seven days of local availability, distinct provenance components, and an observed behavioral cue. Copied content or shared provenance cannot supply independent support. Authorized-workflow controls and contradictory evidence suppress the increment. Similarity never increases evidence confidence or verification status. Consequence and source novelty break ranking ties; this novelty is the existing exploratory reference heuristic, not verified novelty in the world. Local availability clustering is not evidence of synchronized agent activity.

Stage three maps only budget-selected leads to official ATLAS IDs, retaining matched text, reference import, source URL, original citations and uncertainty. Communication and shared artifacts map to AML.T0118 and its subtechniques; configuration persistence to AML.T0081; possible defense evasion to AML.T0107; attack orchestration to AML.T0124. Other rules cover impersonation, prompt injection, obfuscation and attack-path adaptation. The rules are project hypotheses, not MITRE endorsements. Negative, authorized or hypothetical contexts are explicitly qualified. Unknown intent remains null.

The escalation list is a bounded request for human review, not an autonomous action queue. Use the existing Investigation queue to record reviewer notes and decisions for retained leads. The next offline graph update preserves dismissed/deferred rows while excluding them from escalation. Source-level claims are never promoted to verified incidents by the correlation layer. Historical reference records remain in their separate view.

## Dashboard views

- **Coordination Explorer:** selectable genuine stored graph edges, observed/inferred filters, component membership, priority changes, budget controls and costs. Graph layout is illustrative; edge content is stored evidence.
- **MITRE ATLAS Threat Map:** descriptive technique/tactic mapping counts, version/hash/license, original citations, exact text and uncertainty. Unanalyzed observations are not negative findings.
- **Historical Incident Comparison:** separate incident/publication dates, report metadata, supplied classifications, title-term analogies and licensing. Missing classifications stay missing.
- **Incident Evolution Timeline:** local availability and reported event dates, with a separate historical-reference timeline. Date-only metadata is displayed at day-level resolution, not claimed as exact midnight publication.

## Evaluation and limits

See `reports/stateful-correlation-evaluation.md` and its JSON for measured equal-workload results, Wilson/cluster intervals, source coverage, misses, costs and time-sliced selection. The new 24-record sequence is authored development/contract data; the prior 12 test cases are unchanged. Labels do not enter detector inputs. Both methods receive identical available records, common review K, and an explicit common tie-break. No model selection or training is performed. The synthetic tests show no aggregate precision/recall gain, and the current unlabeled live corpus shows no top-ten change.

Historical event dates cannot substitute for public availability. DSEWiki/AIID 1668 and AIID 1828 have no independently verified pre-publication observations in this project. Their discovery dates and publication dates cannot support prospective early-warning claims. AIID classifiers are publisher taxonomies, not independent labels of covert communication.

A credible next evaluation needs independently human-audited useful-lead labels, incident/lineage-disjoint splits, archived availability evidence, a prospectively frozen ruleset and equal review budgets. Until then, real-world recall, false-positive rate, time to first actionable signal and unknown-source coverage remain unknown. Brown et al.'s 30% earlier result is not attributed to this system. Model training is not justified.
