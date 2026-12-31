"""Frozen FAQ comparison: V5 and V6 on the same corpus, then V6 with new documents."""
import hashlib
import json
import statistics
import time
from dialogue import Assistant
from indexer import ROOT,clean,read_lines
from rerank import RankedAssistant
from run import start

OUT=ROOT/'results'
DIGEST='d576e7c9d9536b749a013e6376176ef6863bd94a5ba7345d91562c74dd08b38d'


def score(rows):
    n=len(rows)
    positive=sum(bool(r['ids']) for r in rows)
    cited=sum(bool(r['pred']) for r in rows)
    hit=sum(bool(set(r['ids'])&set(r['pred'])) for r in rows)
    incorrect=sum(bool(r['pred']) and not r['ids'] for r in rows)
    strict=sum((bool(set(r['ids'])&set(r['pred'])) and all(clean(a) in clean(r['answer']) for a in r['answers'])) if r['ids'] else not r['pred'] for r in rows)
    return dict(n=n,positive=positive,cited=cited,correct_id=hit,wrong_id=cited-hit,strict=strict,
                accuracy=strict/n,refusal=1-cited/n,citation_f1=2*hit/max(1,positive+cited),
                wrong_source=(cited-hit)/max(1,cited),unsupported_answer=incorrect,
                median_ms=round(statistics.median(r['ms'] for r in rows),1),
                median_cited_ms=round(statistics.median(r['ms'] for r in rows if r['pred']),1) if cited else None)


def compare(models,cases):
    results=[]
    # Rotate the first profile across questions to reduce systematic order effects.
    names=list(models)
    for i,row in enumerate(cases):
        pos=i%len(names)
        for name in names[pos:]+names[:pos]:
            begin=time.perf_counter()
            r=models[name].answer(row['question'])
            elapsed=(time.perf_counter()-begin)*1000
            if '不可用' in r['mode']:
                raise RuntimeError('No model response; do not count silent fallback')
            pred=[d['id'] for d in r['sources']]
            results.append(dict(**row,profile=name,pred=pred,mode=r['mode'],answer=r['answer'],ms=round(elapsed,2)))
    return results


def main():
    data=(ROOT/'tests/faq_blind.jsonl').read_bytes().replace(b'\r\n',b'\n')
    assert hashlib.sha256(data).hexdigest()==DIGEST
    cases=[json.loads(line) for line in data.splitlines()]
    assert len(set(r['question'] for r in cases))==48
    a=Assistant()
    b=RankedAssistant(extra=False)
    c=RankedAssistant(extra=True,cross=b.cross)
    assert [d['id'] for d in a.faq]==[d['id'] for d in b.faq]
    assert len(a.faq)==70 and len(c.faq)==95
    models={'V5':a,'V6-fixed':b,'V6-expanded':c}
    server=start(large=True)
    try:
        for model in models.values():
            model.answer('备份恢复演练有什么用？')
        rows=compare(models,cases)
        dev_cases=[dict(group='dev',**case) for case in read_lines('test.jsonl') if case['ids'] and case['ids'][0].startswith('K')]
        dev=compare(models,dev_cases)
    finally:
        server.terminate()
        server.wait(timeout=10)
    summary={'sha256':DIGEST}
    for name in models:
        summary[name]={group:score([r for r in rows if r['profile']==name and group in ('all',r['group'])])
                       for group in ['all','core','guide','defense','outside','near']}
        summary[name]['dev16']=score([r for r in dev if r['profile']==name])
        print(name,summary[name]['all'])
    OUT.mkdir(exist_ok=True)
    (OUT/'faq-dev.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in dev),encoding='utf8')
    (OUT/'faq-comparison.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    (OUT/'faq-comparison.json').write_text(json.dumps(summary,indent=2),encoding='utf8')


if __name__=='__main__':main()
