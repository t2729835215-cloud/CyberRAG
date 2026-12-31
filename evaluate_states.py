"""Paired retrieval-only evaluation; no generation, no question-dependent tuning."""
import json, hashlib
from evaluate import ROOT, OUT, grade, metrics
from hybrid import Hybrid, evidence_answer


def main():
    model=Hybrid()
    summary={}
    rows=[]
    seen=set()
    for split in ('holdout','blind2'):
        path=ROOT/'tests'/(split+'.jsonl')
        corpus=[json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
        assert len(corpus)==(35 if split=='holdout' else 30)
        digest=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        if split=='blind2':
            assert digest=='9e391bc304edd714bc0ceda1e974369698391bd9ca7374499a17213d13c12212'
        summary[split]={'sha256':digest}
        for item in corpus:
            assert item['question'] not in seen
            seen.add(item['question'])
            if item['group'] not in ('policy','incomplete'):
                continue
            assert bool(item['ids'])==(item['group']=='policy')
            for phrase in item['answers']:
                assert any(phrase in model.by_id[identifier]['text'] for identifier in item['ids'])
            for version in ['v3','v3.1']:
                model.flexible=version=='v3.1'
                result=evidence_answer(model,item['question'],llm=False)
                rows.append(dict(split=split,version=version,**item,**result,**grade(item,result)))
        for version in ['v3','v3.1']:
            sample=[r for r in rows if r['split']==split and r['version']==version]
            policy=[r for r in sample if r['gold']]
            incomplete=[r for r in sample if not r['gold']]
            score=dict(policy_n=len(policy),correct_id=sum(r['hit'] for r in policy),wrong_id=sum(r['unsupported'] for r in policy),incomplete_n=len(incomplete),clarified=sum(r['mode']=='补充条件' for r in incomplete),incomplete_answered=sum(r['cited'] for r in incomplete),citation_f1=metrics(sample)['citation_f1'])
            summary[split][version]=score
            print(split,version,score)
    OUT.mkdir(exist_ok=True)
    (OUT/'states.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    (OUT/'states.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')


if __name__=='__main__':
    main()
