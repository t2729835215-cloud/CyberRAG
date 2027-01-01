"""Rebuild the editable slides and speaker script: python defense/build_slides.py (python-pptx 1.0.2)."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR,MSO_AUTO_SIZE
from pptx.oxml.xmlchemy import OxmlElement

OUT=Path(__file__).resolve().parent
P=Presentation();P.slide_width=Pt(960);P.slide_height=Pt(540)
P.core_properties.author='CyberRAG AI Assistant';P.core_properties.title='CyberRAG｜引用了原文，为什么还是答错？'
ink='112F38';green='007765';mint='77E4C6';paper='F4F8F7';white='FFFFFF';gray='47636B';line='DBE7E5';orange='B85228';pale='E0F4EC'
notes=[]
C=RGBColor.from_string

def box(x,y,w,h,c):
    a=S.shapes.add_shape(MSO_SHAPE.RECTANGLE,Pt(x),Pt(y),Pt(w),Pt(h));a.fill.solid();a.fill.fore_color.rgb=C(c);a.line.fill.background();a.shadow.inherit=False

def text(x,y,w,h,value,size=17,c=ink,b=False,right=False):
    a=S.shapes.add_textbox(Pt(x),Pt(y),Pt(w),Pt(h));f=a.text_frame;f.word_wrap=False;f.auto_size=MSO_AUTO_SIZE.NONE
    f.margin_left=f.margin_right=f.margin_top=f.margin_bottom=0;f.vertical_anchor=MSO_ANCHOR.MIDDLE
    p=f.paragraphs[0];p.alignment=PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
    r=p.add_run();r.text=value;r.font.name='Microsoft YaHei';r.font.size=Pt(size);r.font.bold=b;r.font.color.rgb=C(c)
    east=OxmlElement('a:ea');east.set('typeface','Microsoft YaHei');r._r.get_or_add_rPr().append(east)

def slide(section,title,ref,dark=False):
    global S
    S=P.slides.add_slide(P.slide_layouts[6]);fill=S.background.fill;fill.solid();fill.fore_color.rgb=C(ink if dark else paper)
    fg=white if dark else ink;accent=mint if dark else green
    box(46,32,6,15,accent);text(61,28,760,23,'CYBERRAG    /    '+section,12,accent,True)
    text(46,59,870,57,title,31,fg,True);box(46,489,868,1,gray if dark else line)
    text(46,497,780,23,ref,11,mint if dark else gray);text(848,497,65,23,f'{len(P.slides):02d} / 10',11,accent,True,True)

def note(title,sec,script):
    S.notes_slide.notes_text_frame.text=script;notes.append((title,sec,script))

def row(y,k,v,hint):
    box(46,y,868,72,white);box(46,y,5,72,green);text(66,y,145,72,k,17,green,True);text(215,y,675,38,v,19,ink,True);text(215,y+35,690,30,hint,14,gray)

def bars(y,title,values,maximum=48):
    text(46,y,865,31,title,18,ink,True)
    for j,(label,n) in enumerate(values):
        yy=y+39+j*39;color=[gray,green,orange][j]
        text(46,yy,175,27,label,15,color,True);box(220,yy+6,570,16,line);box(220,yy+6,570*n/maximum,16,color)
        text(798,yy,110,28,f'{n} / {maximum}',17,color,True,True)

def takeaway(value):
    box(46,428,868,45,pale);text(62,428,837,45,value,16,green,True)

slide('01 NLP   ·   课程项目','引用了原文，为什么还是答错？','唐钰林   /   sz2615026     ·     选题由学生确定，主要代码、合成数据、实验与报告由 AI 助手完成。',True)
text(46,147,850,89,'CyberRAG',65,mint,True);text(49,251,870,51,'基于检索增强生成的中文网络安全防御问答系统',26,white,True)
box(49,338,56,3,mint);text(49,366,850,48,'从找对文档，到判断证据是否足够',21,white)
note('开场与贡献说明',30,'大家好，我是唐钰林。这次选题是中文网络安全防御问答。选题由我确定，主要代码、合成数据、实验和报告由 AI 助手完成，下面展示的是开发原型。今天主要讨论一个问题：如果回答里的每一个字都能在原文找到，回答就一定可靠吗？')

slide('问题定义','找到相关文件，还要找对问题所问的属性','失败案例  /  tests/multi_v9.json  ·  场务02.txt  ·  V9 留出题')
text(46,129,865,52,'“网球场晚上开灯要另外付多少钱？”',24,green,True)
box(46,202,507,192,white);text(67,213,450,32,'检索到的原文',15,gray,True)
for i,v in enumerate(['网球场提前五天开放预约。','网球场每次可订两小时。','到场后凭校园卡在球场门房签到。','取消网球场预约须至少提前六小时。']):text(67,250+32*i,475,29,v,17)
box(572,202,342,192,ink);text(594,222,300,34,'资料里有预约和签到规则',17,mint,True);text(594,278,300,43,'缺少照明费用',26,white,True);text(594,339,285,32,'应提示补充收费说明。',16,white)
takeaway('检索相关性、文字一致性、证据充分性，是三个不同的判断。')
note('失败案例',35,'先用一个不涉及安全操作的校园案例说明。问题问的是夜间照明收费，检索到的文件确实是网球场的规定。但里面的数字是提前五天、可订两小时和提前六小时取消，没有一项是费用。这里直接展示原文并没有编造文字，却仍然没有回答问题。类似地，备份任务成功也不能直接推出已经通过了恢复演练。')

slide('系统设计','三类问题，三条不同的证据路径','实现  /  app.py  ·  dialogue.py  ·  hybrid.py  ·  multidoc.py  ·  provenance.py')
row(134,'公共科普','语义与字词召回  →  候选重排  →  Qwen3 选句','标准模式保留原文，模型主要选择证据句编号，而不是自由改写。')
row(222,'模拟内规','识别对象、场景、渠道与状态  →  追问  →  引用条款','缺条件时请用户补充；制度中的时限与审批要求仅供教学。')
row(310,'个人文档','本机解析  →  多文档排序  →  可选核验  →  原文摘录','个人文件不交给聊天模型，不持久保存，不回退到公共库。')
takeaway('校园模式共 5,540 条：5,400 条规则合成制度 + 140 篇科普，非 5,540 份真实行业文件。')
note('三条路径',40,'系统首先区分有无附件。没有附件的公共科普问题会先召回候选，再做重排序，由 Qwen 选择相关原句。模拟内规主要依赖结构化条件，多轮对话用于补齐缺失信息。个人文档则只在本机检索，回答由原文摘录组成。总量中有五千四百条来自规则组合，所以数量不能等同于真实知识覆盖度。')

slide('实验 01   /   公共科普','同一批 48 道题，标准模式多答对 4 道','数据  /  results/faq-comparison.json  ·  70 篇同库对照  ·  Qwen3-4B')
bars(129,'严格正确  ·  来源与要点都要命中，负例须拒答',[('快速模式',37),('标准模式',41)])
for i,(label,a,b) in enumerate([('引用 F1','86.96%','94.44%'),('请求耗时中位数','296 ms','820 ms')]):
    x=46+442*i;box(x,283,426,117,white);text(x+18,294,390,31,label,15,gray);text(x+18,332,390,49,a+'   →   '+b,24,ink,True)
takeaway('更准确，但更慢。候选生成、重排和阈值同时改变，不能把全部收益归给重排器。')
note('科普对照实验',36,'这组实验把语料固定为七十篇，两个配置回答同一批四十八题。其中三十六题有证据，十二题应拒答。严格正确要求引用来源和关键短语都对。标准模式多答对四道，引用 F1 也有提升，但中位响应耗时从二百九十六毫秒增加到八百二十毫秒。这里同时修改了候选生成、重排和阈值，不能当作单一模块的因果效果。')

slide('实验 02   /   证据核验','多拒对 15 道缺依据题，也多误拒了 4 道','数据  /  results/support.json  ·  60 道模拟留出题  ·  完整模式仍为网页默认')
bars(122,'无依据时正确拒答   /   越高越好',[('精简检索',1),('全文属性检查',13),('严格核验',16)],30)
bars(275,'有依据时误拒   /   越低越好',[('精简检索',2),('全文属性检查',3),('严格核验',6)],30)
takeaway('相同检索候选下，三组严格正确数为 26、38、39（共 60 题）。严格核验仍会漏判。')
note('拒答与误拒',45,'再看个人文档。新题有三十道正例和三十道负例，负例中十二道是多问缺一项。三个策略共享同一批候选证据。相比精简检索，分句核验把正确拒答从一道提高到十六道，但是误拒也从两道增加到六道。比如资料写有每八分钟发一班，分句筛选有时反而漏掉这一句。严格核验还不能稳定识别语义，因此只是可选项。')

slide('实验 03   /   模型直接生成','把数字都留下，只改变它属于谁','数据  /  results/attribution.jsonl  ·  配对编号 1 的缺目标版本  ·  摘列座位数')
text(46,125,870,53,'白桦馆在工作日的座位数是多少？',23,green,True)
for i,(a,b,c) in enumerate([('水杉馆','工作日','90'),('白桦馆','周末','51'),('红枫馆','工作日','24'),('红枫馆','周末','83')]):
    y=189+i*52;box(46,y,467,47,white if i!=2 else 'FCEDE5')
    for x,v in [(65,a),(219,b),(381,c+' 个')]:text(x,y,130,47,v,17,orange if i==2 else ink,i==2)
box(535,189,379,203,ink);text(557,204,330,33,'基础提示输出',15,mint,True);text(557,242,320,61,'24',42,white,True);text(557,315,338,32,'属于红枫馆，不属于白桦馆。',17,white);text(557,351,312,28,'期望输出：未知',16,mint,True)
takeaway('24 对合成输入 × 2 种提示 = 96 次生成。此处绕过网页的检索与原文回退。')
note('数字归属',35,'为了单独检查模型生成，实验绕过网页检索，给模型四行记录。每对问题只改目标行的地点，数字都保留。在这个例子里，白桦馆只有周末记录。模型输出二十四，但这是红枫馆工作日的座位数。条件核对提示要求地点、日期类型和指标同时对应，缺少任意一项都输出未知。')

slide('实验 03   /   评分口径','严格多答对 16 题，放宽格式后多答对 8 题','数据  /  results/attribution.json  ·  每种提示 48 次  ·  宽松口径为 AI 事后复核')
bars(126,'严格正确  ·  仅允许整数或“未知”',[('基础提示',26),('条件核对',42)])
bars(270,'按语义复核  ·  允许完整句子',[('基础提示',34),('条件核对',42)])
takeaway('两组有依据题的严格正确数都是 22/24。严格分数的差异来自缺依据题。')
note('评分口径',37,'严格计分下，基础提示答对二十六道，条件提示答对四十二道。不过基础提示有九次格式异常。复核发现，七次用整句表达未知，一次正确回答了八十分钟。所以允许自然语言后，差距缩小到八道。这个复核不是独立的人工评价。这里的成绩只适用于合成数值任务，不能称作系统总体准确率。')

slide('验证边界','处理超过 32K 的输入，不等于可靠长文推理','数据  /  results/long-context.json  ·  results/long-verify.json  ·  check_archive.py')
row(134,'长输入配置','Qwen3-0.6B  ·  35,840 tokens 窗口','Vulkan；首轮实际处理 33,930–33,984 tokens。默认 4B 配置窗口为 8,192。')
row(222,'编号定位','首轮 6/6，换种子并反序复核 2/3','目标位于约 5%、50%、95% 处。移除目标后，长输入仍输出了一个编号。')
row(310,'环境复现','干净虚拟环境：重建基础数据、索引和离线 API','已有模型环境另测 GPU、浏览器及引用；没有验证异机完整 GPU 部署。')
takeaway('短输入首轮只答对 1/6；样本小，复核同时改变种子和顺序，不能推断越长越好。')
note('长上下文与复现',36,'长输入验证使用的是零点六 B 小模型，不是默认的四 B 配置。首轮六次都处理了超过三万二千个 token，并且找到了指定编号，但反向复核有一次读错。移除目标后还出现了无依据的编号。因此这里只能说明长输入确实经过推理，不能证明长文推理可靠。干净环境复现和原有显卡环境的测试也分别记录。')

slide('现场演示','用两份文档，演示一次引用和一次拒答','本机  /  http://127.0.0.1:8765   ·   examples/备份计划.txt   +   examples/日志规范.md')
S.shapes.add_picture(str(OUT.parent/'demo-v11.png'),Pt(46),Pt(135),width=Pt(442))
for i,(num,a,b) in enumerate([('01','同时上传两份文档','选择“严格核验”模式。'),('02','问备份时间和归档周期','点击 [1]、[2]，核对各自原文。'),('03','再问备份时间和费用','查看缺失属性提示，不猜测金额。')]):
    y=147+i*91;text(519,y,49,32,num,17,green,True);text(567,y,344,32,a,18,ink,True);text(567,y+34,344,30,b,15,gray)
text(520,429,385,36,'若现场服务不可用，改用报告中的实测记录。',13,gray)
note('现场演示',65,'切换到本地网页，选择文档问答，同时上传备份计划和日志规范，选严格核验。第一问：异地备份时间和日志归档周期分别是什么？点击两个编号，分别核对每周五和每月一次。第二问：异地备份时间是何时，异地备份费用是多少钱？这里有时间没有费用，系统应提示缺少费用并请用户拆问。最后打开实验看板，指出正确拒答与误拒这两个分母。若未能启动，说明这是预期操作，改展示已保存的结果。')

slide('总结与讨论','引用可以核对，证据仍需判断','CyberRAG   /   01 NLP     ·     唐钰林   sz2615026     ·     感谢聆听',True)
for j,(k,v) in enumerate([('检索','同库科普题多答对 4 道，代价是响应变慢。'),('拒答','严格核验减少无依据引用，也增加误拒。'),('生成','数字在原文出现，仍可能属于另一个对象。')]):
    y=147+j*70;text(48,y,130,47,k,21,mint,True);text(173,y,720,47,v,21,white)
box(48,377,856,1,gray);text(48,399,857,56,'下一步：用真实领域问题和独立人工标注，验证条件是否一一对应。',18,mint,True)
note('总结',26,'总结起来，找到文档、确认它能回答问题、正确使用证据，是三个不同的任务。当前系统仍会混淆条件，也会误拒。下一步优先补充真实领域问题和独立人工标注，用同一标准检查回答究竟是否得到证据支持。谢谢各位老师。')

P.save(OUT/'CyberRAG-V12.pptx')
seconds=sum(s for _,s,_ in notes)
(OUT/'speech.md').write_text(f'# CyberRAG 答辩练习稿｜{seconds//60} 分 {seconds%60} 秒（含演示，预计）\n\nAI 起草的练习材料。请先自行复现、核对并用自己的语言讲解；未亲自完成的步骤不要称为本人独立完成。\n\n'+'\n\n'.join(f'## {i:02} {title}｜{sec} 秒\n\n{script}' for i,(title,sec,script) in enumerate(notes,1))+'\n',encoding='utf8')
