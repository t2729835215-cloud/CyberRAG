from typing import Literal
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from indexer import ROOT
from rag import Search, respond

app = FastAPI(title='CyberRAG')
engine = Search()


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
    return respond(engine,item.question.strip(),[m.model_dump() for m in item.history])
