"""Conservative source dependence and separate publication/event chronology."""
from datetime import datetime,timedelta
from urllib.parse import urlsplit
from .evidence import timestamp


def origin_groups(record):
    """Explicit lineage is operator-owned; never infer independence from URL count."""
    url=record.get('source_url') or record.get('url','')
    host=urlsplit(url).hostname or 'unknown'
    known=(host=='collusion.wiki' or
           (host in ('github.com','api.github.com','raw.githubusercontent.com') and
            'swarm-ai-research/wiki-agent-swarm-incident' in url))
    groups=set(record.get('origin_groups') or [])
    if known:groups.add('dsewiki-investigation-and-derivatives')
    if not groups:groups.add(record.get('source_group') or record.get('source') or host)
    return groups


def dependency_components(records):
    """Connected components: shared origins, references or identical text collapse."""
    groups=[]
    for record in records:
        tokens={'origin:'+o for o in origin_groups(record)}
        url=record.get('source_url') or record.get('url')
        if url:tokens.add('url:'+url)
        tokens.update('url:'+u for u in record.get('derived_from',[]))
        content=record.get('content_hash') or record.get('summary','').strip().casefold()
        if content:tokens.add('content:'+content)
        matching=[g for g in groups if g & tokens]
        for group in matching:tokens |= group;groups.remove(group)
        groups.append(tokens)
    return len(groups)


def chronology(record,as_of,days=30):
    """Newly found is never synonymous with newly published or recently occurring."""
    now=timestamp(as_of)
    if not now:raise ValueError('as_of needs timezone')
    end=datetime.fromisoformat(now);start=end-timedelta(days=days)
    def age(value):
        normalized=timestamp(value)
        if not normalized:return 'unknown'
        date=datetime.fromisoformat(normalized)
        if date>end:return 'future_or_invalid'
        return 'recent' if date>=start else 'older'
    scope=record.get('scope','')
    category=record.get('category','')
    if category in ('research demonstration','reproducible experiment','authorized_deployment') or scope=='public_demonstration':
        kind='public_demonstration'
    elif scope=='post_publicity_reference':kind='post_publicity_reference_possible_imitation'
    elif scope in ('historical_reference','historical_benchmark','historical'):kind='historical_reference'
    else:kind='unverified_activity'
    publication=age(record.get('published_at') or record.get('publication_claim'))
    event=age(record.get('event_at'))
    return dict(evidence_class=kind,publication_recency=publication,event_recency=event,
                recent_activity_supported=(kind=='unverified_activity' and event=='recent'),
                newly_published=publication=='recent',window_days=days,
                limitation='Publication date is not event date. Post-publicity imitation is an alternative, not established attribution.')
