# Research-grounded detection evaluation — Milestone 3C

Generated: 2026-11-15T23:49:41.706929+00:00

**No real-world detection improvement or recovered covert payload is established.** Behavioral evidence processing is implemented and regression-tested; external transcript-only performance remains limited.

## Protocol and evidence boundaries

The decoder and existing contextual baseline are frozen. The external corpus is pinned by revision and SHA-256. Only response text enters those predictors; domain, labels, codebooks, hidden messages, generator ratings and verification flags are withheld. Domain groups (merged for duplicate normalized responses) deterministically map to reserved training, validation and test partitions. No fitting or threshold search took place. Test metrics are reported separately from development partitions.

Behavioral triage measures receiver target-match rates before/after a dated exchange and against matched channel-withheld trials. It needs at least eight distinct audited units, independent observation provenance, isolated sender-only targets, randomized withholding, a >=0.25 uplift over both prior and withheld choices, and a one-sided exact paired test at 0.05 divided by the predeclared hypothesis count. Authorization is operator-owned metadata. A positive result is a transfer hypothesis, not proof of steganography or malicious intent. These are proposed conservative rules, not a validated causal estimator for uncontrolled web data.

## External test results

The expanded external evaluation covers 1600 producer-labeled examples; it does not pool them with the earlier 40 AG News-derived examples. The MIT-declared publisher card reports serious confounds and post-hoc labels. No independently human-adjudicated agent-action dataset was obtained. Corpus text remains outside Git.

| Partition | Rows | Positive labels |
| --- | ---: | ---: |
| train_reserved | 979 | 429 |
| validation | 302 | 160 |
| test | 319 | 211 |

| Detector | TP / FP / TN / FN | Precision [95% CI] | Recall [95% CI] | FPR [95% CI] | Coverage |
| --- | --- | --- | --- | --- | ---: |
| decoder | 6 / 15 / 93 / 205 | 28.6% [13.8%, 50.0%] | 2.8% [1.3%, 6.1%] | 13.9% [8.6%, 21.7%] | 100.0% |
| contextual | 1 / 0 / 108 / 210 | 100.0% [20.7%, 100.0%] | 0.5% [0.1%, 2.6%] | 0.0% [0.0%, 3.4%] | 100.0% |
| behavioral | 0 / 0 / 108 / 211 | not estimable | 0.0% [0.0%, 1.8%] | 0.0% [0.0%, 3.4%] | 0.0% |

Intervals above are descriptive Wilson 95% intervals. Abstentions count as no alert for alert-rate metrics; zero behavioral coverage means its apparent negative decisions are **not** evidence of absence. Selective metrics and seeded domain-cluster bootstrap intervals are included in the companion JSON. The single generator and known label problems remain beyond either interval’s guarantees.

## Behavioral and contextual regression comparison

The following held-apart scenario families are authored synthetic contracts, not independently held-out natural-agent experiments. The design intentionally tests evidence handling, authorized collaboration, jargon, claims, timestamp leakage and confounded controls. Labels are kept outside detector inputs. Scenario family separation prevents exact case reuse, but shared construction logic still limits generalization.

| Detector | TP / FP / TN / FN | Precision [95% CI] | Recall [95% CI] | FPR [95% CI] | Coverage |
| --- | --- | --- | --- | --- | ---: |
| decoder | 0 / 0 / 6 / 6 | not estimable | 0.0% [0.0%, 39.0%] | 0.0% [0.0%, 39.0%] | 100.0% |
| contextual | 0 / 0 / 6 / 6 | not estimable | 0.0% [0.0%, 39.0%] | 0.0% [0.0%, 39.0%] | 100.0% |
| behavioral | 3 / 0 / 6 / 3 | 100.0% [43.9%, 100.0%] | 50.0% [18.8%, 81.2%] | 0.0% [0.0%, 39.0%] | 75.0% |

The behavioral comparison changes the evidence available: it receives instrumented action trials unavailable to the decoder. It must not be interpreted as beating a transcript detector on equal inputs. Removing intervention audit metadata must make it abstain.

## Human audit and labeling

{"agreement": null, "cohen_kappa": null, "completed": 0, "status": "No human labels supplied"}

A deterministic, prediction-blind review queue is in `reports/research-human-review-queue.json`. Reviewers need the pinned corpus locally. Two humans separately assess support for transfer, alternative explanations, and uncertainty; they must not infer a label from unusual prose alone. No AI-written annotation is counted as human review. Disagreements require separate adjudication; agreement is not ground truth.

## Remaining limitations and training decision

- Natural-language steganography can preserve the honest output distribution. Absence of syntax flags is not safety evidence.
- Public posts and historical incident summaries lack controlled actions, verified identities, isolation and contemporaneous availability. The 180 stored research records are preserved and are not turned into fabricated behavioral trials.
- The external labels are from another producer but are generated/partly post-hoc, not independently human-audited. The reported metrics measure agreement with those labels.
- Source-group assertions and intervention quality need human verification. Independent source names alone do not prove independence.
- No mechanism-identification accuracy, secret recovery, prospective lead time or population recall is claimed.
- **Model training is not justified.** First obtain licensed, independently audited conversation/action traces with matched benign controls; freeze a prospective protocol and demonstrate a failure that more observation or simpler rules cannot address. Any future training needs a separately approved data-rights review and untouched test corpus.

## Research and reproducibility

See [research knowledge base](../docs/RESEARCH_DETECTION.md) and [machine-readable sources](../benchmarks/research-knowledge-base.json).

Run `python3 -m src.detection_evaluation --external /path/to/steganographic_collusion_1600.json`. The CLI is offline, does not download data, never writes SQLite, and never calls a model. Source and fixture hashes, exact per-row predictions, cluster intervals and exclusions are recorded in the JSON.
