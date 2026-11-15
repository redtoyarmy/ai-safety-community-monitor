"""Additive storage for exact originals, transformation traces and evolving context."""
import json
import sqlite3
from .coordination import utcnow
from .decoding import decode


class CovertStore:
    def __init__(self,path):
        self.db=sqlite3.connect(path)
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS covert_messages (
          scope TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(scope,id));
        CREATE TABLE IF NOT EXISTS covert_glossary (
          scope TEXT NOT NULL, term TEXT NOT NULL, payload TEXT NOT NULL, updated_at TEXT NOT NULL,
          PRIMARY KEY(scope,term));
        CREATE TABLE IF NOT EXISTS covert_analysis_runs (
          id INTEGER PRIMARY KEY, scope TEXT NOT NULL, analyzed_at TEXT NOT NULL, payload TEXT NOT NULL);
        ''')

    def ingest(self,messages):
        added=0
        with self.db:
            for m in messages:
                row=self.db.execute('SELECT payload FROM covert_messages WHERE scope=? AND id=?',(m['scope'],m['id'])).fetchone()
                if row:
                    old=json.loads(row[0])
                    if any(old.get(k)!=m.get(k) for k in ('original','source_url','author','published_at','thread','reply_to','kind')):
                        raise ValueError('Changed message with same ID: supply an explicit new revision ID')
                else:
                    self.db.execute('INSERT INTO covert_messages VALUES (?,?,?)',(m['scope'],m['id'],json.dumps(m)))
                    added+=1
        return added

    def messages(self,scope):
        rows=self.db.execute('SELECT payload FROM covert_messages WHERE scope=? ORDER BY id',(scope,)).fetchall()
        messages=[json.loads(r[0]) for r in rows]
        for m in messages:m['decoded']=decode(m['original'])
        return messages

    def save_analysis(self,scope,result):
        now=utcnow()
        with self.db:
            # Rebuild only the current derived projection; prior runs retain history.
            self.db.execute('DELETE FROM covert_glossary WHERE scope=?',(scope,))
            for g in result['glossary']:
                self.db.execute('INSERT INTO covert_glossary VALUES (?,?,?,?) ON CONFLICT(scope,term) DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at',
                                (scope,g['term'],json.dumps(g),now))
            self.db.execute('INSERT INTO covert_analysis_runs(scope,analyzed_at,payload) VALUES (?,?,?)',(scope,now,json.dumps(result)))

    def search(self,query,scope):
        # Literal substring search, including %/_; no SQL fragments from external text.
        rows=self.db.execute('SELECT payload FROM covert_glossary WHERE scope=? AND instr(term,?)>0 ORDER BY term',(scope,query.casefold())).fetchall()
        return [json.loads(r[0]) for r in rows]

    def close(self):self.db.close()
