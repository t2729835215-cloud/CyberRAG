"""Compare the two deployment profiles on identical local, public FAQ evidence. Not a general QA benchmark."""
import json, time, statistics
from run import start
import os
from indexer import ROOT,read_lines
from hybrid import evidence_answer
from dialogue import Assistant
def main():
    engine=Assistant()  # pinned V5 retriever and original 70 FAQ documents
    test=[q for q in read_lines('test.jsonl') if q['ids'] and q['ids'][0].startswith('K')]
    assert len(test)==16
    report={}
    for large in (True,False):
        since=time.perf_counter()
        proc=start(large=large)
        try:
            load=time.perf_counter()-since
            info=dict(model=os.environ['CYBERRAG_MODEL'],backend=os.environ['CYBERRAG_BACKEND'],context=int(os.environ['CYBERRAG_CONTEXT']))
            rows=[]
            for case in test:
                before=time.perf_counter()
                answer=evidence_answer(engine,case['question'])
                elapsed=time.perf_counter()-before
                assert '不可用' not in answer['mode']
                ids=[d['id'] for d in answer['sources']]
                rows.append(dict(question=case['question'],gold=case['ids'],predicted=ids,mode=answer['mode'],answer=answer['answer'],seconds=round(elapsed,3),strict=ids==case['ids'] and all(t in answer['answer'] for t in case['answers'])))
            timed=[r['seconds'] for r in rows if r['predicted']]
            info.update(load_seconds=round(load,2),n=len(rows),answered=len(timed),selected=sum('选句' in r['mode'] for r in rows),strict=sum(r['strict'] for r in rows),median_answer_seconds=round(statistics.median(timed),3))
            print(info,flush=True)
            report[info['model']]=dict(summary=info,rows=rows)
        finally:
            proc.terminate()
            proc.wait(timeout=10)
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results'/'profiles.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
