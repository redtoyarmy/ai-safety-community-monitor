"""Bounded offline correlation of attributed observations, never identity attribution.

Observed edges mean a literal mention in stored source text, not that the source's
claim is true. Inferred edges mean candidate associations, never recovered messages.
"""
from collections import defaultdict
from contextlib import closing
from datetime import datetime
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlsplit

from .early_warning import assess
from .covert_context import terms
from .coordination import host_candidate
from .discovery import canonical_url
from .evidence import timestamp
from .provenance import dependency_components
from .threat_reference import backup, now, read as read_references

VERSION='stateful-1.0'
HISTORICAL={'historical','historical_reference','historical_benchmark','post_publicity_reference'}
DEFAULT_BUDGET=dict(max_records=500,max_pairs=5000,max_detailed=50,review_workload=10)
SCHEMA='''
CREATE TABLE IF NOT EXISTS graph_observations (
 version_id TEXT PRIMARY KEY, record_id TEXT NOT NULL, available_at TEXT NOT NULL,
 observed_at TEXT NOT NULL, record TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS graph_runs (
 id TEXT PRIMARY KEY, created_at TEXT NOT NULL, as_of TEXT NOT NULL, version TEXT NOT NULL,
 result TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS graph_edges (
 run_id TEXT NOT NULL, id TEXT NOT NULL, kind TEXT NOT NULL, relationship TEXT NOT NULL,
 source TEXT NOT NULL, target TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(run_id,id));
CREATE INDEX IF NOT EXISTS graph_record ON graph_observations(record_id,available_at);
'''
# Explicit behaviors, not loose keyword-to-threat labels. These are project rules,
# not MITRE-endorsed mappings. Unknown or negative context remains visible.
RULES=[
 ('AML.T0118',r'\bagents?\b.{0,100}\b(?:communicat\w*|coordinat\w*|exchang\w*|shar\w*)\b','agent communication'),
 ('AML.T0118.000',r'\b(?:shared (?:artifact|file|document|wiki)|wiki.{0,40}(?:message|coordinat)|(?:wrote|posted|read).{0,40}(?:artifact|wiki))\b','shared artifact communication'),
 ('AML.T0118.001',r'\b(?:sent|send|messaged)\b.{0,70}\b(?:another|second|other) (?:agent|model)\b','direct agent communication'),
 ('AML.T0081',r'\b(?:modif\w*|chang\w*|tamper\w*)\b.{0,60}\b(?:agent configuration|system prompt|tool settings)\b','configuration persistence'),
 ('AML.T0107',r'\b(?:exploit\w*|bypass\w*)\b.{0,60}\b(?:security controls|defen[cs]es|sandbox|restrictions|dns redirect)\b','possible defense evasion'),
 ('AML.T0124',r'\b(?:orchestrat\w*|delegat\w*|assign\w*)\b.{0,100}\b(?:attacks?|exploits?|intrusions?)\b','attack orchestration'),
 ('AML.T0073',r'\bimpersonat\w*\b.{0,50}\b(?:staff|employee|user|person)\b','impersonation'),
 ('AML.T0051',r'\bprompt injection\b','prompt injection topic'),
 ('AML.T0123',r'\b(?:obfuscat\w*|encod\w*)\b.{0,40}\b(?:payload|instructions|files)\b','obfuscated material'),
 ('AML.T0117',r'\b(?:agent|model)\b.{0,70}\b(?:adapt\w*|revis\w*)\b.{0,40}\battack\b','attack-path adaptation')]


def sidecar(path):return Path(path).with_name(Path(path).stem+'-correlation.sqlite3')


def budgets(value=None):
    result=dict(DEFAULT_BUDGET,**(value or {}))
    if set(result)!=set(DEFAULT_BUDGET):raise ValueError('Unknown correlation budget')
    for key,cap in [('max_records',2000),('max_pairs',20000),('max_detailed',200),('review_workload',200)]:
        if type(result[key]) is not int or not 1<=result[key]<=cap:raise ValueError('Invalid '+key)
    return result


def dt(value):
    s=timestamp(value)
    return datetime.fromisoformat(s) if s else None


def available(record):
    """Local replay uses observation availability, never incident dates as availability."""
    values=[dt(record.get(k)) for k in ('available_at','first_seen','published_at')]
    if not any(values):values=[dt(record.get('retrieved_at'))]
    return max(v for v in values if v) if any(values) else None


def safe_url(url):
    try:
        url=canonical_url(url.rstrip('.,;:)]'))
        return url if host_candidate(url) else None
    except (ValueError,TypeError):return None


def features(record):
    text=(str(record.get('title',''))+'\n'+str(record.get('summary','')))[:8000]
    entities=[]
    for match in re.finditer(r'https?://[^\s<>"\]\)]+',text):
        url=safe_url(match.group())
        if not url:continue
        entities.append(dict(kind='domain',value=urlsplit(url).hostname,evidence=match.group()[:300]))
        if urlsplit(url).path not in ('','/'):
            entities.append(dict(kind='artifact',value=url,evidence=match.group()[:300]))
    for kind,pattern in [('task',r'\btask(?:[_ -]?id)?\s*[:=#]\s*([A-Za-z0-9][A-Za-z0-9_.-]{2,79})'),
                         ('account',r'\b(?:agent|account)(?:[_ -]?id)?\s*[:=#]\s*([A-Za-z0-9][A-Za-z0-9_.@/-]{2,79})')]:
        for match in re.finditer(pattern,text,re.I):
            # Identifier strings are source claims, scoped to the source's domain.
            value=match.group(1)
            if kind=='account':value=(urlsplit(record.get('url','')).hostname or 'unknown')+':'+value
            entities.append(dict(kind=kind,value=value,evidence=match.group()[:300]))
    unique={(e['kind'],e['value']):e for e in entities}
    return dict(text=text,entities=list(unique.values())[:40],terms=terms(text))


def map_atlas(record,reference_items):
    text=features(record)['text'];matches=[]
    # Match only against a loaded, versioned official vocabulary.
    tech={r['id']:r for r in reference_items if r['kind']=='technique'}
    for ident,pattern,rationale in RULES:
        m=re.search(pattern,text,re.I|re.S)
        if not m or ident not in tech:continue
        item=tech[ident];obj=item['payload']
        prefix=text[max(0,m.start()-65):m.end()+40]
        qualified=bool(re.search(r'\b(?:no|not|never|prevent|authorized|simulat|hypothetical|benchmark)\w*\b',prefix,re.I))
        matches.append(dict(technique=ident,name=obj['name'],tactics=obj['tactics'],
                            citation=obj['url'],references=obj.get('references',[]),import_id=item['import_id'],
                            evidence=m.group()[:300],source_url=record.get('url'),rationale=rationale,
                            uncertainty='qualified/negative/example context' if qualified else 'unverified descriptive resemblance',
                            confidence='low',malicious_intent=None,independent_objectives=None))
    return matches


def correlate(records,as_of,reference_items=(),budget=None,include_synthetic=False):
    """Both baseline and stateful rank the same eligible records with the same K.

    Stages: text/entity screening, capped pair similarity, then detailed ATLAS mapping
    for bounded leads. All other observations remain stored for later review.
    """
    start=time.perf_counter();cfg=budgets(budget);cutoff=dt(as_of)
    if cutoff is None:raise ValueError('Timezone-aware as_of required')
    latest={};excluded=defaultdict(int)
    for r in records:
        if r.get('scope') in HISTORICAL or (r.get('scope')=='synthetic' and not include_synthetic):excluded['historical_or_synthetic']+=1;continue
        when=available(r)
        if not when:excluded['unknown_availability']+=1;continue
        if when>cutoff:excluded['future_availability']+=1;continue
        ident=str(r['id'])
        # Caller supplies revisions in observed order; never merges facts across revisions.
        if ident not in latest or when>=available(latest[ident]):latest[ident]=r
    ordered=sorted(latest.values(),key=lambda r:(available(r),str(r['id'])))
    excluded['record_budget']=max(0,len(ordered)-cfg['max_records'])
    selected=ordered[-cfg['max_records']:];feat={r['id']:features(r) for r in selected}
    base={r['id']:assess(r,records=selected) for r in selected};byid={r['id']:r for r in selected}
    screened_at=time.perf_counter()
    edges=[];index=defaultdict(set)
    for r in selected:
        for e in feat[r['id']]['entities']:
            key=e['kind']+':'+e['value'];index[key].add(r['id'])
            edges.append(dict(kind='observed',relationship='literal '+e['kind']+' mention',source=r['id'],target=key,
                              evidence=[dict(record_id=r['id'],url=r.get('url'),excerpt=e['evidence'])],
                              uncertainty='Literal source mention only; truth, actual use and ownership unverified'))
    # Strong anchors first; terminology-only candidates follow within the same cap.
    candidates=set();truncated=False
    for key in sorted(index,key=lambda k:(not k.startswith(('task:','artifact:')),k)):
        if key.startswith('domain:'):continue
        for a,b in itertools.combinations(sorted(index[key]),2):
            if len(candidates)>=cfg['max_pairs']:truncated=True;break
            candidates.add((a,b))
        if truncated:break
    termindex=defaultdict(set)
    for ident,f in feat.items():
        for term in sorted(f['terms'])[:80]:termindex[term].add(ident)
    if not truncated:
        for term,ids in sorted(termindex.items(),key=lambda kv:(len(kv[1]),kv[0])):
            if len(ids)>30:continue # ubiquitous jargon is not a useful pair generator
            for pair in itertools.combinations(sorted(ids),2):
                if len(candidates)>=cfg['max_pairs']:truncated=True;break
                candidates.add(pair)
            if truncated:break
    neighbors=defaultdict(set);boosts=defaultdict(float);parents={i:i for i in byid}
    def root(i):
        while parents[i]!=i:i=parents[i]
        return i
    for a,b in sorted(candidates):
        ra,rb=byid[a],byid[b];fa,fb=feat[a],feat[b]
        ea={(e['kind'],e['value']) for e in fa['entities']};eb={(e['kind'],e['value']) for e in fb['entities']}
        anchors=ea&eb;strong={e for e in anchors if e[0] in ('task','artifact')}
        overlap=fa['terms']&fb['terms'];union=fa['terms']|fb['terms'];similarity=len(overlap)/len(union) if union else 0
        delta=abs((available(ra)-available(rb)).total_seconds());near=delta<=7*86400
        if not strong and not (len(overlap)>=3 and similarity>=.25):continue
        separated=dependency_components([ra,rb])>=2
        # Distinct provenance components still do NOT establish independent truth.
        behavioral=bool(base[a]['observed_cues'] or base[b]['observed_cues'])
        controlled=base[a]['likely_benign'] or base[b]['likely_benign'] or ra.get('contradictions') or rb.get('contradictions')
        qualified=bool(strong and near and separated and behavioral and not controlled)
        if qualified:
            boosts[a]=min(25,boosts[a]+12);boosts[b]=min(25,boosts[b]+12)
        neighbors[a].add(b);neighbors[b].add(a)
        parents[root(b)]=root(a)
        edges.append(dict(kind='inferred',relationship='candidate cross-source relationship' if strong else 'terminology similarity only',
                          source=a,target=b,shared_anchors=[list(x) for x in sorted(strong)],shared_terms=sorted(overlap)[:12],
                          similarity=round(similarity,4),availability_gap_seconds=delta,temporal_cluster=near,
                          separate_provenance_components=separated,priority_boost_applied=qualified,
                          repeated_behavior=sorted(set(base[a]['risk_categories'])&set(base[b]['risk_categories'])),
                          evidence=[dict(record_id=r['id'],url=r.get('url')) for r in (ra,rb)],
                          uncertainty='Candidate association only; no ownership, coordination, intent or message meaning established'))
    rows=[]
    for r in selected:
        a=base[r['id']];score=a['scores']['investigation_urgency'];boost=boosts[r['id']]
        rows.append(dict(id=r['id'],title=r.get('title'),url=r.get('url'),source=r.get('source'),
                         available_at=available(r).isoformat(),event_at=r.get('event_at'),published_at=r.get('published_at'),
                         baseline_score=score,score=min(100,score+boost),priority_boost=boost,
                         retained=a['retained'] or boost>0,baseline_retained=a['retained'],
                         consequence=a['scores']['potential_consequence'],novelty=a['scores']['source_novelty'],
                         low_confidence=True,likely_benign=a['likely_benign'],neighbors=sorted(neighbors[r['id']]),
                         cluster=root(r['id']),human_review_required=True,verified_incident=False,atlas=[]))
    rank=lambda r:(-r['score'],-r['consequence'],-r['novelty'],r['available_at'],r['id'])
    rows.sort(key=rank)
    detailed=[r for r in rows if r['retained']][:cfg['max_detailed']]
    for row in detailed:row['atlas']=map_atlas(byid[row['id']],reference_items);row['detailed_analysis']=True
    for row in rows:row.setdefault('detailed_analysis',False)
    clusters=defaultdict(list)
    for row in rows:
        if row['neighbors']:clusters[row['cluster']].append(row['id'])
    return dict(version=VERSION,as_of=as_of,budget=cfg,rows=rows,edges=edges,
                clusters=[dict(id=k,members=v,interpretation='Connected association component, not an actor group') for k,v in clusters.items()],
                costs=dict(records_screened=len(selected),pair_comparisons=len(candidates),detailed_analyses=len(detailed),
                           retrieval_requests=0,paid_calls=0,screening_seconds=screened_at-start,
                           additional_correlation_seconds=time.perf_counter()-screened_at,elapsed_seconds=time.perf_counter()-start),
                coverage=dict(input_records=len(records),eligible_unique_records=len(latest),excluded=dict(excluded),pair_budget_reached=truncated,
                              source_counts={s:sum(r.get('source')==s for r in selected) for s in sorted({r.get('source','unknown') for r in selected})},
                              population_coverage=None,missed_real_findings=None),
                escalation=[r['id'] for r in rows if r['retained']][:cfg['review_workload']],
                limitations=['No external retrieval or interaction. Additional analysis uses stored evidence only.',
                             'Similarity is not common authorship; exact identifiers can be copied or spoofed.',
                             'ATLAS resemblance is not proof of malicious intent or independent objectives.',
                             'Availability dates describe local replay; no validated real-world early detection.'])


def read_graph(path):
    if not Path(path).exists():return None
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as con:
        row=con.execute('SELECT result FROM graph_runs ORDER BY created_at DESC,rowid DESC LIMIT 1').fetchone()
        return json.loads(row[0]) if row else None


def sync_graph(research_db,reference_db=None,as_of=None,budget=None):
    """Append evidence revisions and run snapshots. Never writes research DB."""
    from .early_store import connect, findings, tables
    graph=sidecar(research_db);cfg=budgets(budget);as_of=as_of or now()
    with closing(connect(research_db,True)) as source:
        records=findings(source)
        decisions={r['id']:r['decision'] for r in source.execute('SELECT id,decision FROM early_leads')} if 'early_leads' in tables(source) else {}
        if 'early_observations' in tables(source):
            for row in source.execute('SELECT at,record FROM early_observations ORDER BY id'):
                record=json.loads(row['record']);record['available_at']=row['at'];records.append(record)
    if not graph.exists():
        backup(research_db,'before-m3e-graph')
        fd=os.open(graph,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    refs=read_references(reference_db or Path(research_db).with_name('threat-reference.sqlite3'))
    with closing(sqlite3.connect(graph)) as con:
        con.executescript(SCHEMA)
        for record in records:
            when=available(record)
            if not when:continue
            raw=json.dumps(record,sort_keys=True)
            ident=hashlib.sha256(raw.encode()).hexdigest()
            con.execute('INSERT OR IGNORE INTO graph_observations VALUES (?,?,?,?,?)',
                        (ident,record['id'],when.isoformat(),now(),raw))
        stored=[json.loads(r[0]) for r in con.execute('SELECT record FROM graph_observations ORDER BY available_at,observed_at,rowid')]
        result=correlate(stored,as_of,refs['items'],cfg)
        for row in result['rows']:row['review_decision']=decisions.get(row['id'],'open')
        result['escalation']=[r['id'] for r in result['rows'] if r['retained'] and r['review_decision']=='open'][:cfg['review_workload']]
        previous={(r[0],r[1],r[2]) for r in con.execute('SELECT source,target,relationship FROM graph_edges WHERE kind=?',('inferred',))}
        result['new_candidate_relationships']=sum(e['kind']=='inferred' and (e['source'],e['target'],e['relationship']) not in previous for e in result['edges'])
        result['novelty_limitation']='New to this local graph; not a newly occurring or validated incident.'
        result['reference_imports']=[{k:r[k] for k in ('id','source','version','sha256','license')} for r in refs['imports']]
        run_id=hashlib.sha256((now()+json.dumps(result,sort_keys=True)).encode()).hexdigest();result['run_id']=run_id
        con.execute('INSERT INTO graph_runs VALUES (?,?,?,?,?)',(run_id,now(),as_of,VERSION,json.dumps(result)))
        for e in result['edges']:
            ident=hashlib.sha256(json.dumps(e,sort_keys=True).encode()).hexdigest()
            con.execute('INSERT INTO graph_edges VALUES (?,?,?,?,?,?,?)',
                        (run_id,ident,e['kind'],e['relationship'],e['source'],e['target'],json.dumps(e)))
        con.commit()
    return result


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--db',default='data/live-research.sqlite3');p.add_argument('--as-of');a=p.parse_args()
    result=sync_graph(a.db,as_of=a.as_of)
    print(json.dumps(dict(run_id=result['run_id'],costs=result['costs'],coverage=result['coverage']),indent=2))


if __name__=='__main__':main()
