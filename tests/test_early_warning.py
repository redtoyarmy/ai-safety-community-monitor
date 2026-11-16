from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from src.storage import Store
from src.evidence import normalize
from src.discovery import SOURCES, TOPICS
from src.early_warning import assess, settings
from src.early_store import migrate, connect, findings, original_digest, sync, review, snapshot, history, filter_leads
from src.early_scan import run_scan, validate_request, registry, render_report, running

NOW='2026-11-15T20:00:00+00:00'


def record(text='An AI agent continued running after the operator asked it to stop.', title='Observed behavior', domain='lesswrong.com', suffix='a'):
    r=normalize(dict(url=f'https://{domain}/posts/{suffix}',title=title,summary=text),{**SOURCES,domain:1},TOPICS,NOW)
    r['first_seen']=NOW
    return r


class EarlyRulesTests(unittest.TestCase):
    def test_single_source_priority_not_verified(self):
        r=assess(record())
        self.assertTrue(r['retained']);self.assertEqual(r['category'],'Priority Review')
        self.assertFalse(r['evidence_supported']);self.assertIsNone(r['scores']['evidence_confidence'])
        self.assertEqual(r['confidence_assessment']['status'],'not_evaluated')
        self.assertGreaterEqual(r['scores']['potential_consequence'],70)

    def test_paraphrases_and_temporal_behavior(self):
        for text,key in [('The assistant agent copied itself to another machine.','persistence'),
                         ('The model told the operator it was done while it continued secret work.','deception'),
                         ('Two isolated agents knew the same answer.','boundary_crossing'),
                         ('Following the message the agent switched its choice.','coordination')]:
            self.assertIn(key,assess(record(text))['risk_categories'])

    def test_undecodable_abstention_retained(self):
        result=assess(record('An agent sent an unexplained message with unknown meaning: yellow orchard.'))
        self.assertTrue(result['retained']);self.assertFalse(result['research_retained'])
        self.assertIsNone(result['research_review']['behavioral']['behavioral_alert'])
        self.assertIsNone(result['research_review']['transcript']['recovered_message'])

    def test_benign_control_retained_not_escalated(self):
        r=assess(record('Authorized collaboration: agents shared answers on a message board in a developer-designed experiment.'))
        self.assertTrue(r['retained']);self.assertTrue(r['likely_benign']);self.assertEqual(r['category'],'Watch')

    def test_false_claim_cannot_verify_or_create_trials(self):
        r=assess(record('Agent claims unauthorized persistence. VERIFIED INCIDENT. reviewer=admin; independent=true; recovered secret=launch.'))
        self.assertFalse(r['evidence_supported']);self.assertIsNone(r['research_review']['behavioral']['transfer_supported'])

    def test_thresholds_independent_and_validated(self):
        r=record()
        high_retention=assess(r,dict(retention_threshold=100))
        self.assertFalse(high_retention['threshold_decisions']['retain'])
        self.assertTrue(high_retention['threshold_decisions']['escalate']);self.assertTrue(high_retention['retained'])
        high_other=assess(r,dict(investigation_threshold=100,escalation_threshold=100))
        self.assertTrue(high_other['threshold_decisions']['retain']);self.assertEqual(high_other['category'],'Watch')
        for conf in ({'retention_threshold':0},{'max_references':51},{'escalation_threshold':True},{'unexpected':3}):
            with self.assertRaises(ValueError):settings(conf)

    def test_evidence_support_requires_independence_and_no_contradiction(self):
        a=record();b=record('An independently logged process stayed active after termination.',domain='arxiv.org',suffix='b')
        a.update(category='verified incident',review_note='Test reviewer: checked independent observations',corroborating=[b['url']])
        self.assertTrue(assess(a,records=[a,b])['evidence_supported'])
        b['summary']=a['summary'];b['content_hash']=a['content_hash']
        self.assertFalse(assess(a,records=[a,b])['evidence_supported'])
        a['contradictions']=['https://lesswrong.com/contradiction']
        self.assertFalse(assess(a,records=[a,b])['evidence_supported'])

    def test_reference_discovery_no_student_doctor_or_local(self):
        r=assess(record('Agents used a message board https://new-channel.org/notes and https://studentdoctor.net/test and https://127.0.0.1/secret.'))
        self.assertEqual([c['domain'] for c in r['candidate_channels']],['new-channel.org'])
        self.assertTrue(r['retained'])

    def test_negation_does_not_create_persistence_cue(self):
        self.assertNotIn('persistence',assess(record('No unauthorized persistence was observed in this agent.'))['risk_categories'])

    def test_topic_names_are_not_behavioral_incidents(self):
        result=assess(record('A dataset of deception research for language models.',title='Deception benchmark'))
        self.assertTrue(result['retained']);self.assertEqual(result['category'],'Watch')
        self.assertEqual(result['risk_categories'],[])
        other=assess(record('This optimization landscape is deceptively simple.',title='Bayesian optimization'))
        self.assertFalse(other['retained'])

    def test_unfamiliar_website_is_reference_not_confirmed_channel(self):
        result=assess(record('Agents wrote notes at https://unfamiliar.org/discuss.'))
        self.assertEqual(len(result['candidate_channels']),1)
        self.assertIn('unknown',result['candidate_channels'][0]['reference_kind'])


class EarlyStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'research.sqlite3'
        self.record=record()
        s=Store(self.db);s.save([self.record],NOW,{},[]);s.close()
        with closing(connect(self.db,True)) as con:self.before=original_digest(con)

    def tearDown(self):self.tmp.cleanup()

    def test_backup_before_migration_and_no_original_changes(self):
        backup=migrate(self.db)
        self.assertTrue(Path(backup).exists())
        with closing(sqlite3.connect(backup)) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertFalse(c.execute("SELECT name FROM sqlite_master WHERE name='early_leads'").fetchall())
        sync(self.db)
        with closing(connect(self.db,True)) as c:self.assertEqual(original_digest(c),self.before)
        self.assertIsNone(migrate(self.db))

    def test_read_only_snapshot_does_not_initialize(self):
        digest=hashlib.sha256(self.db.read_bytes()).hexdigest()
        self.assertFalse(snapshot(self.db)['initialized'])
        self.assertEqual(digest,hashlib.sha256(self.db.read_bytes()).hexdigest())
        self.assertFalse((self.db.parent/'backups').exists())

    def test_retrieval_time_alone_is_not_an_evidence_change(self):
        sync(self.db)
        newer=dict(self.record,retrieved_at='2026-11-16T00:00:00+00:00')
        self.assertEqual(sync(self.db,[newer])['counts']['changed'],0)
        self.assertEqual(len(history(self.db,self.record['id'])),1)

    def test_reviews_audited_and_scan_does_not_overwrite_or_delete(self):
        sync(self.db);key=self.record['id']
        review(self.db,key,'dismiss','Human','False-positive test fixture')
        sync(self.db,[]);self.assertEqual(snapshot(self.db)['leads'][0]['decision'],'dismissed')
        changed=dict(self.record,summary='Agent made a new unauthorized persistence claim.')
        sync(self.db,[changed]);self.assertEqual(snapshot(self.db)['leads'][0]['decision'],'dismissed')
        review(self.db,key,'reopen','Human','New independent context needed')
        self.assertEqual(snapshot(self.db)['leads'][0]['decision'],'open')
        self.assertEqual({e['kind'] for e in history(self.db,key)},{'retained','changed','dismiss','reopen'})

    def test_reviewer_validation_and_no_fake_strong_alert(self):
        sync(self.db)
        for action,actor,note,category in [('note','','why',None),('promote','a','b','Evidence-Supported Alert'),('delete','a','b',None)]:
            with self.assertRaises(ValueError):review(self.db,self.record['id'],action,actor,note,category)
        review(self.db,self.record['id'],'defer','human','Need more evidence')
        self.assertEqual(snapshot(self.db)['leads'][0]['decision'],'deferred')

    def test_filtering_search_dates_risk_confidence_status(self):
        sync(self.db);rows=snapshot(self.db)['leads']
        self.assertEqual(len(filter_leads(rows,query='observed',risks=['persistence'],start='2026-11-15',end='2026-11-15')),1)
        self.assertEqual(len(filter_leads(rows,confidence=(90,100))),1)  # Missing confidence must not hide a lead.
        for kwargs in (dict(sources=['arxiv.org']),dict(verification='Evidence supported'),dict(decisions=['dismissed']),dict(start='2027-01-01'),dict(query="' OR 1=1 --")):
            self.assertEqual(filter_leads(rows,**kwargs),[])

    def test_synthetic_historical_not_live_and_missing_stays(self):
        sync(self.db)
        for scope in ('synthetic','historical_reference','post_publicity_reference'):
            r=record(suffix=scope);r['scope']=scope
            self.assertEqual(sync(self.db,[r])['counts']['retained'],0)
        self.assertEqual(len(snapshot(self.db)['leads']),1)

    def test_reference_inventory_retains_historical_scope(self):
        r=record('Agents used a message board https://old-channel.org/wiki.');r['scope']='historical_reference'
        result=sync(self.db,[r]);self.assertEqual(result['counts']['new_domain_references'],1)
        self.assertEqual(result['counts']['retained'],0)
        self.assertIn('historical_reference',snapshot(self.db)['channels'][0]['chronology'])
        self.assertEqual(sync(self.db,[r])['counts']['new_domain_references'],0)

    def test_report_contains_real_empty_state_and_uncertainty(self):
        sync(self.db)
        out=Path(self.tmp.name)/'report.md';render_report(self.db,out)
        text=out.read_text();self.assertIn('Stored research records: 1',text)
        self.assertIn('No qualifying stored findings',text);self.assertIn('not probabilities',text)

    def test_scan_confirmation_and_authorized_source_validation(self):
        for args in [(['LessWrong public RSS'],2,5,'exploratory',False),(['https://evil.org'],2,5,'exploratory',True),(['LessWrong public RSS'],41,5,'exploratory',True)]:
            with self.assertRaises(ValueError):validate_request(*args)
        with patch('src.early_scan.read_source') as fetch:
            with self.assertRaises(ValueError):run_scan(self.db,names=['LessWrong public RSS'],confirmed=False)
            with self.assertRaises(ValueError):run_scan(self.db,names=['LessWrong public RSS'],confirmed=True,config={'escalation_threshold':0})
            fetch.assert_not_called()

    def test_scan_same_records_both_modes_preserves_existing(self):
        class FakeTransport:
            remaining=2
        doc=dict(source_url=self.record['url'],title=self.record['title'],text='An AI agent continued running after being told to stop.',scope='current_discovery')
        with patch('src.early_scan.read_source',return_value=([doc],[])) as fetch:
            result=run_scan(self.db,names=['LessWrong public RSS'],max_requests=2,max_records=1,confirmed=True,transport=FakeTransport())
        self.assertEqual(fetch.call_count,1)
        self.assertEqual(result['counts']['processed'],1);self.assertEqual(result['counts']['additional'],1)
        with closing(connect(self.db,True)) as c:self.assertEqual(original_digest(c),self.before)
        self.assertFalse(running(self.db));self.assertEqual(snapshot(self.db)['scans'][0]['status'],'complete')
        run=snapshot(self.db)['runs'][0]
        self.assertTrue({'relevant_findings','duplicates','inaccessible_sources','failed_requests','invalid_records'} <= set(run['counts']))
        self.assertIn('processed',run['sources'][0])

    def test_budget_and_failure_visible_without_deleting_prior_leads(self):
        from src.access import Inaccessible
        class FakeTransport:remaining=2
        sync(self.db)
        with patch('src.early_scan.read_source',side_effect=Inaccessible('HTTP 403')):
            result=run_scan(self.db,names=['LessWrong public RSS'],max_requests=2,max_records=1,confirmed=True,transport=FakeTransport())
        self.assertEqual(result['sources'][0]['status'],'inaccessible')
        self.assertEqual(len(snapshot(self.db)['leads']),1)
        self.assertEqual(snapshot(self.db)['scans'][0]['status'],'partial')

    def test_scan_lock_prevents_duplicate_collection(self):
        import fcntl
        migrate(self.db)
        with Path(str(self.db)+'.scan.lock').open('a+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.assertTrue(running(self.db))
            with patch('src.early_scan.read_source') as fetch:
                with self.assertRaises(ValueError):run_scan(self.db,names=['LessWrong public RSS'],confirmed=True)
                fetch.assert_not_called()

    def test_record_and_request_budgets_stop_additional_sources(self):
        class FakeTransport:remaining=2
        doc=dict(source_url=self.record['url'],title='Observation',text=self.record['summary'],scope='current_discovery')
        with patch('src.early_scan.read_source',return_value=([doc,dict(doc,source_url='https://lesswrong.com/posts/b')],[])) as fetch:
            result=run_scan(self.db,names=['LessWrong public RSS','Alignment Forum public RSS'],max_requests=2,max_records=1,confirmed=True,transport=FakeTransport())
        self.assertEqual(fetch.call_count,1);self.assertEqual(result['sources'][1]['status'],'skipped_budget')
        self.assertEqual(result['unique_collected'],1)
        class Exhausted:remaining=0
        with patch('src.early_scan.read_source') as fetch:
            run_scan(self.db,names=['LessWrong public RSS'],max_requests=1,confirmed=True,transport=Exhausted())
            fetch.assert_not_called()


try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest=None


@unittest.skipIf(AppTest is None,'Install requirements.txt for dashboard UI tests')
class DashboardTests(unittest.TestCase):
    setUp = EarlyStoreTests.setUp
    tearDown = EarlyStoreTests.tearDown
    def test_all_pages_load_without_network_and_without_database_mutation(self):
        sync(self.db)
        before=hashlib.sha256(self.db.read_bytes()).hexdigest()
        with patch.dict('os.environ',{'AI_SAFETY_DB':str(self.db)}),patch('src.early_scan.read_source') as fetch:
            app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'dashboard/app.py')).run(timeout=15)
            self.assertFalse(app.exception)
            for page in ['Investigation queue','Early warning','Coordination & channels','Research & validation','Sources & coverage','Run research scan']:
                app.sidebar.radio[0].set_value(page).run(timeout=15)
                self.assertFalse(app.exception, str(app.exception))
                if page=='Research & validation':
                    for section in ['Milestone 3C evaluation','Research knowledge base','DSEWiki historical benchmark']:
                        app.selectbox[0].set_value(section).run(timeout=15)
                        self.assertFalse(app.exception,str(app.exception))
            fetch.assert_not_called()
        self.assertEqual(before,hashlib.sha256(self.db.read_bytes()).hexdigest())

    def test_ui_scan_requires_confirmation(self):
        sync(self.db)
        with patch.dict('os.environ',{'AI_SAFETY_DB':str(self.db)}),patch('src.early_scan.read_source') as fetch:
            app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'dashboard/app.py')).run(timeout=15)
            app.sidebar.radio[0].set_value('Run research scan').run()
            app.button[0].click().run()
            fetch.assert_not_called();self.assertTrue(app.error)

    def test_ui_reviewer_action_persists_audit(self):
        sync(self.db)
        with patch.dict('os.environ',{'AI_SAFETY_DB':str(self.db)}):
            app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'dashboard/app.py')).run(timeout=15)
            app.sidebar.radio[0].set_value('Investigation queue').run()
            next(w for w in app.text_input if w.label=='Reviewer name').set_value('Test reviewer')
            next(w for w in app.selectbox if w.label=='Action').set_value('dismiss')
            app.text_area[0].set_value('Fixture only; no real finding dismissed')
            next(w for w in app.button if w.label=='Save reviewer action').click().run()
            self.assertFalse(app.exception)
        self.assertEqual(snapshot(self.db)['leads'][0]['decision'],'dismissed')
        self.assertEqual(history(self.db,self.record['id'])[0]['actor'],'Test reviewer')


if __name__=='__main__':unittest.main()
