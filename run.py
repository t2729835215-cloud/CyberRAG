import subprocess, time, requests, sys
from indexer import ROOT
from rag import MODEL


def start():
    runtime = ROOT/'runtime'
    exe = runtime/'llama-server.exe'
    weights = runtime/'qwen.gguf'
    if not exe.exists() or not weights.exists():
        raise FileNotFoundError('Run python -S setup_model.py first')
    log = (runtime/'server.log').open('wb')
    proc = subprocess.Popen([str(exe),'-m',str(weights),'--host','127.0.0.1','--port','18089','-np','1','-c','40960','-t','6'],stdout=log,stderr=subprocess.STDOUT)
    log.close()
    try:
        for _ in range(90):
            if proc.poll() is not None:
                break
            try:
                if requests.get(MODEL+'/health',timeout=1).ok:
                    return proc
            except requests.RequestException:
                pass
            time.sleep(1)
        raise RuntimeError('See runtime/server.log')
    except BaseException:
        proc.terminate()
        raise


if __name__=='__main__':
    import uvicorn
    server = None if '--offline' in sys.argv else start()
    try:
        uvicorn.run('app:app',host='127.0.0.1',port=8765)
    finally:
        if server:
            server.terminate()
