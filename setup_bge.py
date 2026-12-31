"""Install the two pinned BGE files into the ignored local runtime directory."""
import hashlib
from pathlib import Path
import subprocess

BASE = 'https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/75c43b069aac4d136ba6bc1122f995fedcfd2781/'
DIR = Path(__file__).resolve().parent / 'runtime' / 'bge'
FILES = {'onnx/model_quantized.onnx': '15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc',
         'vocab.txt': 'ca4f9781030019ab9b253c6dcb8c7878b6dc87a5'}


def download():
    DIR.mkdir(parents=True, exist_ok=True)
    for path, expected in FILES.items():
        dest = DIR / Path(path).name
        temp = dest if dest.exists() else dest.with_suffix('.part')
        if not dest.exists():
            subprocess.run(['curl','-fsSL','--retry','2','--max-time','180',BASE+path,'-o',str(temp)],check=True)
        raw = temp.read_bytes()
        digest = hashlib.sha256(raw) if path.endswith('.onnx') else hashlib.sha1(b'blob %d\0'%len(raw)+raw)
        if digest.hexdigest() != expected:
            raise ValueError('Unexpected file content: '+path)
        if temp != dest:
            temp.replace(dest)
        print(path,len(raw),'verified')


if __name__=='__main__':
    download()
