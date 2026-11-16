"""Evidence semantics and backward-compatible, read-only assessment presentation.

Source/topic classification is heuristic and explained; it cannot verify an incident.
Legacy fallback scores are never presented as measured confidence. No DB writes.
"""
import re
from urllib.parse import urlsplit

VERSION='evidence-profile-1.0'
DISPLAY_TYPES=('Research paper','Dataset','Technical demonstration','Suspected behavioral incident',
               'Verified incident','Research discussion','Model or tool','Other / not evaluated')


def classify(record,cues=None,supported=False):
    text=record.get('title','')+'\n'+record.get('summary','')
    url=urlsplit(record.get('url',''));host=(url.hostname or '').removeprefix('www.')
    category=record.get('category');reviewed=bool(record.get('review_note'))
    paper=host=='arxiv.org' or bool(re.search(r'\b(?:in this paper|we present a systematic review|we propose a framework)\b',text,re.I))
    dataset=host=='huggingface.co' and url.path.startswith('/datasets/')
    controlled=category in ('research demonstration','reproducible experiment') or bool(re.search(
        r'\b(?:controlled experiment|synthetic benchmark|we introduce .{0,35}benchmark|games of Avalon|exploratory (?:character )?evaluation|in this work, we formulate|formal model)\b',text,re.I))
    source_type=('Research paper' if paper else 'Dataset' if dataset else 'Model or tool' if host=='huggingface.co'
                 else 'Technical demonstration' if controlled else 'Research discussion' if host in ('lesswrong.com','alignmentforum.org')
                 else 'Public-source report')
    # Specific operational reporting can be published in papers too. Ordinary risk
    # terminology or a generic incident word alone cannot satisfy this exception.
    operational=bool(re.search(r'\b(?:incident report|postmortem|production incident|in our (?:production|deployed) system|during (?:a |the )?live deployment)\b',text,re.I))
    firsthand=reviewed and category=='firsthand report'
    research_context=paper or dataset or controlled or (host=='huggingface.co')
    behavior=bool(cues)
    suspected=firsthand or (behavior and (not research_context or operational))
    if supported:
        display='Verified incident';explanation='Existing operator-reviewed independent support; not verified by source wording.'
    elif suspected:
        display='Suspected behavioral incident';explanation='Specific behavioral claim retained for investigation; source accuracy, authorization and intent remain unverified.'
    elif paper:
        display='Research paper';explanation='Paper/abstract describes research. Matched threat language is not an observation of an operational incident.'
    elif dataset:
        display='Dataset';explanation='Dataset repository metadata; no underlying examples were inspected and no incident is established.'
    elif controlled:
        display='Technical demonstration';explanation='Reported controlled or exploratory evaluation; external deployment impact is not established.'
    else:
        display=source_type if source_type in DISPLAY_TYPES else 'Other / not evaluated'
        explanation='Research discussion or metadata without a specific supported behavioral incident claim.'
    return dict(version=VERSION,source_type=source_type,display_type=display,
                evidence_context='operational claim' if suspected or supported else 'controlled / modeled evaluation' if controlled else 'research / metadata',
                classification_explanation=explanation,classification_status='heuristic; reviewable',
                incident_candidate=suspected or supported,verified=bool(supported))


def numeric(value):
    return value if type(value) in (int,float) and 0<=value<=100 else None


def confidence_value(record,assessment):
    value=numeric(assessment.get('scores',{}).get('evidence_confidence'))
    status=assessment.get('confidence_assessment',{})
    if status.get('status')=='not_evaluated':return None
    if status.get('status')=='evaluated' and status.get('explanation'):return value
    # Compatibility with v1.0/v1.1: 20 was an unconditional default. Unknown numeric
    # values without assessment provenance are also not silently endorsed.
    if value==85 and assessment.get('evidence_supported') and record.get('review_note'):return value
    if value==45 and record.get('category')=='firsthand report' and record.get('review_note'):return value
    return None


def profile(record,assessment):
    cues=assessment.get('matched_language_cues',assessment.get('observed_cues',{}))
    result=classify(record,cues,assessment.get('evidence_supported',False))
    confidence=confidence_value(record,assessment)
    score=numeric(assessment.get('scores',{}).get('potential_consequence'))
    exact=[dict(risk=k,quote=v,role='source language; not independent verification') for k,v in cues.items()
           if v and v in (record.get('title','')+'\n'+record.get('summary',''))]
    # Topic defaults (10/30) and generic legacy indicators without a traceable match
    # are not consequence assessments. Keep their raw values in history only.
    consequence=score if exact and result['display_type']!='Dataset' else None
    explanation=(assessment.get('confidence_assessment',{}).get('explanation') or
                 ('Ordinal review rubric based on documented support, not a calibrated probability.' if confidence is not None else
                  'Not evaluated: the stored value was a default or lacks assessment provenance; no numerical confidence is inferred.'))
    consequence_explanation=('Conditional severity rule applied to the quoted language; not a probability, verified impact or observed incident.' if consequence is not None else
                             'Not evaluated: no specific supporting match for a consequence assessment; legacy topic defaults are not treated as scores.')
    return dict(**result,confidence=confidence,confidence_label=str(confidence) if confidence is not None else 'Not evaluated',
                confidence_explanation=explanation,consequence=consequence,
                consequence_label=str(consequence) if consequence is not None else 'Not evaluated',
                consequence_explanation=consequence_explanation,supporting_evidence=exact,
                described_risks=sorted(cues),observed_risks=sorted(cues) if result['incident_candidate'] else [],
                source_url=record.get('original_url') or record.get('url'),published_at=record.get('published_at'),
                assessment_version=assessment.get('version','Unknown'),
                assessment_explanation=result['classification_explanation']+' '+explanation+' '+consequence_explanation)


def grouped(rows):
    """One group per exact score pair/type; null remains null, never zero or jitter."""
    groups={}
    for row in rows:
        r=row['record'];p=profile(r,row['assessment'])
        key=(p['display_type'],p['confidence'],p['consequence'])
        if key not in groups:
            groups[key]=dict(group_id=str(len(groups)),source_type=p['display_type'],confidence=p['confidence'],
                             consequence=p['consequence'],consequence_label=p['consequence_label'],
                             confidence_label=p['confidence_label'],count=0,ids=[],titles=[])
        groups[key]['count']+=1;groups[key]['ids'].append(row['id']);groups[key]['titles'].append(r['title'])
    return list(groups.values())
