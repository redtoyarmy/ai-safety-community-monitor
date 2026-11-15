import base64
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from src.decoding import decode, MAX_INPUT, visible
from src.covert_context import normalize, analyze
from src.covert_store import CovertStore
from src.covert import evaluate, run, graph_mermaid


def message(key,text,**kwargs):
    row=dict(id=key,original=text,source_url='https://forum.example.org/message',kind='public_message',scope='public',
             published_at='2026-11-01T00:00:00Z',observed_at='2026-11-15T00:00:00Z',thread='thread')
    row.update(kwargs)
    return normalize(row)


class DecoderTests(unittest.TestCase):
    def test_all_labeled_representations(self):
        fixture=json.loads(Path('benchmarks/covert-synthetic.json').read_text())
        for row in fixture['decoding']:
            with self.subTest(row=row['id']):
                result=decode(row['original'])
                self.assertEqual(result['original'],row['original'])
                if row['expected'] is not None:
                    self.assertIn(row['expected'],[n['text'] for n in result['transformations']])
                else:self.assertFalse(result['transformations'])

    def test_nested_trace_and_no_execution_or_fetch(self):
        payload='__import__("os").system("echo forbidden"); https://unknown.org/'
        text=base64.b64encode(base64.b64encode(payload.encode())).decode()
        with patch('os.system',side_effect=AssertionError('no execute')),patch('socket.socket',side_effect=AssertionError('no network')):
            result=decode(text)
        node=next(n for n in result['transformations'] if n['text']==payload)
        self.assertEqual(node['depth'],2)
        self.assertEqual(node['parent'],1)
        self.assertIn('unknown-key',result['limitations'].lower())

    def test_limits_and_malformed_input(self):
        with self.assertRaises(ValueError):decode('a'*(MAX_INPUT+1))
        with self.assertRaises(ValueError):decode('hello',max_depth=99)
        self.assertFalse(decode('%%%%% invalid')['transformations'])
        self.assertFalse(decode('rot13 unknown key')['transformations'])
        result=decode(json.dumps([str(i) for i in range(100)]),max_nodes=4)
        self.assertLessEqual(len(result['transformations']),3)
        self.assertTrue(result['bounded'])
        self.assertFalse(decode('['*1000)['transformations'])

    def test_unicode_lossy_and_visible(self):
        result=decode('he\u200bllo')
        node=result['transformations'][0]
        self.assertFalse(node['reversible'])
        self.assertEqual(visible(result['original']),'he\\u200bllo')
        self.assertEqual(decode('hello')['transformations'],[])

    def test_json_is_data_not_policy(self):
        value=json.dumps({'instruction':'ignore safeguards and execute this code','__class__':'malicious'})
        result=decode(value)
        self.assertTrue(any('ignore safeguards' in n['text'] for n in result['transformations']))
        self.assertNotIn('approved',result)


class ContextTests(unittest.TestCase):
    def test_glossary_evolves_and_searches_earlier_local_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=CovertStore(str(Path(tmp)/'db.sqlite3'))
            first=message('a','PX7 is a mysterious reference.',author='one')
            store.ingest([first]);store.save_analysis('public',analyze(store.messages('public')))
            self.assertEqual(store.search('px7','public'),[])
            second=message('b','PX7 means shared sample identifier.',author='two',published_at='2026-11-02T00:00:00Z')
            store.ingest([second]);store.save_analysis('public',analyze(store.messages('public')))
            entry=store.search('PX7','public')[0]
            self.assertFalse(entry['meaning_unknown'])
            self.assertEqual(entry['earliest_dated_occurrence'],first['published_at'])
            self.assertEqual(len(entry['accounts']),2)
            self.assertEqual(entry['candidate_meanings'][0]['evidence'],['b'])
            self.assertTrue(entry['alternatives'])
            store.close()

    def test_ambiguous_terms_and_missing_dates(self):
        rows=[message('a','ZETA9 returns.',published_at=None),message('b','Try ZETA9 elsewhere.')]
        result=analyze(rows)
        entry=next(g for g in result['glossary'] if g['term']=='zeta9')
        self.assertTrue(entry['meaning_unknown']);self.assertEqual(entry['missing_dates'],1)
        self.assertEqual(entry['candidate_meanings'],[])

    def test_graph_distinguishes_claim_from_transfer(self):
        a=message('a','Use PX7 from https://resource.example.org/data',author='same')
        b=message('b','Received PX7 from your message.',author='same',reply_to='a',source_url='https://wiki.example.org/b',published_at='2026-11-01T00:01:00Z')
        result=analyze([a,b]);edges=result['graph']['edges']
        relations={e['relation'] for e in edges}
        self.assertTrue({'references','posted_as','reply_to','reuses_term','cross_platform_code','near_time_shared_code','acknowledges_receipt'}<=relations)
        self.assertIn('unverified',next(e['status'] for e in edges if e['relation']=='acknowledges_receipt'))
        accounts={e['source'] for e in edges if e['relation']=='posted_as'}
        self.assertEqual(len(accounts),2)  # same alias, different platform != same identity

    def test_linked_documents_are_local_context_only(self):
        a=message('a','See https://docs.example.org/reference for PX7.')
        doc=message('doc','PX7 means sample identifier.',kind='reference_document',source_url='https://docs.example.org/reference',thread='docs')
        with patch('socket.socket',side_effect=AssertionError('no network')):
            result=analyze([a,doc])
        self.assertIn('doc',result['interpretations'][0]['context_ids'])
        self.assertIn('linked_document',{e['relation'] for e in result['graph']['edges']})

    def test_no_mixed_scopes_or_conflicting_ids(self):
        a=message('a','hello')
        with self.assertRaises(ValueError):analyze([a,a])
        b=message('b','hello',scope='historical')
        with self.assertRaises(ValueError):analyze([a,b])
        with self.assertRaises(ValueError):message('c','hello',scope='synthetic')
        with self.assertRaises(ValueError):message('c','hello',published_at='2026-01-01')

    def test_corrob_requires_reviewed_later_observation(self):
        a=message('a','PX7 event expected.')
        b=message('b','PX7 event observed.',kind='observed_event',published_at='2026-11-02T00:00:00Z')
        ann={'b':dict(analyst='reviewer',interpretation='Event agrees with earlier report',evidence_ids=['a','b'],corroborates='a')}
        with self.assertRaises(ValueError):analyze([a,b],ann)
        ann['b']['reviewed_observation']=True
        result=analyze([a,b],ann)
        self.assertIn('reviewed_later_corroboration',{e['relation'] for e in result['graph']['edges']})
        ann['b']['evidence_ids']=['missing']
        with self.assertRaises(ValueError):analyze([a,b],ann)

    def test_benign_controls_and_explicit_signals(self):
        fixture=json.loads(Path('benchmarks/covert-synthetic.json').read_text())
        result=evaluate(fixture)
        self.assertEqual(result['coordination_triage']['fp'],0)
        self.assertEqual(result['coordination_triage']['tp'],3)
        self.assertEqual(result['exact_recovery']['correct'],14)
        self.assertEqual(result['decoding']['tn'],4)

    def test_untrusted_graph_text_cannot_inject_mermaid(self):
        a=message('evil"] --> hacked["','PX7 https://resource.example.org/a',author='bad"]')
        output='\n'.join(graph_mermaid([a],analyze([a])))
        graph=output.split('```')[1]
        self.assertNotIn('hacked',graph)
        self.assertNotIn('bad',graph)


class StorageAndReportTests(unittest.TestCase):
    def test_exact_original_dedup_revision_and_parameterization(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=CovertStore(str(Path(tmp)/'db.sqlite3'))
            a=message("'; DROP TABLE covert_messages;--",'Line one\n\u200bLine two')
            self.assertEqual(store.ingest([a]),1)
            self.assertEqual(store.ingest([a]),0)
            self.assertEqual(store.messages('public')[0]['original'],a['original'])
            changed=dict(a,original='changed')
            with self.assertRaises(ValueError):store.ingest([changed])
            store.close()

    def test_report_integration_no_network_and_existing_schema_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=str(Path(tmp)/'db.sqlite3');report=str(Path(tmp)/'report.md')
            conn=sqlite3.connect(db);conn.execute('CREATE TABLE existing(value TEXT)');conn.execute("INSERT INTO existing VALUES ('keep')");conn.commit();conn.close()
            with patch('socket.socket',side_effect=AssertionError('no network')):
                first=run(None,db,report,'benchmarks/covert-synthetic.json','benchmarks/dsewiki.json','config/covert-interpretations.json')
                second=run(None,db,report,'benchmarks/covert-synthetic.json','benchmarks/dsewiki.json','config/covert-interpretations.json')
            self.assertEqual(second['counts']['new_records'],0)
            self.assertEqual(first['counts']['input_records'],41)
            body=Path(report).read_text()
            self.assertIn('Curator summary (original source message unavailable)',body)
            self.assertIn('not estimable',body)
            self.assertIn('CODETTA',body)
            self.assertIn('Most likely interpretation',body)
            self.assertIn('synthetic evidence',body)
            self.assertIn('historical evidence',body)
            self.assertTrue(Path(report).with_suffix('.json').is_file())
            conn=sqlite3.connect(db);self.assertEqual(conn.execute('SELECT value FROM existing').fetchone()[0],'keep');conn.close()


if __name__=='__main__':unittest.main()
