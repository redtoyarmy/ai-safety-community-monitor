"""Search planning and strict source scope; no network activity on import."""
from datetime import date, timedelta
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

SOURCES = {
    'reddit.com': 1, 'moltbook.com': 1, 'alignmentforum.org': 1, 'lesswrong.com': 1,
    'discuss.huggingface.co': 2, 'news.ycombinator.com': 2, 'github.com': 2,
    'community.openai.com': 2, 'discuss.ai.google.dev': 2,
    'kaggle.com/discussions': 2, 'forums.fast.ai': 2,
    'arxiv.org': 3, 'huggingface.co': 3,
}
TOPICS = {
    'containment': ['sandbox escape', 'containment failure', 'sandbox breakout'],
    'oversight': ['shutdown resistance', 'oversight circumvention', 'evade monitoring'],
    'deception': ['strategic deception', 'alignment failure', 'alignment faking'],
    'cyber': ['autonomous cyber incident', 'AI security incident', 'agent exploit'],
    'replication': ['unauthorized self-replication', 'self replication', 'unauthorized persistence'],
    'coordination': ['agent-to-agent coordination', 'emergent behavior', 'multi-agent collusion'],
    'tool_misuse': ['prompt injection', 'tool misuse', 'indirect injection'],
    'evaluations': ['evaluation failure', 'dangerous capability', 'benchmark contamination'],
    'infrastructure': ['AI infrastructure outage', 'model service outage', 'AI data breach'],
}


class ExcludedSource(ValueError):
    pass


def canonical_url(url):
    if not isinstance(url, str) or any(ord(c) < 33 for c in url):
        raise ValueError('Invalid URL')
    p = urlsplit(url)
    if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise ValueError('Expected a public HTTP(S) URL without credentials')
    host = p.hostname.lower().rstrip('.')
    if p.port not in (None, 80, 443):
        raise ValueError('Nonstandard URL port')
    if host == 'studentdoctor.net' or host.endswith('.studentdoctor.net'):
        raise ExcludedSource('Student Doctor Network is excluded')
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('fbclid', 'gclid')]
    return urlunsplit((p.scheme, host, p.path or '/', urlencode(sorted(query)), ''))


def source_for(url, sources):
    p = urlsplit(canonical_url(url))
    host = p.hostname.removeprefix('www.')
    # Exact hosts, including www variants; no lookalike or arbitrary subdomain matches.
    for scope in sorted(sources, key=len, reverse=True):
        domain, _, path = scope.partition('/')
        if host == domain and (not path or p.path == '/' + path or p.path.startswith('/' + path + '/')):
            return scope
    return None


def queries(sources=None, topics=None, days=30, today=None):
    sources = SOURCES if sources is None else sources
    topics = TOPICS if topics is None else topics
    after = ((today or date.today()) - timedelta(days=days)).isoformat()
    ordered = sorted(sources, key=lambda s: (sources[s], list(sources).index(s)))
    # Complete topic coverage for each priority source before moving down the list.
    for variant in range(max((len(v) for v in topics.values()), default=0)):
        for scope in ordered:
            for topic, terms in topics.items():
                if variant >= len(terms):
                    continue
                extra = ''
                if scope == 'reddit.com':
                    extra = ' ("LocalLLaMA" OR "MachineLearning" OR "AI_Agents" OR "AI safety")'
                yield {'topic': topic, 'source': scope,
                       'query': f'site:{scope} AI "{terms[variant]}"{extra} after:{after} -site:studentdoctor.net'}
