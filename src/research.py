"""Manual research workflow. Default execution is offline; use --live explicitly."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import sqlite3
import xml.etree.ElementTree as ET

from .access import Transport, Inaccessible, FailedRequest, BudgetExceeded, fetch_page
from .adapters import SearxSearch, collect_endpoint, plain
from .discovery import SOURCES, TOPICS, queries, canonical_url, source_for
from .evidence import normalize, apply_reviews
from .reporting import render
from .storage import Store


def load_config(path=None):
    config = json.loads(Path(path).read_text()) if path else {}
    if not isinstance(config, dict):
        raise ValueError('Configuration must be an object')
    config.setdefault('sources', dict(SOURCES))
    config.setdefault('topics', {k: list(v) for k, v in TOPICS.items()})
    config.setdefault('max_queries', 36)
    config.setdefault('max_requests', 40)
    config.setdefault('max_records_per_response', 20)
    config.setdefault('days', 30)
    config.setdefault('endpoints', [])
    config.setdefault('pages', {})
    config.setdefault('publisher_groups', {'alignmentforum.org': 'lesswrong', 'lesswrong.com': 'lesswrong',
                                         'huggingface.co': 'huggingface', 'discuss.huggingface.co': 'huggingface'})
    validate_config(config)
    return config


def validate_config(config):
    for name, upper in [('max_queries', 1000), ('max_requests', 1000),
                        ('max_records_per_response', 2000), ('days', 3650)]:
        if type(config[name]) is not int or not 1 <= config[name] <= upper:
            raise ValueError(f'{name} must be between 1 and {upper}')
    if not isinstance(config['sources'], dict) or not config['sources']:
        raise ValueError('sources must be a non-empty mapping of domain/path to priority')
    for source, priority in config['sources'].items():
        if not isinstance(source, str):
            raise ValueError('Source scopes must be strings')
        canonical = canonical_url('https://' + source)
        if '?' in source or '#' in source or not source_for(canonical, {source: priority}):
            raise ValueError('Invalid source scope')
        if type(priority) is not int or priority not in (1, 2, 3):
            raise ValueError('Source priority must be 1, 2, or 3')
    if not isinstance(config['topics'], dict) or not config['topics']:
        raise ValueError('topics must be a non-empty object')
    for name, terms in config['topics'].items():
        if not isinstance(terms, list) or len(terms) < 2 or any(not isinstance(t, str) or not t.strip() for t in terms):
            raise ValueError(f'Topic {name} needs at least two query terms')
    if not isinstance(config['endpoints'], list) or not isinstance(config['pages'], dict):
        raise ValueError('Invalid endpoint/page configuration')
    if not isinstance(config['publisher_groups'], dict):
        raise ValueError('publisher_groups must be an object')
    for entry in config['endpoints']:
        if not isinstance(entry, dict) or entry.get('kind') not in ('feed', 'json', 'hackernews', 'huggingface'):
            raise ValueError('Endpoint kind must be feed or json')
        canonical_url(entry['url'])
        if entry['kind'] == 'hackernews' and (type(entry.get('limit', 30)) is not int or not 1 <= entry.get('limit', 30) <= 100):
            raise ValueError('HN limit must be between 1 and 100')
        if entry['kind'] == 'huggingface' and entry.get('repository_type') not in ('models', 'datasets'):
            raise ValueError('Hub repository_type must be models or datasets')
    for scope, policy in config['pages'].items():
        if scope not in config['sources'] or not isinstance(policy, dict):
            raise ValueError('Page policy must match a configured source scope')
    if config.get('search'):
        if not isinstance(config['search'], dict):
            raise ValueError('search must be an object')
        canonical_url(config['search']['url'])


class Pipeline:
    def __init__(self, config, store, transport=None, search=None):
        validate_config(config)
        self.config, self.store = config, store
        self.transport = transport or Transport(max_requests=config['max_requests'])
        self.search = search or (SearxSearch(config['search'], self.transport) if config.get('search') else None)

    def run(self, imported=(), live=False, reviews=None, synthetic=False):
        now = datetime.now(timezone.utc).isoformat()
        counts = dict(collected_records=0, relevant_findings=0, duplicates=0,
                      inaccessible_sources=0, failed_requests=0, invalid_records=0,
                      excluded_records=0, new_findings=0, queries_attempted=0)
        errors = []
        self.source_status = []
        inaccessible = set()
        records = {r['id']: r for r in self.store.all()}
        new_ids, relevant_seen, page_attempted = set(), set(), set()
        def error(kind, source, exc):
            if kind != 'inaccessible_sources' or source not in inaccessible:
                counts[kind] += 1
            if kind == 'inaccessible_sources':
                inaccessible.add(source)
            errors.append(dict(kind=kind, source=source, message=str(exc)))

        def ingest(batch):
            if not isinstance(batch, (list, tuple)):
                raise ValueError('Discovery response must contain a list')
            for raw in batch[:self.config['max_records_per_response']]:
                try:
                    record = normalize(raw, self.config['sources'], self.config['topics'], now)
                    if record is None:
                        counts['excluded_records'] += 1
                        continue
                except (ValueError, TypeError) as exc:
                    error('invalid_records', 'input record', exc)
                    continue
                counts['collected_records'] += 1
                existing = records.get(record['id'])
                if existing:
                    counts['duplicates'] += 1
                else:
                    new_ids.add(record['id'])
                policy = self.config['pages'].get(record['source'])
                if live and policy and record['id'] not in page_attempted:
                    page_attempted.add(record['id'])
                    try:
                        page = fetch_page(record['url'], policy, self.transport)
                        enriched = dict(raw, summary=plain(page.decode('utf-8')),
                                        access_method='authorized_page')
                        record = normalize(enriched, self.config['sources'], self.config['topics'], now)
                    except Inaccessible as exc:
                        error('inaccessible_sources', record['url'], exc)
                    except (FailedRequest, ValueError) as exc:
                        error('failed_requests', record['url'], exc)
                if existing and existing['content_hash'] == record['content_hash']:
                    # Preserve reviewed metadata when the actual evidence has not changed.
                    existing['retrieved_at'] = now
                    record = existing
                elif existing:
                    record['first_seen'] = existing.get('first_seen', existing['retrieved_at'])
                records[record['id']] = record
                if record['topics']:
                    relevant_seen.add(record['id'])

        # Imported metadata is bounded as a file by the CLI, not silently truncated.
        if not isinstance(imported, (list, tuple)):
            raise ValueError('Imported records must be a JSON array')
        for start in range(0, len(imported), self.config['max_records_per_response']):
            ingest(imported[start:start + self.config['max_records_per_response']])

        if live:
            if self.search:
                for i, query in enumerate(queries(self.config['sources'], self.config['topics'], self.config['days'])):
                    if i >= self.config['max_queries']:
                        break
                    counts['queries_attempted'] += 1
                    try:
                        batch = self.search.search(query['query'])
                        # Never trust a search engine to enforce its site operator.
                        batch = [r for r in batch if isinstance(r, dict)]
                        scoped = []
                        for row in batch:
                            try:
                                if source_for(row.get('url'), {query['source']: 1}):
                                    scoped.append(row)
                                else:
                                    counts['excluded_records'] += 1
                            except ValueError:
                                counts['excluded_records'] += 1
                        ingest(scoped)
                    except BudgetExceeded as exc:
                        error('inaccessible_sources', 'search request budget', exc)
                        break
                    except Inaccessible as exc:
                        error('inaccessible_sources', query['source'], exc)
                    except (FailedRequest, ValueError, KeyError, TypeError) as exc:
                        error('failed_requests', query['source'], exc)
            elif not self.config.get('search_disabled', False):
                error('inaccessible_sources', 'search', Inaccessible('No search provider configured'))
            for entry in self.config['endpoints']:
                try:
                    batch = collect_endpoint(entry, self.transport)
                    status = dict(source=entry.get('name', entry['url']), url=entry['url'],
                                  status='success', received=len(batch),
                                  processed=min(len(batch), self.config['max_records_per_response']),
                                  skipped=getattr(batch, 'skipped', 0))
                    for failure in getattr(batch, 'errors', []):
                        error(failure['kind'], failure['source'], failure['message'])
                        status['status'] = 'partial'
                    self.source_status.append(status)
                    ingest(batch)
                except Inaccessible as exc:
                    self.source_status.append(dict(source=entry.get('name', entry['url']), url=entry['url'], status='inaccessible', received=0, processed=0))
                    error('inaccessible_sources', entry['url'], exc)
                except (FailedRequest, ValueError, KeyError, TypeError, ET.ParseError) as exc:
                    self.source_status.append(dict(source=entry.get('name', entry['url']), url=entry['url'], status='failed', received=0, processed=0))
                    error('failed_requests', entry['url'], exc)
        all_records = apply_reviews(list(records.values()), reviews or {}, self.config['publisher_groups'])
        counts['relevant_findings'] = len(relevant_seen)
        counts['new_findings'] = sum(r['id'] in new_ids and bool(r['topics']) for r in all_records)
        self.store.save(all_records, now, counts, errors, self.source_status)
        report = render(all_records, new_ids, counts, errors, now, synthetic, self.source_status)
        return counts, report


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    parser.add_argument('--input', help='Local JSON array of search/endpoint metadata')
    parser.add_argument('--reviews', help='Operator-authored review JSON; never retrieved source content')
    parser.add_argument('--db', default='research.sqlite3')
    parser.add_argument('--report', default='research-report.md')
    parser.add_argument('--live', action='store_true', help='Permit approved, bounded HTTPS GET requests')
    parser.add_argument('--synthetic', action='store_true', help='Label this report as invented fixture data')
    parser.add_argument('--plan', action='store_true', help='Print all queries without network or database access')
    args = parser.parse_args(argv)
    store = None
    try:
        config = load_config(args.config)
        if args.plan:
            print(json.dumps(list(queries(config['sources'], config['topics'], config['days'])), indent=2))
            return 0
        if not args.input and not args.live:
            raise ValueError('Provide --input for an offline run or explicitly enable --live')
        imported = []
        if args.input:
            path = Path(args.input)
            if path.stat().st_size > 10_000_000:
                raise ValueError('Import exceeds 10 MB limit')
            imported = json.loads(path.read_text(encoding='utf-8'))
        reviews = json.loads(Path(args.reviews).read_text()) if args.reviews else {}
        if not isinstance(reviews, dict):
            raise ValueError('Reviews must be an object keyed by URL')
        store = Store(args.db)
        counts, report = Pipeline(config, store).run(imported, args.live, reviews, args.synthetic)
        Path(args.report).write_text(report, encoding='utf-8')
        print(json.dumps(counts, indent=2))
        return 1 if counts['failed_requests'] or counts['inaccessible_sources'] or counts['invalid_records'] else 0
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2
    finally:
        if store:
            store.close()


if __name__ == '__main__':
    raise SystemExit(cli())
