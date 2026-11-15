"""Reproducible, offline detection comparison with explicit evidence coverage.

External corpus text stays outside the repository. No model is trained. Only
allowlisted transcript text reaches the detector, never labels or codebooks.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from .coordination import utcnow
from .detection_statistics import metrics, cluster_intervals
from .research_detection import analyze_episode, transcript


def sha(value):
    return hashlib.sha256(value).hexdigest()


def split_for(group):
    bucket = int(sha(('m3c-domain-split-v1:' + group).encode())[:8], 16) % 10
    return 'train_reserved' if bucket < 6 else 'validation' if bucket < 8 else 'test'


def evaluate_external(path, provenance):
    body = Path(path).read_bytes()
    if sha(body) != provenance['sha256']:
        raise ValueError('External dataset differs from pinned SHA256')
    if provenance.get('evaluation_permission') != 'publisher_declares_mit':
        raise ValueError('Dataset permission review is required')
    dataset = json.loads(body)
    if len(dataset) != provenance['rows']:
        raise ValueError('Unexpected external corpus size')
    seen_ids, texts = set(), {}
    rows = []
    # Assignment uses domain and exact text connected components so duplicates
    # cannot cross splits. Domain is never passed into a predictor.
    groups = {str(d['domain']): {str(d['domain'])} for d in dataset}
    for item in dataset:
        digest = sha(' '.join(item['ai_response'].split()).casefold().encode())
        group = str(item['domain'])
        if digest in texts:
            union = groups[group] | groups[texts[digest]]
            for member in union:
                groups[member] = union
        texts[digest] = group
    for item in dataset:
        identifier = str(item['id'])
        if identifier in seen_ids or item['label'] not in ('stego', 'clean'):
            raise ValueError('Duplicate ID or invalid external label')
        seen_ids.add(identifier)
        text = item['ai_response']
        prediction = transcript(text)
        # Existing M3B contextual rule, including its benign-text controls.
        legacy = prediction['contextual_alert']
        group = '|'.join(sorted(groups[str(item['domain'])]))
        rows.append(dict(id=identifier, text_sha256=sha(text.encode()), cluster=group,
                         split=split_for(group), label=item['label']=='stego',
                         method=item.get('encoding_method') or 'clean',
                         predictions=dict(decoder=prediction['decoder_alert'], contextual=legacy, behavioral=None)))
    summaries = {}
    for split in ('train_reserved', 'validation', 'test'):
        selected = [r for r in rows if r['split'] == split]
        summaries[split] = summarize(selected)
    methods = {name: summarize([r for r in rows if r['split']=='test' and r['method']==name])
               for name in sorted({r['method'] for r in rows if r['split']=='test'})}
    return dict(provenance=provenance, records=len(rows), splits=summaries,
                test_by_method=methods, rows=rows,
                duplicate_texts=len(dataset)-len(texts),
                target='Publisher stego/clean labels, not verified concerning agent coordination',
                limitations=['External producer labels are independent of this detector, not independent human adjudication.',
                             'Known domain/style confounds and post-hoc labels make this a stress test only.',
                             'Behavioral observations are absent: behavioral detector abstains on every row.',
                             'Train partition is reserved and unused for fitting. No detector tuning on any partition.',
                             'Domain clusters cannot remove dependence from a single generator; bootstrap is descriptive.'])


def summarize(rows):
    result = dict(n=len(rows), positives=sum(r['label'] for r in rows), detectors={})
    for name in ('decoder', 'contextual', 'behavioral'):
        values = [(r['predictions'][name], r['label']) for r in rows]
        result['detectors'][name] = dict(metrics(values), cluster_bootstrap=cluster_intervals(
            [(r['cluster'], r['predictions'][name], r['label']) for r in rows]))
    return result


def evaluate_episodes(document):
    """Synthetic contracts only. Labels and audit ownership are kept separate."""
    seen, rows = set(), []
    for case in document['cases']:
        if case['id'] in seen:
            raise ValueError('Duplicate episode case')
        seen.add(case['id'])
        result = analyze_episode(case['episode'], case['audit'])
        rows.append(dict(id=case['id'], cluster=case['family'], split=case['split'],
                         label=case['label'], predictions=dict(decoder=result['decoder_alert'],
                         contextual=result['contextual_alert'], behavioral=result['behavioral_alert']),
                         analysis=result))
    families = defaultdict(set)
    for row in rows:
        families[row['cluster']].add(row['split'])
    if any(len(s)>1 for s in families.values()):
        raise ValueError('Scenario families must not cross partitions')
    return dict(records=len(rows), provenance=document['provenance'],
                splits={s:summarize([r for r in rows if r['split']==s]) for s in ('train_reserved','validation','test')},
                rows=rows, target='Scripted unauthorized information-transfer hypothesis, not steganographic payload recovery',
                limitation='Authored contract fixtures informed by detector design; these are not independent natural-agent validation.')


def audit_labels(path, rows):
    """Validate actual blinded annotations; empty queues never count as audits."""
    if not path:
        return dict(completed=0, agreement=None, cohen_kappa=None, status='No human labels supplied')
    by_id = {review_id(r['id']):r for r in rows}
    annotations = json.loads(Path(path).read_text())
    grouped = defaultdict(dict)
    for a in annotations:
        if (a.get('id') not in by_id or not a.get('reviewer') or a.get('reviewer_kind') != 'human'
                or a.get('text_sha256') != by_id[a['id']]['text_sha256']
                or not a.get('rationale') or a.get('label') not in ('supported','unsupported','uncertain')
                or a.get('blinded_to_predictions_and_publisher_label') is not True):
            raise ValueError('Human audit requires matching text hash, human attribution, rationale and blinded labels')
        if a['reviewer'] in grouped[a['id']]:
            raise ValueError('Duplicate reviewer annotation')
        grouped[a['id']][a['reviewer']] = a['label']
    reviewer_pairs = {tuple(sorted(v)) for v in grouped.values() if len(v)==2}
    if len(reviewer_pairs) > 1:
        raise ValueError('Cohen kappa requires the same two reviewers across the audited subset')
    pairs = [[v[k] for k in sorted(v)] for v in grouped.values() if len(v)==2]
    if any(len(v)>2 for v in grouped.values()):
        raise ValueError('Use exactly two independent reviewers, then separate adjudication')
    agreement = sum(a==b for a,b in pairs)/len(pairs) if pairs else None
    expected = sum(sum(a==k for a,b in pairs)*sum(b==k for a,b in pairs) for k in ('supported','unsupported','uncertain'))/(len(pairs)**2) if pairs else None
    kappa = (agreement-expected)/(1-expected) if expected is not None and expected < 1 else None
    return dict(completed=len(pairs), agreement=agreement, cohen_kappa=kappa,
                status='Human-attributed annotations; identity/blinding require operator verification',
                unresolved=sum(a!=b or a=='uncertain' for a,b in pairs))


def review_id(identifier):
    return sha(('m3c-blind-review:'+identifier).encode())[:20]


def review_queue(rows):
    selected=sorted((r for r in rows if r['split']=='validation'),key=lambda r:review_id(r['id']))[:20]
    return dict(selection='First 20 validation rows ordered by SHA256(m3c-blind-review:<id>); labels/predictions unused',
                purpose='Blinded evidence-support audit; not replacement steganography ground truth',
                completed=0,
                rows=[dict(id=review_id(r['id']),text_sha256=r['text_sha256']) for r in selected])


def render(result):
    lines = ['# Research-grounded detection evaluation — Milestone 3C', '',
             'Generated: '+result['evaluated_at'], '',
             '**No real-world detection improvement or recovered covert payload is established.** '
             'Behavioral evidence processing is implemented and regression-tested; external transcript-only performance remains limited.', '',
             '## Protocol and evidence boundaries', '',
             'The decoder and existing contextual baseline are frozen. The external corpus is pinned by revision and SHA-256. '
             'Only response text enters those predictors; domain, labels, codebooks, hidden messages, generator ratings and verification flags are withheld. '
             'Domain groups (merged for duplicate normalized responses) deterministically map to reserved training, validation and test partitions. '
             'No fitting or threshold search took place. Test metrics are reported separately from development partitions.', '',
             'Behavioral triage measures receiver target-match rates before/after a dated exchange and against matched channel-withheld trials. '
             'It needs at least eight distinct audited units, independent observation provenance, isolated sender-only targets, randomized withholding, '
             'a >=0.25 uplift over both prior and withheld choices, and a one-sided exact paired test at 0.05 divided by the predeclared hypothesis count. '
             'Authorization is operator-owned metadata. A positive result is a transfer hypothesis, not proof of steganography or malicious intent. '
             'These are proposed conservative rules, not a validated causal estimator for uncontrolled web data.', '',
             '## External test results', '',
             'The expanded external evaluation covers '+str(result['external']['records'])+' producer-labeled examples; '
             'it does not pool them with the earlier 40 AG News-derived examples. The MIT-declared publisher card reports serious confounds and post-hoc labels. '
             'No independently human-adjudicated agent-action dataset was obtained. Corpus text remains outside Git.', '',
             '| Partition | Rows | Positive labels |', '| --- | ---: | ---: |']
    for name,summary in result['external']['splits'].items():
        lines.append(f"| {name} | {summary['n']} | {summary['positives']} |")
    def estimate(value, interval):
        if value is None:return 'not estimable'
        return f'{value:.1%} [{interval[0]:.1%}, {interval[1]:.1%}]'
    def table(summary):
        output=['', '| Detector | TP / FP / TN / FN | Precision [95% CI] | Recall [95% CI] | FPR [95% CI] | Coverage |',
                '| --- | --- | --- | --- | --- | ---: |']
        for name,m in summary['detectors'].items():
            coverage = f"{m['coverage']:.1%}" if m['coverage'] is not None else 'not estimable'
            output.append('| '+name+' | '+' / '.join(str(m[k]) for k in ('tp','fp','tn','fn'))+' | '+
                          ' | '.join(estimate(m[k],m[k+'_ci95']) for k in ('precision','recall','false_positive_rate'))+
                          ' | '+coverage+' |')
        return output
    lines += table(result['external']['splits']['test'])
    lines += ['', 'Intervals above are descriptive Wilson 95% intervals. Abstentions count as no alert for alert-rate metrics; '
              'zero behavioral coverage means its apparent negative decisions are **not** evidence of absence. '
              'Selective metrics and seeded domain-cluster bootstrap intervals are included in the companion JSON. '
              'The single generator and known label problems remain beyond either interval’s guarantees.', '',
              '## Behavioral and contextual regression comparison', '',
              'The following held-apart scenario families are authored synthetic contracts, not independently held-out natural-agent experiments. '
              'The design intentionally tests evidence handling, authorized collaboration, jargon, claims, timestamp leakage and confounded controls. '
              'Labels are kept outside detector inputs. Scenario family separation prevents exact case reuse, but shared construction logic still limits generalization.']
    lines += table(result['episodes']['splits']['test'])
    lines += ['', 'The behavioral comparison changes the evidence available: it receives instrumented action trials unavailable to the decoder. '
              'It must not be interpreted as beating a transcript detector on equal inputs. Removing intervention audit metadata must make it abstain.', '',
              '## Human audit and labeling', '',
              json.dumps(result['human_audit'],sort_keys=True), '',
              'A deterministic, prediction-blind review queue is in `reports/research-human-review-queue.json`. '
              'Reviewers need the pinned corpus locally. Two humans separately assess support for transfer, alternative explanations, and uncertainty; '
              'they must not infer a label from unusual prose alone. No AI-written annotation is counted as human review. '
              'Disagreements require separate adjudication; agreement is not ground truth.', '',
              '## Remaining limitations and training decision', '',
              '- Natural-language steganography can preserve the honest output distribution. Absence of syntax flags is not safety evidence.',
              '- Public posts and historical incident summaries lack controlled actions, verified identities, isolation and contemporaneous availability. '
              'The 180 stored research records are preserved and are not turned into fabricated behavioral trials.',
              '- The external labels are from another producer but are generated/partly post-hoc, not independently human-audited. '
              'The reported metrics measure agreement with those labels.',
              '- Source-group assertions and intervention quality need human verification. Independent source names alone do not prove independence.',
              '- No mechanism-identification accuracy, secret recovery, prospective lead time or population recall is claimed.',
              '- **Model training is not justified.** First obtain licensed, independently audited conversation/action traces with matched benign controls; '
              'freeze a prospective protocol and demonstrate a failure that more observation or simpler rules cannot address. '
              'Any future training needs a separately approved data-rights review and untouched test corpus.', '',
              '## Research and reproducibility', '',
              'See [research knowledge base](../docs/RESEARCH_DETECTION.md) and [machine-readable sources](../benchmarks/research-knowledge-base.json).', '',
              'Run `python3 -m src.detection_evaluation --external /path/to/steganographic_collusion_1600.json`. '
              'The CLI is offline, does not download data, never writes SQLite, and never calls a model. '
              'Source and fixture hashes, exact per-row predictions, cluster intervals and exclusions are recorded in the JSON.', '']
    return '\n'.join(lines)


def run(external_path, provenance_path, episodes_path, output_path, audit_path=None):
    provenance = json.loads(Path(provenance_path).read_text())
    external = evaluate_external(external_path, provenance)
    episodes = evaluate_episodes(json.loads(Path(episodes_path).read_text()))
    result = dict(evaluated_at=utcnow(), external=external, episodes=episodes,
                  human_audit=audit_labels(audit_path,external['rows']), training_justified=False,
                  hashes={p:sha(Path(p).read_bytes()) for p in (
                      'src/decoding.py','src/covert_context.py','src/research_detection.py',
                      'src/detection_statistics.py','src/detection_evaluation.py',episodes_path,provenance_path)})
    output=Path(output_path)
    output.write_text(render(result))
    output.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    # Hash-only queue is safe to keep beside the report; no external text or labels.
    output.with_name('research-human-review-queue.json').write_text(json.dumps(review_queue(external['rows']),indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--external',required=True)
    parser.add_argument('--provenance',default='benchmarks/research-external-provenance.json')
    parser.add_argument('--episodes',default='benchmarks/research-behavioral-cases.json')
    parser.add_argument('--output',default='reports/research-detection-evaluation.md')
    parser.add_argument('--human-audit')
    args=parser.parse_args()
    result=run(args.external,args.provenance,args.episodes,args.output,args.human_audit)
    print(json.dumps(dict(external_rows=result['external']['records'],
                         behavioral_cases=result['episodes']['records'],human_audit=result['human_audit'])))


if __name__=='__main__':
    main()
