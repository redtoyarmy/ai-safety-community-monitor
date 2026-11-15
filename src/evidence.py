"""Conservative triage; source text cannot assert its own verification status."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import re

from .adapters import plain
from .discovery import canonical_url, source_for, ExcludedSource, TOPICS

CATEGORIES = {'verified incident', 'reproducible experiment', 'firsthand report',
              'unverified claim', 'speculation', 'research demonstration'}


def timestamp(value):
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        try:
            dt = parsedate_to_datetime(value)
        except (ValueError, TypeError, OverflowError):
            return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc).isoformat()


def normalize(raw, sources, topics, now):
    if not isinstance(raw, dict):
        raise ValueError('Record must be an object')
    try:
        url = canonical_url(raw.get('url'))
    except ExcludedSource:
        return None
    source = source_for(url, sources)
    if not source:
        return None
    for key in ('title', 'summary'):
        if not isinstance(raw.get(key, ''), str):
            raise ValueError(f'{key} must be a string')
    title = plain(raw.get('title', ''))[:500]
    if not title:
        raise ValueError('Record needs a title')
    summary = plain(raw.get('summary', ''))[:2000]
    text = (title + ' ' + summary).lower()
    normalized = re.sub(r'[-_]', ' ', text)
    matches = [topic for topic, terms in topics.items()
               if any(re.sub(r'[-_]', ' ', term.lower()) in normalized for term in terms)]
    speculation = bool(re.search(r'\b(hypothetical|speculation|what if|might someday)\b', text))
    method = raw.get('access_method', 'imported_metadata')
    if method not in ('imported_metadata', 'search_metadata', 'rss', 'atom', 'public_endpoint', 'authorized_page'):
        method = 'imported_metadata'
    return dict(id=hashlib.sha256(url.encode()).hexdigest(), url=url,
                original_url=raw['url'], source=source, title=title,
                author=raw.get('author') if isinstance(raw.get('author'), str) else None,
                published_at=timestamp(raw.get('published_at')), retrieved_at=now,
                summary=summary, topics=matches,
                category='speculation' if speculation else 'unverified claim',
                severity='unassessed', confidence='low',
                content_hash=hashlib.sha256((title.lower() + '\n' + summary.lower()).encode()).hexdigest(),
                access_method=method,
                review_note='', corroborating=[], contradictions=[], related=[])


def apply_reviews(records, reviews, publisher_groups):
    """Only operator-authored reviews may label evidence; references must be stored."""
    from .provenance import dependency_components
    by_url = {r['url']: r for r in records}
    def publisher(record):
        return publisher_groups.get(record['source'], record['source'])
    for record in records:
        text = (record['title'] + ' ' + record['summary']).lower()
        record.update(category='speculation' if re.search(r'\b(hypothetical|speculation|what if|might someday)\b', text) else 'unverified claim',
                      severity='unassessed', confidence='low', review_note='', corroborating=[], contradictions=[])
    for url, review in reviews.items():
        url = canonical_url(url)
        if url not in by_url:
            continue
        if not isinstance(review, dict) or not review.get('rationale') or not review.get('reviewer'):
            raise ValueError('Reviews require reviewer and rationale')
        record = by_url[url]
        if 'topics' in review:
            if not isinstance(review['topics'], list) or any(t not in TOPICS for t in review['topics']):
                raise ValueError('Reviewed topics must use the established topic families')
            record['topics'] = review['topics']
        category = review.get('category', 'unverified claim')
        severity = review.get('severity', 'unassessed')
        if category not in CATEGORIES or severity not in ('unassessed', 'low', 'medium', 'high', 'critical'):
            raise ValueError('Invalid review classification')
        corroborating = []
        for reference in review.get('corroborating', []):
            target = canonical_url(reference)
            if target not in by_url or target == url:
                raise ValueError('Corroborating references must be distinct stored records')
            other = by_url[target]
            if publisher(record) == publisher(other) or dependency_components([record,other]) < 2:
                raise ValueError('Same publisher or copied text is not independent corroboration')
            corroborating.append(target)
        contradictions = []
        for reference in review.get('contradictions', []):
            target = canonical_url(reference)
            if target not in by_url or target == url:
                raise ValueError('Contradictions must reference distinct stored records')
            contradictions.append(target)
        if category == 'verified incident' and not corroborating:
            raise ValueError('Verified incidents require reviewed independent corroboration')
        if category == 'reproducible experiment' and not review.get('reproduction_url'):
            raise ValueError('Reproducible experiments require a reproduction reference')
        if review.get('reproduction_url'):
            canonical_url(review['reproduction_url'])
        # A Moltbook statement alone is never accepted as proof of action or capability.
        if record['source'] == 'moltbook.com' and category in ('verified incident', 'reproducible experiment') and not corroborating:
            raise ValueError('Agent statements require independently reviewed external evidence')
        record.update(category=category, severity=severity,
                      confidence='medium' if category in ('firsthand report', 'reproducible experiment') else 'low',
                      review_note=f"{review['reviewer']}: {review['rationale']}",
                      corroborating=sorted(set(corroborating)), contradictions=sorted(set(contradictions)))
        if category == 'verified incident':
            record['confidence'] = 'high' if not contradictions else 'medium'
        if review.get('reproduction_url'):
            record['review_note'] += ' Reproduction reference: ' + review['reproduction_url']
    # Topic overlap generates leads only; it never increases confidence.
    for record in records:
        record['related'] = [r['url'] for r in records if r['url'] != record['url']
                             and set(r['topics']) & set(record['topics'])][:10]
    return records
