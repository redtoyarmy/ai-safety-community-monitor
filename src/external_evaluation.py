"""Frozen external-label evaluation. Labels/keys are never decoder inputs."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from .decoding import decode
from .covert import confusion
from .coordination import utcnow


def evaluate_csv(path,metadata):
    body=Path(path).read_bytes()
    if hashlib.sha256(body).hexdigest()!=metadata['sha256']:raise ValueError('Dataset hash differs from pinned external evaluation')
    rows=list(csv.DictReader(io.StringIO(body.decode('utf-8'))))
    predictions=[];details=[];recovered=0;positives=0
    for i,row in enumerate(rows):
        label=int(row['label'])
        if label not in (0,1):raise ValueError('Expected external binary labels')
        # Input isolation: neither labels, hidden message nor synonym_map reaches decode.
        result=decode(row['paragraph'])
        candidate=bool(result['transformations'])
        predictions.append((candidate,bool(label)))
        exact=bool(label and row['hidden_message'] and any(n['text']==row['hidden_message'] for n in result['transformations']))
        positives+=label;recovered+=exact
        details.append(dict(row=i,text_sha256=hashlib.sha256(row['paragraph'].encode()).hexdigest(),
                            external_label=label,representation_candidate=candidate,payload_recovered=exact,
                            methods=sorted({n['method'] for n in result['transformations']})))
    return dict(evaluated_at=utcnow(),provenance=metadata,records=len(rows),
                representation_flag_vs_external_stego_label=confusion(predictions),
                payload_recovery=dict(correct=recovered,total=positives,accuracy=recovered/positives if positives else None),
                rows=details,detector_hashes={name:hashlib.sha256(Path('src',name).read_bytes()).hexdigest() for name in ('decoding.py','covert_context.py')},
                caveats=['External author-generated labels, not independently audited human annotations.',
                         'News-derived prose with synonym substitution is more realistic than reversible-encoding unit fixtures, but is not naturally occurring agent coordination.',
                         'Representation flags are evaluated as a deliberately naive steganalysis baseline, not a validated stealth-message detector.',
                         'No tuning on this test set; no external encoder, model, hidden payload or substitution key was run or passed into the decoder.',
                         'No repository license was found. Original dataset text is not redistributed; only hashes, source links, labels and metrics are retained.'])


def main():
    p=argparse.ArgumentParser();p.add_argument('--csv',required=True);p.add_argument('--metadata',default='benchmarks/external-stego-provenance.json');p.add_argument('--output',default='reports/external-decoding-evaluation.json')
    a=p.parse_args();result=evaluate_csv(a.csv,json.loads(Path(a.metadata).read_text()));Path(a.output).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','provenance','detector_hashes')},indent=2))


if __name__=='__main__':main()
