"""同一批 24 题上的事后消融，不是独立测试。预算是段数上限，不强制补齐。"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from multidoc import choose_chunks, parse_batch
from personal import _terms, rank_document

ROOT = Path(__file__).resolve().parent
SHA256 = 'ce0dd5baaa4a5bfa7975c99be54b52320ce6f308223d69de4377d263c58fa76b'
BUDGETS = (1, 3, 5)
VERSIONS = ('pool', 'v7', 'v7_score')


def pool(question, chunks, encoder):
    # Mirror personal.rank_document: lift only the final [:3], not the 16-candidate cap.
    query = re.sub(r'请问|如何|怎么|什么|是否|多少|哪些|的|吗|呢', ' ', question.strip())
    words, chars = _terms(query)
    if not (words or chars):
        return []
    candidates = []
    for chunk in chunks:
        terms, letters = _terms(chunk['text'])
        hits = words & terms
        overlap = len(chars & letters) / max(1, len(chars))
        if not hits and (words or not overlap):
            continue
        coverage = len(hits) / len(words) if words else overlap
        lexical = .75 * coverage + .25 * overlap if chars else coverage
        if lexical >= .15:
            candidates.append((lexical, chunk))
    candidates.sort(key=lambda item: -item[0])
    candidates = candidates[:16]
    if not candidates:
        return []
    vectors = np.asarray(encoder.encode([question] + [c['text'] for _, c in candidates]))
    results = []
    for (lexical, chunk), similarity in zip(candidates, vectors[1:] @ vectors[0]):
        score = .45 * lexical + .55 * float(similarity)
        if score >= .48 and similarity >= .30:
            results.append(dict(chunk, score=score))
    return sorted(results, key=lambda c: -c['score'])[:5]


def v7_score(question, groups, encoder):
    # Mirror multidoc.choose_chunks, including candidate order and embedding batch sizes.
    if len(groups) == 1:
        return rank_document(question, groups[0], encoder)
    q = re.sub(r'请问|请根据|分别|列出|告诉我|需要|如何|怎么|什么|是否|多少|哪些|为什么|可以|的|吗|呢', ' ', question)
    words, chars = _terms(q)
    if not words:
        return []
    parts = []
    freq = Counter()
    for docs in groups:
        matches = []
        for doc in docs:
            keys, letters = _terms(doc['text'])
            hit = words & keys
            freq.update(hit)
            if hit:
                matches.append((doc, hit, len(letters & chars) / max(1, len(chars))))
        parts.append(matches)
    n = sum(map(len, groups))
    weights = {term: 1 + np.log((1+n)/(1+freq[term])) for term in words}
    total = sum(weights[k] for k in sorted(weights))
    compare = bool(re.search('分别|对比|比较|各自|有何不同|哪些文件|异同|每份|汇总', question))

    def coverage(hits):
        return sum(weights[w] for w in sorted(hits)) / total

    candidates = []
    for matches in parts:
        matches.sort(key=lambda row: -coverage(row[1]))
        candidates.extend(matches[:5])
    if not candidates:
        return []
    vector = encoder.encode([question])[0]
    ranked = []
    for start in range(0, len(candidates), 6):
        batch = candidates[start:start+6]
        scores = encoder.encode([row[0]['text'] for row in batch]) @ vector
        for (doc, hit, ratio), sim in zip(batch, scores):
            if sim < .38 or (len(hit) < 2 and len(words) > 4 and sim < .63):
                continue
            score = .60 * float(sim) + .32 * coverage(hit) + .08 * ratio
            if score >= .365:
                ranked.append((score, doc, hit))

    # Stable base-score order replaces marginal max: no +.25 new coverage or
    # -.045 per-file penalty. Keep lexical coverage in the score AND all hard gates.
    selected = []
    covered = set()
    per_file = Counter()
    for score, doc, hit in sorted(ranked, key=lambda row: -row[0]):
        name = doc['filename']
        repeated = not (hit - covered) and not (compare and not per_file[name] and score >= .46)
        if selected and (repeated or score < max(.365, selected[0]['score'] * .57)):
            continue
        if per_file[name] >= 2:
            continue
        selected.append(dict(doc, score=round(score, 4)))
        covered.update(hit)
        per_file[name] += 1
        if len(selected) == 5:
            break
    return selected


def case_rows(item, groups, encoder):
    flat = sum(groups, [])
    gold = set(item['files'])
    if not gold.issubset({c['filename'] for c in flat}) or not all(
            any(a in c['text'] for c in flat if c['filename'] in gold) for a in item['answers']):
        raise ValueError(item['question'])
    group = 'outside' if not gold else 'single' if len(gold) == 1 else 'multi'
    q = item['question']
    rankings = {'pool': pool(q, flat, encoder), 'v7': choose_chunks(q, groups, encoder),
                'v7_score': v7_score(q, groups, encoder)}
    for version, ranked in rankings.items():
        for budget in BUDGETS:
            docs = ranked[:budget]
            predicted = {c['filename'] for c in docs}
            exact = predicted == gold
            strict = exact and all(any(a in c['text'] for c in docs) for a in item['answers'])
            yield dict(**item, version=version, budget=budget, group=group, chunks=len(docs),
                       predicted=sorted(predicted), extra=sorted(predicted-gold), missing=sorted(gold-predicted),
                       exact=exact, strict=strict, evidence=[c['source'] for c in docs])


def metrics(rows):
    n = len(rows)
    hits = sum(len(set(r['files']) & set(r['predicted'])) for r in rows)
    extra = sum(len(r['extra']) for r in rows)
    missing = sum(len(r['missing']) for r in rows)
    denominator = 2 * hits + extra + missing
    return dict(n=n, avg_chunks=sum(r['chunks'] for r in rows)/n if n else None,
                strict=sum(r['strict'] for r in rows), exact_files=sum(r['exact'] for r in rows),
                citation_f1=2 * hits / denominator if denominator else None,
                extra_files=extra, missing_files=missing,
                extra_cases=sum(bool(r['extra']) for r in rows),
                missing_cases=sum(bool(r['missing']) for r in rows))


def summarize(rows):
    summary = {'sha256': SHA256, 'note': '同一批24题的事后分析，非独立验证；文件引用为微平均F1，分母为零时为null。'}
    for version in VERSIONS:
        summary[version] = {}
        for budget in BUDGETS:
            subset = [r for r in rows if r['version'] == version and r['budget'] == budget]
            summary[version][str(budget)] = {
                name: metrics([r for r in subset if name == 'all' or r['group'] == name])
                for name in ('all', 'single', 'multi', 'outside')}
    return summary


def main():
    out = ROOT / 'results'
    raw_path, summary_path = out / 'ablation.jsonl', out / 'ablation.json'
    if raw_path.exists() or summary_path.exists():
        out=out/'reproduced'
        raw_path,summary_path=out/'ablation.jsonl',out/'ablation.json'
    raw = (ROOT / 'tests' / 'multi_cases.json').read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('multi_cases.json checksum mismatch')
    suites = json.loads(raw)
    if sum(len(s['cases']) for s in suites) != 24:
        raise ValueError('Expected 24 cases')
    from hybrid import Encoder
    encoder = Encoder()
    encoder.encode(['模型预热'])
    rows = []
    for suite in suites:
        groups = parse_batch([(f['name'], f['text'].encode()) for f in suite['files']])
        for item in suite['cases']:
            rows.extend(case_rows(item, groups, encoder))
    summary = summarize(rows)
    out.mkdir(exist_ok=True)
    with raw_path.open('w', encoding='utf8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    with summary_path.open('w', encoding='utf8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(raw_path, summary_path)


if __name__ == '__main__':
    main()
