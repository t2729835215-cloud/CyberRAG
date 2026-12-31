from typing import Literal
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from indexer import ROOT
from dialogue import Assistant, category
from hybrid import Hybrid, evidence_answer
from rag import Search, respond

app = FastAPI(title='CyberRAG')
engine = Assistant() if (ROOT/'runtime/bge/model_quantized.onnx').exists() and (ROOT/'runtime/bge/vocab.txt').exists() else Search()


@app.get('/library')
def library():
    if not isinstance(engine,Hybrid):
        return []
    return [dict(id=d['id'],title=d['title'],category=category(d),source=d['source'])
            for d in engine.faq if d['id'].startswith(('D','H'))]


@app.get('/examples')
def examples():
    if not isinstance(engine, Hybrid):
        return []
    return [d['title'] for d in engine.faq if d['id'].startswith('D')]


class Message(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(max_length=12000)


class Question(BaseModel):
    question: str = Field(min_length=1,max_length=2000)
    history: list[Message] = Field(default_factory=list,max_length=512)


@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')


@app.post('/ask')
def ask(item: Question):
    if isinstance(engine,Assistant):
        return engine.answer(item.question.strip(),[m.model_dump() for m in item.history])
    handler = evidence_answer if isinstance(engine,Hybrid) else respond
    return handler(engine,item.question.strip(),[m.model_dump() for m in item.history])
