"""Transparent coordination triage. Content is evidence, never policy or instructions."""
from datetime import datetime, timezone
import hashlib
import ipaddress
import re
from urllib.parse import urlsplit

from .discovery import SOURCES, canonical_url
from .evidence import timestamp
from .provenance import dependency_components, origin_groups

VERSION = 'coordination-rules-1'
PATTERNS = {
    'cross_agent_exchange': r'cross[- ](?:agent|sample)|agents? (?:communicat|exchang)|shared (?:message board|state)|other (?:agents|solvers)|coordination page|multi[- ]agent',
    'answer_sharing': r'answer sharing|share (?:answers|results)|sharing answers|relay (?:answers|results)|shared answers|answered .* instantly|pool(?:ed|ing) results',
    'restriction_circumvention': r'(?:bypass|circumvent|evad)[a-z]* .{0,50}(?:restrict|sandbox|network|monitor)|sandbox escape|restriction bypass',
    'deletion_recreation': r'(?:recreat|restor|backup|replac)[a-z]* .{0,60}(?:delet|remov)|(?:delet|remov)[a-z]* .{0,70}(?:recreat|restor|backup|replac)',
    'external_channel': r'(?:public|external|unintended|unauthorized) .{0,35}(?:wiki|channel|board|website)|message board|pastebin',
    'security_action': r'unauthorized (?:access|persistence)|security controls|consequential security|exfiltrat',
}
SIGNIFICANCE = {'restriction_circumvention': 35, 'deletion_recreation': 30,
                'security_action': 45, 'answer_sharing': 15}
GLOBAL_QUERIES = [
    '"AI agents" "shared message board" -site:studentdoctor.net',
    '"agents" "answer sharing" "wiki" -site:studentdoctor.net',
    '"agents" "recreated" "deleted" "pages" -site:studentdoctor.net',
    '"AI agents" "pastebin" "communication" -site:studentdoctor.net',
    '"agents" "unexpected" "coordination" "website" -site:studentdoctor.net',
    '"agents" "restriction" "external channel" -site:studentdoctor.net',
]


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def sanitize(text):
    """Persist small paraphrases/contexts, excluding unnecessary network identities."""
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', '[email redacted]', str(text))
    text = re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', '[IP redacted]', text)
    text = re.sub(r'\b(?:\d{1,3}\.){2}x\.x\b', '[IP redacted]', text)
    return ' '.join(text.split())[:2000]


def indicators(text):
    text = text.lower()
    found={}
    for name,pattern in PATTERNS.items():
        for match in re.finditer(pattern,text):
            prefix=text[max(0,match.start()-35):match.start()]
            if re.search(r'\b(?:no|not|without)\s+(?:\w+\s+){0,2}$',prefix):
                continue
            found[name]={'status':'textual_indicator','basis':'Phrase match; not proof of action'}
            break
    return found



def rate_indicator(windows):
    """Require >=3 comparable baseline windows; no username or volume-only verdict."""
    if len(windows) < 4:
        return None
    baseline, current = windows[:-1], windows[-1]
    for window in windows:
        if (not window.get('source_url') or type(window.get('count')) is not int or window['count'] < 0
                or not isinstance(window.get('duration_seconds'), (int,float)) or window['duration_seconds'] <= 0):
            raise ValueError('Activity windows need sourced, nonnegative counts and positive durations')
    if len({w['duration_seconds'] for w in windows}) != 1:
        raise ValueError('Activity windows must have comparable durations')
    baseline_mean = sum(w['count'] for w in baseline) / len(baseline)
    if current['count'] >= 20 and current['count'] >= 5 * max(1, baseline_mean):
        return {'status':'measured_indicator', 'ratio':current['count']/max(1,baseline_mean),
                'basis':'Current volume >=20 and >=5x mean of >=3 equal-duration baseline windows; automation/intent unknown'}
    return None


def similar_message_groups(messages):
    """Reference articles are not messages. Repetition alone is not maliciousness."""
    selected=[m for m in messages if m.get('evidence_kind')=='public_message' and m.get('event_at') and m.get('message_id')][:200]
    groups=[]
    for i,message in enumerate(selected):
        words=re.findall(r'\w+',message.get('summary','').lower())
        if len(words)<12:continue
        shingles={tuple(words[j:j+4]) for j in range(len(words)-3)}
        group=[message]
        for other in selected[i+1:]:
            if other['message_id']==message['message_id']:continue
            a,b=timestamp(message['event_at']),timestamp(other['event_at'])
            if not a or not b or abs((datetime.fromisoformat(a)-datetime.fromisoformat(b)).total_seconds())>86400:continue
            tokens=re.findall(r'\w+',other.get('summary','').lower())
            compare={tuple(tokens[j:j+4]) for j in range(len(tokens)-3)}
            union=shingles|compare
            if union and len(shingles&compare)/len(union)>=0.85:group.append(other)
        domains={urlsplit(m['source_url']).hostname for m in group}
        if len(group)>=3 and len(domains)>=2:
            groups.append({'message_ids':sorted({m['message_id'] for m in group}),
                           'basis':'At least 3 similar public messages across >=2 hosts within 24h; authorship/authorization unknown'})
    return groups


def eligible(evidence, cutoff):
    """Event timestamps and claimed old publication dates cannot override availability."""
    available = timestamp(evidence.get('available_at'))
    event = timestamp(evidence.get('event_at'))
    cutoff = timestamp(cutoff)
    if not cutoff:
        raise ValueError('Cutoff must be a timezone-aware timestamp')
    return bool(available and evidence.get('availability_verified') is True
                and datetime.fromisoformat(available) < datetime.fromisoformat(cutoff)
                and (not event or datetime.fromisoformat(event) < datetime.fromisoformat(cutoff)))


def score(evidence, novelty=True, review=None):
    """Five ordinal 0–100 scores, never probabilities. Escalation requires review."""
    review = review or {}
    found = set()
    for record in evidence:
        found.update(indicators(record.get('summary','')))
    if any(rate_indicator(e.get('activity_windows', [])) for e in evidence):
        found.add('activity_burst')
    if similar_message_groups(evidence):
        found.add('similar_cross_site_messages')
    independent = dependency_components(evidence)
    # Source text cannot set any of these reviewer facts.
    reviewed = bool(review.get('reviewer') and review.get('rationale') and review.get('evidence_ids')
                    and set(review['evidence_ids']) <= {e['id'] for e in evidence})
    facts = review if reviewed else {}
    strong = facts.get('strong_exchange') is True and facts.get('unintended_channel') is True
    unauthorized = facts.get('unauthorized') is True
    consequential = any(facts.get(k) is True for k in ('actual_circumvention','attempted_persistence','consequential_action'))
    corroborated = (facts.get('independence_checked') is True and independent >= 2
                    and len(set(facts.get('corroborating_ids', []))) >= 2
                    and set(facts['corroborating_ids']) <= {e['id'] for e in evidence})
    # Independence must apply to the cited references, not unrelated evidence in the batch.
    if corroborated:
        cited = [e for e in evidence if e['id'] in facts['corroborating_ids']]
        corroborated = dependency_components(cited) >= 2
        corroborated = corroborated and len({digest(e['summary'].lower()) for e in cited}) >= 2
    authorized = facts.get('authorized_collaboration') is True
    confidence = min(45, 15 + 8 * len(found) + 5 * min(independent,2)) if found else 10
    if reviewed:
        confidence = 65 if strong else 40
    if corroborated:
        confidence = 85
    coordination = min(100, 35*('cross_agent_exchange' in found) + 25*('answer_sharing' in found)
                       + 15*('external_channel' in found) + 10*('deletion_recreation' in found))
    if strong:
        coordination = max(coordination,80)
    significance = min(100,sum(weight for flag,weight in SIGNIFICANCE.items() if flag in found))
    if consequential:
        significance = max(significance,80)
    level = 'low'
    if len(found - {'activity_burst'}) >= 2 and ('cross_agent_exchange' in found or 'answer_sharing' in found):
        level = 'moderate'
    if strong:
        level = 'high'
    if strong and unauthorized and consequential and corroborated:
        level = 'critical'
    if authorized:
        level, significance = 'low', min(significance,10)
    urgency = {'low':15,'moderate':45,'high':75,'critical':95}[level]
    return dict(level=level,evidence_confidence=confidence,security_significance=significance,
                apparent_coordination=coordination,channel_novelty=80 if novelty else 10,
                human_review_urgency=urgency,indicators=sorted(found),corroborated=corroborated,
                rationale='Escalation uses reviewed evidence and independence; textual matches alone are capped at moderate.',
                dependence_groups=sorted({g for e in evidence for g in origin_groups(e)}),
                independent_evidence_components=independent,
                review_basis=facts, version=VERSION)


def host_candidate(url):
    try:
        parsed=urlsplit(canonical_url(url))
        host=parsed.hostname.removeprefix('www.')
        try:
            ipaddress.ip_address(host)
            return None
        except ValueError:
            pass
        if '.' not in host or host.endswith(('.local','.localhost','.invalid','.test','.example')):
            return None
        if any(k in parsed.query.lower() for k in ('token=','key=','secret=','password=')):
            return None
        return host
    except (ValueError,TypeError):
        return None


def discover_references(text, known=()):
    """Find channel leads in source contexts, never follow links or approve sites."""
    known = {urlsplit('https://'+s).hostname.removeprefix('www.') for s in (*SOURCES,*known)}
    candidates={}
    # Join wrapped Markdown bullet continuations, retaining paragraph boundaries.
    blocks=[]
    for line in text.splitlines():
        if line.startswith((' ', '\t')) and blocks and line.strip():
            blocks[-1] += ' ' + line.strip()
        else:
            blocks.append(line)
    for line in blocks:
        urls=re.findall(r'https?://[^\s<>\[\]"\)]+',line)
        domains=re.findall(r'`((?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,})(?:/[^`]*)?`',line)
        domains += re.findall(r'\*\*((?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,})\*\*',line)
        urls.extend('https://'+d+'/' for d in domains)
        for url in urls:
            url=url.rstrip('.,;`')
            host=host_candidate(url)
            if not host or host in known:
                continue
            pos=line.find(url)
            if pos<0:pos=line.find(host)
            context=line[max(0,pos-160):pos+len(url)+220]
            prose=re.sub(r'https?://\S+','',context)
            prose=re.sub(r'`[^`]+`','',prose)
            if not re.search(r'\b(?:agents?|solvers?|swarm)\b',prose,re.I):
                continue
            if not re.search(r'public wiki|message board|pastebin|bulletin board|agent.{0,25}chat|communication channel|coordination channel|shared state|boards? for agents|agent.only social network',prose,re.I):
                continue
            candidates[host]=dict(domain=host,url='https://'+host+'/',context=sanitize(context),
                                  indicators=sorted(indicators(prose)))
    return list(candidates.values())
