"""Local regression checks; needs BGE and the index, no running Qwen process."""
import unittest
from unittest.mock import patch
from hybrid import Hybrid, evidence_answer


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Hybrid()

    def test_examples(self):
        docs=[d for d in self.engine.faq if d['id'].startswith('D')]
        self.assertEqual(len(docs),25)
        for d in docs:
            with self.subTest(doc=d['id']):
                hits,_ = self.engine.retrieve(d['title'])
                self.assertEqual([h['id'] for h in hits],[d['id']])

    def test_ambiguous(self):
        hits,note=self.engine.retrieve('模拟内规：订单库，核心交易，本地快照，演练通过或校验失败')
        self.assertEqual(hits,[])
        self.assertIn('状态',note)

    def test_unsupported(self):
        hits,_=self.engine.retrieve('日志文学和回忆录有什么区别？')
        self.assertFalse(hits)

    def test_negation(self):
        for selection in ('1','0','999','确保无人维护'):
            with patch('hybrid.prompt_for',return_value=('test',1)),patch('hybrid.post',return_value={'content':selection}):
                result=evidence_answer(self.engine,'离职交接需要注意什么？')
                self.assertIn('避免关键文档',result['answer'])
                self.assertNotIn('确保无人维护',result['answer'])


if __name__=='__main__':
    unittest.main()
