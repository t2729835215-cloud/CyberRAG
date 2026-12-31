import base64, binascii, os
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from personal import parse_document, rank_document, MAX_BYTES
from rag import query_for
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from indexer import ROOT
from dialogue import Assistant, category
from rerank import RankedAssistant, DIR
from hybrid import Hybrid, evidence_answer
from rag import Search, respond

app = FastAPI(title='CyberRAG')
engine = Assistant() if (ROOT/'runtime/bge/model_quantized.onnx').exists() and (ROOT/'runtime/bge/vocab.txt').exists() else Search()


profiles={'fast':engine}
if isinstance(engine,Assistant) and all((DIR/name).is_file() for name in ('model_quantized.onnx','tokenizer.json')):
    ranked=RankedAssistant(extra=False)
    profiles.update(standard=ranked,expanded=RankedAssistant(extra=True,cross=ranked.cross))
    engine=ranked


def profile_engine(profile):
    if not isinstance(engine,Assistant):
        return engine
    if profile=='standard':
        return engine
    if profile not in profiles:
        raise HTTPException(503,'未安装重排序模型。请运行 python setup_v6.py 后重启。')
    return profiles[profile]


@app.get('/library')
def library(profile: Literal['standard','fast','expanded']='standard'):
    selected=profile_engine(profile)
    if not isinstance(selected,Hybrid):
        return []
    return [dict(id=d['id'],title=d['title'],category=category(d),source=d['source'])
            for d in selected.faq if d['id'].startswith(('D','H','L'))]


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
    return JSONResponse({'detail':'请检查文件大小和问答长度；文件上限 2 MiB。'},status_code=422)


@app.get('/runtime')
def runtime_info():
    return dict(reranker='standard' in profiles,model=os.getenv('CYBERRAG_MODEL','未由启动器加载'),backend=os.getenv('CYBERRAG_BACKEND','本地检索'),context=int(os.getenv('CYBERRAG_CONTEXT','0')))


class Document(BaseModel):
    name: str = Field(min_length=1,max_length=255)
    data: str = Field(min_length=1,max_length=4*((MAX_BYTES+2)//3))


class Question(BaseModel):
    profile: Literal['standard','fast','expanded']='standard'
    document: Document | None = None
    question: str = Field(min_length=1,max_length=2000)
    history: list[Message] = Field(default_factory=list,max_length=512)


@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')


@app.post('/ask')
def ask(item: Question):
    if item.document is not None:
        if not isinstance(engine,Hybrid):
            raise HTTPException(503,'请先安装 BGE 本地语义模型。')
        try:
            raw=base64.b64decode(item.document.data,validate=True)
        except (binascii.Error,ValueError):
            raise HTTPException(422,'文档编码无效，请重新选择文件。') from None
        try:
            chunks=parse_document(item.document.name,raw)
        except ValueError as error:
            raise HTTPException(422,str(error)) from None
        query=query_for(item.question.strip(),[m.model_dump() for m in item.history])
        docs=rank_document(query,chunks,engine.encoder)
        if not docs:
            return dict(answer='当前文档中没有找到足够相关的内容，请换用原文中的关键词。',sources=[],mode='文档 · 证据不足')
        # Keep the file entirely in the local retrieval path. Never send its content to llama.cpp.
        result='\n\n'.join(d['text'].replace('[','［').replace(']','］')+f' [{i}]' for i,d in enumerate(docs,1))
        return dict(answer=result,sources=docs,mode='个人文档 · 相关原文')
    if isinstance(engine,Assistant):
        selected=profile_engine(item.profile)
        result=selected.answer(item.question.strip(),[m.model_dump() for m in item.history])
        if result['sources'] and not result['sources'][0]['id'].startswith('P'):
            label='快速' if not isinstance(selected,RankedAssistant) else ('扩展库' if item.profile=='expanded' else '标准')
            result['mode']=label+' · '+result['mode']
        return result
    handler = evidence_answer if isinstance(engine,Hybrid) else respond
    return handler(engine,item.question.strip(),[m.model_dump() for m in item.history])
