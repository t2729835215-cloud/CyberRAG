import base64, binascii, os, json
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from personal import MAX_BYTES
from provenance import validate
from multidoc import MAX_FILES, file_answer
from rag import query_for
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from indexer import ROOT
from dialogue import Assistant, category
from rerank import RankedAssistant, DIR
from hybrid import Hybrid
from rag import Search, respond

app = FastAPI(title='CyberRAG')
engine = Assistant() if (ROOT/'runtime/bge/model_quantized.onnx').exists() and (ROOT/'runtime/bge/vocab.txt').exists() else Search()


profiles={'fast':engine}
if isinstance(engine,Assistant) and all((DIR/name).is_file() for name in ('model_quantized.onnx','tokenizer.json')):
    ranked=RankedAssistant(extra=False)
    profiles.update(standard=ranked,expanded=RankedAssistant(extra=True,cross=ranked.cross),
                    campus=RankedAssistant(campus=True,cross=ranked.cross))
    engine=ranked


def profile_engine(profile):
    if not isinstance(engine,Assistant):
        return engine
    if profile=='standard':
        return engine
    if profile not in profiles:
        raise HTTPException(503,'未安装重排序模型。请运行 python setup_v6.py 后重启。')
    return profiles[profile]


Profile=Literal['standard','fast','expanded','campus']


@app.get('/library')
def library(profile: Profile='standard'):
    selected=profile_engine(profile)
    if not isinstance(selected,Hybrid):
        return []
    return [dict(id=d['id'],title=d['title'],category=category(d),source=d['source'])
            for d in selected.faq if d['id'].startswith(('D','H','L','C','U'))]


@app.get('/examples')
def examples():
    if not isinstance(engine, Hybrid):
        return []
    return [d['title'] for d in engine.faq if d['id'].startswith('D')]


class Message(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(max_length=12000)


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    # Never echo document contents or chat history from a validation error.
    return JSONResponse({'detail':'请检查输入：最多 5 份文档，每份 ≤2 MiB，合计 ≤6 MiB。'},status_code=422)


@app.get('/runtime')
def runtime_info():
    return dict(reranker='standard' in profiles,model=os.getenv('CYBERRAG_MODEL','未由启动器加载'),backend=os.getenv('CYBERRAG_BACKEND','本地检索'),context=int(os.getenv('CYBERRAG_CONTEXT','0')))


class Document(BaseModel):
    name: str = Field(min_length=1,max_length=255)
    data: str = Field(min_length=1,max_length=4*((MAX_BYTES+2)//3))


class Question(BaseModel):
    strategy: Literal['v7','adaptive','strict']='v7'
    profile: Profile='standard'
    document: Document | None = None
    documents: list[Document] | None = Field(default=None,min_length=1,max_length=MAX_FILES)
    question: str = Field(min_length=1,max_length=2000)
    history: list[Message] = Field(default_factory=list,max_length=512)


@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')


@app.get('/dashboard')
def dashboard():
    return FileResponse(ROOT/'dashboard.html')


@app.get('/api/experiments')
def experiments():
    # Fixed aggregate files only. Never expose individual prompts or local documents.
    def load(name):
        return json.loads((ROOT/'results'/name).read_text(encoding='utf-8'))
    try:
        long_data=load('long-context.json') if (ROOT/'results/long-context.json').is_file() else None
        if long_data:
            long_data['rows']=[{k:r[k] for k in ('position','kind','evaluated','generated','exact','seconds','offset')} for r in long_data['rows']]
        ablation=load('ablation.json') if (ROOT/'results/ablation.json').is_file() else None
        adaptive=load('adaptive.json') if (ROOT/'results/adaptive.json').is_file() else None
        support=load('support.json') if (ROOT/'results/support.json').is_file() else None
        attribution=load('attribution.json') if (ROOT/'results/attribution.json').is_file() else None
        return dict(attribution=attribution,support=support,adaptive=adaptive,long_context=long_data,ablation=ablation,faq=load('faq-comparison.json'),dialogues=load('dialogues.json'),multidoc=load('multidoc.json'),
                    profiles=[record['summary'] for record in load('profiles.json').values()],
                    states=load('states.json'))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        raise HTTPException(503,'评测结果缺失或格式不完整，请检查 results 目录。') from None


@app.post('/ask')
def ask(item: Question):
    if item.document is not None and item.documents is not None:
        raise HTTPException(422,'请只使用一种文档输入方式。')
    uploads=item.documents or ([item.document] if item.document is not None else [])
    if uploads:
        if not isinstance(engine,Hybrid):
            raise HTTPException(503,'请先安装 BGE 本地语义模型。')
        try:
            files=[(doc.name,base64.b64decode(doc.data,validate=True)) for doc in uploads]
        except (binascii.Error,ValueError):
            raise HTTPException(422,'文档编码无效，请重新选择文件。') from None
        query=query_for(item.question.strip(),[m.model_dump() for m in item.history])
        try:
            result=file_answer(query,files,engine.encoder,item.strategy)
            if item.strategy=='strict':
                result['mode']='严格核验 · '+result['mode']
            elif len(files)>1:
                result['mode']=('精简 · ' if item.strategy=='adaptive' else '完整 · ')+result['mode']
            return validate(result,files=len(files))
        except ValueError as error:
            raise HTTPException(422,str(error)) from None
    if isinstance(engine,Assistant):
        selected=profile_engine(item.profile)
        result=selected.answer(item.question.strip(),[m.model_dump() for m in item.history])
        if result['sources'] and not result['sources'][0]['id'].startswith('P'):
            label='快速' if not isinstance(selected,RankedAssistant) else {'expanded':'扩展库','campus':'校园库'}.get(item.profile,'标准')
            result['mode']=label+' · '+result['mode']
        return validate(result)
    # Without the semantic model, use the top excerpt, not unchecked free generation.
    result=respond(engine,item.question.strip(),[m.model_dump() for m in item.history],llm=False)
    result['sources']=result['sources'][:1]
    return validate(result)
