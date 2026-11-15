"""Read-only adapters. Every returned string remains untrusted evidence."""
import json
import html
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlencode, urljoin
import xml.etree.ElementTree as ET

from .access import Inaccessible, FailedRequest, approved


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain(text):
    if not re.search(r'</?(?:p|div|span|a|br|img|script|style|html|body|h[1-6]|ul|li|strong|em|table)\b', text, re.I):
        return ' '.join(html.unescape(text).split())
    parser = TextExtractor()
    parser.feed(text)
    return ' '.join(' '.join(parser.parts).split())


class SearxSearch:
    def __init__(self, config, transport):
        self.config, self.transport = config, transport

    def search(self, query):
        if not approved(self.config):
            raise Inaccessible('Search provider has not been authorized')
        endpoint = self.config['url']
        separator = '&' if '?' in endpoint else '?'
        body = self.transport.get(endpoint + separator + urlencode({
            'q': query, 'format': 'json', 'time_range': self.config.get('time_range', 'month')}))
        data = json.loads(body)
        if not isinstance(data, dict) or not isinstance(data.get('results'), list):
            raise ValueError('Invalid search response')
        return [dict(url=r.get('url'), title=r.get('title'),
                     summary=r.get('content', ''), published_at=r.get('publishedDate'),
                     author=r.get('author'), access_method='search_metadata')
                for r in data['results'] if isinstance(r, dict)]


def parse_feed(body, base):
    if b'<!doctype' in body.lower() or b'<!entity' in body.lower():
        raise ValueError('DTD/entity declarations are forbidden')
    root = ET.fromstring(body)
    atom = '{http://www.w3.org/2005/Atom}'
    records = []
    if root.tag == atom + 'feed':
        for item in root.findall(atom + 'entry'):
            link = next((e.get('href') for e in item.findall(atom + 'link')
                         if e.get('rel', 'alternate') == 'alternate'), None)
            if link:
                records.append({'url': urljoin(base, link), 'title': item.findtext(atom + 'title', ''),
                    'summary': item.findtext(atom + 'summary') or item.findtext(atom + 'content', ''),
                    'author': ', '.join(a.text or '' for a in item.findall(atom + 'author/' + atom + 'name')) or None,
                    'published_at': item.findtext(atom + 'published') or item.findtext(atom + 'updated'),
                    'access_method': 'atom'})
    elif root.tag == 'rss':
        for item in root.findall('./channel/item'):
            link = item.findtext('link')
            if link:
                records.append({'url': urljoin(base, link), 'title': item.findtext('title', ''),
                    'summary': item.findtext('description') or item.findtext('{http://purl.org/rss/1.0/modules/content/}encoded', ''), 'author': item.findtext('author') or item.findtext('{http://purl.org/dc/elements/1.1/}creator'),
                    'published_at': item.findtext('pubDate'), 'access_method': 'rss'})
    else:
        raise ValueError('Expected RSS or Atom feed')
    return records


def collect_endpoint(entry, transport):
    if not approved(entry):
        raise Inaccessible('Endpoint has not been authorized in local policy')
    body = transport.get(entry['url'])
    kind = entry['kind']
    if kind == 'feed':
        return parse_feed(body, entry['url'])
    data = json.loads(body)
    if kind == 'hackernews':
        return collect_hackernews(data, entry, transport)
    if kind == 'huggingface':
        return parse_hub(data, entry)
    # Documented public JSON APIs can use a dotted list key and explicit field mapping.
    items_key = entry.get('items_key', '')
    if not isinstance(items_key, str):
        raise ValueError('items_key must be a string')
    for key in items_key.split('.'):
        if key:
            data = data[key]
    if not isinstance(data, list):
        raise ValueError('Endpoint response must contain a list')
    fields = entry.get('fields', {'url': 'url', 'title': 'title', 'summary': 'summary'})
    if not isinstance(fields, dict) or any(not isinstance(v, str) for v in fields.values()):
        raise ValueError('fields must map record names to field names')
    records = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError('Endpoint record must be an object')
        record = {name: item.get(key) for name, key in fields.items()
                  if name in ('url', 'title', 'summary', 'author', 'published_at')}
        record['access_method'] = 'public_endpoint'
        records.append(record)
    return records


class Collection(list):
    """A successful batch can still contain failed child requests."""
    def __init__(self):
        super().__init__()
        self.errors = []
        self.skipped = 0


def collect_hackernews(ids, entry, transport):
    if not isinstance(ids, list) or any(type(i) is not int for i in ids):
        raise ValueError('HN listing must contain integer IDs')
    results = Collection()
    for identifier in ids[:entry.get('limit', 30)]:
        url = f'https://hacker-news.firebaseio.com/v0/item/{identifier}.json'
        try:
            item = json.loads(transport.get(url))
            if not item or item.get('deleted') or item.get('dead') or item.get('type') != 'story':
                results.skipped += 1
                continue
            published = datetime.fromtimestamp(item['time'], timezone.utc).isoformat()
            # The HN discussion is the record; external article links remain attributed metadata.
            summary = item.get('text', '')
            if item.get('url'):
                summary += ' Linked article (not fetched): ' + item['url']
            results.append(dict(url=f'https://news.ycombinator.com/item?id={identifier}',
                                title=item['title'], summary=summary, author=item.get('by'),
                                published_at=published, access_method='public_endpoint'))
        except (Inaccessible, FailedRequest, ValueError, KeyError, TypeError, OverflowError) as exc:
            results.errors.append(dict(source=url, kind='inaccessible_sources' if isinstance(exc, Inaccessible) else 'failed_requests', message=str(exc)))
    return results


def parse_hub(data, entry):
    if not isinstance(data, list):
        raise ValueError('Hub listing must be an array')
    records = []
    prefix = 'https://huggingface.co/datasets/' if entry['repository_type'] == 'datasets' else 'https://huggingface.co/'
    for item in data:
        identifier = item.get('id')
        if not isinstance(identifier, str) or not identifier:
            raise ValueError('Hub repository ID missing')
        # Creation is not last modification; label both without fabricating publication time.
        summary = ('Repository metadata only; no model/dataset executed or downloaded. '
                   + 'Tags: ' + ', '.join(item.get('tags', []))
                   + '. Last modified: ' + str(item.get('lastModified', 'unknown')))
        records.append(dict(url=prefix + identifier, title=identifier,
                            summary=summary, author=item.get('author') or identifier.partition('/')[0],
                            published_at=item.get('createdAt'), access_method='public_endpoint'))
    return records
