import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from test_multi import upload
from support_gate import missing_support
from evaluate_support import score


class SupportTest(unittest.TestCase):
    def test_cost(self):
        self.assertIn('费用',missing_support('预约多少钱？',[dict(text='每人可预约三小时。')]))
        self.assertEqual(missing_support('预约多少钱？',[dict(text='预约费用为十元。')]),[])

    def test_nearby_subject(self):
        docs=[dict(text='游泳馆开放到下午五点。打印每页一元。')]
        self.assertEqual(missing_support('游泳馆多少钱？',docs,clauses=False),[])
        self.assertIn('费用',missing_support('游泳馆多少钱？',docs))

    def test_compound(self):
        docs=[dict(text='图书借期三周。')]
        self.assertEqual(missing_support('图书能借多久，押金是多少？',docs),['押金'])
        self.assertEqual(missing_support('图书能借多久，押金是多少？',docs+[dict(text='押金为二十元。')]),[])

    def test_denominators(self):
        rows=[dict(files=['a'],predicted=[],correct=False),dict(files=[],predicted=['a'],correct=False)]
        r=score(rows)
        self.assertEqual((r['correct'],r['false_reject'],r['unsupported']),(0,1,1))

    def test_local_api(self):
        client=TestClient(app)
        args=dict(document=upload('示例.txt','网球场提前五天开放预约。网球场每次可订两小时。'),strategy='strict')
        with patch('requests.Session.request',side_effect=AssertionError('network')):
            good=client.post('/ask',json=dict(args,question='网球场提前几天开放预约？')).json()
            self.assertEqual(good['citation_check'],'extractive-match')
            bad=client.post('/ask',json=dict(args,question='网球场预约需要多少钱？')).json()
            self.assertFalse(bad['sources'])
            self.assertIn('费用',bad['missing_attributes'])
            self.assertNotIn('五天',bad['answer'])
