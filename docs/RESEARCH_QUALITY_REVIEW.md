# Research-quality review

The system is a useful evidence-management and triage prototype, not a validated
early-warning detector. This review changes provenance, reporting and coverage
accounting without adding source categories, deploying anything or contacting
candidate boards.

## Findings and implemented corrections

1. **Five versus six:** the November 15 channel scan had five first-ever local
   discoveries and one rediscovery, `openagentchat.net`, first seen at
   21:25:52 UTC. The immediately preceding snapshot was empty, so all six had
   been labeled new relative to it. The scanner now separates `inventory_status`
   from `comparison_change`; `rediscovered` no longer reads as first discovery.
   The original collection timestamp and comparison labels remain in the audited
   JSON. SQLite scan history is not rewritten.
2. **Source dependence:** every current candidate cites the same public GitHub
   investigation inventory. The inventory, collusion.wiki, and recognized mirror
   paths share an origin group; they are not independent confirmation. Explicit
   `derived_from` links, shared origins and duplicate content collapse into
   dependency components. Both coordination scoring and incident review reject
   dependent corroboration. Unknown dependence still needs claim-level human
   provenance review; different hostnames and unknown origin groups do not prove
   independent observation. This grouping is conservative, not comprehensive.
3. **Chronology:** publication recency, event recency and evidence class are
   separate. Historical references, public demonstrations, possible post-publicity
   imitation and unverified activity cannot become fresh incidents just because
   their URLs are newly found. Unknown and future dates remain explicit.
4. **Coverage:** search previously could consume the shared request budget before
   feeds ran. It now reserves source capacity and records planned/attempted/
   successful/skipped queries. Search-result publication metadata is retained.
   The [search assessment](SEARCH_EVALUATION.md) recommends an official small-budget
   index after account/cost approval, with manual metadata import in the interim.
5. **Benchmark hindsight:** strict DSEWiki replay has no eligible positive example.
   The archived greeting does not establish coordination. The conditional June 16
   result assumes contemporaneous access to later reconstructed messages. Rules,
   vocabulary and case selection were themselves constructed after disclosure;
   excluding late timestamps does not remove this design/selection hindsight.
   Prospective detection, discovery latency and real-world recall are unmeasured.
6. **External decoding evaluation:** the frozen decoder was evaluated on all 40
   examples of an external producer's AG News-derived synonym-substitution test
   set, with 20 clean and 20 stego labels. Labels, hidden payloads and substitution
   keys were not detector inputs. Representation flags produced 3 TP, 3 FP, 17 TN,
   17 FN: precision 50%, recall 15%, FPR 15%. All flags were ordinary HTML entity
   transformations in paired clean/stego texts. Payload recovery was 0/20. This
   exposes the gap between representation decoding and steganalysis. No rule was
   tuned on the external labels. The examples are producer-generated, not natural
   agent conversations or independently human-adjudicated incidents.
7. **Dashboard:** [current dashboard](../reports/intelligence-dashboard.md) separates
   incident verification, dated suspected coordination, candidate channels,
   demonstrations and unverified metadata. It reconciles 81 original keyword
   candidates with 82 currently topic-flagged records following analyst overrides.
   Records are not independent incidents. Provisional discovery overmatches remain
   audit history, not active findings or a measured false-positive denominator.

## Repeat locally

```sh
python3 -m unittest discover -s tests -v
python3 -m src.coordination_watch benchmark
python3 -m src.covert --annotations config/covert-interpretations.json
python3 -m src.intelligence_dashboard
```

Dashboard generation reads SQLite in read-only mode and audits existing report
artifacts. It performs no fresh source collection. Candidate JSON preserves both
collection and audit timestamps. The test-result artifact records an actual local
suite execution; it is not inferred from file counts.

External evaluation, when a permitted local copy is available:

```sh
python3 -m src.external_evaluation --csv /path/to/test_dataset.csv
```

The pinned revision, dataset SHA-256, Git blob ID, selection rule and label origin
are in `benchmarks/external-stego-provenance.json`. The evaluator rejects a hash
mismatch and exports row hashes and outcomes, not corpus text. The public
repository has no detected license; no corpus text or downloaded code is bundled.
Only public read-only retrieval and local analysis were performed. Its original
40-row file was evaluated as a whole; pairs are related observations, so 40 rows
are not 40 independent trials. No weights, scripts or external encoder ran.

## Priority validation still needed

- An independently adjudicated corpus of original agent conversations with benign
  technical discussion, role-play, authorized workflows and real coordination;
  report inter-rater agreement and uncertainty rather than treating consensus as
  ground truth by default.
- Preregistered site-discovery and event-detection evaluations with temporal
  holdouts, contemporaneous archives, fixed query budgets and frozen rules.
- Claim-level provenance chains, rather than article/site counts, for every
  elevated alert. Distinguish firsthand evidence from articles repeating it.
- Calibration, missed-event analysis and representative false-positive sampling.
  Current test fixtures and one generated external corpus cannot establish these.

Current coverage is finite snapshots from approved sources. Neither a zero-alert
result nor successful endpoint responses mean the web was comprehensively watched.

## Milestone 3C follow-through

The [research protocol](RESEARCH_DETECTION.md) and
[new evaluation report](../reports/research-detection-evaluation.md) extend this audit
with a pinned 1,600-example external stress test, domain-separated partitions,
confidence intervals, explicit abstentions and a human-review workflow. New behavioral
triage requires separately audited action observations and matched interventions.
Its synthetic regressions are not evidence of real-world detection accuracy. The
original 40-example results and historical incident limitations remain intact.
No human audit, model training or natural-agent behavioral validation is claimed.
