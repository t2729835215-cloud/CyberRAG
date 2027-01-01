"""V10 paired ablation: run the V9 retriever once, vary only the abstention rule."""
from collections import Counter
import hashlib,json
from pathlib import Path
from hybrid import Encoder
from multidoc import parse_batch,choose_chunks,adaptive
from support_gate import missing_support

ROOT=Path(__file__).resolve().parent
MODES=('adaptive','attributes','strict')


def score(rows):
    pos=[r for r in rows if r['files']]
    neg=[r for r in rows if not r['files']]
    return dict(n=len(rows),correct=sum(r['correct'] for r in rows),positive=len(pos),negative=len(neg),
                rejected=sum(not r['predicted'] for r in neg),false_reject=sum(not r['predicted'] for r in pos),
                answered_correct=sum(r['correct'] for r in pos),unsupported=sum(bool(r['predicted']) for r in neg))


def evaluate(name,encoder):
    raw=(ROOT/'tests'/f'{name}.json').read_bytes().replace(b'\r\n',b'\n')
    if name=='support_v10' and hashlib.sha256(raw).hexdigest()!='f01574d5b2c7249c340466115152a62e2ae19c63d21d1fd638025fec7ab3bfc7':
        raise ValueError('V10 test data changed')
    data=json.loads(raw)
    rows=[]
    for suite in data:
        groups=parse_batch([(d['name'],d['text'].encode()) for d in suite['files']])
        flat=sum(groups,[])
        for case in suite['cases']:
            q=case['question']
            gold=set(case['files'])
            keys=case['answers']
            assert bool(keys)==bool(gold) and all(keys) and gold<={d['filename'] for d in flat}
            assert all(any(k in d['text'] and d['filename'] in gold for d in flat) for k in keys)
            kind=case.get('kind','absent' if not gold else 'single' if len(gold)==1 else 'multi')
            assert (kind in ('single','multi'))==bool(gold)
            docs=adaptive(q,choose_chunks(q,groups,encoder))
            for mode in MODES:
                missing=[] if mode=='adaptive' else missing_support(q,docs,clauses=mode=='strict')
                kept=[] if missing else docs
                pred={d['filename'] for d in kept}
                correct=pred==gold and all(any(k in d['text'] for d in kept) for k in keys)
                rows.append(dict(case,kind=kind,mode=mode,correct=correct,predicted=sorted(pred),missing=missing,
                                 original=[d['source'] for d in docs]))
    counts=Counter(r['kind'] for r in rows if r['mode']=='adaptive')
    if name=='support_v10':
        assert counts==Counter(single=18,multi=12,absent=18,partial=12),counts
    else:assert len(rows)==144
    summary={'sha256':hashlib.sha256(raw).hexdigest()}
    for mode in MODES:
        subset=[r for r in rows if r['mode']==mode]
        summary[mode]={k:score([r for r in subset if k=='all' or r['kind']==k]) for k in ['all',*sorted(counts)]}
        print(name,mode,summary[mode]['all'],flush=True)
    return summary,rows


if __name__=='__main__':
    encoder=Encoder()
    results={}
    records=[]
    for label,name in [('dev','multi_v9'),('holdout','support_v10')]:
        results[label],rows=evaluate(name,encoder)
        records.extend(dict(r,split=label) for r in rows)
    out=ROOT/'results'
    if (out/'support.json').exists():out=out/'reproduced'
    out.mkdir(exist_ok=True,parents=True)
    (out/'support.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    (out/'support.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf8')
