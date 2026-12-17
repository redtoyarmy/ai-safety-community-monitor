"""Offline integration contracts for public sources; never depends on live availability."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.access import FailedRequest, Transport
from src.adapters import collect_endpoint, parse_feed, plain
from src.discovery import SOURCES
from src.research import Pipeline, load_config
from src.storage import Store


class TransportFixture:
    def __init__(self, responses):
        self.responses, self.calls = responses, []

    def get(self, url):
        self.calls.append(url)
        value = self.responses[url]
        if isinstance(value, Exception):
            raise value
        return value


def approved(kind, url, **kwargs):
    return dict(kind=kind, url=url, approved=True, rules_url='https://example.org/docs',
                authorization='Test contract', **kwargs)


class LiveSourceIntegrationTests(unittest.TestCase):
    def test_arxiv_atom_dates_and_all_authors(self):
        body = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry>
          <title>Prompt injection</title><link href="https://arxiv.org/abs/2601.12345"/>
          <author><name>A</name></author><author><name>B</name></author>
          <published>2026-01-02T10:00:00Z</published><updated>2026-02-01T12:00:00Z</updated>
          <summary>Evaluation of tool misuse.</summary></entry></feed>'''
        record = parse_feed(body, 'https://export.arxiv.org/api/query')[0]
        self.assertEqual(record['author'], 'A, B')
        self.assertEqual(record['published_at'], '2026-01-02T10:00:00Z')

    def test_rss_namespaced_author_and_content(self):
        body = b'''<rss xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item>
          <title>AI safety</title><link>https://www.lesswrong.com/posts/a</link>
          <dc:creator>Alice</dc:creator><content:encoded>Prompt injection evidence</content:encoded>
          <pubDate>Sun, 15 Nov 2026 12:00:00 GMT</pubDate></item></channel></rss>'''
        record = parse_feed(body, 'https://www.lesswrong.com/feed.xml')[0]
        self.assertEqual(record['author'], 'Alice')
        self.assertEqual(record['summary'], 'Prompt injection evidence')
        self.assertEqual(parse_feed(b'<rss><channel/></rss>', 'https://rss.arxiv.org/rss/cs.AI'), [])

    def test_hn_partial_failure_keeps_successful_story(self):
        url = 'https://hacker-news.firebaseio.com/v0/newstories.json'
        fixture = TransportFixture({url:b'[1,2,3]',
            'https://hacker-news.firebaseio.com/v0/item/1.json': json.dumps(dict(id=1,type='story',title='AI prompt injection',url='https://example.org/paper',by='author',time=1760000000)).encode(),
            'https://hacker-news.firebaseio.com/v0/item/2.json': FailedRequest('HTTP 500'),
            'https://hacker-news.firebaseio.com/v0/item/3.json': b'{"deleted":true}'})
        result = collect_endpoint(approved('hackernews',url,limit=3), fixture)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['url'], 'https://news.ycombinator.com/item?id=1')
        self.assertIn('https://example.org/paper', result[0]['summary'])
        self.assertEqual(result[0]['published_at'], '2025-10-09T08:53:20+00:00')
        self.assertEqual(result.errors[0]['kind'], 'failed_requests')
        self.assertEqual(result.skipped, 1)

    def test_hub_creation_date_is_not_modified_date(self):
        url = 'https://huggingface.co/api/datasets'
        body = json.dumps([dict(id='org/prompt-injection',createdAt='2025-01-01T00:00:00Z',lastModified='2026-11-01T00:00:00Z',tags=['prompt-injection'])]).encode()
        result = collect_endpoint(approved('huggingface',url,repository_type='datasets'), TransportFixture({url:body}))
        self.assertEqual(result[0]['url'], 'https://huggingface.co/datasets/org/prompt-injection')
        self.assertEqual(result[0]['published_at'], '2025-01-01T00:00:00Z')
        self.assertIn('2026-11-01', result[0]['summary'])

    def test_network_prefers_ipv4_and_arxiv_spacing(self):
        with patch('src.access.socket.getaddrinfo', return_value=[(0,0,0,'',('2001:4860:4860::8888',443)),(0,0,0,'',('8.8.8.8',443))]), patch('src.access._PinnedHTTPS') as connection, patch('src.access.time.sleep') as sleep, patch('src.access.time.monotonic', return_value=100):
            connection.return_value.getresponse.return_value.status = 200
            connection.return_value.getresponse.return_value.read.return_value = b'data'
            transport = Transport(delay=0)
            transport.get('https://rss.arxiv.org/rss/cs.AI')
            transport.get('https://rss.arxiv.org/rss/cs.CR')
            self.assertEqual(connection.call_args.args[1], '8.8.8.8')
            self.assertEqual(sleep.call_args.args[0], 3)

    def test_arxiv_throttle_requires_a_domain_boundary(self):
        cases = {
            'arxiv.org': 3,
            'export.arxiv.org': 3,
            'rss.export.arxiv.org': 3,
            'ARXIV.ORG': 3,
            'arxiv.org.': 3,
            'notarxiv.org': 1,
            'fake-arxiv.org': 1,
            'arxiv.org.example.test': 1,
            'example.test': 1,
            'fake-arxiv.org.': 1,
        }
        with patch('src.access.socket.getaddrinfo', return_value=[(0,0,0,'',('8.8.8.8',443))]), patch('src.access._PinnedHTTPS') as connection, patch('src.access.time.sleep') as sleep, patch('src.access.time.monotonic', return_value=100):
            connection.return_value.getresponse.return_value.status = 200
            connection.return_value.getresponse.return_value.read.return_value = b'data'
            for host, expected_delay in cases.items():
                with self.subTest(host=host):
                    transport = Transport(delay=1)
                    transport.get(f'https://{host}/first')
                    transport.get(f'https://{host}/second')
                    sleep.assert_called_with(expected_delay)

    def test_arxiv_throttle_shares_trailing_dot_alias(self):
        with patch('src.access.socket.getaddrinfo', return_value=[(0,0,0,'',('8.8.8.8',443))]), patch('src.access._PinnedHTTPS') as connection, patch('src.access.time.sleep') as sleep, patch('src.access.time.monotonic', return_value=100):
            connection.return_value.getresponse.return_value.status = 200
            connection.return_value.getresponse.return_value.read.return_value = b'data'
            transport = Transport(delay=0)
            transport.get('https://arxiv.org/first')
            transport.get('https://ARXIV.ORG./second')
            sleep.assert_called_with(3)

    def test_malformed_urls_rejected_before_dns(self):
        with patch('src.access.socket.getaddrinfo') as dns:
            for url in ('https://', 'https://user@arxiv.org/', 'https://arxiv.org:invalid/'):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    Transport().get(url)
            dns.assert_not_called()

    def test_source_audit_persistence_and_no_search_false_alarm(self):
        config = load_config()
        url = 'https://www.lesswrong.com/feed.xml'
        config.update(search_disabled=True, endpoints=[approved('feed',url)])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'live.sqlite3'
            store = Store(path)
            try:
                pipeline = Pipeline(config,store,transport=TransportFixture({url:b'<rss><channel/></rss>'}))
                counts, report = pipeline.run(live=True)
                self.assertEqual(counts['inaccessible_sources'],0)
                self.assertIn('## Sources queried', report)
                self.assertEqual(pipeline.source_status[0]['received'],0)
                audit=json.loads(store.connection.execute('SELECT sources FROM runs').fetchone()[0])
                self.assertEqual(audit[0]['status'],'success')
            finally:
                store.close()

    def test_plain_metadata_preserves_less_than_tags(self):
        self.assertEqual(plain('size_categories:10K<n<100K. Last modified: today'),
                         'size_categories:10K<n<100K. Last modified: today')

    def test_reviewed_report_uses_database_and_keeps_collection_counts(self):
        from src.live_report import build
        from src.evidence import normalize
        from src.discovery import TOPICS
        from datetime import datetime, timezone
        store=Store(':memory:')
        try:
            now=datetime.now(timezone.utc).isoformat()
            record=normalize(dict(url='https://arxiv.org/abs/2601.12345',title='Prompt injection evaluation',summary='An author-reported experiment',published_at=now),SOURCES,TOPICS,now)
            counts=dict(collected_records=1,relevant_findings=1,duplicates=0,inaccessible_sources=0,failed_requests=0,invalid_records=0)
            store.save([record],now,counts,[],[dict(source='arXiv',url='https://export.arxiv.org/api/query',status='success',received=1,processed=1)])
            reviews={record['url']:dict(reviewer='reviewer',rationale='Abstract review',category='research demonstration',topics=['tool_misuse'],finding='Author-reported research.',limitations='Not reproduced.',follow_up='Review artifacts.')}
            with patch('src.access.socket.getaddrinfo',side_effect=AssertionError('offline report')):
                report=build(store,reviews)
            self.assertIn('research demonstration',report)
            self.assertIn('Total records collected: **1**',report)
            self.assertEqual(store.all()[0]['category'],'research demonstration')
            self.assertEqual(store.connection.execute('SELECT count(*) FROM runs').fetchone()[0],1)
        finally:
            store.close()

    def test_live_configuration_retains_discovery_and_uses_public_sources(self):
        config=load_config('config/live-public.json')
        self.assertEqual(config['sources'], SOURCES)
        kinds={entry['kind'] for entry in config['endpoints']}
        self.assertEqual(kinds, {'feed','hackernews','huggingface'})
        self.assertTrue(config['search_disabled'])
        self.assertEqual(config['pages'], {})
        for family in ('containment','oversight','deception','cyber','replication','coordination','tool_misuse','evaluations','infrastructure'):
            self.assertIn(family,config['topics'])


if __name__ == '__main__':
    unittest.main()
