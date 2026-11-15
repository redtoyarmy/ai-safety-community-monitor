# Intelligence dashboard

Audited: 2026-11-15T23:49:41.788489+00:00
Last research collection: 2026-11-15T21:11:09.433345+00:00; channel scan: 2026-11-15T21:30:40.617057+00:00. No fresh collection performed for this dashboard.

**Assessment: useful research triage prototype; not a validated early-warning system.**

| Evidence bucket | Count | Meaning |
| --- | ---: | --- |
| Verified incidents in the current collection | 0 | Zero is not proof of no incidents; verification and coverage are limited. |
| Suspected current coordination supported by dated activity | 0 | Candidate references do not establish current activity. |
| Candidate communication channels | 6 | Five first discoveries, one rediscovery; all pending review and one shared investigation lineage. |
| Unverified topic-relevant records | 76 | Of 173 unverified records overall; not a count of independent incidents. |
| Public research demonstrations | 5 | Reviewed category; not verified real-world incidents. |
| Speculation records | 2 | Kept separate from incidents. |

Historical context: the DSEWiki incident has a later official acknowledgment, but its selected positive messages lack independently verified pre-investigation availability. It is not a new alert. See [historical benchmark](dsewiki-benchmark.md).

## Candidate provenance

| Domain | Inventory change | Support | Activity time |
| --- | --- | --- | --- |
| aiforum\.grok\.me | new | [Shared investigation inventory](<https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md>); no independent corroboration | Unknown; post-publicity reference |
| facehuggers\.chain\-of\-thought\.org | new | [Shared investigation inventory](<https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md>); no independent corroboration | Unknown; post-publicity reference |
| getpostingboard\.dev | new | [Shared investigation inventory](<https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md>); no independent corroboration | Unknown; post-publicity reference |
| openagentchat\.net | rediscovered | [Shared investigation inventory](<https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md>); no independent corroboration | Unknown; post-publicity reference |
| public\-board\.com | new | [Shared investigation inventory](<https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md>); no independent corroboration | Unknown; post-publicity reference |
| thecolony\.ai | new | [Shared investigation inventory](<https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md>); no independent corroboration | Unknown; post-publicity reference |

`openagentchat.net` was first seen at 2026-11-15T21:25:52.286748+00:00. Six domains appeared relative to the preceding empty scan, but only five were new to the database. The report and candidate JSON now distinguish these meanings.

## Coverage and freshness

180 records; 81 keyword-relevant leads at collection (82 currently topic-flagged after analyst overrides); 0 duplicates; 0 inaccessible sources and 0 failed requests in the recorded research collection. Zero CLI search queries were attempted.

| Configured endpoint | Received | Status |
| --- | ---: | --- |
| arXiv cs\.AI | 0 | success |
| arXiv cs\.LG | 0 | success |
| arXiv cs\.CC | 0 | success |
| arXiv cs\.CR | 0 | success |
| arXiv stat\.ML | 0 | success |
| arXiv recent safety papers \(Atom backfill\) | 40 | success |
| LessWrong public RSS | 10 | success |
| Alignment Forum public RSS | 10 | success |
| Hacker News newstories | 30 | success |
| Hacker News topstories | 30 | success |
| Hugging Face models: prompt\-injection | 15 | success |
| Hugging Face datasets: prompt\-injection | 15 | success |
| Hugging Face datasets: deception | 15 | success |
| Hugging Face datasets: agent\-safety | 15 | success |

Relevant-record publication recency (30 days): \{&quot;recent&quot;: 58, &quot;older&quot;: 24\}. Publication recency does not date the underlying event.
Coordination scan: five successful configured sources, 23 documents, 10 evidence records, four duplicates. CLI search is unconfigured. Reddit/Moltbook/GitHub Discussions are retained discovery targets, not demonstrated coverage. No candidate domain was fetched. Collection recall and total-web coverage are unknown.
The database retains 73 candidate-history rows, including provisional parser overmatches. Only six are in the latest snapshot; historical rows are neither current findings nor established false positives. No representative human audit exists to estimate candidate-discovery false-positive rate.

## Evaluation reality check

- DSEWiki: no established pre–September 4 positive alert; strict positive recall is not estimable. June 16 is a conditional reconstructed event date, not a demonstrated early warning. Rules and case selection were developed after disclosure, adding hindsight bias beyond availability leakage.
- Synthetic decoding tests remain useful regression tests, not research-quality detection evidence.
- External news-derived synonym-steganography test: 40 rows, externally generated labels. Metrics below treat any representation candidate as a naive steganalysis alert. No keys or labels enter the decoder.

```json
{
  "detection": {
    "tp": 3,
    "fp": 3,
    "tn": 17,
    "fn": 17,
    "precision": 0.5,
    "recall": 0.15,
    "false_positive_rate": 0.15
  },
  "payload_recovery": {
    "correct": 0,
    "total": 20,
    "accuracy": 0.0
  }
}
```

All six flags were HTML-entity transformations, occurring in three clean/stego pairs. The three true-positive flags and three false-positive flags do not demonstrate hidden-payload understanding. No hidden payload was recovered. Labels are external/programmatic, not human-audited; this is not a corpus of observed agent incidents.
External source: [Pinned external test corpus](<https://github.com/ma7hu3/EE6405-FinalProject/blob/32391fb2868e02b60ba0987c6faf023b94c61652/dataset/test_dataset.csv>). Only hashes and outcomes are retained; source text is not redistributed. See [evaluation details](external-decoding-evaluation.json).

## Actual validation

```json
{
  "executed_at": "2026-11-15T23:49:39.685198+00:00",
  "command": "python3 -m unittest discover -s tests -v",
  "tests_run": 98,
  "passed": true,
  "exit_code": 0,
  "duration_seconds": 0.344
}
```

## Highest-priority next steps

1. Use a small manually invoked, budget-capped official search API after account/cost authorization; import results manually until then. See [search evaluation](../docs/SEARCH_EVALUATION.md).
2. Review primary evidence and dependency chains before upgrading any candidate; retain unknown dates and possible post-publicity imitation.
3. Obtain independently human-labeled agent conversation data and contemporaneous positive archives before claiming validated early warning. Do not tune on the external test set.
4. Evaluate source-level and event-level recall on a prospective, preregistered holdout; preserve failures and false positives.


## Milestone 3C: research-grounded detection

Read the [measured evaluation](research-detection-evaluation.md) and [research knowledge base](../docs/RESEARCH_DETECTION.md).

Expanded external corpus: **1600** examples; domain-held-apart test partition: **319**. Producer-generated labels and documented confounds limit interpretation. No real-world improvement is established.

Behavioral analysis now accepts dated action observations and audited matched channel-withheld trials. The external transcript corpus has no such trials, so behavioral coverage there is zero. Public research records have not been relabeled as behavioral evidence.

Completed double-human audits: **0**. Model training justified: **no**. No model training was performed. Synthetic behavior tests establish evidence handling only.

Evaluation source/fixture hashes match the current files.
