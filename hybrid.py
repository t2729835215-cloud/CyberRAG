"""V3: keep the original sparse index untouched. Embed only the small FAQ and policy vocabulary."""
import json
import re
import sys
from indexer import ROOT, clean, np, terms
from states import states
from make_data import ASK, POLICIES
from rag import Search, query_for, post, prompt_for
import requests

VENDOR = ROOT/'runtime'/'vendor'
if VENDOR.is_dir():
    sys.path.insert(0,str(VENDOR))


class Encoder:
    def __init__(self):
        from tokenizers import BertWordPieceTokenizer
        import onnxruntime as ort
        base = ROOT/'runtime'/'bge'
        self.tokenizer = BertWordPieceTokenizer(str(base/'vocab.txt'),lowercase=True)
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=512)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        self.session = ort.InferenceSession(str(base/'model_quantized.onnx'),opts,providers=['CPUExecutionProvider'])

    def encode(self, texts):
        enc = self.tokenizer.encode_batch(texts)
        batch = {k:np.asarray([getattr(t,prop) for t in enc],dtype=np.int64) for k,prop in
                 [('input_ids','ids'),('attention_mask','attention_mask'),('token_type_ids','type_ids')]}
        x = self.session.run(None,{a.name:batch[a.name] for a in self.session.get_inputs()})[0]
        if x.ndim==3:
            x=x[:,0,:]
        return x / np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-8)


# Synonyms from the published development generator are training vocabulary, not blind data.
def dictionaries():
    for num,((topic,_,_,raw),ask) in enumerate(zip(POLICIES,ASK),1):
        slots=[]
        for block,aliases in zip(raw.strip().split('|'),ask[1:5]):
            labels=[line.split()[0] for line in block.strip().splitlines()]
            slots.append([(label,alias.lower()) for label,alias in zip(labels,aliases.split())])
        yield 'P'+str(num),topic,ask[0],slots


FIELDS = [('业务对象','业务类型','副本类型','校验或演练状态'),('数据类别','用途','渠道','审批状态'),
          ('日志类型','环境','存储方式','当前状态'),('人员或账号','权限类型','所属平台','复核状态'),
          ('终端类型','更新优先级','所在场地','变更状态')]


class Hybrid:
    def __init__(self, flexible=True, extra_files=()):
        self.flexible = flexible
        self.base = Search()
        self.by_id = {d['id']:d for d in self.base.rows}
        self.faq = [d for d in self.base.rows if not d['id'].startswith('P')]
        for name in ('defense.jsonl',*extra_files):
            extra=ROOT/'resources'/name
            if extra.exists():
                self.faq.extend(json.loads(line) for line in extra.read_text(encoding='utf-8').splitlines() if line.strip())
        self.encoder=Encoder()
        self.lex = list(dictionaries())
        self.keywords = [set(terms(d['title']+' '+d['text'])) for d in self.faq]
        descriptions=[d['title']+'。'+d['text'] for d in self.faq]
        self.vectors=np.vstack([self.encoder.encode(descriptions[i:i+8]) for i in range(0,len(descriptions),8)])
        self.titles=self.encoder.encode([d['title'] for d in self.faq])

    def policy(self,q):
        candidates=[]
        for num,(prefix,topic,alias,slots) in enumerate(self.lex):
            found=[]
            for axis in slots:
                hits=[]
                for idx,(label,syn) in enumerate(axis,1):
                    for word in {label,syn}:
                        if word in q:
                            hits.append((word,idx))
                # Ignore e.g. 个人信息 nested within 敏感个人信息.
                choices={idx for word,idx in hits if not any(word!=w and word in w for w,_ in hits)}
                found.append(choices)
            if self.flexible and sum(bool(c) for c in found[:3])>=2:
                found[3]=states(num,q,found[3])
            strength=sum(bool(c) for c in found)
            if strength>=2 or (('模拟' in q or '内规' in q) and (topic in q or alias in q or strength)):
                candidates.append((strength,num,found))
        if not candidates:
            return ([], '请说明要查询的模拟制度类别和具体情境。') if '内规' in q or '模拟制度' in q else None
        candidates.sort(key=lambda x:-x[0])
        strength,num,found=candidates[0]
        if len(candidates)>1 and candidates[1][0]==strength:
            return [],'问题中包含多个制度场景，请分开提问。'
        prefix,topic,_,slots=self.lex[num]
        missing=[]
        for i,choices in enumerate(found):
            if len(choices)!=1:
                missing.append(FIELDS[num][i]+'（如'+ '、'.join(x[0] for x in slots[i][:2])+'）')
        if missing:
            return [],f'查询模拟内规「{topic}」还需要确认：'+'；'.join(missing)+'。请补充这些条件。'
        ident=prefix+'-'+''.join(str(next(iter(c))) for c in found)
        return [dict(self.by_id[ident],score=1.0)],''

    def retrieve(self,q):
        q=clean(q).lower()
        if not q:
            return [],'请输入具体问题。'
        match=self.policy(q)
        if match is not None:
            return match
        q=re.sub(r'\bmfa\b','多因素认证',q)
        if re.search('离职|离岗|员工离开',q) and re.search('交接|账号|账户|权限|停用',q):
            q+=' 离职交接 停用主账号'
        emb=self.encoder.encode([q])[0]
        semantic=.65*(self.vectors@emb)+.35*(self.titles@emb)
        words=set(terms(q))
        overlap=np.array([len(words & keys)/max(1,len(words)) for keys in self.keywords])
        scores=.78*semantic+.22*overlap
        idx=int(scores.argmax())
        if semantic[idx]<.56 or (semantic[idx]<.67 and overlap[idx]<.08):
            return [],'知识库没有足够的相关证据。请换一种问法，或说明需要了解的安全防护场景。'
        return [dict(self.faq[idx],score=round(float(scores[idx]),4))],''


def evidence_answer(engine,q,history=(),llm=True):
    query=query_for(q,history)
    if history and '还需要确认' in history[-1]['content']:
        prior=[]
        for msg in reversed(history):
            if msg['role']=='assistant' and '还需要确认' not in msg['content']:
                break
            if msg['role']=='user':
                prior.append(msg['content'])
        query=' '.join(list(reversed(prior[:4]))+[q])
    sources,note=engine.retrieve(query)
    if not sources:
        return dict(answer=note,sources=[],mode='补充条件' if '确认' in note else '证据不足')
    doc=sources[0]
    text=doc['text']
    if doc['id'].startswith('P'):
        return dict(answer=text+' [1]',sources=sources,mode='模拟内规 · 四项核对原文')
    # Extractive RAG: Qwen selects relevant sentences, never rewrites facts or negations.
    parts=[s for s in re.split(r'(?<=[。！？])',text) if s.strip()]
    answer,mode,tokens=text,'证据摘录',0
    if llm and len(parts)>1:
        try:
            numbered='\n'.join(f'{i}. {s}' for i,s in enumerate(parts,1))
            prompt,tokens=prompt_for(q+' 请只输出能完整回答问题的证据句编号，用英文逗号分隔。如 1,2。不要改写。',history,numbered)
            result=post('/completion',dict(prompt=prompt,temperature=0,n_predict=32,seed=73,stop=['<|im_end|>']))['content'].strip()
            if re.fullmatch(r'[1-9](?:\s*[,，、]\s*[1-9])*',result):
                selected={int(x)-1 for x in re.findall(r'\d',result)}
                if max(selected)<len(parts):
                    selected.update(i for i,s in enumerate(parts) if re.search('不|避免|除非|禁止|切勿|仅|务必|不能|前提|否则',s))
                    answer=''.join(parts[i] for i in sorted(selected))
                    mode='Qwen3 · 证据选句'
        except (requests.RequestException,ValueError,KeyError):
            mode='模型不可用 · 证据摘录'
    return dict(answer=answer+' [1]',sources=sources,mode=mode,prompt_tokens=tokens)
