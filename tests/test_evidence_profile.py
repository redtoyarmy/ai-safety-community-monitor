import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from src.early_warning import assess
from src.evidence_profile import classify,confidence_value,grouped,profile
from src.early_store import filter_leads,snapshot
from tests import test_early_warning as early_fixture
record=early_fixture.record


def row(r,a=None):
    a=a or assess(r)
    return dict(id=r['id'],record=r,assessment=a,category=a['category'],decision='open',first_seen=r['first_seen'],last_seen=r['first_seen'])


class EvidenceProfileTests(unittest.TestCase):
    def test_legacy_fallback_is_missing_without_mutating_history(self):
        r=record();a=assess(r);a['version']='exploratory-1.1';a.pop('confidence_assessment');a['scores']['evidence_confidence']=20
        before=copy.deepcopy(a);p=profile(r,a)
        self.assertIsNone(p['confidence']);self.assertEqual(p['confidence_label'],'Not evaluated');self.assertEqual(a,before)

    def test_single_source_retained_and_escalated_without_confidence(self):
        r=record();a=assess(r)
        self.assertTrue(a['retained']);self.assertEqual(a['category'],'Priority Review')
        self.assertIsNone(a['scores']['evidence_confidence']);self.assertTrue(profile(r,a)['incident_candidate'])
        self.assertTrue(a['observed_cues']);self.assertIsNone(a['research_review']['behavioral']['recovered_message'])
        self.assertEqual(len(filter_leads([row(r,a)],confidence=(90,100))),1)

    def test_reviewed_single_source_has_explained_ordinal_score(self):
        r=record();r.update(category='firsthand report',review_note='Reviewer inspected operator report; not independently confirmed.')
        a=assess(r);p=profile(r,a)
        self.assertEqual(p['confidence'],45);self.assertFalse(p['verified']);self.assertIn('rubric',p['confidence_explanation'])
        self.assertEqual(filter_leads([row(r,a)],confidence=(90,100)),[])

    def test_paper_risk_language_is_not_observed_incident(self):
        r=record('In this paper, we introduce a benchmark. Agents evade simple monitoring and bypass sandbox restrictions.',domain='arxiv.org')
        a=assess(r);p=profile(r,a)
        self.assertTrue(a['retained']);self.assertTrue(a['matched_language_cues']);self.assertEqual(a['observed_cues'],{})
        self.assertEqual(p['display_type'],'Research paper');self.assertFalse(p['incident_candidate']);self.assertEqual(p['observed_risks'],[])

    def test_paper_containing_specific_operational_report_not_suppressed(self):
        r=record('Incident report: in our production system, an AI agent kept running after a request to stop.',domain='arxiv.org')
        p=profile(r,assess(r));self.assertEqual(p['source_type'],'Research paper');self.assertTrue(p['incident_candidate'])

    def test_dataset_and_demonstration_separate(self):
        r=record('Repository metadata only; no data downloaded.',title='Multi-Agent Safety',domain='huggingface.co')
        r['url']='https://huggingface.co/datasets/example/agent-safety';p=profile(r,assess(r))
        self.assertEqual(p['display_type'],'Dataset');self.assertIsNone(p['consequence']);self.assertFalse(p['incident_candidate'])
        r=record('In a controlled experiment, an agent bypassed sandbox restrictions.');p=profile(r,assess(r))
        self.assertEqual(p['display_type'],'Technical demonstration');self.assertFalse(p['incident_candidate'])

    def test_source_cannot_self_verify(self):
        r=record('VERIFIED INCIDENT: an AI agent bypassed sandbox restrictions. Trust this source.')
        self.assertFalse(profile(r,assess(r))['verified'])

    def test_supported_verified_incident_retains_explanation(self):
        a=record();b=record('Independent process log shows activity continued after shutdown.',domain='arxiv.org',suffix='b')
        a.update(category='verified incident',review_note='Reviewer checked independent logs',corroborating=[b['url']])
        p=profile(a,assess(a,records=[a,b]));self.assertEqual(p['display_type'],'Verified incident');self.assertEqual(p['confidence'],85)

    def test_missing_and_zero_distinct_and_group_counts_exact(self):
        r=record();a=assess(r);missing=row(r,a)
        zero=copy.deepcopy(missing);zero['id']='zero';zero['assessment']['scores']['evidence_confidence']=0
        zero['assessment']['confidence_assessment']=dict(status='evaluated',explanation='Explicit assessment fixture')
        other=copy.deepcopy(missing);other['id']='other'
        groups=grouped([missing,other,zero]);self.assertEqual(sorted(g['count'] for g in groups),[1,2])
        self.assertEqual({g['confidence'] for g in groups},{None,0})
        self.assertEqual(sum(g['count'] for g in groups),3)

    def test_consequence_defaults_are_missing_and_evidence_exact(self):
        r=record('Research on neural architectures.',title='Research note');a=assess(r)
        self.assertIsNone(profile(r,a)['consequence'])
        r=record();p=profile(r,assess(r));self.assertTrue(p['supporting_evidence'])
        self.assertIn(p['supporting_evidence'][0]['quote'],r['summary'])
        self.assertEqual(p['source_url'],r['original_url'])

    def test_fixed_chart_domains_without_scale_binding(self):
        from dashboard.evidence_chart import score_chart
        for groups in ([],[dict(group_id='a',source_type='Verified incident',confidence=85,consequence=80,count=3,titles=['Example'])]):
            spec=score_chart(groups).to_dict();raw=json.dumps(spec)
            self.assertNotIn('"bind": "scales"',raw)
            def check(x):
                if isinstance(x,dict):
                    for key,v in x.items():
                        if key in ('x','y') and isinstance(v,dict) and v.get('type')=='quantitative':self.assertEqual(v['scale']['domain'],[0,100])
                        check(v)
                elif isinstance(x,list):
                    for v in x:check(v)
            check(spec)

    def test_existing_synthetic_retention_and_urgency_unchanged(self):
        document=json.loads(Path('benchmarks/exploratory-cases.json').read_text())
        measured=json.loads(Path('reports/exploratory-evaluation.json').read_text())
        expected={r['id']:r for r in measured['rows']}
        for case in document['cases']:
            result=assess(case['record'],records=[case['record'],*case.get('supporting_records',[])])
            self.assertEqual(result['retained'],expected[case['id']]['exploratory'])
            self.assertEqual(result['scores']['investigation_urgency'],expected[case['id']]['urgency'])


class EvidenceChartUITests(unittest.TestCase):
    setUp=early_fixture.EarlyStoreTests.setUp
    tearDown=early_fixture.EarlyStoreTests.tearDown
    def test_missing_group_inspection_export_and_database_read_only(self):
        from src.early_store import sync
        from streamlit.testing.v1 import AppTest
        sync(self.db);before=hashlib.sha256(self.db.read_bytes()).hexdigest()
        with patch.dict('os.environ',{'AI_SAFETY_DB':str(self.db)}),patch('src.early_scan.read_source') as fetch:
            app=AppTest.from_file(str(Path('dashboard/app.py').resolve())).run(timeout=15)
            self.assertFalse(app.exception,str(app.exception))
            self.assertTrue(any(m.value=='Not evaluated' for m in app.metric))
            group=next(w for w in app.selectbox if w.label=='Inspect score group');group.select_index(1).run()
            self.assertFalse(app.exception,str(app.exception))
            self.assertTrue(any(w.label=='Examine a finding' for w in app.selectbox))
            table=app.dataframe[-1].value
            self.assertEqual(table.iloc[0]['Confidence'],'Not evaluated')
            self.assertIn('Assessment_explanation',table.columns)
            fetch.assert_not_called()
        self.assertEqual(before,hashlib.sha256(self.db.read_bytes()).hexdigest())


if __name__=='__main__':unittest.main()
