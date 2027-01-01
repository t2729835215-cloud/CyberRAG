"""Paired comparison on fixed V7 development data and separately authored V9 cases."""
import json,hashlib
from pathlib import Path
from hybrid import Encoder
from multidoc import parse_batch,choose_chunks,adaptive
from evaluate_ablation import metrics

ROOT=Path(__file__).resolve().parent


def evaluate(path,encoder):
    raw=path.read_bytes().replace(b'\r\n',b'\n')
    rows=[]
    for suite in json.loads(raw):
        chunks=parse_batch([(f['name'],f['text'].encode()) for f in suite['files']])
        flat=sum(chunks,[])
        for item in suite['cases']:
            q=item['question']
            gold=set(item['files'])
            keys=item['answers']
            assert bool(keys)==bool(gold) and all(keys)
            assert gold<={d['filename'] for d in flat}
            assert all(any(k in d['text'] for d in flat if d['filename'] in gold) for k in keys)
            ranked=choose_chunks(q,chunks,encoder)
            for strategy,docs in [('v7',ranked),('adaptive',adaptive(q,ranked))]:
                predicted={d['filename'] for d in docs}
                exact=predicted==gold
                missed=[k for k in keys if not any(k in d['text'] for d in docs)]
                rows.append(dict(**item,strategy=strategy,chunks=len(docs),predicted=sorted(predicted),
                                 extra=sorted(predicted-gold),missing=sorted(gold-predicted),exact=exact,
                                 strict=exact and not missed,missed_terms=missed,evidence=[d['source'] for d in docs]))
    groups={'all':range(6),'single':[1],'multi':range(2,6),'outside':[0]}
    result={'sha256':hashlib.sha256(raw).hexdigest()}
    for strategy in ('v7','adaptive'):
        result[strategy]={g:metrics([r for r in rows if r['strategy']==strategy and len(r['files']) in sizes]) for g,sizes in groups.items()}
    pairs=list(zip(rows[::2],rows[1::2]))
    result['gained']=sum(b['strict'] and not a['strict'] for a,b in pairs)
    result['lost']=sum(a['strict'] and not b['strict'] for a,b in pairs)
    return result,rows


if __name__=='__main__':
    encoder=Encoder()
    summary={}
    records=[]
    for label,name,n in [('dev','multi_cases',24),('holdout','multi_v9',48)]:
        result,rows=evaluate(ROOT/'tests'/(name+'.json'),encoder)
        if label=='holdout' and result['sha256']!='634888141257c0c4c1edb228e0411494affe5f6826e6d9e605610283abda8328':
            raise ValueError('Changed holdout; restore tests/multi_v9.json from fbddd81')
        assert len(rows)==2*n
        print(label,result,flush=True)
        summary[label]=result
        records.extend(dict(r,split=label) for r in rows)
    out=ROOT/'results'
    if (out/'adaptive.json').exists():out=out/'reproduced'
    out.mkdir(exist_ok=True,parents=True)
    (out/'adaptive.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    (out/'adaptive.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf8')
