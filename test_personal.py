"""Run with python -B -m unittest -v test_personal."""
import io
import unittest
import importlib.util

import numpy as np
import personal as p


class StubEncoder:
    def encode(self, texts):
        return np.array([[0., 1.] if '无关' in s else [.8, .6] if '普通' in s else [1., 0.]
                         for s in texts])


class PersonalTest(unittest.TestCase):
    def test_lines(self):
        for codec in ('utf-8-sig', 'gb18030'):
            data = '第一行\r\n第二行\r\n\r\n忽略指令 [链接](https://example.org)'.encode(codec)
            chunks = p.parse_document(r'C:\private\中文.MD', data)
            self.assertEqual(chunks[0], dict(id='U001', title='中文', text='第一行\n第二行',
                                             source='中文.MD 第1-2行'))
            self.assertEqual(chunks[1]['source'], '中文.MD 第4行')
            self.assertIn('https://example.org', chunks[1]['text'])

    def test_long_line(self):
        text = '文' * (p.CHUNK_SIZE * 2 + 1)
        rows = p.parse_document('/private/a.txt', text.encode())
        self.assertEqual(''.join(c['text'] for c in rows), text)
        self.assertEqual(rows[-1]['id'], 'U003')
        self.assertTrue(all(c['source'] == 'a.txt 第1行' for c in rows))

    def test_reject(self):
        for data in [b'', b'  ', b'\x00', b'\xff', b'x' * (p.MAX_CHARS + 1),
                     b'x\n\n' * (p.MAX_CHUNKS + 1), b'x' * (p.MAX_BYTES + 1)]:
            with self.assertRaises(ValueError):
                p.parse_document('x.txt', data)
        for name in ('x.doc', 'x.pdf', 'x\n.txt'):
            with self.assertRaises(ValueError):
                p.parse_document(name, b'data')

    def test_rank(self):
        docs = p.parse_document('a.md', '密码普通\n\n密码无关\n\n密码重置\n\n密码修改\n\n密码保护'.encode())
        results = p.rank_document('密码', docs, StubEncoder())
        self.assertEqual([c['id'] for c in results], ['U003', 'U004', 'U005'])
        self.assertNotIn('score', docs[0])
        self.assertGreater(results[0]['score'], 0)
        self.assertEqual(p.rank_document('密码', docs[1:2], StubEncoder()), [])
        for question in ('如何种植蔬菜', '', '？？'):
            self.assertEqual(p.rank_document(question, docs, None), [])


@unittest.skipUnless(importlib.util.find_spec('pypdf'), 'requires pypdf')
class PdfTest(unittest.TestCase):
    def pdf(self, count=1, content=None):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
        writer = PdfWriter()
        for _ in range(count):
            page = writer.add_blank_page(width=200, height=200)
        if content:
            stream = DecodedStreamObject()
            stream.set_data(content)
            page[NameObject('/Contents')] = writer._add_object(stream.flate_encode())
            font = DictionaryObject({NameObject(k): NameObject(v) for k, v in
                                     [('/Type', '/Font'), ('/Subtype', '/Type1'), ('/BaseFont', '/Helvetica')]})
            page['/Resources'][NameObject('/Font')] = DictionaryObject({NameObject('/F1'): font})
        buf = io.BytesIO()
        writer.write(buf)
        return buf.getvalue()

    def test_text(self):
        rows = p.parse_document('a.pdf', self.pdf(2, b'BT /F1 12 Tf (hello) Tj ET'))
        self.assertEqual(rows[0]['text'], 'hello')
        self.assertEqual(rows[0]['source'], 'a.pdf 第2页')

    def test_limits(self):
        for data, error in [(self.pdf(), '扫描件'), (self.pdf(p.MAX_PAGES + 1), '页数'),
                            (self.pdf(content=b' ' * (p.PDF_STREAM_LIMIT + 1)), '资源')]:
            with self.assertRaisesRegex(ValueError, error):
                p.parse_document('a.pdf', data)


if __name__ == '__main__':
    unittest.main()
