"""Local extractive provenance check, not a relevance or truth classifier."""
import re


def _quoted(value):
    return value.replace('[','［').replace(']','］')


def _sentences(answer,text):
    # Require ordered full sentences. Never validate a substring missing a negation.
    if not answer.strip():return False
    if answer==text:return True
    def split(value):
        return [s for s in re.split(r'(?<=[。！？])',value) if s.strip()]
    wanted=split(answer)
    offset=0
    for s in split(text):
        if offset<len(wanted) and s==wanted[offset]:
            offset+=1
        elif re.search('不|避免|除非|禁止|切勿|仅|务必|不能|前提|否则',s):
            return False
    return offset==len(wanted) and ''.join(wanted)==answer


def validate(result,*,files=0):
    docs=result['sources']
    if not docs:return result
    answer=result['answer']
    if files:
        expected=[]
        for i,doc in enumerate(docs,1):
            prefix=_quoted(doc['source'])+'\n' if files>1 else ''
            expected.append(prefix+_quoted(doc['text'])+f' [{i}]')
        ok=answer=='\n\n'.join(expected)
    else:
        ok=(len(docs)==1 and answer.endswith(' [1]') and not re.search(r'\[\d+\]',answer[:-4])
            and _sentences(answer[:-4],docs[0]['text']))
    if not ok:
        return dict(answer='答复与引用原文不一致，已停止展示，请重新提问。',mode='引用校验未通过',sources=[])
    return dict(result,mode=result['mode']+' · 原文匹配',citation_check='extractive-match')
