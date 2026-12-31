"""Compare concatenated V5-style ranking with V7 multi-file ranking, using identical chunks."""
from pathlib import Path
import hashlib,json,time,statistics
from hybrid import Encoder
from multidoc import parse_batch,choose_chunks
from personal import rank_document

ROOT=Path(__file__).resolve().parent


def metrics(rows):
    denominator=sum(len(r['files']) for r in rows)+sum(len(r['predicted']) for r in rows)
    hits=sum(len(set(r['files'])&set(r['predicted'])) for r in rows)
    return dict(n=len(rows),exact_files=sum(r['exact'] for r in rows),
                strict=sum(r['strict'] for r in rows),citation_f1=2*hits/denominator if denominator else None,
                median_ms=round(statistics.median(r['ms'] for r in rows),2))


def main():
    raw=(ROOT/'tests'/'multi_cases.json').read_bytes().replace(b'\r\n',b'\n')
    assert hashlib.sha256(raw).hexdigest()=='ce0dd5baaa4a5bfa7975c99be54b52320ce6f308223d69de4377d263c58fa76b'
    suites=json.loads(raw)
    encoder=Encoder()
    encoder.encode(['模型预热'])
    results=[]
    for suite in suites:
        chunks=parse_batch([(f['name'],f['text'].encode()) for f in suite['files']])
        flat=sum(chunks,[])
        for i,item in enumerate(suite['cases']):
            gold=set(item['files'])
            assert gold.issubset({c['filename'] for c in flat})
            assert all(any(a in c['text'] for c in flat if c['filename'] in gold) for a in item['answers'])
            for version in (['pool','v7'] if i%2==0 else ['v7','pool']):
                start=time.perf_counter()
                docs=rank_document(item['question'],flat,encoder) if version=='pool' else choose_chunks(item['question'],chunks,encoder)
                elapsed=time.perf_counter()-start
                predicted=sorted({c['filename'] for c in docs})
                exact=set(predicted)==gold
                strict=exact and all(any(a in c['text'] for c in docs) for a in item['answers'])
                results.append(dict(**item,version=version,exact=exact,strict=strict,predicted=predicted,
                                    evidence=[c['source'] for c in docs],ms=round(elapsed*1000,2)))
    assert len(results)==48
    summary={'sha256':hashlib.sha256(raw).hexdigest()}
    for version in ['pool','v7']:
        subset=[r for r in results if r['version']==version]
        summary[version]={name:metrics([r for r in subset if pred(len(r['files']))]) for name,pred in
                          [('all',lambda n:True),('single',lambda n:n==1),('multi',lambda n:n>1),('outside',lambda n:n==0)]}
    print(summary)
    out=ROOT/'results'
    out.mkdir(exist_ok=True)
    (out/'multidoc.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    (out/'multidoc.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in results),encoding='utf8')


if __name__=='__main__':main()
