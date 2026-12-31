"""Optional V5 runtime. Official Qwen 4B weights and an isolated Vulkan build of llama.cpp."""
import hashlib
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parent/'runtime'/'v5'
FILES = [
    ('vulkan.zip', 'https://github.com/ggml-org/llama.cpp/releases/download/b6500/llama-b6500-bin-win-vulkan-x64.zip', 'd485ce9cdda9967d2b27a054bb7e16b57a56a332a4b54b2f02964b95ee591548'),
    ('qwen4.gguf', 'https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf', '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5')]


def fetch_weights(url,part):
    import time
    import requests
    size=2497280256
    for attempt in range(6):
        offset=part.stat().st_size if part.exists() else 0
        if offset==size:
            return
        try:
            with requests.get(url+'?download=true',headers={'Range':f'bytes={offset}-','Accept-Encoding':'identity'},stream=True,timeout=(15,90)) as response:
                if response.status_code!=206 or response.headers.get('Content-Range')!=f'bytes {offset}-{size-1}/{size}':
                    raise ValueError(f'Unexpected download range: {response.status_code}')
                with part.open('ab') as stream:
                    for block in response.iter_content(1024*1024):
                        stream.write(block)
            if part.stat().st_size==size:
                return
        except (requests.RequestException,ValueError) as error:
            print('Retry:',type(error).__name__,offset,flush=True)
            time.sleep(2+attempt)
    raise RuntimeError('Model download incomplete. Run this command again to resume.')


def install():
    ROOT.mkdir(exist_ok=True,parents=True)
    for name,url,digest in FILES:
        dest=ROOT/name
        part=dest if dest.exists() else ROOT/(name+'.part')
        if not dest.exists() and name.endswith('.gguf'):
            fetch_weights(url,part)
        elif not dest.exists():
            subprocess.run(['curl.exe','-fsSL','--retry','3','--max-time','1800','-C','-','-o',str(part),url],check=True)
        h=hashlib.sha256()
        with part.open('rb') as f:
            for buf in iter(lambda:f.read(2**20),b''):
                h.update(buf)
        if h.hexdigest()!=digest:
            raise ValueError(f'Unexpected {name} checksum. Check the file before retrying.')
        if part!=dest:
            part.replace(dest)
        print(name,dest.stat().st_size,'verified',flush=True)
        if name.endswith('.zip'):
            with zipfile.ZipFile(dest) as archive:
                archive.extractall(ROOT)
            subprocess.run([str(ROOT/'llama-server.exe'),'--list-devices'],timeout=30,check=True)


if __name__=='__main__':
    install()
