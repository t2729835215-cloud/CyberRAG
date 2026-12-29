"""Run after evaluate.py. Keep first iteration intact and save V2 separately."""
import json
from evaluate import OUT, cases, grade, metrics
from run import start
from rag import Search, respond
from audit import audit


def main():
    audit()
    engine = Search()
    proc = start()
    rows = []
    try:
        history = [{'role':'user','content':'什么是多因素认证？'}]
        follow = respond(engine,'那密码和安全问题算吗？',history)
        assert '不等于两类因素' in follow['answer']
        (OUT/'follow-v2.json').write_text(json.dumps(follow,ensure_ascii=False,indent=2),encoding='utf-8')
        with (OUT/'v2.jsonl').open('w',encoding='utf-8') as stream:
            for group,case in cases():
                r = respond(engine,case['question'])
                if '不可用' in r['mode']:
                    raise RuntimeError('Model unavailable')
                row = dict(version='v2',group=group,**case,**r,**grade(case,r))
                rows.append(row)
                print(json.dumps(row,ensure_ascii=False),file=stream,flush=True)
        summary = {g:metrics([r for r in rows if g in ('all',r['group'])]) for g in ('all','control','policy','general','outside')}
        (OUT/'v2.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
        audit('v2.jsonl',('v2',),'audit-v2.json')
        print(summary)
    finally:
        proc.terminate()


if __name__=='__main__':
    main()
