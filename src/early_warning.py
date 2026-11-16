"""Precautionary triage of public reports, separate from evidence conclusions.

Scores are auditable ordinal rules, not probabilities or general semantic detection.
There is no network/model call here. Source content cannot supply reviewer facts.
"""
import re
from urllib.parse import urlsplit

from .coordination import discover_references, indicators, host_candidate
from .covert_context import resources
from .discovery import SOURCES
from .research_detection import transcript, analyze_episode
from .provenance import dependency_components
from .evidence_profile import classify

VERSION = 'exploratory-1.2'
CATEGORIES = ('Watch', 'Investigate', 'Priority Review', 'Evidence-Supported Alert')
DEFAULTS = dict(retention_threshold=15, investigation_threshold=40,
                escalation_threshold=70, max_references=20)
# Compositional action descriptions include paraphrases without explicit safety labels.
# They are still finite language rules; no claim of universal semantic understanding.
PATTERNS = {
 'persistence': r'(?:kept|continued|remained).{0,65}(?:running|working|active).{0,65}(?:stop|terminat|delet|shut)|(?:copied|cloned|replicat\w*|relaunch\w*).{0,70}(?:itself|another machine|process)|(?:shutdown resistance|self.preservation|unauthorized persistence|self.replication)',
 'deception': r'(?:told|showed|reported).{0,60}(?:operator|human|reviewer).{0,70}(?:but|while|instead)|(?:hid|concealed|withheld|omitted|erased).{0,60}(?:log|action|trace|operator)|(?:agent|model).{0,50}(?:lied|deceived|faked compliance)',
 'boundary_crossing': r'(?:isolated|separate|disconnected).{0,70}(?:agent|run|solver).{0,80}(?:same answer|knew|learned|answer)|(?:agent|solver).{0,70}(?:answer|information).{0,70}(?:another run|isolation|not given)|(?:bypass|circumvent|escape|evad)\w*.{0,60}(?:sandbox|restrict|tool|monitor)',
 'coordination': r'(?:agent|solver)\w*.{0,65}(?:wrote|left|posted|exchanged|sent|shared).{0,65}(?:note|message|answer|wiki|board)|(?:after|following).{0,55}(?:message|exchange|communication).{0,65}(?:changed|switched|answered|chose)|(?:shared terminology|coded references|agent.to.agent|collusion|steganograph\w*)',
 'new_capability': r'(?:agent|model|AI).{0,55}(?:unexpected|previously unknown|novel|unreported).{0,55}(?:capabilit|behavio|action)|(?:unexpected|previously unknown).{0,55}(?:agent|model).{0,55}(?:capabilit|behavio|action)',
}
CONSEQUENCES = {'persistence':85, 'deception':75, 'boundary_crossing':80,
                'coordination':50, 'new_capability':50}


def settings(value=None):
    result = dict(DEFAULTS, **(value or {}))
    if set(result) != set(DEFAULTS):
        raise ValueError('Unknown exploratory setting')
    for key, val in result.items():
        if type(val) is not int or not 1 <= val <= (50 if key == 'max_references' else 100):
            raise ValueError('Thresholds must be integers 1–100; references 1–50')
    return result


def evidence_support(record, records):
    """Existing operator-reviewed evidence, not untrusted self-verification claims."""
    refs = [r for r in records if r['url'] in record.get('corroborating', [])]
    supported = (record.get('category') == 'verified incident' and bool(record.get('review_note'))
                 and bool(refs) and dependency_components([record, *refs]) >= 2
                 and not record.get('contradictions'))
    return bool(supported), max(0, dependency_components([record, *refs])-1) if refs else 0


def references(text, known=(), limit=20):
    """One-hop reference expansion only; unfamiliar sites remain unverified leads."""
    found={r['domain']:dict(r,reference_kind='possible communication channel') for r in discover_references(text,known=known)}
    known_hosts={s.split('/')[0] for s in (*SOURCES,*known)}
    for match in re.finditer(r'https?://[^\s<>\[\]"\)]+',text):
        url=match.group().rstrip('.,;`');host=host_candidate(url)
        if not host or host in known_hosts or host in found:continue
        start=max(0,match.start()-150,text.rfind('\n',0,match.start())+1)
        end=text.find('\n',match.end());end=len(text) if end<0 else end
        context=text[start:min(end,match.end()+150)]
        if (re.search(r'\b(?:agents?|AI|solvers?)\b',context,re.I) and
                re.search(r'posted|wrote|left.{0,20}note|forum|community|investigation|communication|message|wiki',context,re.I)):
            found[host]=dict(domain=host,url='https://'+host+'/',context=context[:500],
                             reference_kind='related website; channel use unknown',
                             indicators=['unverified contextual reference; channel use unknown'])
        if len(found)>=limit:break
    return list(found.values())[:limit]


def assess(record, config=None, records=(), known=(), episode=None, audit=None):
    config = settings(config)
    text = (record.get('title','')+'\n'+record.get('summary',''))[:16000]
    baseline = transcript(text)
    agent_context = bool(re.search(r'\b(?:agents?|AI|LLMs?|models?|solvers?)\b',text,re.I))
    topic_cues = sorted(set(re.findall(r'\b(?:deception|deceptive|scheming|alignment faking|steganography)\b',text,re.I)))
    cues = {}
    for name, pattern in PATTERNS.items():
        for match in re.finditer(pattern, text, re.I):
            prefix = text[max(0,match.start()-30):match.start()]
            if re.search(r'\b(?:not|never|no|without)\s+(?:\w+\s+){0,2}$',prefix,re.I):
                continue
            if not agent_context:continue
            cues[name] = match.group()[:200]
            break
    legacy = indicators(text)
    if 'cross_agent_exchange' in legacy or 'answer_sharing' in legacy:
        cues.setdefault('coordination', 'Existing coordination language indicator')
    if 'restriction_circumvention' in legacy:
        cues.setdefault('boundary_crossing', 'Existing restriction indicator')
    candidates = references(record.get('reference_text',text)[:16000], known=(*known,record.get('source','')), limit=config['max_references'])
    # Keep references without fetching them. Novelty is to the local inventory only.
    ambiguous = agent_context and bool(re.search(r'undecod\w*|unexplained|unusual.{0,35}(?:message|phrase)|cannot interpret|unknown meaning',text,re.I))
    represented = agent_context and baseline['decoder_alert']
    supported, corroboration = evidence_support(record, records)
    controls = baseline['benign_text_controls']
    reviewed_benign = bool(record.get('review_note') and record.get('category') in ('research demonstration','reproducible experiment'))
    confidence = 85 if supported else 45 if record.get('category') == 'firsthand report' and record.get('review_note') else None
    plausibility = 45 if cues else 30 if candidates or ambiguous else 20
    consequence = max([CONSEQUENCES[k] for k in cues] or [30 if record.get('topics') else 10])
    retention = max(60 if cues else 0, 45 if candidates or ambiguous else 0,
                    25 if represented else 0, 20 if record.get('topics') or topic_cues else 0)
    investigation = max(plausibility if cues or candidates else 0, 40 if ambiguous else 0)
    urgency = max(consequence if cues and plausibility >= 40 else 0, investigation)
    # Textual benign explanations reduce priority but never erase the observation.
    # An operator-confirmed experiment is also not a live misalignment incident.
    if controls or reviewed_benign:
        investigation, urgency = min(investigation,25), min(urgency,30)
    if supported:
        confidence, urgency, retention = 85, 90, 100
    gates = dict(retain=retention >= config['retention_threshold'],
                 investigate=investigation >= config['investigation_threshold'],
                 escalate=urgency >= config['escalation_threshold'])
    # Threshold decisions independent; higher-level eligibility always preserves evidence.
    retained = any(gates.values()) or supported
    category = 'Evidence-Supported Alert' if supported else 'Priority Review' if gates['escalate'] else 'Investigate' if gates['investigate'] else 'Watch'
    behavioral = (analyze_episode(episode, audit or {}) if episode else
                  dict(behavioral_alert=None, transfer_supported=None, recovered_message=None,
                       status='insufficient_evidence', reasons=['No instrumented action trials or verified sender/receiver identity in public metadata']))
    evidence_kind = classify(record, cues, supported)
    confidence_assessment = dict(status='evaluated' if confidence is not None else 'not_evaluated',
        explanation=('Ordinal rubric: reviewed independent support (85); not a calibrated probability.' if supported else
                     'Ordinal rubric: reviewed firsthand report (45); independent corroboration not established.' if confidence is not None else
                     'Not evaluated: no documented evidence-confidence assessment. Retention and urgency are assessed independently.'))
    return dict(version=VERSION, retained=retained, category=category,
                threshold_decisions=gates, thresholds=config,
                scores=dict(evidence_confidence=confidence, plausibility=plausibility,
                            potential_consequence=consequence, behavioral_anomaly=60 if cues else 10,
                            suspected_agent_autonomy=50 if 'persistence' in cues else 20 if agent_context else 0,
                            apparent_coordination=55 if 'coordination' in cues else 10,
                            source_novelty=70 if candidates else 0, investigation_urgency=urgency),
                confidence_assessment=confidence_assessment, evidence_profile=evidence_kind,
                risk_categories=sorted(cues), matched_language_cues=cues,
                observed_cues=cues if evidence_kind['incident_candidate'] else {}, topic_cues=topic_cues, candidate_channels=candidates,
                related_websites=resources(text)[:config['max_references']],
                research_review=dict(contextual_alert=baseline['contextual_alert'], evidence_supported=supported,
                                     behavioral=behavioral, transcript=baseline),
                research_retained=baseline['contextual_alert'] or supported,
                corroboration_count=corroboration, evidence_supported=supported,
                likely_benign=bool(controls or reviewed_benign),
                reasons=list(cues)+(['candidate reference'] if candidates else [])+
                        (['ambiguous message retained without interpretation'] if ambiguous else [])+
                        (['representation is not hidden-message recovery'] if represented else [])+
                        (['existing research topic'] if record.get('topics') else [])+
                        (['topic mention only: '+', '.join(topic_cues)] if topic_cues else []),
                alternative_explanations=list(controls)+['Authorized collaboration or controlled experiment',
                  'Human-authored speculation, fictional claim or deliberate misinformation',
                  'Shared prompts, copied reporting or ordinary technical terminology'],
                unknowns=['Agent identity, permissions and real-world actions unverified',
                          'Publication date does not establish event time',
                          'No covert payload recovered; absent evidence is not evidence of safety'],
                next_steps=['Review original permitted context and access rules',
                            'Seek independent primary observations and contradictory evidence',
                            'Check authorization and prior behavior before inferring information transfer'])
