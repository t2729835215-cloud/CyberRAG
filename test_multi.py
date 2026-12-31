import base64
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from multidoc import parse_batch


def upload(name,text):
    return dict(name=name,data=base64.b64encode(text.encode()).decode())


class MultiAPI(unittest.TestCase):
    client=TestClient(app)

    def test_multiple(self):
        docs=[upload('甲.txt','异地备份时间为每周五。'),upload('乙.md','日志归档周期为每月一次。'),upload('其他.txt','水果清单：香蕉和苹果。')]
        with patch('requests.Session.request',side_effect=AssertionError('no external HTTP')):
            result=self.client.post('/ask',json={'question':'异地备份时间和日志归档周期分别是什么？','documents':docs}).json()
        self.assertEqual({d['filename'] for d in result['sources']},{'甲.txt','乙.md'})
        self.assertEqual(len({d['id'] for d in result['sources']}),2)
        for phrase in ['[1]','[2]','每周五','每月一次','第1行']:
            self.assertIn(phrase,result['answer'])
        unrelated=self.client.post('/ask',json={'question':'怎么设置多因素认证？','documents':docs}).json()
        self.assertFalse(unrelated['sources'])

    def test_limits(self):
        doc=upload('A.md','模拟说明')
        for fields in [dict(documents=[]),dict(documents=[doc]*6),dict(document=doc,documents=[doc]),dict(documents=[doc,upload('a.MD','其他')])]:
            self.assertEqual(self.client.post('/ask',json={'question':'规则',**fields}).status_code,422)
        with self.assertRaisesRegex(ValueError,'6 MiB'):
            parse_batch([(str(i)+'.txt',b'a'*1600000) for i in range(4)])

    def test_dashboard_data(self):
        response=self.client.get('/api/experiments')
        self.assertEqual(response.status_code,200)
        data=response.json()
        self.assertEqual(data['faq']['V6-fixed']['all']['n'],48)
        self.assertEqual(len(data['profiles']),2)
        self.assertNotIn('question',response.text)
        self.assertNotIn('demo-private',response.text)
