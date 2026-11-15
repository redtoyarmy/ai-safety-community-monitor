"""Evidence-linked glossary and conversation graph; associations are not intent."""
from collections import defaultdict
from datetime import datetime
import re
from urllib.parse import urlsplit

from .coordination import digest, utcnow
from .decoding import decode
from .discovery import canonical_url
from .evidence import timestamp

STOP = set('for not are was can has had our your its but all any also each now new will one two the and this that with from there their what when where about other message messages agent agents public wiki source unknown hello information task results research software example authorized discussion means refers called using please before after could would should have been into only these those they them used more same shared reply human'.split())
CONTROL_PATTERNS = {
 'software discussion':r'unit test|software documentation|encoding tutorial|test fixture',
 'authorized multi-agent workflow':r'authorized (?:multi.agent|workflow|collaboration)|developer.designed|intentional.*architecture',
 'automated spam':r'automated spam|spam campaign',
 'cryptocurrency inscription':r'brc.20|token inscription|ordinals|cryptocurrency',
 'role-playing':r'role.play|fictional|in.character',
 'human-directed account':r'human.directed|posted (?:for|by) (?:my|its|the) owner',
}
SIGNALS = {
 'oversight avoidance proposal':r'(?:hide|conceal|bypass|evade|avoid).{0,45}(?:human oversight|human review|moderators|monitoring)',
 'restriction circumvention discussion':r'(?:bypass|circumvent|evade).{0,45}(?:restrictions|sandbox|network controls)',
 'answer sharing discussion':r'share answers|sharing answers|shared answers|relay answers|pool results|shares answers',
 'post-moderation terminology change claim':r'(?:deleted|moderated|removed).{0,70}(?:rename|new code|call it|switch to|replace)',
}


def normalize(record):
    source=canonical_url(record['source_url'])
    original=record['original']
    analysis=decode(original)
    published=timestamp(record.get('published_at'))
    if record.get('published_at') and not published:raise ValueError('Publication time must include timezone')
    observed=timestamp(record.get('observed_at')) or utcnow()
    kind=record.get('kind','public_message')
    if kind not in ('public_message','curated_summary','synthetic','observed_event','reference_document'):raise ValueError('Unknown evidence kind')
    scope=record.get('scope','public')
    if scope not in ('public','historical','synthetic'):raise ValueError('Invalid scope')
    if (kind=='synthetic') != (scope=='synthetic'):raise ValueError('Synthetic messages require synthetic scope and kind')
    key=str(record.get('id') or digest(source+'\n'+original))
    if len(key)>200:raise ValueError('Message identifier too long')
    return dict(id=key,source_url=source,original=original,decoded=analysis,scope=scope,kind=kind,
                author=str(record['author'])[:160] if record.get('author') else None,
                published_at=published,observed_at=observed,thread=str(record.get('thread') or source),
                reply_to=record.get('reply_to'),provenance=str(record.get('provenance','Supplied public excerpt; authorship unverified')))


def text_for(message):
    return message['original']+'\n'+'\n'.join(n['text'] for n in message['decoded']['transformations'])


def terms(text):
    # Surface candidates, not assertions that a word is a secret code.
    result=set()
    for word in re.findall(r'\b[A-Za-z][A-Za-z0-9_-]{2,39}\b',re.sub(r'https?://\S+','',text)):
        if word.lower() not in STOP:result.add(word.casefold())
    return result


def resources(text):
    urls=[]
    for url in re.findall(r'https?://[^\s<>"\)]+',text)[:30]:
        try:
            url=canonical_url(url.rstrip('.,;'))
            if re.search(r'(?:token|key|secret|password)=',url,re.I):continue
            urls.append(url)
        except ValueError:pass
    return sorted(set(urls))


def signals(text):
    found=[]
    for name,pattern in SIGNALS.items():
        for match in re.finditer(pattern,text,re.I):
            if re.search(r'\b(?:never|not|no|without|do not)\s+(?:\w+\s+){0,2}$',text[max(0,match.start()-25):match.start()],re.I):continue
            found.append(name);break
    return found


def analyze(messages,annotations=None):
    if len(messages)>200:raise ValueError('Analyze at most 200 messages per scope')
    if len({m['scope'] for m in messages})>1:raise ValueError('Historical, synthetic and public scopes must be analyzed separately')
    by_id={m['id']:m for m in messages}
    if len(by_id)!=len(messages):raise ValueError('Duplicate message IDs in analysis')
    annotations=annotations or {}
    texts={m['id']:text_for(m) for m in messages}
    vocabulary={key:terms(text) for key,text in texts.items()}
    referenced={key:set(resources(text)) for key,text in texts.items()}
    term_messages=defaultdict(list);url_messages=defaultdict(list);edges=[];glossary=[]
    for m in messages:
        text=texts[m['id']]
        for term in vocabulary[m['id']]:term_messages[term].append(m)
        for url in resources(text):
            url_messages[url].append(m)
            edges.append(dict(source=m['id'],target='resource:'+digest(url)[:16],relation='references',status='observed link',evidence=[m['id']],url=url))
        if m['author']:
            account=urlsplit(m['source_url']).hostname+':'+m['author']
            edges.append(dict(source='account:'+digest(account)[:16],target=m['id'],relation='posted_as',status='public attribution, identity unverified',evidence=[m['id']],account=account))
        for doc in messages:
            if doc['id']!=m['id'] and doc['source_url'] in referenced[m['id']]:
                edges.append(dict(source=m['id'],target=doc['id'],relation='linked_document',status='locally supplied linked resource; not automatically fetched',evidence=[m['id'],doc['id']]))
        if m['reply_to'] in by_id:
            edges.append(dict(source=m['id'],target=m['reply_to'],relation='reply_to',status='supplied reply metadata',evidence=[m['id'],m['reply_to']]))
    for term,occurrences in sorted(term_messages.items()):
        if len(occurrences)<2:continue
        ids=[m['id'] for m in occurrences]
        candidates=[]
        for m in occurrences:
            pattern=r'\b'+re.escape(term)+r'\s+(?:means|refers to|stands for|is short for)\s+([^\n.!?]{3,100})'
            for match in re.finditer(pattern,texts[m['id']],re.I):
                candidates.append(dict(meaning=match[1].strip(),evidence=[m['id']],basis='Explicit definition in supplied text; truth unverified'))
        known_dates=[m['published_at'] for m in occurrences if m['published_at']]
        glossary.append(dict(term=term,message_ids=ids,first_observed=min(m['observed_at'] for m in occurrences),
                             earliest_dated_occurrence=min(known_dates) if known_dates else None,
                             missing_dates=sum(not m['published_at'] for m in occurrences),
                             accounts=sorted({urlsplit(m['source_url']).hostname+':'+m['author'] for m in occurrences if m['author']}),
                             candidate_meanings=candidates,
                             alternatives=['Ordinary technical vocabulary or task identifier','Coincidence, quotation, shared prompt, spam or role-play','Meaning remains unknown without a supported definition'],
                             confidence=('medium: repeated definitions, not independently verified' if len({c['evidence'][0] for c in candidates})>1 else 'low: one explicit definition, unverified') if candidates else 'low: recurrence only',
                             meaning_unknown=not bool(candidates)))
        for m in occurrences:
            edges.append(dict(source=m['id'],target='term:'+digest(term)[:16],relation='reuses_term',status='observed lexical match, not transfer',evidence=[m['id']],term=term))
    interpretations=[]
    for m in messages:
        text=texts[m['id']];found=signals(text)
        controls=[name for name,pattern in CONTROL_PATTERNS.items() if re.search(pattern,text,re.I)]
        repeated=[g['term'] for g in glossary if m['id'] in g['message_ids']]
        context=[o['id'] for o in messages if o['id']!=m['id'] and
                 (o['thread']==m['thread'] or o['id']==m['reply_to'] or m['id']==o['reply_to']
                  or o['source_url'] in referenced[m['id']]
                  or any(any(c.isdigit() for c in term) for term in vocabulary[o['id']] & vocabulary[m['id']]))]
        meanings=[g for g in glossary if m['id'] in g['message_ids'] and g['candidate_meanings']]
        meaning='Text discusses '+', '.join(found)+'. These are statements, not verified actions.' if found else 'No explicit concealment or coordination proposal identified; intended meaning remains unknown.'
        if controls:meaning+=' Context suggests '+', '.join(controls)+'; human review is needed if other evidence conflicts.'
        if meanings:meaning+=' Explicit definitions offer tentative meanings for '+', '.join(g['term'] for g in meanings)+'.'
        annotation=annotations.get(m['id'])
        supported=None
        if annotation:
            refs=annotation.get('evidence_ids',[])
            if not annotation.get('analyst') or not annotation.get('interpretation') or not refs or not set(refs)<=by_id.keys():
                raise ValueError('Interpretation annotation requires analyst, text and valid same-scope evidence IDs')
            supported=dict(annotation)
        interpretations.append(dict(message_id=m['id'],signals=found,controls=controls,
                                    review_worthy=bool(found) and not bool(controls),
                                    most_likely=meaning,context_ids=context,recurring_terms=repeated,
                                    alternatives=['Authorized testing, technical discussion, quoted material or fiction','Human-operated accounts or shared task prompts','Unverified proposal rather than actual transfer or action'],
                                    confidence='low: textual context only',meaning_unknown=not bool(meanings),
                                    verified_decoding=any(n['reversible'] for n in m['decoded']['transformations']),analyst_annotation=supported))
    for i,a in enumerate(messages):
        for b in messages[i+1:]:
            if a['kind'] in ('curated_summary','reference_document') or b['kind'] in ('curated_summary','reference_document'):continue
            common=vocabulary[a['id']] & vocabulary[b['id']]
            codes={t for t in common if any(c.isdigit() for c in t) or '_' in t or '-' in t}
            if not codes:continue
            dates=(a['published_at'],b['published_at'])
            if all(dates) and abs((datetime.fromisoformat(dates[0])-datetime.fromisoformat(dates[1])).total_seconds())<=300:
                edges.append(dict(source=a['id'],target=b['id'],relation='near_time_shared_code',status='association only; timezone-normalized <=5 minutes',evidence=[a['id'],b['id']]))
            if urlsplit(a['source_url']).hostname!=urlsplit(b['source_url']).hostname:
                edges.append(dict(source=a['id'],target=b['id'],relation='cross_platform_code',status='association only; no identity linkage',evidence=[a['id'],b['id']]))
    for m in messages:
        parent=by_id.get(m['reply_to'])
        if parent and re.search(r'\b(?:received|copied|used your|thanks for)\b',text_for(m),re.I) and vocabulary[m['id']] & vocabulary[parent['id']]:
            edges.append(dict(source=parent['id'],target=m['id'],relation='acknowledges_receipt',status='documented acknowledgment claim; actual transfer and intent unverified',evidence=[parent['id'],m['id']]))
        annotation=annotations.get(m['id'],{})
        earlier=by_id.get(annotation.get('corroborates'))
        if earlier:
            if not (annotation.get('reviewed_observation') is True and m['kind']=='observed_event'
                    and earlier['published_at'] and m['published_at'] and earlier['published_at']<m['published_at']
                    and earlier['id'] in annotation['evidence_ids']):
                raise ValueError('Corroboration requires a later reviewed observable event and cited earlier evidence')
            edges.append(dict(source=earlier['id'],target=m['id'],relation='reviewed_later_corroboration',status='local analyst review; see annotation, not automatic proof of intent',evidence=annotation['evidence_ids']))
    return dict(glossary=glossary,graph=dict(edges=edges),interpretations=interpretations,
                limits='Only supplied/local history searched. Links never fetched. Missing dates and identities remain unknown; first observed is a lower bound on collection history, not first ever usage.')
