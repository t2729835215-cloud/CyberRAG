import unittest
from provenance import validate
from multidoc import adaptive


class ProvenanceTest(unittest.TestCase):
    def faq(self,answer):
        return validate(dict(mode='选句',answer=answer,sources=[dict(text='每周备份。保留两份。禁止公开。')]))

    def test_ordered_excerpt(self):
        self.assertEqual(self.faq('每周备份。禁止公开。 [1]')['citation_check'],'extractive-match')

    def test_tampering(self):
        for answer in ['每周备份。 [1]','每天备份。禁止公开。 [1]','公开。 [1]','禁止公开。 [2]','禁止公开。每周备份。 [1]']:
            self.assertFalse(self.faq(answer)['sources'],answer)

    def test_files(self):
        docs=[dict(source='甲 第1行',text='记录[2]'),dict(source='乙 第2行',text='三月')]
        text='甲 第1行\n记录［2］ [1]\n\n乙 第2行\n三月 [2]'
        def check(s):return validate(dict(answer=s,sources=docs,mode='完整'),files=2)['sources']
        self.assertEqual(check(text),docs)
        for new in ['甲 第2行','乙 第1行']:
            self.assertFalse(check(text.replace('甲 第1行',new)))
        self.assertFalse(check(text.replace('［2］','[2]')))
        self.assertFalse(check(text.replace('[2]','[1]')))

    def test_abstention(self):
        self.assertNotIn('citation_check',validate(dict(answer='不足',sources=[])))

    def test_filter(self):
        a=dict(filename='A',score=.8,text='档案保存期限为一年。')
        b=dict(filename='B',score=.5,text='保存期限有变。')
        c=dict(filename='C',score=.6,text='图书借阅周期为三周。')
        self.assertEqual(adaptive('档案保存期限？',[a,b]),[a])
        self.assertEqual(adaptive('档案保存期限和图书借阅周期分别是？',[a,b,c]),[a,c])
        self.assertEqual(adaptive('缺依据',[]),[])
