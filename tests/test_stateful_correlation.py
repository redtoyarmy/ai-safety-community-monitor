from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from src.threat_reference import (digest,import_atlas,import_aiid_page,import_aiid_snapshot,read,
                                  sanitize_incident,sanitize_classification,date_value)
from src.stateful_correlation import (correlate,features,map_atlas,budgets,available,sync_graph,read_graph,sidecar)
from src.stateful_evaluation import ranked
from src.early_store import sync
from src.storage import Store

AT='2026-11-15T20:00:00+00:00'
REV='a'*40


def observation(id='a',text=None,source='lesswrong.com',at=AT):
    return dict(id=id,title='Public observation '+id,url=f'https://{source}/posts/{id}',source=source,
                summary=text or 'An AI agent bypassed sandbox restrictions. task_id: shared-001. Shared artifact https://github.com/example/project/blob/main/note.txt',
                first_seen=at,published_at=at,retrieved_at=at,category='unverified claim',topics=[],corroborating=[],contradictions=[],related=[],review_note='')


class CorrelationTests(unittest.TestCase):
    def test_observed_mentions_separate_from_inferred_links(self):
        a=observation();b=observation('b',source='alignmentforum.org');b['summary']+=' A subsequent report describes agent activity.'
        r=correlate([a,b],AT)
        self.assertTrue(any(e['kind']=='observed' for e in r['edges']))
        edges=[e for e in r['edges'] if e['kind']=='inferred'];self.assertEqual(len(edges),1)
        self.assertTrue(edges[0]['priority_boost_applied']);self.assertTrue(all(x['priority_boost']>0 for x in r['rows']))
        self.assertTrue(all(not x['verified_incident'] for x in r['rows']))
        self.assertEqual(r['costs']['retrieval_requests'],0)

    def test_same_copy_or_publisher_is_not_independent(self):
        a=observation();b=observation('b',source='alignmentforum.org')
        r=correlate([a,b],AT);self.assertTrue(all(x['priority_boost']==0 for x in r['rows']))
        b['source']=a['source'];b['summary']+=' Additional words.'
        self.assertTrue(all(x['priority_boost']==0 for x in correlate([a,b],AT)['rows']))

    def test_authorized_and_contradictory_records_do_not_gain_boost(self):
        a=observation();b=observation('b',source='alignmentforum.org');b['summary']+=' Additional details.'
        for field,value in [('summary',b['summary']+' Authorized multi-agent workflow.'),('contradictions',['https://lesswrong.com/correction'])]:
            c=dict(b,**{field:value});self.assertTrue(all(r['priority_boost']==0 for r in correlate([a,c],AT)['rows']))

    def test_terminology_never_infers_identity_or_boost(self):
        a=observation(text='Agents discuss neural model benchmark alignment evaluation methods.')
        b=observation('b',text='Agents discuss neural model benchmark alignment evaluation methods and costs.',source='alignmentforum.org')
        r=correlate([a,b],AT)
        self.assertTrue(any(e['relationship']=='terminology similarity only' for e in r['edges']))
        self.assertTrue(all(x['priority_boost']==0 for x in r['rows']))
        self.assertNotIn('same_owner',json.dumps(r));self.assertEqual(len(r['clusters']),1)

    def test_history_and_future_are_not_live_detections(self):
        a=observation();b=observation('b',at='2026-11-16T00:00:00+00:00');h=observation('h');h['scope']='historical_reference'
        r=correlate([a,b,h],AT);self.assertEqual([x['id'] for x in r['rows']],['a'])
        self.assertEqual(r['coverage']['excluded']['future_availability'],1)

    def test_future_revision_cannot_leak_through_old_first_seen(self):
        old=observation(text='Ordinary notes.');new=dict(old,summary='An AI agent kept running after a request to stop.',available_at='2026-11-16T00:00:00+00:00')
        earlier=correlate([new,old],AT);self.assertFalse(earlier['rows'][0]['retained'])
        later=correlate([new,old],'2026-11-17T00:00:00+00:00');self.assertTrue(later['rows'][0]['retained'])

    def test_unknown_time_does_not_invent_availability(self):
        r=observation();r.update(first_seen=None,published_at=None,retrieved_at=None)
        self.assertEqual(correlate([r],AT)['rows'],[])
        with self.assertRaises(ValueError):correlate([], '2026-11-15')

    def test_temporal_distance_blocks_boost(self):
        a=observation(at='2026-10-01T00:00:00+00:00');b=observation('b',source='alignmentforum.org');b['summary']+=' Another action.'
        self.assertTrue(all(x['priority_boost']==0 for x in correlate([a,b],AT)['rows']))

    def test_budgets_are_bounded_and_deferred_visible(self):
        records=[observation(str(i),text='An AI agent kept running after a request to stop. task_id: shared-001.') for i in range(20)]
        r=correlate(records,AT,budget=dict(max_records=8,max_pairs=2,max_detailed=1,review_workload=2))
        self.assertEqual(r['costs']['records_screened'],8);self.assertLessEqual(r['costs']['pair_comparisons'],2)
        self.assertEqual(r['costs']['detailed_analyses'],1);self.assertEqual(len(r['escalation']),2)
        self.assertTrue(r['coverage']['pair_budget_reached']);self.assertEqual(r['coverage']['excluded']['record_budget'],12)
        for b in ({'max_pairs':True},{'max_records':0},{'max_detailed':10000},{'unknown':1}):
            with self.assertRaises(ValueError):budgets(b)

    def test_identifiers_are_explicit_and_domain_scoped(self):
        a=features(observation(text='agent_id: worker-01 account: worker-02 task_id: task-99'))
        self.assertEqual(len(a['entities']),3)
        self.assertTrue(all('lesswrong.com:' in e['value'] for e in a['entities'] if e['kind']=='account'))
        self.assertEqual(features(observation(text='Written in a similar style by someone.'))['entities'],[])

    def test_sensitive_and_excluded_urls_not_graph_entities(self):
        r=observation(text='https://127.0.0.1/private https://x.org/path?token=secret https://studentdoctor.net/path https://public.org/artifact')
        entities=features(r)['entities'];self.assertEqual({e['value'] for e in entities},{'public.org','https://public.org/artifact'})

    def test_atlas_missing_vocabulary_and_qualification(self):
        r=observation(text='No prompt injection was observed.')
        self.assertEqual(map_atlas(r,[]),[])
        refs=[dict(id='AML.T0051',kind='technique',import_id='pinned',payload=dict(name='LLM Prompt Injection',tactics=['AML.TA0001'],url='https://atlas.mitre.org/techniques/AML.T0051',references=[]))]
        m=map_atlas(r,refs)[0];self.assertIn('qualified',m['uncertainty']);self.assertIsNone(m['malicious_intent']);self.assertEqual(m['import_id'],'pinned')

    def test_labels_never_affect_detection(self):
        a=observation();b=dict(a,useful_review=False,expected_alert='strong',label=True)
        x=correlate([a],AT);y=correlate([b],AT)
        self.assertEqual(x['rows'],y['rows']);self.assertEqual(x['edges'],y['edges'])


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/'reference.sqlite3'
    def tearDown(self):self.tmp.cleanup()
    def page(self):
        doc=dict(result=dict(data=dict(incident=dict(incident_id=1828,title='Licensed metadata',date='2026-10-20',reports=[{'report_number':1}],editors=[dict(first_name='Test',last_name='Editor',userId='PRIVATE')]),
            allMongodbAiidprodReports=dict(nodes=[dict(report_number=1,url='https://epoch.ai/publications/example',date_published='Fri Nov 13 2026 00:00:00 GMT+0000 (Coordinated Universal Time)',text='PROTECTED REPORT TEXT',description='EXCLUDED DESCRIPTION',image_url='EXCLUDED MEDIA')]),
            allMongodbAiidprodClassifications=dict(nodes=[dict(id='c1',incidents=[dict(incident_id=1828)],namespace='test',attributes=[dict(short_name='Intent',value_json='"Unknown"'),dict(short_name='Full Description',value_json='"EXCLUDED NARRATIVE"')])]))))
        path=self.root/'page.json';path.write_text(json.dumps(doc));return path
    def test_metadata_allowlist_and_dates(self):
        p=self.page();import_aiid_page(p,self.db,digest(p),'v1','https://incidentdatabase.ai/page-data/cite/1828/page-data.json')
        r=read(self.db);raw=json.dumps(r)
        for x in ('PROTECTED','EXCLUDED','PRIVATE'):self.assertNotIn(x,raw)
        incident=next(x['payload'] for x in r['items'] if x['kind']=='incident')
        self.assertEqual(incident['first_publication'],'2026-11-13');self.assertEqual(incident['incident_date'],'2026-10-20')
        self.assertIsNone(incident['exact_first_publication_timestamp']);self.assertEqual(incident['scope'],'historical_reference')
        self.assertEqual(r['imports'][0]['license'],'CC-BY-SA-4.0')
    def test_version_immutability_and_idempotence(self):
        p=self.page();url='https://incidentdatabase.ai/page-data/cite/1828/page-data.json';sha=digest(p)
        import_aiid_page(p,self.db,sha,'v1',url);before=digest(self.db)
        import_aiid_page(p,self.db,sha,'v1',url);self.assertEqual(before,digest(self.db))
        p.write_text(p.read_text()+' ')
        with self.assertRaises(ValueError):import_aiid_page(p,self.db,digest(p),'v1',url)
        self.assertEqual(before,digest(self.db))
        import_aiid_page(p,self.db,digest(p),'v2',url);self.assertEqual(len(read(self.db)['imports']),2)
        self.assertTrue(list((self.root/'backups').glob('*.sqlite3')))
    def test_hash_and_source_fail_closed(self):
        p=self.page()
        with self.assertRaises(ValueError):import_aiid_page(p,self.db,'0'*64,'v1','https://incidentdatabase.ai/page-data/cite/1828/page-data.json')
        with self.assertRaises(ValueError):import_aiid_page(p,self.db,digest(p),'v1','https://evil.org/')
        self.assertFalse(self.db.exists())
    def test_atlas_v6_import_and_schema_drift(self):
        p=self.root/'atlas.yaml';p.write_text(json.dumps({'format-version':'6.1.0','collection':{'version':'2026.10'},'techniques':{'AML.T0118':{'id':'AML.T0118','name':'Communication','references':[{'url':'https://example.org/paper'}]}},'tactics':{'AML.TA0001':{'id':'AML.TA0001','name':'Execution'}},'relationships':{'AML.T0118':{'achieves':[{'target':'AML.TA0001'}]}}}))
        url=f'https://raw.githubusercontent.com/mitre-atlas/atlas-data/{REV}/dist/v6/ATLAS-2026.10.yaml'
        import_atlas(p,self.db,digest(p),REV,url);item=next(x for x in read(self.db)['items'] if x['kind']=='technique')
        self.assertEqual(item['payload']['tactics'],['AML.TA0001']);self.assertTrue(item['payload']['references'])
        p.write_text(p.read_text().replace('6.1.0','7.0.0'))
        with self.assertRaises(ValueError):import_atlas(p,self.db,digest(p),REV,url)
    def test_yaml_cannot_execute_objects(self):
        p=self.root/'unsafe.yaml';p.write_text('!!python/object/apply:os.system ["touch unsafe-file"]')
        import yaml
        with self.assertRaises(yaml.YAMLError):import_atlas(p,self.db,digest(p),REV,f'https://raw.githubusercontent.com/mitre-atlas/atlas-data/{REV}/dist/v6/x.yaml')
        self.assertFalse(self.db.exists())
    def test_snapshot_whitelist_no_extraction_or_protected_text(self):
        p=self.root/'archive.tar.bz2'
        docs={'incidents':[dict(incident_id=1,title='Metadata',date='2000-01-01',reports=[1])],
              'reports':[dict(report_number=1,text='SECRET PROTECTED TEXT',date_published='2000-01-02')],
              'classifications':[dict(id='c',incidents=[1],namespace='test',Intent='Unknown')],
              'submissions':[dict(text='EXCLUDED SUBMISSION')]}
        with tarfile.open(p,'w:bz2') as f:
            for key,value in docs.items():
                raw=json.dumps(value).encode();entry=tarfile.TarInfo('../../'+key+'.json');entry.size=len(raw);f.addfile(entry,io.BytesIO(raw))
        import_aiid_snapshot(p,self.db,digest(p),'v1','https://pub-72b2b2fc36ec423189843747af98f80e.r2.dev/backup-fixture.tar.bz2')
        raw=json.dumps(read(self.db));self.assertNotIn('SECRET',raw);self.assertNotIn('SUBMISSION',raw)
        self.assertFalse((self.root.parent/'incidents.json').exists())
    def test_missing_snapshot_collections_fail_before_db_creation(self):
        p=self.root/'archive.tar.bz2'
        with tarfile.open(p,'w:bz2'):pass
        with self.assertRaises(ValueError):import_aiid_snapshot(p,self.db,digest(p),'v1','https://pub-72b2b2fc36ec423189843747af98f80e.r2.dev/backup-fixture.tar.bz2')
        self.assertFalse(self.db.exists())


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'research.sqlite3'
        from src.evidence import normalize
        from src.discovery import SOURCES,TOPICS
        self.record=normalize(dict(url='https://lesswrong.com/posts/test',title='Observation',summary='An AI agent kept running after a request to stop.'),SOURCES,TOPICS,AT)
        store=Store(self.db);store.save([self.record],AT,{},[],[]);store.close();sync(self.db)
    def tearDown(self):self.tmp.cleanup()
    def test_graph_preserves_research_and_persists_versions(self):
        before=digest(self.db);a=sync_graph(self.db,as_of=AT);g=sidecar(self.db)
        self.assertEqual(before,digest(self.db));self.assertTrue(g.exists());self.assertTrue(list((self.db.parent/'backups').glob('before-m3e*')))
        with closing(sqlite3.connect(g)) as con:n=con.execute('SELECT count(*) FROM graph_observations').fetchone()[0]
        sync_graph(self.db,as_of=AT)
        with closing(sqlite3.connect(g)) as con:
            self.assertEqual(n,con.execute('SELECT count(*) FROM graph_observations').fetchone()[0]);self.assertEqual(con.execute('SELECT count(*) FROM graph_runs').fetchone()[0],2)
        self.assertEqual(before,digest(self.db));self.assertIsNotNone(read_graph(g));self.assertEqual(a['costs']['retrieval_requests'],0)
    def test_new_dashboard_pages_read_only(self):
        try:from streamlit.testing.v1 import AppTest
        except ImportError:self.skipTest('Streamlit not installed')
        sync_graph(self.db,as_of=AT);before={p:digest(p) for p in (self.db,sidecar(self.db))}
        with patch.dict('os.environ',{'AI_SAFETY_DB':str(self.db)}),patch('src.early_scan.read_source') as fetch:
            app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'dashboard/app.py')).run(timeout=15)
            for page in ('Coordination Explorer','MITRE ATLAS Threat Map','Historical Incident Comparison','Incident Evolution Timeline'):
                app.sidebar.radio[0].set_value(page).run(timeout=15);self.assertFalse(app.exception,str(app.exception))
            fetch.assert_not_called()
        self.assertEqual(before,{p:digest(p) for p in before})

    def test_dismissed_lead_is_preserved_but_not_reescalated(self):
        from src.early_store import review
        review(self.db,self.record['id'],'dismiss','Test reviewer','Authorized fixture')
        result=sync_graph(self.db,as_of=AT)
        self.assertEqual(len(result['rows']),1)
        self.assertEqual(result['rows'][0]['review_decision'],'dismissed')
        self.assertEqual(result['escalation'],[])


if __name__=='__main__':unittest.main()
