"""Equal-input, equal-workload experiments. No fitting or real-world label claims."""
import hashlib
import json
from pathlib import Path
import time
from .stateful_correlation import correlate, read_graph, sidecar, VERSION, available
from .early_warning import assess
from .early_store import snapshot
from .detection_statistics import metrics, cluster_intervals
from .threat_reference import read as read_references


def ranked(rows,k,mode):
    score='baseline_score' if mode=='exploratory' else 'score'
    keep='baseline_retained' if mode=='exploratory' else 'retained'
    return [r['id'] for r in sorted(rows,key=lambda r:(-r[score],-r['consequence'],-r['novelty'],r['available_at'],r['id'])) if r[keep]][:k]


def compare(records,labels,k,as_of,groups=None):
    result=correlate(records,as_of,budget={'review_workload':k},include_synthetic=True)
    modes={};byid={r['id']:r for r in result['rows']}
    for mode in ('exploratory','stateful'):
        selected=set(ranked(result['rows'],k,mode));pairs=[(i in selected,labels[i]) for i in byid if i in labels]
        modes[mode]=dict(metrics=metrics(pairs),selected=sorted(selected),review_workload=len(selected),
                         missed_labeled_ids=sorted(i for i in byid if labels.get(i) and i not in selected))
        if groups:modes[mode]['cluster_intervals']=cluster_intervals([(groups[i],i in selected,labels[i]) for i in byid],iterations=500)
    return dict(modes=modes,costs=result['costs'],coverage=result['coverage'],
                newly_prioritized_ids=sorted(set(modes['stateful']['selected'])-set(modes['exploratory']['selected'])),
                newly_retained_ids=[r['id'] for r in result['rows'] if r['retained'] and not r['baseline_retained']],
                candidate_relationships=sum(e['kind']=='inferred' for e in result['edges']))


def evaluate(db='data/live-research.sqlite3'):
    authored=json.loads(Path('benchmarks/stateful-cases.json').read_text());cases=authored['cases']
    records=[c['record'] for c in cases];labels={c['record']['id']:c['useful_review'] for c in cases};groups={c['record']['id']:c['group'] for c in cases}
    experiment=compare(records,labels,6,'2026-10-05T00:00:00+00:00',groups)
    first={m:{} for m in ('exploratory','stateful')};slices=[]
    for date in authored['cutoffs']:
        r=correlate(records,date,include_synthetic=True,budget={'review_workload':6})
        for mode in first:
            for ident in ranked(r['rows'],6,mode):
                if labels[ident]:first[mode].setdefault(ident,date)
        slices.append(dict(as_of=date,eligible=len(r['rows']),selected={m:ranked(r['rows'],6,m) for m in first}))
    delays={}
    from datetime import datetime
    for mode,found in first.items():
        seconds=[(datetime.fromisoformat(at)-available(next(r for r in records if r['id']==i))).total_seconds() for i,at in found.items()]
        delays[mode]=dict(first_review_signal_by_id=found,mean_seconds_from_local_availability=sum(seconds)/len(seconds) if seconds else None,
                          censored_positive_ids=sorted(i for i,y in labels.items() if y and i not in found))
    old=json.loads(Path('benchmarks/exploratory-cases.json').read_text());oldcases=[c for c in old['cases'] if c['partition']=='test']
    frozen=compare([c['record'] for c in oldcases],{c['record']['id']:c['useful_lead'] for c in oldcases},5,'2026-11-16T01:00:00+00:00')
    live=read_graph(sidecar(db));live_summary=None
    if live:
        baseline=ranked(live['rows'],10,'exploratory');new=ranked(live['rows'],10,'stateful')
        live_summary=dict(records=len(live['rows']),review_workload=10,baseline_selected=baseline,stateful_selected=new,
                          newly_prioritized_ids=sorted(set(new)-set(baseline)),
                          priority_increases=sum(r['priority_boost']>0 for r in live['rows']),
                          observed_edges=sum(e['kind']=='observed' for e in live['edges']),inferred_edges=sum(e['kind']=='inferred' for e in live['edges']),
                          candidate_components=len(live['clusters']),costs=live['costs'],coverage=live['coverage'],
                          new_candidate_relationships=live.get('new_candidate_relationships'),
                          precision=None,recall=None,false_positive_rate=None,time_to_first_actionable_signal=None,
                          novel_validated_discoveries=None,label_status='No independent human labels; queue changes are not discoveries')
    refs=read_references(Path(db).with_name('threat-reference.sqlite3'))
    historical=[]
    for item in refs['items']:
        if item['kind']=='incident' and item['id'] in ('1668','1828'):
            r=item['payload'];historical.append(dict(id=r['id'],url=r['url'],incident_date=r['incident_date'],earliest_report_date=r['first_publication'],
                                                     exact_first_publication_timestamp=None,prospective_lead_time=None,
                                                     limitation='Historical reference only. No independently verified pre-publication observations in this project.'))
    files=['src/stateful_correlation.py','src/early_warning.py','benchmarks/stateful-cases.json','benchmarks/exploratory-cases.json']
    return dict(version=VERSION,protocol='Frozen rule comparison at equal K. AI-authored regression data, not independent holdout; no fitting or training.',
                label_provenance=authored['label_provenance'],human_audits_completed=0,synthetic_sequence=experiment,
                time_sliced_synthetic=dict(cutoffs=slices,delays=delays,meaning='Review-eligible labeled useful signal, not confirmed incident; scheduled slice resolution is 1 day.'),
                previous_frozen_cases=frozen,unlabeled_live=live_summary,historical_candidates=historical,
                hashes={f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files},
                training_justified=False,validated_real_world_improvement=False,
                limitations=['No transfer of Brown et al. 30% earlier detection result.',
                             'Wilson and cluster intervals are descriptive for authored cases; labels and case selection dominate uncertainty.',
                             'Source coverage is observed collection coverage, not coverage of the unknown source population.',
                             'ATLAS and incident reports are reference knowledge, never positive test labels or recovered messages.',
                             'Bulk AIID archives unavailable (403); subset coverage and unvalidated bulk adapter disclosed.'])


def write_report(result):
    Path('reports/stateful-correlation-evaluation.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Milestone 3E — threat intelligence and stateful correlation evaluation','',
           'This is an experimental local research implementation. No validated real-world detection improvement or earlier-warning claim is established.',
           '', '## Equal-workload experiments','',result['protocol'],'',
           'Metrics below use **AI-authored synthetic useful-review labels**, not maliciousness labels. No independent human audits have been completed. Labels and group IDs never enter detector inputs.',
           '', '| Dataset / detector | Review workload | Precision (95% Wilson) | Recall (95% Wilson) | False-positive rate (95% Wilson) |',
           '|---|---:|---|---|---|']
    def rate(m,k):
        v=m[k];ci=m[k+'_ci95'];return 'Not estimable' if v is None else f'{v:.1%} [{ci[0]:.1%}, {ci[1]:.1%}]'
    for dataset in ('previous_frozen_cases','synthetic_sequence'):
        for mode,r in result[dataset]['modes'].items():
            m=r['metrics'];lines.append(f"| {dataset} / {mode} | {r['review_workload']} | {rate(m,'precision')} | {rate(m,'recall')} | {rate(m,'false_positive_rate')} |")
    live=result['unlabeled_live'] or {}
    lines += ['', 'The old 12-case test partition is unchanged. The new 24-record sequence is authored development/contract data, not an independent test set. Records from the same scenario form bootstrap clusters. Exact selected IDs, misses, costs and cluster intervals are in the companion JSON.',
              '', '## Local corpus and costs','',f"Screened {live.get('records')} stored records with K=10 for both methods. {live.get('priority_increases')} records received a correlation priority increase; {len(live.get('newly_prioritized_ids',[]))} entered the top ten relative to the baseline.",
              f"Stored graph: {live.get('observed_edges')} literal mention edges, {live.get('inferred_edges')} inferred associations, {live.get('candidate_components')} association components. These are not discoveries of coordinated actors.",
              '', 'Correlation requests: **0**; paid calls: **0**. Exact local elapsed time, pair comparisons, detailed analyses and source counts are in JSON. Detailed-analysis and pair budgets can defer work; a deferred analysis is not a negative finding.',
              '', 'Live precision, recall, false-positive rate, novel validated discoveries, missed findings and time to first actionable signal are **not estimable** without independent labels and prospective observations.',
              '', '## Time-sliced evaluation and leakage controls','',
              'Synthetic replay advances through four fixed daily cutoffs. Only observations available by each cutoff enter either method. The JSON reports first review selection, delay from availability and right-censored positives. This tests chronology mechanics, not real-world warning time.',
              'Publication, incident and local observation dates remain distinct. Historical reference records are excluded from the live graph and review counts. Neither AIID metadata nor historical incident labels is fed into the detector or used as prospective ground truth.',
              '', '## Reference coverage and licensing','',
              '[MITRE ATLAS](https://github.com/mitre-atlas/atlas-data) 2026.10, format 6.1.0, pinned Git revision and SHA256 in [provenance](threat-reference-provenance.json). All 221 techniques and 16 tactics imported; original references retained. Apache 2.0; project mapping rules are modifications and do not imply MITRE endorsement.',
              '[AIID snapshots](https://incidentdatabase.ai/research/snapshots/) and [terms](https://incidentdatabase.ai/terms-of-use/) reviewed. Official archive and Excel export each returned HTTP 403. Selected official structured pages supply incidents 1, 1668 and 1828, plus five classification records for incident 1. No classifications were supplied for 1668 or 1828. This is not complete AIID coverage.',
              'Imported AIID metadata is attributed to Responsible AI Collaborative and contributors, under CC BY-SA 4.0. Report text, report descriptions, submissions, internal account IDs, media and narrative classification fields are excluded. Any redistribution of adapted reference metadata must retain attribution and share-alike terms. The bulk snapshot adapter is tested on authored archive fixtures but could not be validated against the unavailable production archive.',
              '', '## Historical evaluation candidates','']
    for r in result['historical_candidates']:
        lines.append(f"- [AIID {r['id']}]({r['url']}): incident date {r['incident_date']}; earliest imported report date {r['earliest_report_date']}. Exact first-publication timestamp and prospective lead time unknown.")
    lines += ['', 'DSEWiki/AIID 1668 and its derivative reports share an evidence lineage; report counts are not independent corroboration. Incident 1828 concerns the Trajectory Labs/Epoch AI evaluation and is a separate comparison candidate. Existing DSEWiki records and evaluations were preserved.',
              '', '## Remaining limitations and next validation','',
              'Literal strings can be spoofed or copied. Similar jargon can create large association components. An ATLAS match is a low-confidence descriptive hypothesis; it establishes neither malicious intent nor independent AI objectives. No speculative payload is presented as a recovered message.',
              'Next validation requires independently audited useful-lead labels, case-level split isolation, archived first-availability evidence, and a prospectively frozen K and ruleset. Human review is requested through the local queue; no subjects are contacted and no discovered website is probed.',
              '**Model training is not justified by this benchmark.** No model was trained. Brown et al.’s reported 30% improvement does not apply to this project.','']
    Path('reports/stateful-correlation-evaluation.md').write_text('\n'.join(lines))


if __name__=='__main__':
    result=evaluate();write_report(result)
    print(json.dumps({k:result[k] for k in ('training_justified','validated_real_world_improvement')},indent=2))
