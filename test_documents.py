import base64,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
import test_personal


class DocumentAPI(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)

    def ask(self,q,raw,name='说明.md'):
        return self.client.post('/ask',json=dict(question=q,document=dict(name=name,data=base64.b64encode(raw).decode())))

    def test_local(self):
        with patch('requests.Session.request',side_effect=AssertionError('No HTTP for documents')):
            raw='通知\n\n异地备份安排在每周五下午三点。'.encode()
            r=self.ask('异地备份安排在什么时候？',raw).json()
            self.assertEqual(r['sources'][0]['source'],'说明.md 第3行')
            self.assertIn('周五',r['answer'])
            self.assertFalse(self.ask('多因素认证是什么？',raw).json()['sources'])
            self.assertFalse(self.ask('异地备份安排在什么时候？','水果清单：苹果和香蕉'.encode()).json()['sources'])

    def test_errors(self):
        self.assertEqual(self.ask('q',b'bad','x.pdf').status_code,422)
        self.assertEqual(self.ask('q',b'x','x.exe').status_code,422)
        invalid=self.client.post('/ask',json={'question':'q','document':{'name':'x.txt','data':'SECRET!'}})
        self.assertEqual(invalid.status_code,422)
        self.assertNotIn('SECRET',invalid.text)

    def test_pdf(self):
        raw=test_personal.PdfTest().pdf(2,b'BT /F1 12 Tf (Weekly backup schedule: Friday) Tj ET')
        result=self.ask('Weekly backup schedule',raw,'manual.pdf').json()
        self.assertIn('Friday',result['answer'])
        self.assertEqual(result['sources'][0]['source'],'manual.pdf 第2页')
