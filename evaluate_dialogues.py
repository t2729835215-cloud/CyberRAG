"""Paired policy dialogue benchmark. No Qwen decoding: compare the retrieval and clarification paths."""
import json, hashlib
from hybrid import FIELDS, Hybrid, ROOT, evidence_answer
from dialogue import Assistant


def run(engine,case):
    history=[]
    trace=[]
    for text,expected in zip(case['turns'],case['missing']):
        if isinstance(engine,Assistant):
            result=engine.answer(text,history,llm=False)
        else:
            result=evidence_answer(engine,text,history,llm=False)
        history.extend([dict(role='user',content=text),dict(role='assistant',content=result['answer'])])
        missing=result.get('missing')
        if missing is None:
            missing=[]
            for i,(_,topic,_,_) in enumerate(engine.lex):
                if f'「{topic}」' in result['answer']:
                    missing=[j for j,v in enumerate(FIELDS[i]) if v+'（如' in result['answer']]
                    break
        ids=[s['id'] for s in result['sources']]
        trace.append(dict(user=text,expected=expected,actual=missing,ids=ids,answer=result['answer'],
                          fields_ok=sorted(missing)==sorted(expected) and not ids if expected else ids==[case['id']]))
    return trace


def main():
    raw=(ROOT/'tests/dialogues.jsonl').read_bytes().replace(b'\r\n',b'\n')
    digest=hashlib.sha256(raw).hexdigest()
    assert digest=='2afb2754c0684357619847170baaef59975a6542490ca3188c3d0895dd7d4a49'
    cases=[json.loads(line) for line in raw.splitlines()]
    assert len(cases)==30
    out=ROOT/'results'
    out.mkdir(exist_ok=True)
    details=[]
    scores={'sha256':digest}
    for name,engine in [('V3.1',Hybrid()),('V4',Assistant(guard=False))]:
        subset=[]
        for case in cases:
            assert len(case['turns'])==len(case['missing']) and (not case['missing'][-1])==bool(case['id'])
            if case['id']:
                assert case['id'] in engine.by_id
            trace=run(engine,case)
            row=dict(version=name,group=case['group'],target=case['id'],trace=trace)
            subset.append(row)
            details.append(row)
        pending=[turn for r in subset for turn in r['trace'] if turn['expected']]
        complete=[r for r in subset if r['target']]
        scores[name]=dict(complete=len(complete),resolved=sum(r['trace'][-1]['ids']==[r['target']] for r in complete),
            wrong=sum(bool(r['trace'][-1]['ids']) and r['trace'][-1]['ids']!=[r['target']] for r in complete),
            pending=len(pending),fields_ok=sum(t['fields_ok'] for t in pending),premature=sum(bool(t['ids']) for t in pending),
            end_to_end=sum(all(t['fields_ok'] for t in r['trace']) for r in subset),
            **{group+'_held':sum(not r['trace'][-1]['ids'] for r in subset if r['group']==group) for group in ['incomplete','conflict']})
    print(scores)
    (out/'dialogues.json').write_text(json.dumps(scores,indent=2),encoding='utf8')
    (out/'dialogues.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in details),encoding='utf8')


if __name__=='__main__':
    main()
