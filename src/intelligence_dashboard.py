"""Offline provenance audit and concise dashboard; never launches collection."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import hashlib
from .coordination import utcnow,score
from .provenance import chronology,origin_groups
from .reporting import escape,link


def reconcile(candidate_document):
    """Correct an existing snapshot, retaining collection time and original comparison."""
    for c in candidate_document['candidates']:
        first=c['first_seen']==candidate_document['scanned_at']
        c.setdefault('original_comparison_change',c['change'])
        c['inventory_status']='first_discovery' if first else 'previously_known'
        if c['original_comparison_change']=='new':c['change']='new' if first else 'rediscovered'
    candidate_document['counts']['new_candidates']=sum(c['inventory_status']=='first_discovery' for c in candidate_document['candidates'])
    candidate_document['counts']['previously_known_candidates']=len(candidate_document['candidates'])-candidate_document['counts']['new_candidates']
    return candidate_document


def detection_summary(path):
    """Optional M3C results; never convert evaluation cases into live incidents."""
    if not path or not Path(path).exists():
        return None
    result=json.loads(Path(path).read_text())
    stale=[name for name,digest in result['hashes'].items()
           if not Path(name).exists() or hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest]
    return dict(evaluated_at=result['evaluated_at'],external_records=result['external']['records'],
                external_test=result['external']['splits']['test'],
                synthetic_test=result['episodes']['splits']['test'],
                human_audit=result['human_audit'],training_justified=result['training_justified'],
                stale_inputs=stale,
                interpretation='External producer-label stress test and authored synthetic contracts; no validated real-world gain.')


def audit(db_path,candidates_path,report_path,evaluation_path,tests_path,detection_path='reports/research-detection-evaluation.json'):
    conn=sqlite3.connect('file:'+str(Path(db_path).resolve())+'?mode=ro',uri=True)
    conn.row_factory=sqlite3.Row
    now=utcnow();candidates=reconcile(json.loads(Path(candidates_path).read_text()))
    for c in candidates['candidates']:
        evidence=[]
        for ref in c['references']:
            row=conn.execute('SELECT payload FROM coordination_evidence WHERE id=?',(ref['id'],)).fetchone()
            if not row:raise ValueError('Candidate evidence missing from database')
            e=json.loads(row[0]);e['origin_groups']=sorted(origin_groups(e));evidence.append(e)
            ref['origin_groups']=e['origin_groups'];ref['chronology']=chronology(e,candidates['scanned_at'])
        c['assessment']=dict(score(evidence,novelty=c['inventory_status']=='first_discovery'),evidence_ids=sorted(e['id'] for e in evidence))
    candidates['audit']=dict(audited_at=now,collection_timestamp_unchanged=True,
                             explanation='Original new labels compared to the preceding empty scan. Inventory first_seen shows openagentchat.net was already known; five domains are first discoveries, one is rediscovered. All six currently cite one shared investigation inventory.')
    Path(candidates_path).write_text(json.dumps(candidates,indent=2)+'\n')
    watch=Path(candidates_path).with_name('agent-coordination-watch.md')
    if watch.exists():
        text=watch.read_text().split('\n## Research-quality audit\n')[0]
        rows=text.splitlines()
        for i,row in enumerate(rows):
            if row.startswith('| openagentchat') and row.endswith('| new |'):rows[i]=row[:-len('| new |')]+'| rediscovered |'
        text='\n'.join(rows)+'\n\n## Research-quality audit\n\n'+candidates['audit']['explanation']+'\n\nPublication dates of these references and candidate activity dates are unknown. All six are post-publicity references, with possible imitation as an alternative explanation. None is established newly occurring unauthorized activity. The six domains are not six independent investigations.\n'
        watch.write_text(text)
    records=[dict(r) for r in conn.execute('SELECT * FROM findings')]
    for r in records:r['topics']=json.loads(r['topics'])
    run=conn.execute('SELECT * FROM runs ORDER BY id DESC LIMIT 1').fetchone()
    counts=json.loads(run['counts']);sources=json.loads(run['sources'])
    categories=Counter(r['category'] for r in records)
    relevant=[r for r in records if r['topics']]
    relevant_categories=Counter(r['category'] for r in relevant)
    recency=Counter(chronology(r,now)['publication_recency'] for r in relevant)
    strict=conn.execute("SELECT assessments FROM coordination_scans WHERE scope='historical_benchmark' ORDER BY id DESC LIMIT 1").fetchone()
    strict_metrics=json.loads(strict[0])['strict']['metrics'] if strict else {}
    external=json.loads(Path(evaluation_path).read_text())
    tests=json.loads(Path(tests_path).read_text()) if Path(tests_path).exists() else {'status':'not recorded'}
    inventory_count=conn.execute('SELECT count(*) FROM communication_channels').fetchone()[0]
    conn.close()
    active_suspected=[c for c in candidates['candidates'] if c['assessment']['level'] in ('moderate','high','critical') and any(r['chronology']['recent_activity_supported'] for r in c['references'])]
    data=dict(generated_at=now,collection_at=run['started_at'],candidate_collection_at=candidates['scanned_at'],
              categories=dict(categories),relevant_records=len(relevant),publication_recency=dict(recency),
              candidate_count=len(candidates['candidates']),candidate_first_discoveries=candidates['counts']['new_candidates'],
              candidate_rediscoveries=candidates['counts']['previously_known_candidates'],
              stored_candidate_history=inventory_count,suspected_current_coordination=len(active_suspected),
              coverage=sources,collection_counts=counts,strict_benchmark=strict_metrics,
              external_evaluation={k:v for k,v in external.items() if k not in ('rows','detector_hashes')},tests=tests)
    detection=detection_summary(detection_path)
    if detection:data['research_detection']=detection
    lines=['# Intelligence dashboard','',f'Audited: {now}',f'Last research collection: {run["started_at"]}; channel scan: {candidates["scanned_at"]}. No fresh collection performed for this dashboard.','',
           '**Assessment: useful research triage prototype; not a validated early-warning system.**','',
           '| Evidence bucket | Count | Meaning |','| --- | ---: | --- |',
           f'| Verified incidents in the current collection | {categories["verified incident"]} | Zero is not proof of no incidents; verification and coverage are limited. |',
           f'| Suspected current coordination supported by dated activity | {len(active_suspected)} | Candidate references do not establish current activity. |',
           f'| Candidate communication channels | {len(candidates["candidates"])} | Five first discoveries, one rediscovery; all pending review and one shared investigation lineage. |',
           f'| Unverified topic-relevant records | {relevant_categories["unverified claim"]} | Of {categories["unverified claim"]} unverified records overall; not a count of independent incidents. |',
           f'| Public research demonstrations | {categories["research demonstration"]} | Reviewed category; not verified real-world incidents. |',
           f'| Speculation records | {categories["speculation"]} | Kept separate from incidents. |','',
           'Historical context: the DSEWiki incident has a later official acknowledgment, but its selected positive messages lack independently verified pre-investigation availability. It is not a new alert. See [historical benchmark](dsewiki-benchmark.md).','',
           '## Candidate provenance','', '| Domain | Inventory change | Support | Activity time |','| --- | --- | --- | --- |']
    for c in candidates['candidates']:
        lines.append('| '+escape(c['domain'])+' | '+c['change']+' | '+link(c['references'][0]['url'],'Shared investigation inventory')+'; no independent corroboration | Unknown; post-publicity reference |')
    lines+=['','`openagentchat.net` was first seen at '+next(c['first_seen'] for c in candidates['candidates'] if c['domain']=='openagentchat.net')+'. Six domains appeared relative to the preceding empty scan, but only five were new to the database. The report and candidate JSON now distinguish these meanings.','',
            '## Coverage and freshness','',f'{counts["collected_records"]} records; {counts["relevant_findings"]} keyword-relevant leads at collection ({len(relevant)} currently topic-flagged after analyst overrides); {counts["duplicates"]} duplicates; {counts["inaccessible_sources"]} inaccessible sources and {counts["failed_requests"]} failed requests in the recorded research collection. Zero CLI search queries were attempted.', '',
            '| Configured endpoint | Received | Status |','| --- | ---: | --- |']
    lines += [f'| {escape(s["source"])} | {s["received"]} | {s["status"]} |' for s in sources]
    lines+=['', 'Relevant-record publication recency (30 days): '+escape(json.dumps(dict(recency)))+'. Publication recency does not date the underlying event.',
            'Coordination scan: five successful configured sources, 23 documents, 10 evidence records, four duplicates. CLI search is unconfigured. Reddit/Moltbook/GitHub Discussions are retained discovery targets, not demonstrated coverage. No candidate domain was fetched. Collection recall and total-web coverage are unknown.',
            f'The database retains {inventory_count} candidate-history rows, including provisional parser overmatches. Only six are in the latest snapshot; historical rows are neither current findings nor established false positives. No representative human audit exists to estimate candidate-discovery false-positive rate.','',
            '## Evaluation reality check','',
            '- DSEWiki: no established pre–September 4 positive alert; strict positive recall is not estimable. June 16 is a conditional reconstructed event date, not a demonstrated early warning. Rules and case selection were developed after disclosure, adding hindsight bias beyond availability leakage.',
            '- Synthetic decoding tests remain useful regression tests, not research-quality detection evidence.',
            '- External news-derived synonym-steganography test: '+str(external['records'])+' rows, externally generated labels. Metrics below treat any representation candidate as a naive steganalysis alert. No keys or labels enter the decoder.', '',
            '```json',json.dumps(dict(detection=external['representation_flag_vs_external_stego_label'],payload_recovery=external['payload_recovery']),indent=2),'```','',
            'All six flags were HTML-entity transformations, occurring in three clean/stego pairs. The three true-positive flags and three false-positive flags do not demonstrate hidden-payload understanding. No hidden payload was recovered. Labels are external/programmatic, not human-audited; this is not a corpus of observed agent incidents.',
            'External source: '+link(external['provenance']['source_url'],'Pinned external test corpus')+'. Only hashes and outcomes are retained; source text is not redistributed. See [evaluation details](external-decoding-evaluation.json).','',
            '## Actual validation','', '```json',json.dumps(tests,indent=2),'```','',
            '## Highest-priority next steps','',
            '1. Use a small manually invoked, budget-capped official search API after account/cost authorization; import results manually until then. See [search evaluation](../docs/SEARCH_EVALUATION.md).',
            '2. Review primary evidence and dependency chains before upgrading any candidate; retain unknown dates and possible post-publicity imitation.',
            '3. Obtain independently human-labeled agent conversation data and contemporaneous positive archives before claiming validated early warning. Do not tune on the external test set.',
            '4. Evaluate source-level and event-level recall on a prospective, preregistered holdout; preserve failures and false positives.', '']
    if detection:
        lines += ['', '## Milestone 3C: research-grounded detection', '',
                  'Read the [measured evaluation](research-detection-evaluation.md) and [research knowledge base](../docs/RESEARCH_DETECTION.md).', '',
                  f"Expanded external corpus: **{detection['external_records']}** examples; domain-held-apart test partition: **{detection['external_test']['n']}**. "
                  'Producer-generated labels and documented confounds limit interpretation. No real-world improvement is established.', '',
                  'Behavioral analysis now accepts dated action observations and audited matched channel-withheld trials. '
                  'The external transcript corpus has no such trials, so behavioral coverage there is zero. '
                  'Public research records have not been relabeled as behavioral evidence.', '',
                  f"Completed double-human audits: **{detection['human_audit']['completed']}**. Model training justified: **no**. "
                  'No model training was performed. Synthetic behavior tests establish evidence handling only.', '',
                  '**Stale evaluation inputs: '+escape(', '.join(detection['stale_inputs']))+'; rerun evaluation.**' if detection['stale_inputs'] else 'Evaluation source/fixture hashes match the current files.', '']
    output=Path(report_path);output.write_text('\n'.join(lines));output.with_suffix('.json').write_text(json.dumps(data,indent=2)+'\n')
    return data


def main():
    p=argparse.ArgumentParser();p.add_argument('--db',default='data/live-research.sqlite3');p.add_argument('--candidates',default='reports/channel-candidates.json');p.add_argument('--report',default='reports/intelligence-dashboard.md');p.add_argument('--evaluation',default='reports/external-decoding-evaluation.json');p.add_argument('--tests',default='reports/validation-results.json');a=p.parse_args()
    result=audit(a.db,a.candidates,a.report,a.evaluation,a.tests);print(json.dumps({k:result[k] for k in ('candidate_count','candidate_first_discoveries','candidate_rediscoveries','suspected_current_coordination')},indent=2))


if __name__=='__main__':main()
