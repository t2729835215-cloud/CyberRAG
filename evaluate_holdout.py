"""Frozen holdout. Run once after fixing the V3 implementation; do not tune on these questions."""
from collections import Counter
from hashlib import sha256
import json
from evaluate import OUT, grade, metrics, cases
from hybrid import Hybrid, evidence_answer, ROOT
from rag import respond
from run import start


def main():
    path=ROOT/'tests'/'holdout.jsonl'
    digest=sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    assert digest=='dbd6b36d442a5996df281f4409d2e857bf50bec469681820db4e9d43d65fd344'
    questions=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    assert not {q['question'] for q in questions} & {c['question'] for _,c in cases()}
    from fastapi.testclient import TestClient
    from app import app,engine
    assert isinstance(engine,Hybrid)
    engine.flexible=False  # reproduce frozen V3 rather than V3.1
    client=TestClient(app)
    samples=client.get('/examples').json()
    assert len(samples)==25
    OUT.mkdir(exist_ok=True)
    rows=[]
    server=start()
    try:
        check=client.post('/ask',json={'question':samples[0]}).json()
        assert check['sources'][0]['id']=='D001' and '不可用' not in check['mode'],check
        query='模拟内规：订单库、核心交易、本地快照。'
        first=client.post('/ask',json={'question':query}).json()
        assert not first['sources'] and '确认' in first['answer']
        follow=client.post('/ask',json={'question':'演练通过','history':[{'role':'user','content':query},{'role':'assistant','content':first['answer']}]}).json()
        assert follow['sources'][0]['id']=='P1-1111'
        for case in questions:
            q=case['question']
            for version,output in [('v2',respond(engine.base,q)),('v3',evidence_answer(engine,q))]:
                assert '不可用' not in output['mode']
                rows.append(dict(version=version,**case,**output,**grade(case,output)))
    finally:
        server.terminate()
    results={'sha256':digest,'smoke':[check,first,follow]}
    for ver in ('v2','v3'):
        subset=[r for r in rows if r['version']==ver]
        results[ver]={group:metrics([r for r in subset if group in ('all',r['group'])]) for group in ['all','policy','general','incomplete','outside']}
        results[ver]['modes']=dict(Counter(r['mode'] for r in subset))
        print(ver,results[ver]['all'],results[ver]['modes'])
    (OUT/'holdout.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    (OUT/'holdout.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
