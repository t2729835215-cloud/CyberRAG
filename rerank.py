"""Two-stage FAQ retrieval. Never apply the cross-encoder to personal files."""
from threading import Lock
import re
from dialogue import Assistant
from hybrid import np, terms, clean
from setup_v6 import DIR


class Reranker:
    def __init__(self):
        from tokenizers import Tokenizer
        import onnxruntime as ort
        self.tokenizer=Tokenizer.from_file(str(DIR/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=384)
        self.tokenizer.enable_padding(pad_id=1,pad_token='<pad>')
        cfg=ort.SessionOptions()
        cfg.intra_op_num_threads=4
        cfg.inter_op_num_threads=1
        cfg.enable_cpu_mem_arena=False
        self.model=ort.InferenceSession(str(DIR/'model_quantized.onnx'),cfg,providers=['CPUExecutionProvider'])
        self.lock=Lock()

    def score(self,q,docs):
        with self.lock:
            tokens=self.tokenizer.encode_batch([(q[:512],d['title']+'。'+d['text']) for d in docs])
            fields={'input_ids':'ids','attention_mask':'attention_mask','token_type_ids':'type_ids'}
            batch={key.name:np.array([getattr(x,fields[key.name]) for x in tokens],dtype=np.int64) for key in self.model.get_inputs()}
            return self.model.run(None,batch)[0].reshape(-1)


class RankedAssistant(Assistant):
    def __init__(self,extra=True,cross=None,campus=False):
        files=('guide.jsonl','learn.jsonl') if extra else ('guide.jsonl',)
        super().__init__(extra_files=files+('campus.jsonl','campus_plus.jsonl','public_v11.jsonl') if campus else files)
        self.cross=cross if cross is not None else Reranker()

    def retrieve(self,q):
        q=clean(q).lower()
        match=self.policy(q)
        if match is not None:
            return match
        if not q:
            return [],'请输入具体问题。'
        ranked=self.candidates(q)
        doc,logit,semantic,overlap=ranked[0]
        gap=logit-ranked[1][1]
        # Development-only calibration. A low logit requires decisive separation.
        if logit < -1.55 or (logit<0 and gap<1.25) or (semantic<.43 and overlap<.04):
            return [],'目前没有足够可靠的资料。请补充设备、产品或具体场景，或从首页按分类查找。'
        score=1/(1+np.exp(-np.clip(logit,-30,30)))
        return [dict(doc,score=round(float(score),4),method='BGE 重排',candidates=len(ranked))],''

    def candidates(self,q):
        q=clean(q).lower()
        q=re.sub(r'\bmfa\b','多因素认证',q)
        vector=self.encoder.encode([q])[0]
        body=self.vectors@vector
        title=self.titles@vector
        semantic=.75*body+.25*title
        words=set(terms(q))
        overlap=np.array([len(words & keys)/max(1,len(words)) for keys in self.keywords])
        primary=.84*semantic+.16*overlap
        ids=list(np.argsort(-primary)[:6])
        for order in (body,title,overlap):
            best=int(order.argmax())
            if order[best]>0 and best not in ids:ids.append(best)
        logits=self.cross.score(q,[self.faq[i] for i in ids])
        ranked=[(self.faq[i],float(logit),float(semantic[i]),float(overlap[i])) for i,logit in zip(ids,logits)]
        return sorted(ranked,key=lambda x:-x[1])


if __name__=='__main__':
    from indexer import read_lines
    engine=RankedAssistant(extra=False)
    for row in read_lines('test.jsonl'):
        if row['ids'] and not row['ids'][0].startswith('K'):continue
        ranked=engine.candidates(row['question'])
        print(row['ids'] or '-',[(d['id'],round(l,2),round(s,2),round(o,2)) for d,l,s,o in ranked[:2]],flush=True)
