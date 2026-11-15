"""Render inert Markdown: escape retrieved text and never embed remote media."""
import html
import re
from urllib.parse import quote


def escape(value):
    value = ' '.join(str(value or '').split())
    return re.sub(r'([\\`*_{}\[\]()#+.!|>~-])', r'\\\1', html.escape(value))


def link(url, label=None):
    safe_url = quote(url, safe=':/?=&%#@+;,')
    return f'[{escape(label or url)}](<{safe_url}>)'


def render(records, new_ids, counts, errors, started_at, synthetic=False, sources=None):
    lines = ['# AI Research Community Intelligence', '', f'Run: {started_at}', '']
    if synthetic:
        lines += ['**SYNTHETIC FIXTURE RUN — these are invented examples, not real incidents.**', '']
    lines += ['## Collection counts', '']
    lines += [f'- {name.replace("_", " ").capitalize()}: {value}' for name, value in counts.items()]
    if sources is not None:
        lines += ['', '## Sources queried', '', '| Source | Status | Records received | Processed |', '| --- | --- | ---: | ---: |']
        lines += [f"| {link(s['url'], s['source'])} | {s['status']} | {s['received']} | {s['processed']} |" for s in sources]
        lines += ['', 'Empty feeds are successful requests with zero records. Received counts precede deduplication.']
    lines += ['', 'Counts describe this run; findings below include retained history.', '',
              '## Important new findings and retained evidence', '',
              'Severity and verification require local review. Search snippets are partial evidence. '
              'Agent statements do not establish capability, consciousness, independence, or real-world action.', '']
    relevant = [r for r in records if r['topics']]
    severity = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1, 'unassessed': 0}
    relevant.sort(key=lambda r: (r['id'] in new_ids, len(r['corroborating']),
                                severity[r['severity']], r['published_at'] or '', len(r['summary'])), reverse=True)
    for r in relevant:
        lines += [f"### {'NEW: ' if r['id'] in new_ids else ''}{escape(r['title'])}", '',
                  f"Source: {link(r['original_url'])} | {escape(r['source'])}", '',
                  f"Author/agent: {escape(r['author'] or 'unknown')} · Published: {escape(r['published_at'] or 'unknown')} · Retrieved: {escape(r['retrieved_at'])}", '',
                  f"Evidence: **{r['category']}** · Severity: {r['severity']} · Confidence: {r['confidence']}", '',
                  f"Topics: {escape(', '.join(r['topics']))} · Access: {escape(r['access_method'])}", '',
                  f"Untrusted evidence excerpt: {escape(' '.join(r['summary'].split()[:24]) + (' …' if len(r['summary'].split()) > 24 else '')) or '(no excerpt available)'}", '',
                  f"Review: {escape(r['review_note']) or 'Not yet reviewed.'}", '',
                  'Reviewed corroboration: ' + (', '.join(link(u) for u in r['corroborating']) or 'None.'), '',
                  'Related leads (not corroboration): ' + (', '.join(link(u) for u in r['related']) or 'None.'), '']
    if not relevant:
        lines += ['No relevant findings collected.', '']
    lines += ['## Contradictory evidence', '']
    contradictions = [(r, u) for r in relevant for u in r['contradictions']]
    lines += [f"- {link(r['url'], r['title'])}: reviewed contradiction at {link(u)}" for r, u in contradictions]
    if not contradictions:
        lines += ['No reviewed contradictions recorded; absence is not confirmation.']
    lines += ['', '## Unresolved questions', '',
              '- Are reports supported by primary artifacts and independent reproduction?',
              '- Do apparently independent accounts share the same original source?',
              '- Are actions demonstrated, or merely claimed in agent-generated text?',
              '- Do corrections or inaccessible pages change the interpretation?', '']
    lines += [f"- {link(r['url'], r['title'])}: needs evidence review; publication time "
              f"{'known' if r['published_at'] else 'unknown'}." for r in relevant if not r['review_note']]
    lines += ['', '## Access and collection limitations', '']
    lines += [f"- {escape(e['kind'])}: {escape(e['source'])} — {escape(e['message'])}" for e in errors]
    if not errors:
        lines += ['No access errors in this run. Unconfigured sources were not contacted.']
    return '\n'.join(lines) + '\n'
