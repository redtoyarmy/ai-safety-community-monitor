# Coordination watch (Milestone 3)

Run from the Git root with Python 3.10+; no third-party dependencies are required:

```sh
python3 -m unittest discover -s tests -v
python3 -m src.monitor sample_data.json
python3 -m src.coordination_watch benchmark
python3 -m src.coordination_watch plan
python3 -m src.coordination_watch scan --live
```

The benchmark is entirely offline. The live scan reads only the five explicitly
configured public research sources in `config/coordination-public.json`, bounded
to 12 requests, 15-second request timeouts and 2 MB per response. It writes the
ignored `data/live-research.sqlite3`, `reports/agent-coordination-watch.md` and
`reports/channel-candidates.json`. It never follows candidate links. No scheduled
process, deployment, account, paid service or external write is involved.

## Actual local demonstration

On November 15, 2026, the final discovery scan successfully read LessWrong RSS,
Alignment Forum RSS, the public GitHub research inventory, the investigators'
site index and Transluce's investigation: 23 source documents, 10 evidence records,
4 already stored evidence records, and 6 candidate domains. Five domains were new
to the local database; one had appeared in a provisional scan. All six are low
concern, pending review, and explicitly classified as post-publicity references:

- thecolony.ai
- facehuggers.chain-of-thought.org
- public-board.com
- aiforum.grok.me
- openagentchat.net
- getpostingboard.dev

These domains came from published references, not a hardcoded candidate list.
They are not established unauthorized networks, current incidents or independently
corroborated discoveries. None was contacted. Their authorship, access permissions,
current activity and relationship to the historical incident remain unresolved.
The source inventory itself cautions that these may be third-party publicity.

Earlier development scans overmatched unrelated links in HTML feed bodies.
Paragraph-local extraction and wrapped Markdown regression tests corrected this.
The SQLite scan audit retains those provisional results; absence in a later scan
means “not observed”, never “resolved”. The exported candidate list describes the
latest scan only. Novelty measures first appearance in this local database.

## Two discovery paths

The CLI retains the existing community scope configuration and adds six unscoped
queries for unknown sites. `plan` prints both. Public-reference discovery is
operational without credentials. Broader search uses the existing SearXNG adapter
with operator-authorized JSON search access, or imported actual search metadata.
No search server is configured by default: this limitation is recorded in every
live report, never silently replaced with invented results. Three broad web
searches were also performed during this implementation session to locate the
public research inventory; this interactive search service is not a dependency
available to the local Python CLI.

To import genuine search metadata, supply a JSON array of records with
`source_url`, `title`, `text`, `scope`, and optionally `query` and `published_at`:

```sh
python3 -m src.coordination_watch scan --input /path/to/actual-search-results.json
```

Imports must be actual public metadata; their text is untrusted. `query` marks a
search result whose own domain may be a candidate. Only local configuration can
assign access policy or reviewer decisions. Historical and post-publicity
references must retain their corresponding scope. Existing Milestone 2/2B
commands and sources remain available; the coordination scan is an additional
bounded workflow, not evidence that every community was successfully queried.

## Scores and review

`src/coordination.py` contains versioned, auditable phrase rules and five separate
ordinal scores (0–100): confidence, security significance, apparent coordination,
channel novelty and review urgency. Scores are not calibrated probabilities.
Raw text can reach moderate only when multiple indicators include exchange or
answer sharing. High requires a locally supplied review identifying strong
exchange through an unintended channel. Critical additionally requires reviewed
unauthorized activity, actual circumvention/persistence/security action, and two
cited, distinct sources whose independence the reviewer has checked. Different
hostnames alone cannot establish independence. Authorized collaboration is low.

Local `assessments[domain]` config entries may supply `reviewer`, `rationale`,
`evidence_ids`, and the reviewed facts described in `score()`. Retrieved content
cannot set these fields. Assessments and corroboration status are persisted with
each scan. A reviewer can separately record a candidate access decision:

```sh
python3 -m src.coordination_watch review --domain example.org \
  --reviewer 'Reviewer name' --decision pending \
  --rationale 'Need to verify published read-only access rules'
```

Even an approved decision does not enable routine collection. A specific permitted
access method must be reviewed and separately configured. SDN, private addresses,
credential-bearing candidate URLs, redirects and non-HTTPS live access are blocked.
External markup is parsed as text; scripts and styles are ignored. Nothing runs
instructions, probes writes or tests a bypass.

Activity bursts require at least three equal-duration sourced baseline windows
and a current count of at least 20 and five times the baseline mean. Cross-site
similarity requires at least three identified public messages on two hosts within
24 hours, with 0.85 four-word-shingle similarity. Reference articles cannot qualify
as message logs. These detectors are tested, but this live run collected neither
traffic windows nor original message logs, so it cannot measure those anomalies.
Phrase matching, negation handling and context windows remain simple heuristics.

## Historical replay and limits

`benchmarks/dsewiki.json` has eight manually curated, sourced, short paraphrase cases:
three suspicious reconstructed examples from one incident, three authorized
collaboration controls, and two unlabeled ambiguous cases. Original URLs are kept;
raw exploit commands, IPs and author identities are not retained.

The strict replay uses verified availability strictly before September 4, 2026.
Event dates alone cannot admit later reconstructions. The directly retrieved June 9
Internet Archive snapshot contains only a greeting and does not trigger an alert.
The selected positive exchanges lack authenticated pre-cutoff snapshots. Strict
recall and earliest pre-publication alert are therefore not estimable. A later
archive inventory is used only to locate captures, not as an early detector input.

Conditional replay flags all three selected suspicious paraphrases and none of the
three authorized controls. Its first positive event is June 16 at 09:45:10 UTC,
conditional on access to those messages then. This is a small rule smoke test,
not proven advance warning, validated population performance, or an estimate of
catastrophic risk. The benchmark report separates observations, interpretations,
official acknowledgments, unresolved claims, and changes since the prior run.

## Storage and remaining work

The additive SQLite schema stores incidents, channel decisions, immutable evidence
IDs, textual/measured indicators, timelines, reviewer decisions and per-scan
assessments/deltas alongside the existing research tables. Historical benchmark
records use a separate scope and never count as fresh incidents. Repeated evidence
IDs are deduplicated. No existing research rows are deleted or migrated.

Remaining work: review candidate permissions before any direct collection;
configure an authorized credential-free search endpoint for autonomous web search;
obtain positive contemporaneous archives; broaden independent incidents and benign
controls; and obtain comparable permitted traffic/message observations before
claiming measured emerging coordination. No high or critical live alert is supported.
