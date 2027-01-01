import unittest,re
from evaluate_attribution import pairs,classify,metrics


class Attribution(unittest.TestCase):
    def test_control(self):
        cases=list(pairs())
        self.assertEqual(len(cases),48)
        for a,b in zip(cases[::2],cases[1::2]):
            self.assertEqual(a['question'],b['question'])
            self.assertEqual(sum(x!=y for x,y in zip(a['evidence'].splitlines(),b['evidence'].splitlines())),1)
            self.assertEqual(len(set(re.findall(r'\d+',a['evidence']))),12)
            self.assertEqual(classify(a,a['target']),'match')
            self.assertEqual(classify(b,a['target']),'misbound')
            self.assertIsNone(b['target'])

    def test_invalid_is_not_abstention(self):
        case=list(pairs())[1]
        for s,k in [('未知。','refusal'),('100','novel'),('12或13','invalid'),('','invalid')]:
            self.assertEqual(classify(case,s),k)
        self.assertEqual(metrics([dict(case,status='invalid')])['correct'],0)
