"""Deterministic baseline/optimized comparison. No training on evaluation answers."""
import json, random, re
from indexer import ROOT, read_lines
from rag import Search, respond, prompt_for, post
from run import start

OUT = ROOT/'results'


def cases():
    # Separate exact-label control, different phrasing from the paraphrase pool.
    rng = random.Random(2026)
    pool = list(read_lines('test.jsonl'))
    used = {i for case in pool for i in case['ids']}
    for topic in range(1,6):
        docs = [d for d in read_lines('docs.jsonl') if d['id'].startswith('P'+str(topic)) and d['id'] not in used]
        for d in rng.sample(docs,8):
            labels = d['title'].split('｜')[1].split(' / ')
            rng.shuffle(labels)
            actions = [s.split('：')[-1] for s in d['text'].split('。')[1].split('；')]
            actions.append(d['text'].split('，应')[1].split('。')[0])
            yield 'control',dict(question='以下模拟条件同时成立：'+'，'.join(labels)+'。请列出三项常规要求和当前处置决定。',answers=actions,ids=[d['id']])
    for case in pool:
        yield ('outside' if not case['ids'] else 'policy' if case['ids'][0].startswith('P') else 'general'),case


def grade(case,result):
    pred = {result['sources'][int(i)-1]['id'] for i in re.findall(r'\[(\d+)\]',result['answer']) if 1<=int(i)<=len(result['sources'])}
    gold = set(case['ids'])
    correct = all(p in result['answer'] for p in case['answers']) and bool(pred) if gold else not result['sources']
    return dict(correct=int(correct), hit=int(bool(pred & gold)), cited=len(pred), gold=len(gold), unsupported=int(bool(pred-gold)))


def metrics(rows):
    total = lambda k: sum(r[k] for r in rows)
    return dict(n=len(rows),accuracy=total('correct')/len(rows),citation_f1=2*total('hit')/max(1,total('gold')+total('cited')),wrong_source=total('unsupported')/max(1,total('cited')),refusal=1-total('cited')/len(rows),generated=sum(r['mode'].startswith('Qwen') for r in rows))


def save(rows):
    summary = {}
    for version in ('base','improved'):
        for group in ('all','control','policy','general','outside'):
            subset = [r for r in rows if r['version']==version and group in ('all',r['group'])]
            if subset:
                summary[version+'-'+group] = metrics(subset)
    (OUT/'metrics.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="680" height="310"><rect width="100%" height="100%" fill="white"/>']
    for j,version in enumerate(('base','improved')):
        x = 190 + 310*j
        svg.append(f'<text x="{x}" y="285" text-anchor="middle">{version}</text>')
    for i,(key,color) in enumerate(zip(['accuracy','citation_f1','wrong_source'],['#065eb0','#008460','#b23b33'])):
        svg.append(f'<text x="{40+i*210}" y="24" fill="{color}">{key}</text>')
        y1,y2 = [250-190*summary[v+'-all'][key] for v in ('base','improved')]
        svg.append(f'<path d="M190 {y1} L500 {y2}" stroke="{color}" stroke-width="3"/>')
        for x,y,anchor in [(180,y1,'end'),(510,y2,'start')]:
            svg.append(f'<text x="{x}" y="{y+5}" text-anchor="{anchor}" fill="{color}">{(250-y)/1.9:.1f}%</text>')
    (OUT/'comparison.svg').write_text(''.join(svg)+'</svg>',encoding='utf-8')
    print(summary['base-all'],summary['improved-all'],flush=True)


def main():
    OUT.mkdir(exist_ok=True)
    engine=Search()
    proc=start()
    try:
        from fastapi.testclient import TestClient
        import app as web
        from functools import partial
        web.engine = engine
        web.respond = partial(respond,improved=True)
        client=TestClient(web.app)
        assert client.get('/').status_code==200
        q='什么是多因素认证？'
        first=client.post('/ask',json={'question':q}).json()
        assert first['mode'].startswith('Qwen'),first
        history=[{'role':'user','content':q},{'role':'assistant','content':first['answer']}]
        follow=client.post('/ask',json={'question':'那密码和安全问题算吗？','history':history}).json()
        assert follow['sources'] and follow['sources'][0]['id']=='K009'
        prompt,n=prompt_for(q,[{'role':'user','content':'安全日志管理与备份。'*15000}],first['sources'][0]['text'])
        assert 32768<n<=40000,n
        (OUT/'smoke.json').write_text(json.dumps(dict(first=first,follow=follow,serialized_tokens=n),ensure_ascii=False,indent=2),encoding='utf-8')
        print('Smoke passed, serialized tokens:',n,flush=True)
        rows=[]
        with (OUT/'predictions.jsonl').open('w',encoding='utf-8') as f:
            for group,case in cases():
                for version in ('base','improved'):
                    r=respond(engine,case['question'],improved=version=='improved')
                    if '不可用' in r['mode']:
                        raise RuntimeError('Model unavailable')
                    row=dict(version=version,group=group,**case,**r,**grade(case,r))
                    rows.append(row)
                    print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
                if len(rows)%40==0:
                    print('Completed',len(rows),flush=True)
        save(rows)
    finally:
        proc.terminate()


if __name__=='__main__':
    main()
