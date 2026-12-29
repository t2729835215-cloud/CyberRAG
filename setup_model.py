"""Fetch pinned Windows CPU runtime and official Qwen weights; verify before use."""
import hashlib, subprocess, zipfile
from pathlib import Path
root = Path(__file__).resolve().parent / 'runtime'
root.mkdir(exist_ok=True)
files = [
 ('llama.zip','https://github.com/ggml-org/llama.cpp/releases/download/b6500/llama-b6500-bin-win-cpu-x64.zip','73e00267e852e666a6fce2c3fb7a2603dd1934a37259f3f45c2c1b6983fa605a'),
 ('qwen.gguf','https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf','9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031')]
for name,url,digest in files:
    dest = root / name
    if not dest.exists():
        part = dest.with_suffix('.part')
        subprocess.run(['curl.exe','-fsSL','--retry','3','--max-time','900','-o',str(part),url],check=True)
    else:
        part = dest
    h = hashlib.sha256()
    with part.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576), b''):
            h.update(chunk)
    if h.hexdigest() != digest:
        raise ValueError('SHA256 mismatch: '+name)
    if part != dest:
        part.replace(dest)
    if name.endswith('.zip'):
        with zipfile.ZipFile(dest) as z:
            z.extractall(root)
    print(name, 'verified',flush=True)
