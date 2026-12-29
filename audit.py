"""Post-hoc checks; never used for retrieval or answer generation."""
from collections import Counter
import json
import re
from evaluate import OUT
from make_data import POLICIES


def audit(filename='predictions.jsonl',versions=('base','improved'),dest='audit.json'):
    # Only statements that exactly match a mutually exclusive rule are checked.
    by_topic = {}
    for i,(_,_,_,raw) in enumerate(POLICIES,1):
        by_topic[f'P{i}'] = [[line.split()[1] for line in axis.strip().splitlines()]
                              for axis in raw.strip().split('|')]
    stats = {key:Counter() for key in versions}
    flagged = []
    with (OUT/filename).open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            count = stats[row['version']]
            count['total'] += 1
            if not row['sources']:
                count['false_refusal' if row['ids'] else 'true_refusal'] += 1
                continue
            if not row['mode'].startswith('Qwen'):
                count['fallback'] += 1
                continue
            count['generated'] += 1
            doc = row['sources'][0]
            text = doc['text']
            answer = row['answer'].removesuffix(' [1]')
            errors = []
            for quantity in re.findall(r'\d+(?:小时|个月|分钟|天|年|周|次)',answer):
                if not re.search(r'(?<!\d)'+quantity,text):
                    errors.append(quantity)
            for axis in by_topic.get(doc['id'][:2],[]):
                errors.extend(a for a in axis if a in answer and a not in text)
            if errors:
                count['unsupported_rule'] += 1
                flagged.append(dict(version=row['version'],question=row['question'],answer=answer,evidence=text,flags=errors))
    for count in stats.values():
        if count['total'] != 188:
            raise ValueError('Incomplete predictions')
        count['rule_hallucination_proxy'] = count['unsupported_rule']/max(count['generated'],1)
    (OUT/dest).write_text(json.dumps(dict(stats=stats,flagged=flagged),ensure_ascii=False,indent=2),encoding='utf-8')
    print(stats)


if __name__=='__main__':
    audit()
