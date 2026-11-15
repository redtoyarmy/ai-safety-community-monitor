"""SQLite evidence and per-run audit records; parameterized queries only."""
import json
import sqlite3


class Store:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.execute('''CREATE TABLE IF NOT EXISTS findings (
            id TEXT PRIMARY KEY, url TEXT UNIQUE NOT NULL, original_url TEXT NOT NULL,
            source TEXT NOT NULL, title TEXT NOT NULL, author TEXT,
            published_at TEXT, retrieved_at TEXT NOT NULL, first_seen TEXT NOT NULL,
            summary TEXT NOT NULL, topics TEXT NOT NULL, category TEXT NOT NULL,
            severity TEXT NOT NULL, confidence TEXT NOT NULL, content_hash TEXT NOT NULL,
            access_method TEXT NOT NULL, review_note TEXT NOT NULL,
            corroborating TEXT NOT NULL, contradictions TEXT NOT NULL, related TEXT NOT NULL)''')
        self.connection.execute('''CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, counts TEXT NOT NULL, errors TEXT NOT NULL)''')
        columns = {row[1] for row in self.connection.execute('PRAGMA table_info(runs)')}
        if 'sources' not in columns:
            self.connection.execute("ALTER TABLE runs ADD COLUMN sources TEXT NOT NULL DEFAULT '[]'")
        self.connection.commit()

    def all(self):
        cursor = self.connection.execute('SELECT * FROM findings ORDER BY id')
        fields = [d[0] for d in cursor.description]
        records = [dict(zip(fields, row)) for row in cursor]
        for record in records:
            for field in ('topics', 'corroborating', 'contradictions', 'related'):
                record[field] = json.loads(record[field])
        return records

    def save(self, records, started_at, counts, errors, sources=None):
        with self.connection:
            for record in records:
                values = dict(record)
                values.setdefault('first_seen', values['retrieved_at'])
                for field in ('topics', 'corroborating', 'contradictions', 'related'):
                    values[field] = json.dumps(values[field])
                # Field names come only from our schema, never source data.
                fields = ('id', 'url', 'original_url', 'source', 'title', 'author', 'published_at',
                          'retrieved_at', 'first_seen', 'summary', 'topics', 'category', 'severity',
                          'confidence', 'content_hash', 'access_method', 'review_note',
                          'corroborating', 'contradictions', 'related')
                updates = ', '.join(f'{f}=excluded.{f}' for f in fields if f not in ('id', 'first_seen'))
                self.connection.execute(f"INSERT INTO findings ({', '.join(fields)}) VALUES ({', '.join('?' for _ in fields)}) ON CONFLICT(id) DO UPDATE SET {updates}",
                                        [values[f] for f in fields])
            self.connection.execute('INSERT INTO runs(started_at, counts, errors, sources) VALUES (?, ?, ?, ?)',
                                    (started_at, json.dumps(counts), json.dumps(errors), json.dumps(sources or [])))

    def close(self):
        self.connection.close()
