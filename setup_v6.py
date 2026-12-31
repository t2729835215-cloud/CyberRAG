"""Fetch pinned, checksum-verified ONNX files, never remote Python code."""
from pathlib import Path
import hashlib, time, requests

DIR=Path(__file__).resolve().parent/'runtime'/'reranker'
BASE='https://huggingface.co/Xenova/bge-reranker-base/resolve/280bcc27a84e0b898c251e06fddb25171bd9b101/'
FILES=[('tokenizer.json',17098079,'48564c5c7d3fa64d85d95e65414a542385f88b0f128fd8d4163fd7a57f2be05c'),
       ('onnx/model_quantized.onnx',279301077,'dd98f3e67837d23210a6b7550c08cced4f61845b940ac45be3565840a10f3244')]


def install():
    DIR.mkdir(parents=True,exist_ok=True)
    for name,size,digest in FILES:
        target=DIR/Path(name).name
        temp=target if target.exists() else target.with_suffix('.part')
        for attempt in range(6):
            offset=temp.stat().st_size if temp.exists() else 0
            if offset==size or target.exists():break
            try:
                with requests.get(BASE+name+'?download=true',stream=True,timeout=(15,70),headers={'Range':f'bytes={offset}-','Accept-Encoding':'identity'}) as r:
                    if r.status_code==206 and r.headers.get('Content-Range')==f'bytes {offset}-{size-1}/{size}':
                        mode='ab'
                    elif r.status_code==200:
                        mode='wb'
                    else:
                        print('Retry HTTP',r.status_code,flush=True)
                        time.sleep(3)
                        continue
                    with temp.open(mode) as f:
                        for block in r.iter_content(2**20):f.write(block)
            except requests.RequestException as exc:
                print(type(exc).__name__,flush=True)
                time.sleep(2+attempt)
        h=hashlib.sha256()
        with temp.open('rb') as f:
            for block in iter(lambda:f.read(2**20),b''):h.update(block)
        if h.hexdigest()!=digest:raise ValueError('Download incomplete or SHA256 mismatch: '+name)
        if temp!=target:temp.replace(target)
        print(name,'verified',flush=True)


if __name__=='__main__':install()
