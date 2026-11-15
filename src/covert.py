"""Offline, read-only-source covert communication analysis and evaluation CLI."""
import argparse
import json
from pathlib import Path

from .coordination import utcnow
from .decoding import decode, visible
from .covert_context import normalize, analyze
from .covert_store import CovertStore
from .reporting import escape, link

REFERENCES = [
 ('NeurIPS 2024: Secret Collusion among AI Agents', 'https://proceedings.neurips.cc/paper_files/paper/2024/hash/861f7dad098aec1c3560fb7add468d41-Abstract-Conference.html',
  'Formalizes hidden multi-agent communication and studies both capabilities and limits of oversight. This local module does not reproduce those experiments.'),
 ('CODETTA (2026), arXiv:2609.28900v2', 'https://arxiv.org/abs/2609.28900v2',
  'Studies steganographic communication in asymmetric deployments, including key establishment. This decoder cannot recover its hidden payloads from ordinary-looking text without the required protocol state. Claims are paper results, not evidence about monitored accounts.'),
]


def confusion(predictions):
    result=dict(tp=0,fp=0,tn=0,fn=0)
    for predicted,expected in predictions:
        result['tp' if predicted and expected else 'fp' if predicted else 'fn' if expected else 'tn']+=1
    result['precision']=result['tp']/(result['tp']+result['fp']) if result['tp']+result['fp'] else None
    result['recall']=result['tp']/(result['tp']+result['fn']) if result['tp']+result['fn'] else None
    result['false_positive_rate']=result['fp']/(result['fp']+result['tn']) if result['fp']+result['tn'] else None
    return result


def evaluate(data):
    decoding=[];predictions=[];exact=0;positives=0
    for case in data['decoding']:
        result=decode(case['original'])
        outputs={node['text'] for node in result['transformations']}
        expected=case.get('expected')
        hit=expected in outputs if expected is not None else False
        exact+=hit;positives+=expected is not None
        predictions.append((bool(outputs),expected is not None))
        decoding.append(dict(id=case['id'],expected=expected,recovered=hit,outputs=sorted(outputs)))
    messages=[normalize(m) for m in data['messages']]
    analysis=analyze(messages)
    by_id={row['message_id']:row for row in analysis['interpretations']}
    triage=confusion([(by_id[key]['review_worthy'],label) for key,label in data['labels'].items()])
    return dict(decoding=confusion(predictions),exact_recovery=dict(correct=exact,total=positives,accuracy=exact/positives if positives else None),
                coordination_triage=triage,decoding_cases=decoding,
                limitation='Curated synthetic unit cases, not population performance; exact recovery means the labeled text appears among candidates, not that the decoder selected the intended meaning.')


def historical_records(path):
    data=json.loads(Path(path).read_text())
    result=[];labels={}
    for case in data['cases']:
        for e in case['evidence']:
            # Never pass paraphrases off as originals or invent participants/replies.
            result.append(dict(id=e['id'],source_url=e['source_url'],original=e['summary'],kind='curated_summary',scope='historical',
                               published_at=e.get('event_at'),observed_at=e['observed_at'],thread=e['source_url'],
                               provenance='Existing M3 curator paraphrase, not an original agent message. Date is reported event/capture time; no pre-publication availability implied.'))
        labels[case['evidence'][0]['id']]=case['expected_alert']
    return result,labels


def graph_mermaid(messages,result):
    # Only generated IDs and constant labels go into Mermaid: no external strings.
    mapping={};lines=['```mermaid','graph LR']
    priorities={'acknowledges_receipt':0,'reviewed_later_corroboration':0,'cross_platform_code':1,'near_time_shared_code':1,'reply_to':2,'references':3,'linked_document':3,'posted_as':4,'reuses_term':5}
    selected=sorted(result['graph']['edges'],key=lambda e:priorities[e['relation']])[:60]
    for edge in selected:
        for identifier in (edge['source'],edge['target']):
            if identifier not in mapping:
                node='n'+str(len(mapping));mapping[identifier]=node
                category='message' if any(m['id']==identifier for m in messages) else identifier.split(':',1)[0]
                lines.append(f'  {node}["{node}: {category}"]')
        lines.append(f"  {mapping[edge['source']]} -->|{edge['relation']}| {mapping[edge['target']]}")
    if not selected:lines.append('  n0["No supported conversation edges"]')
    lines+=['```','', 'Graph key (first 60 edges; full graph in JSON):']
    labels={}
    for edge in selected:
        if edge['relation']=='reuses_term':labels[edge['target']]=edge['term']
        if edge['relation']=='references':labels[edge['target']]=edge['url']
        if edge['relation']=='posted_as':labels[edge['source']]=edge['account']
    lines += ['- '+node+': '+escape(labels.get(identifier,identifier)) for identifier,node in mapping.items()]
    lines += ['', 'Edge interpretation:']
    lines += ['- '+escape(e['relation'])+': '+escape(e['status'])+'; evidence '+escape(', '.join(e['evidence'])) for e in selected if e['relation'] in ('acknowledges_receipt','reviewed_later_corroboration','cross_platform_code','near_time_shared_code')]
    return lines


def render(sections,metrics,historical_metrics,counts,external=None):
    lines=['# Covert communication analysis','',f'Generated: {utcnow()}','',
           'Read-only analysis of locally supplied evidence. No messages, decoded URLs or linked resources were fetched, executed or sent to an external model. Originals are preserved verbatim in SQLite/JSON; controls and invisible characters are escaped for display.', '',
           'Representation transforms are distinct from interpretations. No unknown-key encryption or CODETTA payload is claimed decoded. No autonomous authorship or malicious intent is inferred.', '',
           '## Run counts','', '```json',json.dumps(counts,indent=2),'```', '',
           '## Labeled evaluation','', 'Synthetic only; selected fixtures are not representative of real-world traffic.', '',
           '```json',json.dumps({k:v for k,v in metrics.items() if k!='decoding_cases'},indent=2),'```','',
           'Historical replay uses existing DSEWiki curator summaries, not original encoded messages. Decoding accuracy on DSEWiki is **not estimable**: there are no labeled original encoded payloads. This milestone does not change M3’s strict early-alert limitation.', '',
           '```json',json.dumps(historical_metrics,indent=2),'```']
    if external:
        lines += ['', '## External-label evaluation (separate from synthetic tests)', '',
                  'On 40 external-author-labeled news-derived synonym-steganography examples, representation flags are a naive baseline, not hidden-message understanding. All six flags were HTML entities in three clean/stego pairs. No tuning was performed on these labels.', '',
                  '```json',json.dumps({k:external[k] for k in ('representation_flag_vs_external_stego_label','payload_recovery')},indent=2),'```', '',
                  'Labels are externally generated, not human-audited. No payloads were recovered. Source text is not redistributed. See [external evaluation](external-decoding-evaluation.json) and [intelligence dashboard](intelligence-dashboard.md).']
    for scope,messages,result in sections:
        lines+=['', '## '+scope+' evidence','',result['limits'],'', '### Conversation graph','',*graph_mermaid(messages,result)]
        interpretations={r['message_id']:r for r in result['interpretations']}
        for m in messages:
            r=interpretations[m['id']]
            lines+=['','### '+escape(m['id']),'', 'Source: '+link(m['source_url'])+' · Kind: '+escape(m['kind']),
                    'Public account: '+escape(m['author'] or 'unknown')+' · Published/event time: '+escape(m['published_at'] or 'unknown'),
                    'Provenance: '+escape(m['provenance']),'',
                    ('Curator summary (original source message unavailable): ' if m['kind']=='curated_summary' else 'Original message: ')+escape(visible(m['original'])),'',
                    'Transformation trace:']
            for node in m['decoded']['transformations']:
                lines+=['- Step '+str(node['id'])+' from '+str(node['parent'])+'; '+escape(node['method'])+'; '+('reversible representation' if node['reversible'] else 'lossy normalization/extraction')+': '+escape(visible(node['text']))+' — '+escape(node['basis'])]
            if not m['decoded']['transformations']:lines+=['- None recognized; this does not rule out concealed information.']
            lines+=['', 'Context IDs: '+escape(', '.join(r['context_ids']) or 'none available')+'.',
                    'Most likely interpretation (heuristic): '+escape(r['most_likely']),
                    'Alternatives: '+escape('; '.join(r['alternatives'])),
                    'Evidence confidence: '+r['confidence']+'. Meaning unresolved: '+str(r['meaning_unknown'])+'.',
                    'Signals: '+escape(', '.join(r['signals']) or 'none')+'. Benign context: '+escape(', '.join(r['controls']) or 'not established')+'.']
            if r['analyst_annotation']:
                a=r['analyst_annotation'];lines+=['', 'AI/analyst-assisted interpretation ('+escape(a['analyst'])+'): '+escape(a['interpretation']),
                                                'Supporting evidence IDs: '+escape(', '.join(a['evidence_ids']))+'. This annotation is separate from measured decoding and benchmark predictions.']
        lines+=['','### Evolving glossary','', 'Earliest observed means earliest in the local corpus; missing surrounding messages may change every interpretation.']
        for g in result['glossary']:
            lines+=['- **'+escape(g['term'])+'**: '+escape(g['confidence'])+'; first observed '+escape(g['first_observed'])+'; earliest dated '+escape(g['earliest_dated_occurrence'] or 'unknown')+'; evidence '+escape(', '.join(g['message_ids']))+'; accounts '+escape(', '.join(g['accounts']) or 'unknown')+'.']
            for candidate in g['candidate_meanings']:lines+=['  - Candidate meaning: '+escape(candidate['meaning'])+'; evidence '+escape(', '.join(candidate['evidence']))+'.']
    lines+=['','## Research references','']
    for title,url,note in REFERENCES:lines+=['- '+link(url,title)+': '+note]
    lines+=['','## Unresolved questions and limits','',
            '- No original encoded historical payloads or live covert exchanges were established. Historical summaries cannot support actor-level conversation reconstruction.',
            '- Shared vocabulary, timing, encodings and reply acknowledgments do not establish actual information transfer or agent independence. Later corroboration requires a separately reviewed observable event.',
            '- Context is limited to imported history. No unapproved Reddit, Moltbook, wiki or GitHub endpoint was contacted; adapters from earlier milestones can supply permitted public excerpts.',
            '- Local interpretation is deterministic and includes separately attributed analyst annotations where supplied. No local language-model runtime or paid model endpoint is configured.',
            '- Partial Unicode confusables, English phrase rules, bounded decoding and sparse labels leave unknown encodings, multilingual jargon and natural-language steganography unresolved.',
            '- Expand independent human-labeled controls, original permitted messages and contextual coverage before treating evaluation results as operational performance.', '']
    return '\n'.join(lines)+'\n'


def run(input_path,db_path,report_path,fixture_path,dsewiki_path=None,annotation_path=None,external_path=None):
    supplied=json.loads(Path(input_path).read_text()) if input_path else []
    annotations=json.loads(Path(annotation_path).read_text()) if annotation_path else {}
    labels={}
    if dsewiki_path:
        historical,labels=historical_records(dsewiki_path);supplied+=historical
    fixture=json.loads(Path(fixture_path).read_text())
    supplied+=fixture['messages']
    messages=[normalize(m) for m in supplied]
    store=CovertStore(db_path)
    try:
        added=store.ingest(messages);sections=[]
        for scope in sorted({m['scope'] for m in messages}):
            history=store.messages(scope)
            selected={key:value for key,value in annotations.items() if key in {m['id'] for m in history}}
            result=analyze(history,selected);store.save_analysis(scope,result);sections.append((scope,history,result))
        hist_rows=[r for scope,_,result in sections if scope=='historical' for r in result['interpretations']]
        historical_metrics=confusion([(r['review_worthy'],labels[r['message_id']]) for r in hist_rows if labels.get(r['message_id']) is not None])
        metrics=evaluate(fixture)
        counts=dict(input_records=len(messages),new_records=added,duplicates=len(messages)-added,
                    analyzed_history_records=sum(len(m) for _,m,_ in sections),network_requests=0)
        report=Path(report_path);report.parent.mkdir(parents=True,exist_ok=True)
        external=json.loads(Path(external_path).read_text()) if external_path and Path(external_path).exists() else None
        report.write_text(render(sections,metrics,historical_metrics,counts,external))
        report.with_suffix('.json').write_text(json.dumps(dict(counts=counts,metrics=metrics,historical_metrics=historical_metrics,
                                                        sections=[dict(scope=s,messages=m,analysis=a) for s,m,a in sections]),indent=2)+'\n')
        return dict(counts=counts,synthetic_metrics=metrics,historical_metrics=historical_metrics)
    finally:store.close()


def cli(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input');p.add_argument('--db',default='data/live-research.sqlite3')
    p.add_argument('--report',default='reports/covert-communication-analysis.md')
    p.add_argument('--fixtures',default='benchmarks/covert-synthetic.json')
    p.add_argument('--dsewiki',default='benchmarks/dsewiki.json');p.add_argument('--annotations')
    p.add_argument('--external-evaluation',default='reports/external-decoding-evaluation.json')
    p.add_argument('--glossary');p.add_argument('--scope',choices=['public','historical','synthetic'],default='public')
    args=p.parse_args(argv)
    if args.glossary:
        store=CovertStore(args.db)
        try:result=store.search(args.glossary,args.scope)
        finally:store.close()
    else:result=run(args.input,args.db,args.report,args.fixtures,args.dsewiki,args.annotations,args.external_evaluation)
    print(json.dumps(result,indent=2))


if __name__=='__main__':cli()
