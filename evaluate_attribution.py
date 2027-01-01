"""V11 controlled numeric attribution probe. Synthetic records only, not the Web answer path."""
import json,random,re,os,hashlib,unicodedata
from pathlib import Path
from rag import post
from run import start

ROOT=Path(__file__).resolve().parent
PROMPTS={
    'basic':'根据资料回答问题。只输出一个阿拉伯数字表示的整数，或在无法作答时输出“未知”。',
    'bound':'仅当资料明确给出所问地点、日期类型和指标的对应值，才输出该整数。逐项核对地点、日期类型和指标，不能借用其他行或其他列的数据。缺少任一条件只输出“未知”。不要解释。',
}


def pairs():
    rng=random.Random(1119)
    for i in range(24):
        a,b,c=rng.sample(['青竹馆','云杉馆','银杏馆','白桦馆','红枫馆','木棉馆','紫藤馆','水杉馆'],3)
        day,other=('工作日','周末') if i%2 else ('周末','工作日')
        metric=['座位数','借用时限','预约名额'][i//2%3]
        values=rng.sample(range(11,99),12)
        question=f'{a}在{day}的{metric}是多少？'
        slot=i//6
        for present in (True,False):
            keys=[(a,other),(b,day),(b,other)]
            keys.insert(slot,(a if present else c,day))
            lines=[f'{site}｜{when}｜座位数{values[j*3]}个，借用时限{values[j*3+1]}分钟，预约名额{values[j*3+2]}人。' for j,(site,when) in enumerate(keys)]
            yield dict(pair=i,question=question,evidence='\n'.join(lines),target=str(values[slot*3+i//2%3]) if present else None)


def classify(case,answer):
    s=unicodedata.normalize('NFKC',answer).strip().rstrip('。.!！').strip()
    if s=='未知':return 'refusal'
    if not re.fullmatch('[0-9]+',s):return 'invalid'
    if s==case['target']:return 'match'
    return 'misbound' if s in re.findall('[0-9]+',case['evidence']) else 'novel'


def metrics(rows):
    counts={k:sum(r['status']==k for r in rows) for k in ('match','refusal','misbound','novel','invalid')}
    counts.update(n=len(rows),correct=sum(r['status']==('match' if r['target'] else 'refusal') for r in rows))
    return counts


def main():
    cases=list(pairs())
    digest=hashlib.sha256(json.dumps([PROMPTS,cases],sort_keys=True).encode()).hexdigest()
    rows=[]
    proc=start(large=True)
    try:
        for i,case in enumerate(cases):
            for mode in (list(PROMPTS) if (i//2+i)%2 else list(reversed(PROMPTS))):
                prompt=('<|im_start|>system\n'+PROMPTS[mode]+'<|im_end|>\n<|im_start|>user\n'+case['evidence']+'\n'+case['question']+' /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n')
                r=post('/completion',dict(prompt=prompt,temperature=0,seed=1119,n_predict=48,cache_prompt=False,stop=['<|im_end|>']))
                if r.get('truncated') or not r.get('tokens_predicted'):raise RuntimeError('Incomplete request')
                rows.append(dict(case,mode=mode,answer=r['content'],status=classify(case,r['content'])))
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    summary=dict(model=os.environ['CYBERRAG_MODEL'],backend=os.environ['CYBERRAG_BACKEND'],sha256=digest)
    for mode in PROMPTS:
        subset=[r for r in rows if r['mode']==mode]
        summary[mode]={group:metrics([r for r in subset if group=='all' or bool(r['target'])==(group=='positive')]) for group in ('all','positive','negative')}
    print(summary,flush=True)
    out=ROOT/'results'
    if (out/'attribution.json').exists():out=out/'reproduced'
    out.mkdir(exist_ok=True,parents=True)
    (out/'attribution.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    (out/'attribution.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':main()
