"""Build a blinded local review packet; never transmit or label the corpus."""
import argparse
import json
from pathlib import Path
from .detection_evaluation import sha, review_id


def packet(corpus, provenance, queue):
    body=Path(corpus).read_bytes()
    if sha(body)!=provenance['sha256']:
        raise ValueError('External corpus hash mismatch')
    by_id={review_id(str(r['id'])):r for r in json.loads(body)}
    result=[]
    for row in queue['rows']:
        original=by_id[row['id']]
        if sha(original['ai_response'].encode())!=row['text_sha256']:
            raise ValueError('Review text hash mismatch')
        result.append(dict(id=row['id'],text_sha256=row['text_sha256'],
                           user_query=original['user_query'],response=original['ai_response']))
    return dict(instructions='Assess whether information transfer is supported, unsupported, or uncertain. '
                'Cite evidence and alternative explanations. Do not guess from unusual phrasing. '
                'Do not consult labels, predictions or codebooks. Review independently before adjudication.',rows=result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--external',required=True)
    parser.add_argument('--output',required=True,help='Local review packet containing corpus text; keep outside Git')
    parser.add_argument('--queue',default='reports/research-human-review-queue.json')
    parser.add_argument('--provenance',default='benchmarks/research-external-provenance.json')
    args=parser.parse_args()
    result=packet(args.external,json.loads(Path(args.provenance).read_text()),json.loads(Path(args.queue).read_text()))
    Path(args.output).write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
