"""Rebuild a reviewed live report from the local database without any network calls."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from .evidence import apply_reviews
from .reporting import escape, link
from .storage import Store


def build(store, reviews):
    run = store.connection.execute("SELECT started_at, counts, errors, sources FROM runs WHERE sources != '[]' ORDER BY id DESC LIMIT 1").fetchone()
    if not run:
        raise ValueError('No audited live collection in this database')
    started, counts, errors, sources = run
    counts, errors, sources = json.loads(counts), json.loads(errors), json.loads(sources)
    records = store.all()
    records = apply_reviews(records, reviews, {'alignmentforum.org':'lesswrong', 'lesswrong.com':'lesswrong'})
    by_url = {r['url']:r for r in records}
    selected = [(by_url[u], review) for u, review in reviews.items() if u in by_url]
    # Persist the analyst's evidence classifications, leaving the collection audit unchanged.
    with store.connection:
        for r, _ in selected:
            store.connection.execute('UPDATE findings SET category=?, severity=?, confidence=?, review_note=?, topics=?, corroborating=?, contradictions=? WHERE id=?',
                (r['category'],r['severity'],r['confidence'],r['review_note'],json.dumps(r['topics']),json.dumps(r['corroborating']),json.dumps(r['contradictions']),r['id']))
    lines = ['# First live AI safety intelligence report', '',
             f'Collection started (UTC): **{started}**',
             f'Report reviewed (UTC): **{datetime.now(timezone.utc).isoformat()}**', '',
             'Scope: one bounded, unauthenticated, read-only collection. This report contains actual retrieved source metadata only. No synthetic examples were imported.', '',
             '## Collection results', '',
             f"- Total records collected: **{counts['collected_records']}**; stored records: **{len(records)}**.",
             f"- Automated relevant candidates at collection: **{counts['relevant_findings']}**. These are keyword matches, not confirmed incidents.",
             f'- Analyst-selected follow-up findings in retained evidence: **{len(selected)}** (including items missed by keyword triage).',
             f"- Duplicate records in this collection: **{counts['duplicates']}**.",
             f"- Inaccessible sources: **{counts['inaccessible_sources']}**; failed requests: **{counts['failed_requests']}**; invalid records: **{counts['invalid_records']}**.",
             f"- Records missing publication/creation dates: **{sum(not r['published_at'] for r in records)}**.",
             '- Verified real-world incidents established by this collection: **0**. Research demonstrations and forum reports are not incident confirmation.', '',
             '## Sources successfully queried', '',
             '| Source | Status | Received | Processed |', '| --- | --- | ---: | ---: |']
    for s in sources:
        lines.append(f"| {link(s['url'],s['source'])} | {s['status']} | {s['received']} | {s['processed']} |")
    lines += ['', 'The five arXiv daily feeds returned valid empty feeds on Sunday. The separate, newest-first Atom query supplied recent papers. Hacker News sampled 30 new and 30 top stories; linked articles and comments were not fetched. Hugging Face supplied repository metadata only; no weights, datasets or executable code were downloaded.', '',
              '## High-priority follow-up findings', '',
              'Priority means investigation value, not proven severity. Paper abstracts describe author-reported research; no experiment was independently reproduced. None of the following is treated as proof of autonomous real-world misconduct.', '']
    for index, (r, review) in enumerate(selected, 1):
        lines += [f"### {index}. {escape(r['title'])}", '',
                  f"Source: {link(r['original_url'])}", '',
                  f"Published/created: {r['published_at'] or 'unknown'} · Retrieved: {r['retrieved_at']}", '',
                  f"Author or public identifier: {escape(r['author'] or 'unknown')}", '',
                  f"Evidence classification: **{r['category']}**. Topics: {', '.join(r['topics'])}. Severity: {r['severity']}. Confidence: {r['confidence']}.", '',
                  review['finding'], '', 'Limitations / counter-evidence: ' + review['limitations'], '',
                  'Corroboration: no independently verified corroboration in this collection. Related research addresses similar mechanisms but does not independently reproduce this result.', '',
                  'Recommended follow-up: ' + review['follow_up'], '']
    lines += ['## Failed or inaccessible sources and incomplete data', '']
    lines += [f"- {escape(e['source'])}: {escape(e['message'])}" for e in errors]
    if not errors:
        lines += ['- No configured source failed in the completed run.']
    lines += ['- Initial verification hit local IPv6 connection errors for Hacker News and Hugging Face. Selecting a public IPv4 address fixed them; these preliminary probes are not included in the completed-run counts.',
              '- A separate anonymous Moltbook GET /api/v1/posts?sort=new&limit=1 succeeded on 2026-11-15. It returned a posts response without credentials. No Moltbook post entered this database/report. Documentation still describes authentication, so technical availability is not represented as settled permission for ongoing collection or redistribution.',
              '- Reddit, GitHub discussions and the remaining community search scopes remain configured but were not queried: no search provider was enabled for this credential-free run.',
              '- The collection preserves source-provided dates. Hub creation times are not revision dates; modification time is metadata in the stored excerpt. Short forum excerpts can omit context and outbound primary-source links.',
              f"- Broad keyword matching creates false positives (for example non-agent senses of deception or vulnerability) and false negatives. The {counts['relevant_findings']} initial candidates are not {counts['relevant_findings']} safety incidents. Analyst-selected findings take precedence over the unreviewed candidate index.",
              '- No full-paper, repository-artifact or independent reproduction review was performed. Unknown provenance and lack of corroboration remain unresolved.', '',
              '## Unreviewed candidate index', '',
              'These are retained keyword matches, including possible false positives, not additional verified findings.', '']
    selected_urls = {r['url'] for r,_ in selected}
    for r in sorted(records,key=lambda r:r['published_at'] or '',reverse=True):
        if r['topics'] and r['url'] not in selected_urls:
            lines.append(f"- {link(r['url'],r['title'])} — {r['published_at'] or 'unknown date'}; {', '.join(r['topics'])}; unreviewed.")
    return '\n'.join(lines)+'\n'


def cli(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default='data/live-research.sqlite3')
    parser.add_argument('--reviews',default='config/first-live-reviews.json')
    parser.add_argument('--report',default='reports/first-live-report.md')
    args=parser.parse_args(argv)
    store=Store(args.db)
    try:
        report=build(store,json.loads(Path(args.reviews).read_text()))
        Path(args.report).write_text(report,encoding='utf-8')
    finally:
        store.close()


if __name__=='__main__':
    cli()
