"""Local multi-file search. No persistence, model HTTP calls or public corpus fallback."""
from pathlib import PureWindowsPath
import re
import unicodedata
from collections import Counter
import numpy as np
from support_gate import missing_support
from personal import MAX_BYTES, parse_document, rank_document, _terms

MAX_TOTAL=6*1024*1024
MAX_FILES=5


def parse_batch(files):
    if not 1<=len(files)<=MAX_FILES:
        raise ValueError('一次请选择 1 至 5 份文件。')
    if sum(len(raw) for _,raw in files)>MAX_TOTAL:
        raise ValueError('文件合计不得超过 6 MiB。')
    names=set()
    groups=[]
    for i,(name,raw) in enumerate(files,1):
        name=PureWindowsPath(name).name
        key=unicodedata.normalize('NFKC',name).casefold()
        if key in names:
            raise ValueError('同一会话的文件名不能重复，请重命名后再试。')
        names.add(key)
        if not raw or len(raw)>MAX_BYTES:
            raise ValueError(f'第 {i} 份文件为空或超过 2 MiB。')
        try:
            chunks=parse_document(name,raw)
        except ValueError as exc:
            raise ValueError(f'第 {i} 份文件：{exc}') from None
        groups.append([dict(chunk,filename=name,id=f'F{i}-{chunk["id"]}') for chunk in chunks])
    return groups


def choose_chunks(question,groups,encoder):
    if len(groups)==1:
        return rank_document(question,groups[0],encoder)
    # Weight terms shared by many chunks less, retaining a quota per file before ranking.
    q=re.sub(r'请问|请根据|分别|列出|告诉我|需要|如何|怎么|什么|是否|多少|哪些|为什么|可以|的|吗|呢',' ',question)
    words,chars=_terms(q)
    if not words:
        return []
    parts=[]
    freq=Counter()
    for docs in groups:
        matches=[]
        for doc in docs:
            keys,letters=_terms(doc['text'])
            hit=words & keys
            freq.update(hit)
            if hit:
                matches.append((doc,hit,len(letters & chars)/max(1,len(chars))))
        parts.append(matches)
    n=sum(map(len,groups))
    weights={term:1+np.log((1+n)/(1+freq[term])) for term in words}
    total=sum(weights[k] for k in sorted(weights))
    compare=bool(re.search('分别|对比|比较|各自|有何不同|哪些文件|异同|每份|汇总',question))
    def coverage(hits):
        return sum(weights[w] for w in sorted(hits))/total
    candidates=[]
    for matches in parts:
        matches.sort(key=lambda row:-coverage(row[1]))
        candidates.extend(matches[:5])
    if not candidates:
        return []
    vector=encoder.encode([question])[0]
    ranked=[]
    for start in range(0,len(candidates),6):
        batch=candidates[start:start+6]
        scores=encoder.encode([row[0]['text'] for row in batch])@vector
        for (doc,hit,ratio),sim in zip(batch,scores):
            if sim<.38 or (len(hit)<2 and len(words)>4 and sim<.63):
                continue
            score=.60*float(sim)+.32*coverage(hit)+.08*ratio
            if score>=.365:
                ranked.append((score,doc,hit))
    selected=[]
    covered=set()
    per_file=Counter()
    # Prefer additional query concepts over repeated boilerplate. Never force one result per file.
    while ranked and len(selected)<5:
        def marginal(row):
            score,doc,hit=row
            return score+.25*coverage(hit-covered)-.045*per_file[doc['filename']]
        score,doc,hit=max(ranked,key=marginal)
        ranked.remove((score,doc,hit))
        repeated=not (hit-covered) and not (compare and not per_file[doc['filename']] and score>=.46)
        if selected and (repeated or score<max(.365,selected[0]['score']*.57)):
            continue
        if per_file[doc['filename']]>=2:
            continue
        selected.append(dict(doc,score=round(score,4)))
        covered.update(hit)
        per_file[doc['filename']]+=1
    return selected


def adaptive(question,docs):
    """Filter a V7 ranking without changing order or introducing new evidence."""
    if len(docs)<2:
        return docs
    parallel=bool(re.search(r'分别|对比|比较|各自|不同|哪些文件|异同|每份|汇总|各要|各是|各需|各有|和|与|以及|还有|另外|、|[？?].+',question))
    terms,_=_terms(re.sub('需要|多少|什么|如何|怎么|是否|可以|哪些|请问|分别',' ',question))
    seen=set()
    kept=[]
    for d in docs:
        hits=terms & _terms(d['text'])[0]
        novel=len(hits-seen)
        if kept and d['filename'] not in {r['filename'] for r in kept}:
            ratio=d['score']/docs[0]['score']
            # A second source should add evidence, or match a comparison strongly.
            if parallel:
                if not novel and ratio<.83:
                    continue
            elif ratio<.75 or (novel<2 and ratio<.90):
                continue
        seen.update(hits)
        kept.append(d)
    return kept


def file_answer(question,files,encoder,strategy='v7'):
    docs=choose_chunks(question,parse_batch(files),encoder)
    if strategy in ('adaptive','strict') and len(files)>1:
        docs=adaptive(question,docs)
    if strategy=='strict' and docs:
        missing=missing_support(question,docs)
        if missing:
            return dict(answer='找到了相关段落，但没有核实以下信息：'+'、'.join(missing)+'。请补充对应资料，或拆开问题逐项询问。',
                        mode='证据不足 · 暂不作答',sources=[],missing_attributes=missing)
    if not docs:
        return dict(answer='当前文档中没有找到足够相关的内容，请换用原文中的关键词。',sources=[],mode='文档 · 证据不足')
    def quote(s):
        return s.replace('[','［').replace(']','］')
    lines=[]
    for i,d in enumerate(docs,1):
        label=quote(d['source'])+'\n' if len(files)>1 else ''
        lines.append(label+quote(d['text'])+f' [{i}]')
    count=len({d['filename'] for d in docs})
    mode='个人文档 · 相关原文' if len(files)==1 else f'联合检索 · 引用 {count}/{len(files)} 份文件'
    return dict(answer='\n\n'.join(lines),sources=docs,mode=mode)
