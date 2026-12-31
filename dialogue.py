"""V4: turn-aware policy clarification, isolated from legacy reproduction scripts."""
import re
from hybrid import Hybrid, FIELDS, clean, evidence_answer
from states import states

# Additional development vocabulary, learned from V3.1 failures, not dialogue test labels.
EXTRA = [
    [r'演练.{0,8}(?:过了|没问题|合乎要求|符合预期)',r'(校验|核验|校对|验证).{0,6}(错误|报错|没能通过|不匹配|未成功|有问题)|(?:没能|未能|没法)通过.{0,5}(校验|核验)',r'(?:不知道|无法确定|说不清).{0,12}(备份到|恢复到|截止到|截至)',r'(依赖|上游).{0,10}(尚未|还在|没起来|不可用|没准备好|还不行)',r'(疑似|可能|怀疑|担忧).{0,12}(不干净|污染|感染)'],
    [r'(用途|使用目的|实际用).{0,14}(有变化|不一样|对不上|不匹配|不相符)',r'(授权|许可).{0,10}(到头|过了|不再有效|超期)',r'(字段|信息项).{0,10}(超出|比.{0,6}多|过量|多要)',r'(不清|没弄清|没说|不知|未定|没定|未明确|不明确|说不准).{0,12}(谁|接收|收件)|谁.{0,4}(接收|签收).{0,6}(没定|不清楚|不明确)',r'(审核|审批|审查).{0,7}(过了|结束且通过|同意)'],
    [r'(调查|取证).{0,28}(保全|暂存|先别删|先不删|不能清理|保存下来)',r'(时钟|时间).{0,8}(有偏差|偏了|快了|慢了|对不上)',r'(采集|记录|日志).{0,9}(断开|断了|空了|少了|没采到|缺失|丢失)',r'(隐私|敏感|个人信息|身份证|手机号).{0,14}(没做遮掩|原文|可见|直接显示|未脱敏|没脱敏|裸露|未打码|清清楚楚|看得见)',r'(保存|保留|留存).{0,8}(期限已过|期到了|期限到了|期结束|期到头)'],
    [r'不能兼任|不能兼岗|不应兼任|不能同时|自己.{0,4}(审批|审核).{0,4}自己|互相冲突',r'(不清楚|不知道|没查到|不确定|找不着|查不出).{0,10}(谁|责任|归属|负责)',r'(工作|项目|任务|业务).{0,9}(结束了|已完结|已取消|已终止|不用了|已完成)|已经用不到',r'比.{0,6}(获批|批准|审批|申请|需要).{0,6}(多|大|广)|授予过多|越过.{0,5}范围',r'(复核|复查|审查).{0,7}(过了|没发现问题|没有问题|无问题)'],
    [r'(哪儿来|哪里来|来自哪里|从哪来|出处).{0,9}(没|未|不清|无法)|(?:不知道|没核实|不清楚).{0,10}(哪儿来|哪里来|从哪|出处)',r'(试点|试装|试用|试运行).{0,9}(出状况|不顺利|没过|不通过|有故障)',r'(没写|没说|缺少|还没有|没考虑|没有).{0,16}(退回|退到|回滚|回退|还原|恢复旧版)',r'(窗口|时段|维护|升级).{0,12}(重合|撞|冲突|同时进行)',r'(试点|试用|试运行).{0,10}(过了|没出问题|没发现异常|符合预期)']
]


def status_values(topic, text, literals):
    # Process each turn independently. A question in turn 1 must not suppress turn 2.
    if re.search(r'是否|有没有|能否|是不是|不确定|尚不清楚',text):
        text = re.split(r'是否|有没有|能否|是不是|不确定|尚不清楚',text,1)[0]
        literals=set()
    found=states(topic,text,literals)
    for i,pattern in enumerate(EXTRA[topic],1):
        if re.search(pattern,text):
            found.add(i)
    if re.search(r'(?:没有|未|没|不|尚未)(?:能)?(?:通过|成功|合格|过关|达标|正常)',text):
        found.discard((1,5,5,5,5)[topic])
    if topic==4 and re.search(r'(?:试点|试用|试运行).{0,8}(?:没有问题|无异常|没问题|没出问题|没发现异常)',text) and not re.search('但|又|同时|却',text):
        found.discard(2)
        found.add(5)
    return found


def scan(axis,text):
    # Resolve overlapping words by position, not globally (敏感个人信息 vs 个人信息).
    hits=[]
    for i,(label,alias) in enumerate(axis,1):
        for word in {label,alias}:
            for m in re.finditer(re.escape(word),text):
                hits.append((m.start(),m.end(),i))
    return {i for a,b,i in hits if not any(c<=a and d>=b and d-c>b-a for c,d,_ in hits)}


def policy_turns(q,history):
    turns=[q]
    if re.match(r'^(换个问题|重新开始|换个话题|另一个问题|不问了)',q):
        return turns
    for msg in reversed(history[-12:]):
        if msg['role']=='assistant':
            if not msg['content'].startswith('查询模拟内规「'):
                break
        else:
            turns.append(msg['content'])
    return list(reversed(turns))


def recognize(lex,turns,guard=True):
    candidates=[]
    for num,(prefix,topic,alias,axes) in enumerate(lex):
        values=[set() for _ in axes]
        for turn in turns:
            text=clean(turn).lower()
            if re.search('更正为|改成|应该是|以.+为准',text):
                text=re.split('更正为|改成|应该是',text)[-1]
            for k,axis in enumerate(axes):
                now=scan(axis,text)
                if k==3:
                    now=status_values(num,text,now)
                    if guard and num==3 and re.search(r'(?:复核|复查|审查)(?:已经|已|结果为|结果是)?(?:过关|达标|没问题)',text) and not re.search(r'是否|有没有|能否|是不是|不确定|尚不清楚',text):
                        now.add(5)
                if not now:
                    continue
                if len(now)==1 and (re.search(r'更正为|改成|应该是|以.+为准',turn) or
                        (len(values[k])>1 and any(text==name for name,_ in axis))):
                    values[k]=now
                else:
                    values[k].update(now)
        count=sum(bool(v) for v in values)
        text=' '.join(turns)
        explicit='内规' in text or '模拟' in text
        if count>=2 or (explicit and (topic in text or alias in text or count)):
            candidates.append((count, num, values))
    candidates.sort(key=lambda c:-c[0])
    if not candidates:
        return None
    if len(candidates)>1 and candidates[0][0]==candidates[1][0]:
        return {'mode':'补充条件','answer':'请一次只提供一个制度场景，重新说明需要核对的条件。','sources':[],'missing':[0,1,2,3]}
    _,num,values=candidates[0]
    prefix,topic,_,axes=lex[num]
    missing=[k for k,x in enumerate(values) if len(x)!=1]
    if not missing:
        return prefix+'-'+''.join(str(next(iter(v))) for v in values)
    labels=[FIELDS[num][k]+('（信息冲突）' if values[k] else '') for k in missing]
    first=missing[0]
    choices=[label for label,_ in axes[first]]
    note='查询模拟内规「'+topic+'」还需要确认：'+'、'.join(labels)+'。请先选定'+FIELDS[num][first]+'，也可以直接补充。'
    return dict(answer=note,sources=[],mode='补充条件',missing=missing,suggestions=choices)


class Assistant(Hybrid):
    def __init__(self,guard=True,extra_files=('guide.jsonl',)):
        self.guard=guard
        super().__init__(extra_files=extra_files)
        self.exact={clean(d['title']).lower():d for d in self.faq}

    def policy(self,q):
        # Policy resolution happens once in answer(), before the regular FAQ path.
        if q in self.exact:
            return [dict(self.exact[q],score=1.)],''
        if '模拟制度' in q or '内规' in q:
            return [],'请说明模拟内规的类别、对象和使用情境。'
        return None

    def answer(self,q,history=(),llm=True):
        direct=clean(q).lower() in self.exact
        if not direct:
            result=recognize(self.lex,policy_turns(q,history),self.guard)
            if isinstance(result,dict):
                return result
            if result:
                doc=self.by_id[result]
                return dict(answer=doc['text']+' [1]',sources=[dict(doc,score=1.)],mode='模拟内规 · 四项核对原文',missing=[])
        return evidence_answer(self,q,() if direct else history,llm)


def category(doc):
    if doc.get('category'):
        return doc['category']
    n=int(doc['id'][1:])
    for end,group in [(3,'防骗指南'),(6,'设备防护'),(12,'备份恢复'),(17,'账号安全'),(21,'家庭网络'),(25,'隐私保护')]:
        if n<=end:
            return group
    return '其他'
