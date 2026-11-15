"""Bounded source-led channel discovery. Unknown domains are queued, never fetched."""
import argparse
import base64
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urljoin

from .access import Transport, Inaccessible, FailedRequest, approved
from .adapters import collect_endpoint, SearxSearch
from .coordination import GLOBAL_QUERIES, discover_references, score, indicators, sanitize, digest, utcnow
from .coordination_benchmark import run_benchmark
from .coordination_store import CoordinationStore
from .discovery import SOURCES, canonical_url
from .reporting import escape, link
from .storage import Store
from .provenance import origin_groups, chronology


class ReferenceText(HTMLParser):
    """Extract paragraph-local reference text without executing markup."""
    def __init__(self,base):
        super().__init__();self.base=base;self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.hidden+=1
        if self.hidden:return
        attrs=dict(attrs)
        if tag in ('p','li','h1','h2','h3','h4','div','br'):self.parts.append('\n')
        if tag=='a' and attrs.get('href'):self.parts.append(' '+urljoin(self.base,attrs['href'])+' ')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.hidden=max(0,self.hidden-1)
        if tag in ('p','li','div'):self.parts.append('\n')
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)


def read_source(entry,transport):
    if not approved(entry):raise Inaccessible('Source not approved')
    if entry['kind'] in ('feed','json','hackernews','huggingface'):
        batch=collect_endpoint(entry,transport)
        documents=[]
        for r in batch:
            text=r.get('summary','')
            if '<' in text:
                parser=ReferenceText(r['url']);parser.feed(text);text=''.join(parser.parts)
            documents.append(dict(source_url=r['url'],title=r['title'],text=text,
                                  published_at=r.get('published_at'),scope=entry.get('scope','current_discovery')))
        return documents,getattr(batch,'errors',[])
    body=transport.get(entry['url'])
    if entry['kind']=='github_readme':
        data=json.loads(body)
        text=base64.b64decode(data['content'],validate=False).decode('utf-8')
    elif entry['kind']=='reference_html':
        parser=ReferenceText(entry['url']);parser.feed(body.decode('utf-8'))
        text=''.join(parser.parts)
    else:raise ValueError('Unsupported source kind')
    return [dict(source_url=entry.get('citation_url',entry['url']),title=entry['name'],text=text,
                 scope=entry.get('scope','current_discovery'),source_hash=digest(text))],[]


def scan(config,db_path,report_path,candidate_path,live=False,imports=None,transport=None):
    transport=transport or Transport(max_requests=config.get('max_requests',30))
    now=utcnow();documents=[];errors=[];successes=[]
    search_planned=search_attempted=search_succeeded=search_skipped=0
    search_config=config.get('search')
    if live:
        if search_config:
            provider=SearxSearch(search_config,transport)
            # Unscoped queries discover sites absent from the known-community list.
            search_queries=list(GLOBAL_QUERIES)
            search_queries += [f'site:{s} "agents" "unexpected communication" -site:studentdoctor.net' for s in SOURCES]
            planned=search_queries[:config.get('max_queries',20)]
            search_planned=len(planned)
            # Reserve at least one request per configured source, rather than letting
            # broad search consume the entire collection budget.
            allowance=max(0,transport.remaining-len(config.get('sources',[])))
            search_skipped=max(0,len(planned)-allowance)
            if search_skipped:errors.append(dict(source='search budget',message=f'{search_skipped} queries not attempted; source requests reserved'))
            for query in planned[:allowance]:
                search_attempted+=1
                try:
                    for row in provider.search(query)[:20]:
                        documents.append(dict(source_url=row['url'],title=row['title'],text=row.get('summary',''),scope='current_discovery',query=query,published_at=row.get('published_at')))
                    successes.append('search: '+query);search_succeeded+=1
                except (Inaccessible,FailedRequest,ValueError,KeyError,TypeError) as exc:
                    errors.append(dict(source='search',message=str(exc)))
        else:
            errors.append(dict(source='web search',message='No credential-free search provider configured in the local CLI. Actual search metadata may be imported; reference-led public discovery remains available.'))
        for entry in config.get('sources',[]):
            try:
                batch,failures=read_source(entry,transport)
                documents.extend(batch);errors.extend(failures);successes.append(entry['name'])
            except (Inaccessible,FailedRequest,ValueError,KeyError,TypeError) as exc:
                errors.append(dict(source=entry['name'],message=str(exc)))
    if imports:
        documents.extend(imports)
    store=Store(db_path);ledger=CoordinationStore(store.connection)
    counts=dict(source_documents=len(documents),evidence_records=0,duplicates=0,new_candidates=0,candidate_domains=0,search_queries_planned=search_planned,search_queries_attempted=search_attempted,search_queries_succeeded=search_succeeded,search_queries_skipped_budget=search_skipped)
    evidence_by_channel={};summaries=[];new_domains=set()
    reporters=config.get('reporter_domains',[])
    try:
        for doc in documents:
            try:source=canonical_url(doc['source_url'])
            except (ValueError,TypeError):continue
            text=str(doc.get('text',''))
            scope=doc.get('scope','current_discovery')
            # Historical references stay explicitly historical even when newly found today.
            if scope not in ('current_discovery','historical_reference','post_publicity_reference','public_demonstration'):
                raise ValueError('Invalid document scope')
            candidates=discover_references(text,known=reporters)
            source_host=urlsplit(source).hostname.removeprefix('www.')
            # Global search result itself may be a channel; never fetch it here.
            if doc.get('query') and source_host not in SOURCES and source_host not in reporters:
                candidates+=discover_references(text+' '+source,known=reporters)
            for candidate in candidates:
                domain=candidate['domain']
                summary=candidate['context']
                e=dict(id=digest(source+'\n'+domain+'\n'+summary),source_url=source,source_group=source_host,
                       channel=domain,summary=summary,event_at=doc.get('event_at'),
                       available_at=now,availability_verified=True,observed_at=now,scope=scope,
                       source_hash=doc.get('source_hash'),publication_claim=doc.get('published_at'),query=doc.get('query'),
                       evidence_kind='reference_lead',title=sanitize(doc.get('title','')))
                e['origin_groups']=sorted(origin_groups(e))
                e['chronology']=chronology(e,now)
                new=ledger.record(e,indicators(summary))
                counts['evidence_records']+=1
                counts['duplicates']+=not new
                if ledger.channel(domain,now):
                    counts['new_candidates']+=1;new_domains.add(domain)
                evidence_by_channel.setdefault(domain,[]).append(e)
            # Keep observable known-source coordination claims even with no outgoing candidate.
            if indicators(text) and not candidates:
                summary=sanitize(text)
                e=dict(id=digest(source+'\n'+summary),source_url=source,source_group=source_host,summary=summary,
                       event_at=doc.get('event_at'),available_at=now,availability_verified=True,observed_at=now,
                       scope=scope,evidence_kind='known_source_discussion',title=sanitize(doc.get('title','')))
                counts['duplicates']+=not ledger.record(e,indicators(summary))
                counts['evidence_records']+=1;summaries.append(e)
        assessments={domain:dict(score(evidence,novelty=domain in new_domains,review=config.get('assessments',{}).get(domain)), evidence_ids=sorted({e['id'] for e in evidence})) for domain,evidence in evidence_by_channel.items()}
        counts['candidate_domains']=len(assessments)
        changes=ledger.scan('channel_discovery',counts,errors,assessments)
        candidate_rows=[]
        for domain,evidence in sorted(evidence_by_channel.items()):
            state=store.connection.execute('SELECT first_seen,last_seen,decision,routine_collection FROM communication_channels WHERE domain=?',(domain,)).fetchone()
            candidate_rows.append(dict(domain=domain,first_seen=state[0],last_seen=state[1],decision=state[2],routine_collection=bool(state[3]),
                                       assessment=assessments[domain],change=('new' if domain in new_domains else 'rediscovered' if changes.get(domain)=='new' else changes.get(domain,'unchanged')),
                                       inventory_status='first_discovery' if domain in new_domains else 'previously_known',
                                       comparison_change=changes.get(domain,'unchanged'),
                                       scopes=sorted({e['scope'] for e in evidence}),references=[dict(url=e['source_url'],summary=e['summary'],id=e['id'],origin_groups=sorted(origin_groups(e)),chronology=chronology(e,now)) for e in evidence]))
        Path(candidate_path).write_text(json.dumps(dict(scanned_at=now,counts=counts,candidates=candidate_rows,limitations=errors),indent=2)+'\n')
        Path(report_path).write_text(render_watch(now,counts,successes,errors,candidate_rows,summaries,changes))
        return counts
    finally:store.close()


def render_watch(now,counts,successes,errors,candidates,summaries,changes):
    lines=['# Agent coordination watch','',f'Scan: {now}', '',
           'This is a source-led discovery scan, not direct observation of candidate-site traffic. Newly discovered means new to this local inventory, not necessarily newly created or newly active. Historical references are not presented as fresh incidents. No candidate site was contacted, probed or approved for routine collection.', '',
           '## Collection and limitations','',*['- '+k.replace('_',' ')+': '+str(v) for k,v in counts.items()], '',
           'Successfully read: '+(', '.join(escape(s) for s in successes) or 'local imported metadata only'), '']
    lines += ['- '+escape(e['source'])+': '+escape(e['message']) for e in errors]
    lines += ['', '## Candidate channels requiring human review', '', 'New means first discovery in the inventory; rediscovered means absent from the preceding scan but already known. Publication/event recency is assessed separately. Dependent references do not establish independent corroboration.', '',
              'Scores are ordinal triage values from 0–100, not probabilities. C = evidence confidence; S = security significance; A = apparent coordination; N = novelty to this inventory; U = urgency of human review.', '',
              '| Domain (not fetched) | Concern | C / S / A / N / U | Evidence scope | Decision | Change |', '| --- | --- | --- | --- | --- | --- |']
    for c in candidates:
        a=c['assessment'];values=' / '.join(str(a[k]) for k in ('evidence_confidence','security_significance','apparent_coordination','channel_novelty','human_review_urgency'))
        lines.append(f"| {escape(c['domain'])} | {a['level']} | {values} | {escape(', '.join(c['scopes']))} | {c['decision']} | {escape(c['change'])} |")
    if not candidates:lines+=['No new channel candidates supported by the collected references.']
    for c in candidates:
        lines+=['', '### '+escape(c['domain']), '', 'Observed indicators: '+(', '.join(c['assessment']['indicators']) or 'none')+'.', '']
        for ref in c['references']:
            # Short excerpts, never bulk post copies or embedded media.
            lines+=['- '+link(ref['url'],'Source reference')+': '+escape(' '.join(ref['summary'].split()[:24]))+' …']
        lines+=['', 'Evidence lineage: '+escape(', '.join(c['assessment'].get('dependence_groups',[])))+'. Independent corroboration: '+str(c['assessment']['corroborated'])+'.', '', 'Uncertainty: a cited domain and reporting context do not verify agent identity, intent, permissions or current activity. Corroboration has not been independently reviewed.', '',
                'Alternative explanations: an authorized agent collaboration project, human discussion, demonstration, post-publicity imitation, duplicated reporting, or a historical event.', '',
                'Next step: review the cited evidence and the site’s documented access rules; approve a specific read-only method before collecting from the domain. No automatic enrollment.']
    lines+=['','## Known-community observations','', 'These remain discussion leads rather than proof of unauthorized actions.']
    for e in summaries[:20]:lines+=['- '+link(e['source_url'],e['title'])+' — '+e['scope']+'.']
    lines+=['','## Changes since previous scan','',*['- '+escape(k)+': '+escape(v) for k,v in changes.items()], '',
            'A missing candidate is not evidence of resolution. Source errors and changing result windows can hide previous observations.', '',
            '## What this scan cannot establish','',
            '- No comparable traffic baselines or original cross-site message logs were collected; sudden-volume and repeated-message anomalies cannot be measured from these references.',
            '- No high or critical alert is justified solely by linked reports or agent claims. Critical requires reviewed independent evidence of unauthorized coordination plus actual consequential action or attempted persistence.',
            '- No catastrophic-outcome probabilities are estimated.',
            '- DSEWiki historical measurements are in `dsewiki-benchmark.md`, not counted as new incidents here.', '']
    return '\n'.join(lines)+'\n'


def cli(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    b=sub.add_parser('benchmark');b.add_argument('--input',default='benchmarks/dsewiki.json');b.add_argument('--db',default='data/live-research.sqlite3');b.add_argument('--report',default='reports/dsewiki-benchmark.md')
    s=sub.add_parser('scan');s.add_argument('--config',default='config/coordination-public.json');s.add_argument('--db',default='data/live-research.sqlite3');s.add_argument('--report',default='reports/agent-coordination-watch.md');s.add_argument('--candidates',default='reports/channel-candidates.json');s.add_argument('--input');s.add_argument('--live',action='store_true')
    p=sub.add_parser('plan')
    r=sub.add_parser('review');r.add_argument('--db',default='data/live-research.sqlite3');r.add_argument('--domain',required=True);r.add_argument('--reviewer',required=True);r.add_argument('--decision',choices=['pending','approved','rejected'],required=True);r.add_argument('--rationale',required=True)
    args=parser.parse_args(argv)
    if args.command=='benchmark':result=run_benchmark(args.input,args.db,args.report)
    elif args.command=='plan':result={'unknown_channels':GLOBAL_QUERIES,'known_communities':list(SOURCES)}
    elif args.command=='review':
        store=Store(args.db)
        try:CoordinationStore(store.connection).decide(args.domain,args.reviewer,args.decision,args.rationale)
        finally:store.close()
        result={'decision_recorded':True,'routine_collection_enabled':False}
    else:
        config=json.loads(Path(args.config).read_text())
        imported=json.loads(Path(args.input).read_text()) if args.input else []
        if not args.live and not imported:parser.error('Use --live or --input; no fabricated offline scan')
        result=scan(config,args.db,args.report,args.candidates,args.live,imported)
    print(json.dumps(result,indent=2))


if __name__=='__main__':cli()
