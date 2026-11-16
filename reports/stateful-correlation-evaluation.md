# Milestone 3E — threat intelligence and stateful correlation evaluation

This is an experimental local research implementation. No validated real-world detection improvement or earlier-warning claim is established.

## Equal-workload experiments

Frozen rule comparison at equal K. AI-authored regression data, not independent holdout; no fitting or training.

Metrics below use **AI-authored synthetic useful-review labels**, not maliciousness labels. No independent human audits have been completed. Labels and group IDs never enter detector inputs.

| Dataset / detector | Review workload | Precision (95% Wilson) | Recall (95% Wilson) | False-positive rate (95% Wilson) |
|---|---:|---|---|---|
| previous_frozen_cases / exploratory | 5 | 80.0% [37.6%, 96.4%] | 57.1% [25.0%, 84.2%] | 20.0% [3.6%, 62.4%] |
| previous_frozen_cases / stateful | 5 | 80.0% [37.6%, 96.4%] | 57.1% [25.0%, 84.2%] | 20.0% [3.6%, 62.4%] |
| synthetic_sequence / exploratory | 6 | 100.0% [61.0%, 100.0%] | 50.0% [25.4%, 74.6%] | 0.0% [0.0%, 24.2%] |
| synthetic_sequence / stateful | 6 | 100.0% [61.0%, 100.0%] | 50.0% [25.4%, 74.6%] | 0.0% [0.0%, 24.2%] |

The old 12-case test partition is unchanged. The new 24-record sequence is authored development/contract data, not an independent test set. Records from the same scenario form bootstrap clusters. Exact selected IDs, misses, costs and cluster intervals are in the companion JSON.

## Local corpus and costs

Screened 184 stored records with K=10 for both methods. 0 records received a correlation priority increase; 0 entered the top ten relative to the baseline.
Stored graph: 207 literal mention edges, 671 inferred associations, 10 association components. These are not discoveries of coordinated actors.

Correlation requests: **0**; paid calls: **0**. Exact local elapsed time, pair comparisons, detailed analyses and source counts are in JSON. Detailed-analysis and pair budgets can defer work; a deferred analysis is not a negative finding.

Live precision, recall, false-positive rate, novel validated discoveries, missed findings and time to first actionable signal are **not estimable** without independent labels and prospective observations.

## Time-sliced evaluation and leakage controls

Synthetic replay advances through four fixed daily cutoffs. Only observations available by each cutoff enter either method. The JSON reports first review selection, delay from availability and right-censored positives. This tests chronology mechanics, not real-world warning time.
Publication, incident and local observation dates remain distinct. Historical reference records are excluded from the live graph and review counts. Neither AIID metadata nor historical incident labels is fed into the detector or used as prospective ground truth.

## Reference coverage and licensing

[MITRE ATLAS](https://github.com/mitre-atlas/atlas-data) 2026.10, format 6.1.0, pinned Git revision and SHA256 in [provenance](threat-reference-provenance.json). All 221 techniques and 16 tactics imported; original references retained. Apache 2.0; project mapping rules are modifications and do not imply MITRE endorsement.
[AIID snapshots](https://incidentdatabase.ai/research/snapshots/) and [terms](https://incidentdatabase.ai/terms-of-use/) reviewed. Official archive and Excel export each returned HTTP 403. Selected official structured pages supply incidents 1, 1668 and 1828, plus five classification records for incident 1. No classifications were supplied for 1668 or 1828. This is not complete AIID coverage.
Imported AIID metadata is attributed to Responsible AI Collaborative and contributors, under CC BY-SA 4.0. Report text, report descriptions, submissions, internal account IDs, media and narrative classification fields are excluded. Any redistribution of adapted reference metadata must retain attribution and share-alike terms. The bulk snapshot adapter is tested on authored archive fixtures but could not be validated against the unavailable production archive.

## Historical evaluation candidates

- [AIID 1668](https://incidentdatabase.ai/cite/1668/): incident date 2026-05-24; earliest imported report date 2026-09-04. Exact first-publication timestamp and prospective lead time unknown.
- [AIID 1828](https://incidentdatabase.ai/cite/1828/): incident date 2026-10-20; earliest imported report date 2026-11-13. Exact first-publication timestamp and prospective lead time unknown.

DSEWiki/AIID 1668 and its derivative reports share an evidence lineage; report counts are not independent corroboration. Incident 1828 concerns the Trajectory Labs/Epoch AI evaluation and is a separate comparison candidate. Existing DSEWiki records and evaluations were preserved.

## Remaining limitations and next validation

Literal strings can be spoofed or copied. Similar jargon can create large association components. An ATLAS match is a low-confidence descriptive hypothesis; it establishes neither malicious intent nor independent AI objectives. No speculative payload is presented as a recovered message.
Next validation requires independently audited useful-lead labels, case-level split isolation, archived first-availability evidence, and a prospectively frozen K and ruleset. Human review is requested through the local queue; no subjects are contacted and no discovered website is probed.
**Model training is not justified by this benchmark.** No model was trained. Brown et al.’s reported 30% improvement does not apply to this project.
