from pathlib import Path
import json, re, unicodedata
from collections import Counter
import numpy as np
from scipy.sparse import csr_matrix, save_npz, load_npz

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'


def read_lines(name):
    with (DATA / name).open(encoding='utf-8') as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def clean(text):
    return ' '.join(unicodedata.normalize('NFKC', text).split())


def chunks(text, size=420, overlap=60):
    for start in range(0, len(text), size-overlap):
        yield text[start:start+size]
        if start+size >= len(text):
            break


def terms(text):
    for segment in re.findall(r'[a-z0-9]+|[\u4e00-\u9fff]+', clean(text).lower()):
        if segment.isascii():
            yield segment
        else:
            for n in (2, 3):
                for i in range(len(segment)-n+1):
                    yield segment[i:i+n]


def build():
    rows, vocab, cols, values, offsets = [], {}, [], [], [0]
    seen = set()
    for doc in read_lines('docs.jsonl'):
        text = clean(doc['text'])
        key = clean(doc['title']), text
        if not text or key in seen:
            continue
        seen.add(key)
        for block in chunks(text):
            rows.append(dict(doc, text=block))
            for term, freq in Counter(terms(doc['title']+' '+block)).items():
                cols.append(vocab.setdefault(term, len(vocab)))
                values.append(1+np.log(freq))
            offsets.append(len(cols))
    mat = csr_matrix((np.array(values, dtype=np.float32), cols, offsets), shape=(len(rows),len(vocab)))
    idf = np.log((len(rows)+1)/(1+np.bincount(mat.indices, minlength=len(vocab))))+1
    mat.data *= idf[mat.indices]
    norm = np.sqrt(mat.multiply(mat).sum(axis=1).A1).clip(min=1e-8)
    mat.data /= np.repeat(norm, np.diff(mat.indptr))
    save_npz(DATA/'vectors.npz', mat)
    (DATA/'index.json').write_text(json.dumps([vocab, idf.tolist(), rows], ensure_ascii=False), encoding='utf-8')
    print(f'{len(seen)} documents, {len(rows)} chunks, {len(vocab)} features')


class Index:
    def __init__(self):
        self.vocab, self.idf, self.rows = json.loads((DATA/'index.json').read_text(encoding='utf-8'))
        self.matrix = load_npz(DATA/'vectors.npz').tocsc()

    def cosine(self, text):
        counts = Counter(self.vocab[t] for t in terms(text) if t in self.vocab)
        if not counts:
            return np.zeros(len(self.rows))
        weights = np.array([(1+np.log(v))*self.idf[k] for k,v in counts.items()])
        return self.matrix[:,list(counts)] @ (weights / np.linalg.norm(weights))


if __name__ == '__main__':
    build()
