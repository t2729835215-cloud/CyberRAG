"""Synthetic logic checks only: no model, benchmark cases or output files."""
import unittest
from unittest.mock import patch

import numpy as np

import evaluate_ablation as ab
from multidoc import choose_chunks, parse_batch
from personal import rank_document


class Encoder:
    def __init__(self, **scores):
        self.scores = scores

    def encode(self, texts):
        return np.array([[self.scores.get(t, 1.)] for t in texts])


def groups(*texts):
    return parse_batch([(f'{i}.txt', text.encode()) for i, text in enumerate(texts)])


class AblationTest(unittest.TestCase):
    def test_native_and_prefixes(self):
        docs = groups('alpha\n\nalpha\n\nalpha', 'alpha', 'alpha', 'alpha', 'alpha')
        item = dict(question='分别 alpha', files=['0.txt'], answers=['alpha'])
        encoder = Encoder()
        with patch.object(ab, 'pool', wraps=ab.pool) as p, \
             patch.object(ab, 'choose_chunks', wraps=choose_chunks) as v, \
             patch.object(ab, 'v7_score', wraps=ab.v7_score) as s:
            rows = list(ab.case_rows(item, docs, encoder))
            for fn in (p, v, s):
                fn.assert_called_once()
        self.assertEqual(len(rows), 9)
        native = {'pool': rank_document(item['question'], sum(docs, []), encoder),
                  'v7': choose_chunks(item['question'], docs, encoder)}
        for version in ab.VERSIONS:
            subset = [r for r in rows if r['version'] == version]
            self.assertEqual([r['chunks'] for r in subset], [1, 3, 5])
            for row in subset:
                self.assertEqual(row['evidence'], subset[-1]['evidence'][:row['budget']])
            if version in native:
                self.assertEqual(subset[1 if version == 'pool' else 2]['evidence'],
                                 [c['source'] for c in native[version]])
        self.assertEqual(ab.v7_score(item['question'], docs, encoder), native['v7'])
        self.assertEqual(len(ab.v7_score('alpha', docs, encoder)), 1)

    def test_coverage_bonus_removed(self):
        docs = groups('alpha beta', 'alpha')
        encoder = Encoder(alpha=1., **{'alpha beta': .75})
        q = 'alpha beta query'
        self.assertEqual(choose_chunks(q, docs, encoder)[0]['text'], 'alpha beta')
        self.assertEqual(ab.v7_score(q, docs, encoder)[0]['text'], 'alpha')

    def test_file_penalty_removed_but_quota_kept(self):
        docs = groups('alpha\n\nbeta\n\ngamma', 'delta')
        encoder = Encoder(beta=.97, gamma=.95, delta=.94)
        q = 'alpha beta gamma delta'
        self.assertEqual([c['text'] for c in choose_chunks(q, docs, encoder)], ['alpha', 'delta', 'beta'])
        self.assertEqual([c['text'] for c in ab.v7_score(q, docs, encoder)], ['alpha', 'beta', 'delta'])

    def test_metrics(self):
        docs = groups('alpha one', 'beta two', 'gamma three')
        items = [dict(question='none', files=[], answers=[]),
                 dict(question='alpha', files=['0.txt'], answers=['one']),
                 dict(question='alpha', files=['1.txt', '2.txt'], answers=['two'])]
        rows = [r for item in items for r in ab.case_rows(item, docs, Encoder())]
        stats = ab.summarize(rows)['pool']['5']
        self.assertIsNone(stats['outside']['citation_f1'])
        self.assertEqual(stats['single']['strict'], 1)
        self.assertEqual(stats['multi']['missing_files'], 2)
        self.assertEqual(stats['multi']['missing_cases'], 1)
        self.assertEqual(stats['multi']['extra_files'], 1)
        self.assertEqual(stats['all']['citation_f1'], .4)
        self.assertEqual(stats['all']['strict'], 2)
        self.assertEqual(stats['all']['avg_chunks'], 2/3)


if __name__ == '__main__':
    unittest.main()
