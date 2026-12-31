"""Local model launcher. Existing experiments use start() (V4 CPU profile)."""
import os, re, socket, subprocess, time, sys
from indexer import ROOT
from rag import post


def start(large=False,long_gpu=False):
    if large and long_gpu:
        raise ValueError('Select only one model profile')
    runtime = ROOT/'runtime'
    if large or long_gpu:
        runtime /= 'v5'
    exe = runtime/'llama-server.exe'
    weights = ROOT/'runtime'/('v5/qwen4.gguf' if large else 'qwen.gguf')
    if not exe.exists() or not weights.exists():
        raise FileNotFoundError('Missing model runtime: '+str(runtime))
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',18089))==0:
            raise RuntimeError('Port 18089 is busy. Stop the other local model first.')
    context=35840 if long_gpu else (8192 if large else 40960)
    model='Qwen3-4B Q4_K_M' if large else 'Qwen3-0.6B Q8_0'
    args=[str(exe),'-m',str(weights),'--host','127.0.0.1','--port','18089','-np','1','-c',str(context),'-t','6']
    if large:
        args.extend(['--device','Vulkan0','-ngl','18','-b','256','-ub','128'])
    if long_gpu:
        args.extend(['--device','Vulkan0','-ngl','99','-fa','on','-b','512','-ub','256'])
    logfile=runtime/('long.log' if long_gpu else 'server.log')
    with logfile.open('wb') as log:
        proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT)
    os.environ.pop('CYBERRAG_OFFLINE',None)
    try:
        for _ in range(90):
            if proc.poll() is not None:
                break
            try:
                with socket.create_connection(('127.0.0.1',18089),timeout=1) as s:
                    s.sendall(b'GET /health HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n')
                    ready=b' 200 ' in s.recv(128).split(b'\r\n')[0]
            except OSError:
                ready=False
            if ready and proc.poll() is None:
                backend='CPU'
                if large or long_gpu:
                    match=re.search(r'offloaded (\d+)/(\d+) layers to GPU',logfile.read_text(encoding='utf8',errors='replace'))
                    if not match or int(match[1])==0:
                        raise RuntimeError('GPU offload not confirmed')
                    backend=f'Vulkan + CPU ({match[1]}/{match[2]} layers)'
                os.environ.update(CYBERRAG_CONTEXT=str(context),CYBERRAG_MODEL=model,CYBERRAG_BACKEND=backend)
                print(model,backend,'context:',context,flush=True)
                return proc
            time.sleep(.8)
        raise RuntimeError('See '+str(logfile))
    except BaseException:
        proc.terminate()
        proc.wait(timeout=10)
        raise


def launch():
    if '--offline' in sys.argv:
        os.environ['CYBERRAG_OFFLINE']='1'
        return None
    if '--long' in sys.argv:
        return start(long_gpu=True)
    if '--cpu' not in sys.argv and (ROOT/'runtime/v5/qwen4.gguf').exists():
        try:
            return start(large=True)
        except (RuntimeError,OSError) as error:
            print('4B unavailable; attempting CPU profile:',error,flush=True)
    return start()


if __name__=='__main__':
    import uvicorn
    server=launch()
    try:
        uvicorn.run('app:app',host='127.0.0.1',port=8765)
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)
