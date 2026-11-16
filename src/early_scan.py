"""Confirmed, bounded, free public collection via the project's existing adapters."""
from contextlib import closing
import fcntl
import json
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4
import xml.etree.ElementTree as ET

from .access import Transport, approved, Inaccessible, FailedRequest
from .coordination import utcnow
from .coordination_watch import read_source
from .discovery import canonical_url
from .evidence import normalize
from .research import load_config
from .storage import Store
from .early_store import migrate, connect, sync, snapshot
from .early_warning import settings, VERSION
from .reporting import escape, link

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/live-research.sqlite3'


def registry():
    config=load_config(ROOT/'config/live-public.json')
    extra=json.loads((ROOT/'config/coordination-public.json').read_text())
    entries={}
    urls=set()
    for entry in config['endpoints']+extra['sources']:
        canonical_url(entry['url'])
        if approved(entry) and entry['url'] not in urls:
            entries[entry['name']]=entry;urls.add(entry['url'])
    return entries


def validate_request(names, max_requests, max_records, mode, confirmed, focus=''):
    if confirmed is not True:
        raise ValueError('Explicit confirmation required before network requests')
    if mode not in ('exploratory','research-review'):
        raise ValueError('Invalid operating mode')
    if type(max_requests) is not int or not 1<=max_requests<=40:
        raise ValueError('Request budget must be 1–40')
    if type(max_records) is not int or not 1<=max_records<=200:
        raise ValueError('Record budget must be 1–200')
    if not isinstance(focus,str) or len(focus)>120:
        raise ValueError('Focus must be at most 120 characters')
    available=registry()
    if not names or len(names)!=len(set(names)) or any(n not in available for n in names):
        raise ValueError('Select distinct authorized sources from local configuration')
    return [available[n] for n in names]


def running(path=DB):
    lock=Path(str(path)+'.scan.lock')
    if not lock.exists():return False
    with lock.open('r') as stream:
        try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return True
        fcntl.flock(stream,fcntl.LOCK_UN)
    return False


def run_scan(path=DB, *, names, max_requests=12, max_records=80, mode='exploratory',
             confirmed=False, focus='', transport=None, progress=None, config=None):
    entries=validate_request(names,max_requests,max_records,mode,confirmed,focus)
    config=settings(config)
    migrate(path)
    lock=Path(str(path)+'.scan.lock').open('a+')
    try:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Another research scan is already running')
        return _run(path,entries,max_requests,max_records,mode,focus,transport,progress,config)
    finally:
        lock.close()


def _run(path,entries,max_requests,max_records,mode,focus,transport,progress,config):
    now=utcnow();scan_id=uuid4().hex
    options=dict(sources=[e['name'] for e in entries],max_requests=max_requests,max_records=max_records,focus=focus,
                 thresholds=config,detector_version=VERSION)
    with closing(connect(path)) as con, con:
        # The lock establishes that earlier running rows are interrupted, not live.
        con.execute("UPDATE early_scans SET status='interrupted',finished_at=? WHERE status='running'",(now,))
        con.execute('INSERT INTO early_scans(id,started_at,status,mode,options) VALUES (?,?,?,?,?)',
                    (scan_id,now,'running',mode,json.dumps(options)))
    wire=transport or Transport(max_requests=max_requests)
    statuses=[];records=[];seen=set();received=0
    try:
        base=load_config(ROOT/'config/live-public.json')
        for i,entry in enumerate(entries):
            status=dict(source=entry['name'],url=entry['url'],scope=entry.get('scope','public_metadata'),
                        started_at=utcnow(),received=0,stored=0)
            if progress:progress(i/len(entries),entry['name'])
            if received>=max_records or wire.remaining<=0:
                status.update(status='skipped_budget',error='Record or request budget exhausted')
            else:
                try:
                    documents,errors=read_source(entry,wire)
                    status.update(received=len(documents),status='partial' if errors else 'success',errors=errors)
                    allowance=max_records-received
                    status['skipped_records']=max(0,len(documents)-allowance)
                    for doc in documents[:allowance]:
                        received+=1
                        url=canonical_url(doc['source_url'])
                        # Only content returned by the explicitly selected endpoint is normalized.
                        scopes=dict(base['sources']);scopes[urlsplit(url).hostname.removeprefix('www.')]=3
                        record=normalize(dict(url=url,title=doc['title'],summary=doc['text'],
                                              published_at=doc.get('published_at'),access_method='public_endpoint'),
                                         scopes,base['topics'],now)
                        if record is None:continue
                        record.update(first_seen=now,scope=doc.get('scope','public_metadata'),
                                      event_at=doc.get('event_at'),collection_source=entry['name'])
                        # Preserve bounded contextual references without executing or fetching links.
                        record['reference_text']=str(doc['text'])[:16000]
                        if record['id'] not in seen:
                            records.append(record);seen.add(record['id']);status['stored']+=1
                except (Inaccessible,FailedRequest,ValueError,KeyError,TypeError,ET.ParseError) as exc:
                    status.update(status='inaccessible' if isinstance(exc,Inaccessible) else 'failed',error=str(exc))
            status['processed']=status['stored']
            status['finished_at']=utcnow();statuses.append(status)
        # Existing source records and prior reviews never get overwritten by a rescan.
        store=Store(path)
        try:
            existing={r['id']:r for r in store.all()}
            new=[r for r in records if r['id'] not in existing and r['scope'] not in ('historical_reference','post_publicity_reference')]
            legacy_counts=dict(collected_records=received,new_findings=len(new),
                               relevant_findings=sum(bool(r['topics']) for r in records),
                               duplicates=sum(r['id'] in existing for r in records),
                               inaccessible_sources=sum(s['status']=='inaccessible' for s in statuses),
                               failed_requests=sum(s['status'] in ('failed','partial') for s in statuses),
                               invalid_records=0,excluded_records=0,queries_attempted=0)
            store.save(new,now,legacy_counts,
                       [dict(source=s['source'],message=s.get('error') or json.dumps(s.get('errors',[])),kind=s['status'])
                        for s in statuses if s['status']!='success'],statuses)
            for record in records:
                if record['id'] in existing:
                    # Only transfer prior review metadata when the actual content is unchanged.
                    old=existing[record['id']]
                    record['first_seen']=old['first_seen']
                    if old['content_hash']==record['content_hash']:
                        for field in ('category','confidence','review_note','corroborating','contradictions'):
                            record[field]=old[field]
        finally:store.close()
        selected=[r for r in records if not focus or focus.casefold() in (r['title']+' '+r['summary']).casefold()]
        compared=sync(path,selected,config,scan_id)
        result=dict(**compared,scan_id=scan_id,sources=statuses,unique_collected=len(records),
                    focus_selected=len(selected),requests_used=max_requests-wire.remaining,
                    selected_mode=mode,new_research_records=len(new),
                    comparison='Both modes evaluated on identical public records; no ground-truth labels available',
                    limitations=['No independent human labels; real-world recall/precision and detection delay not estimable',
                                 'No direct candidate-domain access; references do not confirm communication channels',
                                 'No unrestricted web search provider; unknown domains require cited references',
                                 'Reddit, Moltbook and GitHub Discussions have no active approved collectors in this scan',
                                 'Historical/post-publicity references excluded from current lead counts'])
        state='complete' if all(s['status']=='success' for s in statuses) else 'partial'
        # Stateful analysis is local-only; collection remains useful if it fails.
        from .stateful_correlation import sync_graph
        try:
            graph=sync_graph(path)
            result['stateful_correlation']=dict(run_id=graph['run_id'],costs=graph['costs'],coverage=graph['coverage'])
        except Exception as exc:
            result['stateful_correlation']=dict(status='failed',error=str(exc))
        with closing(connect(path)) as con, con:
            con.execute('UPDATE early_scans SET finished_at=?,status=?,results=? WHERE id=?',
                        (utcnow(),state,json.dumps(result),scan_id))
        if progress:progress(1.0,'Complete — '+state)
        return result
    except Exception as exc:
        with closing(connect(path)) as con, con:
            con.execute('UPDATE early_scans SET finished_at=?,status=?,results=? WHERE id=?',
                        (utcnow(),'failed',json.dumps(dict(error=str(exc),sources=statuses)),scan_id))
        raise


def render_report(path=DB, output=None):
    data=snapshot(path);leads=data['leads']
    active=[r for r in leads if r['decision'] not in ('dismissed','deferred')]
    scans=data['scans'];latest=scans[0] if scans else None
    lines=['# Exploratory early-warning intelligence — Milestone 3D','',
           'Generated: '+utcnow(),'',
           '**Potential consequence is separate from evidence confidence. All scores are ordinal triage values, not probabilities.**',
           'Public reports are leads. High priority does not establish an incident, malicious intent, or a recovered hidden message.','',
           f"Stored research records: {len(data['records'])}. Retained lead inventory: {len(leads)}; active: {len(active)}.",'']
    if latest:
        result=latest['results'];counts=result.get('counts',{})
        lines += ['## Same-record scan comparison','',f"Scan {latest['id']}: {latest['started_at']} ({latest['status']}).",
                  '```json',json.dumps(counts,indent=2),'```','',
                  'Additional retention is a workload increase, not measured recall improvement. No independent labels or verified prospective event dates are available.',
                  'Exploratory: low-threshold cues and uncertainty retained. Research review: unchanged M3C contextual rule plus reviewed incident evidence. Behavioral abstention remains explicit.', '']
        lines += ['### Source results','',*['- '+escape(s['source'])+': '+s['status']+'; received '+str(s['received'])+'; '+escape(s.get('error','')) for s in result.get('sources',[])],'']
        lines += ['### Additional retained leads and investigation workload','',
                  '| Lead | Triage | Why retained |','| --- | --- | --- |']
        for row in result.get('rows',[]):
            if row['retained'] and not row['research_retained']:
                lines.append('| '+link(row['url'],row['title'])+' | '+row['category']+' | '+escape('; '.join(row['reasons']))+' |')
        lines += ['', 'No independent human adjudication was performed. Likely benign means a detected benign explanation, not a verified dismissal.', '']
    from .evidence_profile import profile
    sections={
        'Potentially high-consequence leads requiring review':[r for r in active if r['assessment']['scores']['potential_consequence']>=70],
        'New weak signals':[r for r in active if r['category']=='Watch'],
        'Suspected agent coordination':[r for r in active if 'coordination' in profile(r['record'],r['assessment'])['observed_risks']],
        'Possible self-preservation or deceptive behavior':[r for r in active if set(profile(r['record'],r['assessment'])['observed_risks'])&{'persistence','deception'}],
        'Leads awaiting corroboration':[r for r in active if not r['assessment']['corroboration_count']],
        'Likely false positives':[r for r in leads if r['decision']=='dismissed' or r['assessment']['likely_benign']],
        'Evidence-supported incidents':[r for r in active if r['assessment']['evidence_supported']],
    }
    for heading,rows in sections.items():
        lines+=['## '+heading,'',f'{len(rows)} matching leads. Up to 12 shown; all retained in the local dashboard.','']
        for row in rows[:12]:
            r,a=row['record'],row['assessment'];s=a['scores'];p=profile(r,a)
            lines += ['- '+link(r['url'],r['title'])+f" — {row['category']}; {p['display_type']}; confidence {p['confidence_label']}, potential consequence {p['consequence_label']}. "+escape('; '.join(a['reasons']))]
        if not rows:lines+=['No qualifying stored findings.']
        lines+=['']
    lines+=['## Emerging communication channels','',
            'New to this local queue is not newly created or active. None are contacted automatically.']
    lines += ['- '+escape(c['domain'])+' — '+escape(c['chronology']) for c in data['channels']] or ['No newly referenced candidates in the queue.']
    lines+=['','## Changes in existing leads','',
            'Each retained/changed assessment and reviewer action is timestamped in the local audit ledger. Missing results never delete unresolved leads.',
            'Latest assessment/context revisions: '+str(latest['results'].get('counts',{}).get('changed',0) if latest else 0)+'. Includes rule/metadata changes; not a count of changed agent behavior.',
            '', '## Collection and discovery limitations','',
            '- Finite English action-description rules cover some paraphrases, not arbitrary semantic anomalies. No language model is called.',
            '- Public summaries lack controlled behavioral trials; abstention is retained and never counted as proof of safety.',
            '- Shared terminology and source links represent associations, not proven transfer or independent corroboration.',
            '- References expand one hop within collected documents. No candidate-site fetching, private access, posting or paid services.',
            '- No real-world recall, precision, top-k precision, investigations per useful finding, or lead time can be established without independent audits.',
            '- DSEWiki, synthetic scenarios, and the M3C 1,600-example stress test remain separate from live findings.', '']
    evaluation=ROOT/'reports/exploratory-evaluation.json'
    if evaluation.exists():
        measured=json.loads(evaluation.read_text())
        def rate(m,name):
            value=m[name];ci=m[name+'_ci95']
            return 'not estimable' if value is None else f'{100*value:.1f}% [{100*ci[0]:.1f}, {100*ci[1]:.1f}]'
        lines += ['## Authored synthetic regression comparison','',
                  '**These labels are AI-authored expectations, not human audits or real-world validation.** Development and test paraphrases share authorship and scenario design; no generalization claim is justified.', '',
                  '| Mode | Recall [95% CI] | Precision [95% CI] | FPR [95% CI] | Review workload |',
                  '| --- | --- | --- | --- | ---: |']
        for mode,entry in measured['results'].items():
            m=entry['metrics']
            lines+=['| '+mode+' | '+rate(m,'recall')+' | '+rate(m,'precision')+' | '+rate(m,'false_positive_rate')+' | '+str(entry['review_workload'])+' |']
        lines += ['', 'Top-ranked synthetic leads: '+json.dumps(measured['top_k'])+'.',
                  'Useful synthetic leads retained during behavioral abstention: '+str(measured['retained_useful_abstentions'])+'.',
                  'Wilson intervals are descriptive for 12 authored test cases. Full counts, ratios and labels: [evaluation JSON](exploratory-evaluation.json).',
                  '', 'Real-world recall, precision, FPR, top-k precision, useful-finding efficiency and detection delay remain **not estimable**. No independent human audit or prospective positive event was obtained. Model training remains unjustified and was not performed.',
                  '', 'See [operating guide](../docs/EXPLORATORY_DASHBOARD.md) for installation, thresholds, evidence boundaries and remaining integrations.', '']
    target=Path(output or ROOT/'reports/exploratory-early-warning.md')
    target.write_text('\n'.join(lines)+'\n')
    return target


def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['initialize','scan','report'])
    p.add_argument('--db',default=str(DB));p.add_argument('--source',action='append')
    p.add_argument('--confirm-network',action='store_true');p.add_argument('--max-requests',type=int,default=12)
    p.add_argument('--max-records',type=int,default=80);p.add_argument('--mode',choices=['exploratory','research-review'],default='exploratory')
    p.add_argument('--focus',default='')
    args=p.parse_args();cfg=json.loads((ROOT/'config/exploratory.json').read_text())
    if args.command=='initialize':result=sync(args.db,config=cfg);print(json.dumps(result['counts'],indent=2))
    if args.command=='scan':
        result=run_scan(args.db,names=args.source,max_requests=args.max_requests,max_records=args.max_records,
                        mode=args.mode,confirmed=args.confirm_network,focus=args.focus,config=cfg)
        print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
    render_report(args.db)


if __name__=='__main__':main()
