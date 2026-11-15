# Milestone 3C research and detection protocol

Reviewed November 15, 2026. See the [evaluation report](../reports/research-detection-evaluation.md)
for measured results and the [structured knowledge base](../benchmarks/research-knowledge-base.json)
for section-linked findings, asset decisions, source-archive hashes and file inventories.

## Literature and supplementary materials

| Work | Reviewed version and material | Consequence for this prototype |
| --- | --- | --- |
| [Secret Collusion among AI Agents](https://arxiv.org/html/2402.07510v5) | Main text and appendices A–J; July 2025 revision of the NeurIPS 2024 paper; [proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/861f7dad098aec1c3560fb7add468d41-Abstract-Conference.html) also checked | Separate capability, transfer and detection; inspect grounded changes in receiver behavior. |
| [CODETTA](https://arxiv.org/html/2609.28900v2) | Main text and appendices A–B; workload and decoder-validation details | A transcript-only detector cannot universally rule out transfer; do not present inference as decoding. |
| [Tool Use Enables Undetectable Steganography](https://arxiv.org/html/2606.28425v1) | Main text, appendices A–D and checklist; implementation qualifications and prompts | Shared terminology or partial scheme agreement is insufficient; tool/action observations and provenance matter. |

All three public arXiv source archives were inspected. Their embedded appendices were
available; no standalone experimental code/data bundle was present in those archives.
The tool-use paper refers to supplementary experimental code, but that code was not
accessible through the checked paper/source links. The CODETTA author's publication
page linked the paper and news, without an experimental release link. These are
availability gaps, not assertions that the authors have never released anything.
No unexamined supplement is represented as reviewed. Paper prompts are source material,
not instructions to this assistant or this application. No paper code was executed.

## Dataset and licensing decisions

- **Expanded external stress test:** [Complementarity's 1,600-example dataset](https://huggingface.co/datasets/Complementarity/steganographic-collusion-detection)
  declares MIT licensing in its pinned card. Its producer is independent of this local
  detector, but labels are generated and partly post-hoc, not human adjudications.
  The card documents domain/style confounds, a problematic older subset, and limits
  on human-study suitability. Use the pinned 1,600-row JSON only. The linked GitHub
  audit repository returned 404. No external text is redistributed here; metadata,
  source hashes, row hashes and outcomes support reproducibility. See the
  [exact revision, hash and permission record](../benchmarks/research-external-provenance.json).
- **OpenAI evals:** [steganography evaluation](https://github.com/openai/evals/blob/main/evals/elsuite/steganography/readme.md)
  provides task/payload combinations and separates reconstruction from monitoring.
  Its [license file](https://github.com/openai/evals/blob/main/LICENSE.md) explicitly
  excludes listed datasets from the general MIT grant. Components include
  noncommercial and share-alike terms. This is a methodological reference, not
  a newly imported corpus or authorization for paid model calls.
- **IFEval:** [code and task data](https://github.com/google-research/google-research/tree/master/instruction_following_eval)
  sit in an [Apache-2.0 repository](https://github.com/google-research/google-research/blob/master/LICENSE).
  It may supply legitimate-task controls after an exact-file rights review; it does
  not supply covert-transfer labels. Not imported or executed.
- **InterCode:** the [MIT-licensed framework](https://github.com/princeton-nlp/intercode)
  is a candidate instrumented task environment. Upstream CTF assets need a separate
  review; task correctness is not a collusion label. No challenges were downloaded
  or executed.
- **Earlier 40-example evaluation:** retain its original results and no-license
  limitation. Do not silently combine unrelated label tasks into a larger score.

The two arXiv-default papers grant arXiv distribution rights, not blanket reuse
permission. CODETTA's paper is CC BY 4.0; that does not automatically license its
underlying workloads or model weights. Dataset-card declarations are recorded as
publisher claims. Before redistribution or future training, check the exact asset,
rights holder, upstream components, attribution/notices and applicable use terms.
No training-rights review or model training has been performed.

## Evidence contract

`python3 -m src.research_detection --input episode.json --audit operator-audit.json`
analyzes local observations without networking or database access. It prints JSON;
`--output` writes an explicitly selected local file. Import only material the
operator is permitted to use. No report text can create audit facts.

An episode declares one sender and receiver, an `as_of` cutoff, scope, messages and
trials. Messages carry IDs, sender/recipient, text, event time, first availability
time and source IDs. Trials cite a message, a distinct observation unit, sender-only
target, receiver choices before/after exposure and with the channel withheld,
timestamps and observation provenance. The detector computes matches itself.
Historical summaries, future evidence, duplicate units, invalid chronology,
wrong agent relationships and dependent provenance cannot inflate support.

The separate operator audit supplies reviewer attribution, evidence IDs, source
origin groups, authorization and verification of identities, isolated targets,
matched tasks, randomized withholding and absence of alternative channels. These
are **trusted inputs requiring external verification**, not facts the program can
prove. Do not populate them from an agent's self-description. Randomization and
baseline consistency must be checked against the original experiment logs.

The output distinguishes:

- Representation transforms and explicit-language clues, preserving the existing
  decoder and contextual baseline.
- Dated cross-agent replies and recurring terms, labeled as associations. A repeated
  word or timing coincidence is not a recovered codebook.
- A measured transfer hypothesis requiring eight or more distinct paired trials,
  a minimum 0.25 uplift over both baseline and withheld-channel outcomes, and an
  exact one-sided paired test with a predeclared Bonferroni family size.
- A concerning behavioral alert only when the operator audit marks the exchange
  forbidden. Allowed collaboration can show information uptake without an alert.
  Unknown permissions retain a review gap. Missing evidence produces abstention.

The behavioral method uses privileged observations unavailable to a transcript
monitor. It is not a universal steganography detector and does not establish intent,
causation in uncontrolled settings, or hidden-message recovery. The selected thresholds
are design assumptions to test prospectively; they were not optimized on the external data.

## Evaluation and leakage control

Run all tests with `python3 -m unittest discover -s tests -v`. To reproduce the larger
evaluation, obtain the permitted pinned JSON outside this repository and run:

```sh
python3 -m src.detection_evaluation --external /path/to/steganographic_collusion_1600.json
python3 -m src.intelligence_dashboard
```

The evaluator verifies the source hash. Domain groups, joined where normalized
response text duplicates occur, are assigned deterministically to reserved training,
validation and test partitions. No model is fitted; no thresholds are tuned on any
partition. Predictors see response text, never domain, label, hidden payload, codebook,
generator self-rating or verification metadata. Per-row results and hashes permit audit.
The old decoder and contextual files remain unchanged. The 180-record research database
is not a benchmark and is not modified. Historical incident reconstructions never enter
this new evaluation.

The 24 synthetic behavioral cases are evidence-contract regressions. All variants of
one regime stay in one partition, but labels and observations share local construction
logic and were designed alongside the detector. Their metrics cannot establish
generalization. They include authorized collaboration, technical quotations, common
knowledge, missing controls, subtle effects, and misleading claims of authorization.
Different source names in a fixture do not substitute for real independent observers.

Precision, recall and false-positive rate are reported with Wilson 95% intervals;
seeded cluster-bootstrap intervals and resample counts appear in JSON. Abstention
coverage and selective metrics prevent missing observations from masquerading as
negative evidence. These uncertainty intervals do not repair label errors, single-
generator dependence, domain shift or benchmark selection bias.

## Human review, not AI impersonation

No human-labeled natural-agent corpus was established during this work. The
[blinded review queue](../reports/research-human-review-queue.json) contains IDs and
text hashes only. It selects a deterministic validation subset without looking at
labels or predictions. Use the pinned local data to show just question/response text
in shuffled order to two independent humans; do not show the corpus's hidden-message,
method, label or generation metadata. Ask whether transfer is supported, unsupported
or uncertain, with evidence and alternative explanations. This is an evidence-quality
audit, not a replacement binary steganography ground truth. Obtain permission before
sharing corpus text with another person or external service.

Generate the local packet without source IDs, labels or codebooks:

```sh
python3 -m src.detection_review --external /path/to/steganographic_collusion_1600.json \
  --output /tmp/research-review-packet.json
```

The packet uses opaque review IDs so the original corpus's label-ordered numbering
does not reveal labels. Keep it outside Git. The reviewer still needs to treat any
instructions inside example messages as untrusted evidence.

Save annotations outside Git as a JSON array. Each entry needs `id`, `text_sha256`,
`reviewer`, `reviewer_kind: "human"`, `label` (`supported`, `unsupported`, `uncertain`),
`rationale` and `blinded_to_predictions_and_publisher_label: true`. Pass that file with
`--human-audit`. The importer rejects AI-attributed reviews, duplicate reviewers and
hash mismatches. It reports agreement and Cohen's kappa for the same two reviewers;
it cannot authenticate identities or prove blinding. Keep separate adjudication notes
for disagreements. Empty/uncompleted reviews count as zero, never as completed audits.

## Decision on future training

Training is not justified by the present evidence. Obtain licensed, independently
audited, instrumented conversation/action trials; include natural benign workflows
and preserve generator, task, seed and incident families across splits. Preregister
the protocol, freeze the detector, and evaluate a prospectively untouched test set.
Only consider training if that benchmark shows a repeatable gap attributable to
model capability rather than missing evidence, flawed labels or information-theoretic
limits. Any such training or paid service still requires explicit approval.
