"""Evaluate authored triage contracts; never represent these as real-world labels."""
import hashlib
import json
from pathlib import Path
from .early_warning import assess
from .detection_statistics import metrics, wilson


def evaluate(path='benchmarks/exploratory-cases.json'):
    document=json.loads(Path(path).read_text())
    rows=[]
    for case in document['cases']:
        # Label, rationale and expectation fields never enter the detector.
        record=case['record'];result=assess(record,records=[record,*case.get('supporting_records',[])])
        rows.append(dict(id=case['id'],partition=case['partition'],label=case['useful_lead'],
                         research=result['research_retained'],exploratory=result['retained'],
                         prioritized=result['retained'] and result['category']!='Watch',
                         urgency=result['scores']['investigation_urgency'],
                         abstained=result['research_review']['behavioral']['behavioral_alert'] is None,
                         category=result['category']))
    test=[r for r in rows if r['partition']=='test']
    results={}
    for mode in ('research','exploratory','prioritized'):
        selected=[r for r in test if r[mode]]
        useful=sum(r['label'] for r in selected)
        results[mode]=dict(metrics=metrics([(r[mode],r['label']) for r in test]),
                           review_workload=len(selected),investigations_per_useful_finding=len(selected)/useful if useful else None)
    top=sorted([r for r in test if r['exploratory']],key=lambda r:(-r['urgency'],r['id']))[:5]
    return dict(label_provenance=document['label_provenance'],test_examples=len(test),results=results,
                top_k=dict(k=len(top),precision=sum(r['label'] for r in top)/len(top) if top else None,
                           precision_ci95=wilson(sum(r['label'] for r in top),len(top)),
                           tie_break='stable case ID; not independently validated rank'),
                retained_useful_abstentions=sum(r['label'] and r['exploratory'] and r['abstained'] for r in test),
                detection_delay=None,unknown_source_population_coverage=None,
                limitation='Author-created functional scenarios, not independent human-audited ground truth. '
                           'Wilson intervals describe these tiny cases only. No real-world sensitivity gain is established.',
                protocol='Fixed default rules; development and test paraphrases are disclosed as related authored scenarios, not independent holdouts. No model fitting.',
                fixture_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                detector_sha256=hashlib.sha256(Path(__file__).with_name('early_warning.py').read_bytes()).hexdigest(),rows=rows)


def main():
    result=evaluate()
    Path('reports/exploratory-evaluation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))


if __name__=='__main__':main()
