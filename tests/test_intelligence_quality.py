import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.provenance import chronology,dependency_components
from src.coordination import score
from src.coordination_watch import scan
from src.intelligence_dashboard import reconcile
from src.external_evaluation import evaluate_csv


class IntelligenceQualityTests(unittest.TestCase):
    def test_reconcile_inventory_and_scan_newness(self):
        data=dict(scanned_at='2026-11-15T12:00:00Z',counts={},candidates=[
            dict(domain='new.org',first_seen='2026-11-15T12:00:00Z',change='new'),
            dict(domain='known.org',first_seen='2026-11-14T12:00:00Z',change='new')])
        result=reconcile(data)
        self.assertEqual(result['counts']['new_candidates'],1)
        self.assertEqual(result['candidates'][1]['change'],'rediscovered')
        self.assertEqual(reconcile(result),result)

    def test_shared_investigation_cannot_make_critical(self):
        evidence=[dict(id='a',source_url='https://collusion.wiki/',summary='Other agents share answers on a public wiki and bypass network restrictions.'),
                  dict(id='b',source_url='https://github.com/swarm-ai-research/wiki-agent-swarm-incident/blob/main/README.md',summary='Another retelling of the same investigation.')]
        review=dict(reviewer='reviewer',rationale='Examined claims',evidence_ids=['a','b'],strong_exchange=True,unintended_channel=True,unauthorized=True,actual_circumvention=True,independence_checked=True,corroborating_ids=['a','b'])
        result=score(evidence,review=review)
        self.assertFalse(result['corroborated']);self.assertNotEqual(result['level'],'critical')
        self.assertEqual(result['independent_evidence_components'],1)

    def test_dependency_graph_transitive_and_duplicate_text(self):
        records=[dict(source_url='https://a.org/a',summary='one'),
                 dict(source_url='https://b.org/b',summary='two',derived_from=['https://a.org/a']),
                 dict(source_url='https://c.org/c',summary='three',derived_from=['https://b.org/b'])]
        self.assertEqual(dependency_components(records),1)
        self.assertEqual(dependency_components([dict(source_url='https://a.org',summary='copied'),dict(source_url='https://b.org',summary='copied')]),1)

    def test_new_publication_does_not_make_historical_event_recent(self):
        asof='2026-11-15T12:00:00Z'
        result=chronology(dict(published_at='2026-11-15T10:00:00Z',event_at='2026-06-15T00:00:00Z',scope='historical_reference'),asof)
        self.assertTrue(result['newly_published']);self.assertFalse(result['recent_activity_supported'])
        self.assertEqual(chronology({},asof)['event_recency'],'unknown')
        self.assertEqual(chronology(dict(category='research demonstration'),asof)['evidence_class'],'public_demonstration')
        self.assertEqual(chronology(dict(scope='post_publicity_reference'),asof)['evidence_class'],'post_publicity_reference_possible_imitation')
        self.assertEqual(chronology(dict(event_at='2027-01-01T00:00:00Z'),asof)['event_recency'],'future_or_invalid')

    def test_rediscovery_does_not_increment_first_discovery_count(self):
        doc=dict(source_url='https://research.org/report',title='Reference',text='Agents use a public wiki https://newchannel.org for shared state.',scope='post_publicity_reference')
        with tempfile.TemporaryDirectory() as tmp:
            args=({},str(Path(tmp)/'db'),str(Path(tmp)/'report'),str(Path(tmp)/'candidates'))
            scan(*args,imports=[doc]);scan(*args,imports=[])
            counts=scan(*args,imports=[doc])
            row=json.loads(Path(args[3]).read_text())['candidates'][0]
            self.assertEqual(counts['new_candidates'],0);self.assertEqual(row['change'],'rediscovered')
            self.assertEqual(row['inventory_status'],'previously_known')

    def test_search_budget_preserves_source_capacity(self):
        class Transport:
            remaining=3
        transport=Transport()
        def search(query):
            transport.remaining-=1
            return []
        config=dict(search={'approved':True},max_queries=20,sources=[{'name':'one'},{'name':'two'}])
        with tempfile.TemporaryDirectory() as tmp:
            with patch('src.coordination_watch.SearxSearch.search',side_effect=search),patch('src.coordination_watch.read_source',return_value=([],[])) as read:
                result=scan(config,str(Path(tmp)/'db'),str(Path(tmp)/'report'),str(Path(tmp)/'c'),live=True,transport=transport)
            self.assertEqual(result['search_queries_attempted'],1)
            self.assertEqual(result['search_queries_succeeded'],1)
            self.assertGreater(result['search_queries_skipped_budget'],0)
            self.assertEqual(read.call_count,2)

    def test_external_labels_and_keys_never_reach_decoder(self):
        import hashlib
        content='paragraph,label,hidden_message,encoding_method,synonym_map\nordinary news text,1,secret,substitution,private-key\n'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'data.csv';path.write_text(content)
            metadata={'sha256':hashlib.sha256(content.encode()).hexdigest()}
            with patch('src.external_evaluation.decode',return_value={'transformations':[]}) as decoder:
                result=evaluate_csv(path,metadata)
            decoder.assert_called_once_with('ordinary news text')
            self.assertEqual(result['payload_recovery']['correct'],0)
            self.assertEqual(result['representation_flag_vs_external_stego_label']['fn'],1)
            self.assertNotIn('private-key',json.dumps(result))
            with self.assertRaises(ValueError):evaluate_csv(path,{'sha256':'wrong'})


if __name__=='__main__':unittest.main()
