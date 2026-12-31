"""Direct llama.cpp generation on deterministic synthetic campus notices. No retrieval or truncation."""
from pathlib import Path
import argparse,hashlib,json,os,random,re,time
import requests
from run import start
from rag import MODEL

OUT=Path(__file__).resolve().parent/'results'
INSTRUCTION='你是校务记录查询助手。只根据记录回答问题。答案只输出一组六位数字，找不到时输出未知。'
HEAD='<|im_start|>system\n'+INSTRUCTION+'<|im_end|>\n<|im_start|>user\n校务归档记录如下。\n'
TAIL='\n请查找“银杏馆蓝鲸项目”的唯一归档编号是多少？只写六位数字。/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'


def request(path,**body):
    with requests.Session() as client:
        client.trust_env=False
        result=client.post(MODEL+path,json=body,allow_redirects=False,timeout=(3,1200))
        result.raise_for_status()
        return result.json()


def tokens(s):
    return request('/tokenize',content=s,parse_special=True,add_special=False)['tokens']


def notices(seed):
    rng=random.Random(seed)
    number=str(rng.randrange(100000,1000000))
    records=[]
    while len(records)<1600:
        place=rng.choice(['图书馆','实验楼','文印室','档案馆','教学楼','行政楼','校史馆','学生活动中心'])
        task=rng.choice(['盘点资产','复核资料目录','整理设备清单','复查备份记录','更新联系名册','归还借用器材','检查资料保管期限'])
        code=str(rng.randrange(100000,1000000))
        if code!=number:
            records.append(f'{place}第{len(records)+1}组：{task}，归档编号为{code}。\n')
    return number,records


def probe(seed,position,long,absent=False):
    expected,records=notices(seed)
    target='【银杏馆蓝鲸项目】归档编号为'+expected+'。\n'
    if absent:
        target=''
        expected='未知'
    # Select whole lines before adding the target, never slice model inputs.
    if long:
        count=int(34000*len(records)/len(tokens(''.join(records))))
    else:
        count=20
    at=round(count*position)
    before=HEAD+''.join(records[:at])
    prompt=before+target+''.join(records[at:count])+TAIL
    ids=tokens(prompt)
    assert (32768<len(ids)<35000 if long else len(ids)<1500)
    assert (prompt.count('银杏馆蓝鲸项目')==1 if absent else prompt.count(expected)==1)
    offset=len(tokens(before))
    then=time.perf_counter()
    result=request('/completion',prompt=ids,temperature=0,seed=17,n_predict=24,cache_prompt=False,stop=['<|im_end|>'])
    elapsed=time.perf_counter()-then
    actual=result.get('tokens_evaluated',result.get('timings',{}).get('prompt_n'))
    if actual!=len(ids) or result.get('truncated') or not result.get('tokens_predicted'):
        raise RuntimeError(f'Incomplete generation: expected={len(ids)}, actual={actual}, predicted={result.get("tokens_predicted")}')
    answer=result['content'].strip()
    row=dict(seed=seed,position=position,kind='long' if long else 'short',prompt_tokens=len(ids),
             evaluated=actual,offset=offset,generated=result['tokens_predicted'],expected=expected,answer=answer,
             exact=answer==expected,contains=bool(re.search(r'(?<!\d)'+expected+r'(?!\d)',answer)),
             sha256=hashlib.sha256(prompt.encode()).hexdigest(),seconds=round(elapsed,3))
    print(row,flush=True)
    return row


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cpu',action='store_true')
    parser.add_argument('--verify',action='store_true',help='New seeds, long first and absent-target controls')
    args=parser.parse_args()
    proc=start(long_gpu=not args.cpu)
    try:
        report=dict(model=os.environ['CYBERRAG_MODEL'],backend=os.environ['CYBERRAG_BACKEND'],context=int(os.environ['CYBERRAG_CONTEXT']),rows=[])
        if args.verify:
            for i,position in enumerate((.05,.5,.95)):
                for long in (True,False):
                    report['rows'].append(probe(9200+i,position,long))
            for long in (True,False):
                report['rows'].append(probe(9300,.5,long,absent=True))
        else:
            for repeat in range(2):
                for i,position in enumerate((.05,.5,.95)):
                    for long in (False,True):
                        report['rows'].append(probe(8120+repeat*3+i,position,long))
        OUT.mkdir(exist_ok=True)
        name='long-verify.json' if args.verify else 'long-context.json'
        (OUT/name).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__=='__main__':main()
