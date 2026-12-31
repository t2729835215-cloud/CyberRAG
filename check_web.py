"""Check the local web demo using an isolated Chrome profile and a temporary loopback port."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread, Event
import socket, subprocess, time
import uvicorn
from fastapi.testclient import TestClient
from app import app, engine
from indexer import ROOT


def main():
    client=TestClient(app)
    for profile,count in [('fast',50),('standard',50),('expanded',75),('campus',100)]:
        if profile in ('expanded','campus') and not client.get('/runtime').json()['reranker']:
            continue
        cards=client.get('/library',params={'profile':profile}).json()
        assert len(cards)==len(set(x['title'] for x in cards))==count
        for item in cards:
            import app as web
            assert web.profile_engine(profile).answer(item['title'],llm=False)['sources'][0]['id']==item['id']
    history=[]
    for q in ['模拟内规：订单库，核心交易，能否恢复？','本地快照','校验失败']:
        r=client.post('/ask',json=dict(question=q,history=history)).json()
        if len(history)<4:
            assert r['suggestions'] and not r['sources']
        else:
            assert r['sources'][0]['id']=='P1-1112'
        history.extend([dict(role='user',content=q),dict(role='assistant',content=r['answer'])])
    conflict=engine.answer('模拟内规：临时访客、只读权限、财务平台，复核过关和权限超出了批准范围。',llm=False)
    assert not conflict['sources'] and conflict['missing']==[3]
    print('Title routes, three-turn FastAPI flow and conflict regression passed.')
    chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    if not chrome.is_file():
        print('Chrome missing; skipped screenshots.')
        return
    # Headless desktop Chrome enforces a minimum window width. Use an exact CSS viewport.
    from fastapi.responses import HTMLResponse
    done=Event()
    status=[]
    @app.get('/_browser',response_class=HTMLResponse)
    def browser():
        return (ROOT/'tests/browser.html').read_text(encoding='utf8')
    @app.get('/_check/{result}')
    def checked(result:str):
        status.append(result)
        done.set()
        return True
    @app.get('/_narrow_preview',response_class=HTMLResponse)
    def preview():
        return '<body style="margin:0"><iframe style="border:none;display:block;width:390px;height:844px" src="/"></iframe></body>'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        url='http://127.0.0.1:'+str(sock.getsockname()[1])
        server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
        worker=Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                proc=subprocess.Popen([str(chrome),'--headless','--disable-gpu','--disable-extensions','--no-first-run','--user-data-dir='+folder,url+'/_browser'])
                try:
                    assert done.wait(22) and status==['pass'],status
                    print('Chrome: session, switch, upload, citation, privacy and deletion passed.')
                finally:
                    proc.terminate()
                    proc.wait(timeout=8)
            pages=[('1400,950','demo-v8.png','/'),('390,844','demo-v8-narrow.png','/_narrow_preview'),
                   ('1440,1060','dashboard-v8.png','/dashboard#long'),('1440,1000','ablation-v8.png','/dashboard#ablation')]
            for size,output,route in pages:
                with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                    subprocess.run([str(chrome),'--headless','--disable-gpu','--disable-extensions','--no-first-run','--user-data-dir='+folder,'--window-size='+size,'--virtual-time-budget=3000','--screenshot='+str(ROOT/output),url+route],check=True,timeout=25)
                assert (ROOT/output).stat().st_size>10000
        finally:
            server.should_exit=True
            worker.join(5)


if __name__=='__main__':
    main()
