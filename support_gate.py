"""Offline attribute heuristics for personal documents. No model calls or logging."""
import re
from personal import _terms

NUM=r'[零一二两三四五六七八九十百千万半\d]+'
RULES=[
 ('押金',r'押金|保证金',r'(押金|保证金).{0,15}(元|块|免收|免费)|免.{0,3}(押金|保证金)|无需.{0,4}押金'),
 ('费用',r'多少钱|几元|多少元|收费|免费|费用|价格|价钱|付多少|交多少|赔多少|要钱|花多少|费[是要为]?多少',r'元[/／每]|[\d一二两三四五六七八九十百千]元|免费|免收|不收费|无需付费|收费标准'),
 ('比例',r'比例|百分之|几成|折扣',r'%|％|百分之|[一二三四五六七八九十]成|[一二三四五六七八九]折'),
 ('人数',r'多少人|几人|几名|几个人|多少名|多少位|容纳人数|人数上限',NUM+r'(?:人|名|位|个座位)|不限人数'),
 ('数量',r'几[份次本册张台件个套辆杯只支把页箱包组球]|多少[份次本册张台件个套辆杯只支把页箱包组球]|数量上限',NUM+r'[份次本册张台件个套辆杯只支把页箱包组球]|不限次数|不限量'),
 ('时长',r'多久|多长时间|几小时|几天|几分钟|多长的时间|多少分钟|多少天|多少小时|借期|提前多[长久]|几周',NUM+r'(?:个)?(?:小时|分钟|天|日|周|个月|学期|工作日|年|晚)|当天|次日|当日|随时'),
 ('时间',r'几点|何时|什么时候|哪天|周几|星期几|时间|时段|哪一天|几号|截止日期|周期',r'[:：]\d{2}|周[一二三四五六日末]|星期|每[天月年周日学]|当日|次日|当天|上午|下午|早上|晚上|中午|[零一二三四五六七八九十\d](?:点|时|月|日|号|天|周)|分钟|随时'),
 ('地点',r'哪里|哪儿|哪[个栋层间一]?[楼室门厅处区馆站台点]|地点|地址|在哪|去哪个|位置|何处',r'楼|层|门|厅|室|馆|台|站|场|区|处|中心|房|路|窗口|柜|线上|网上|平台|办公室|机房|大厅'),
 ('人员',r'谁|找哪位|哪位|哪个部门|什么人|负责人是',r'员|老师|教师|助教|班长|组长|队长|导师|值班|负责|主任|社长|办公室|服务台|管理处|学生会|志愿者|教练|师傅|干事|部门'),
 ('联系方式',r'电话|手机号|邮箱|联系方式',r'\d{5,}|@|电话|邮箱|联系方式'),
 ('原因',r'为什么|为何|什么原因',r'因为|由于|为了|以免|原因|为避免|为防止'),
]
# Some attributes need both the kind of event and an appropriate value.
EVENTS=[('取消',r'取消|撤销|退订',r'取消|撤销|退订'),('逾期',r'逾期|超时|晚还',r'逾期|超时|晚还|过期'),
        ('损坏',r'损坏|摔坏|损毁',r'损坏|摔坏|损毁|赔偿'),('补办',r'补办|补发',r'补办|补发'),
        ('退款',r'退款|退费',r'退款|退费|退还费用'),('翻译',r'译本|英文版',r'译本|翻译|英文版'),
        ('雨天',r'下雨|雨天|降雨',r'下雨|雨天|降雨|遇雨'),('照明',r'照明|开灯|灯光',r'照明|灯光|开灯')]


def missing_support(question,docs,*,clauses=True):
    if not docs:return ['相关原文']
    sentences=[s for d in docs for s in re.split(r'[。！？；\n]',d['text']) if s.strip()]
    missing=[]
    # Restrict evidence to lexically close sentences when a subject overlaps.
    parts=re.split(r'[？?；;，,]|还有|另外|以及|并且|(?<=钱)和|(?<=久)和',question) if clauses else [question]
    for part in parts:
        attrs=[(label,pat) for label,trigger,pat in RULES+EVENTS if re.search(trigger,part)]
        if not attrs:continue
        terms,_=_terms(re.sub(r'请问|多少|什么|哪个|哪里|如何|怎么|是否|需要|可以|几个|多久|分别|时间|提前|哪儿|在哪',' ',part))
        candidates=sentences
        if clauses and terms and sentences:
            overlap=[len(terms & _terms(s)[0]) for s in sentences]
            best=max(overlap,default=0)
            if best:
                candidates=[s for s,n in zip(sentences,overlap) if n>=max(1,best-1)]
        for label,pat in attrs:
            if label=='费用' and any(k=='押金' for k,_ in attrs) and not re.search('收费|费用|免费|价格',part):continue
            if label=='时间' and '多长时间' in part:continue
            if not any(re.search(pat,s) for s in candidates):missing.append(label)
    return list(dict.fromkeys(missing))
