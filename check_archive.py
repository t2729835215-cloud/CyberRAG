"""Rebuild the sparse Web baseline from a committed archive. No model weights required."""
from pathlib import Path
import tempfile,subprocess,sys,zipfile,os,venv,argparse

ROOT=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--reuse-python',action='store_true',help='Reuse installed dependencies; not a fresh Python environment')
    args=parser.parse_args()
    env=dict(os.environ,PYTHONIOENCODING='utf-8',CYBERRAG_OFFLINE='1')
    env.pop('PYTHONPATH',None)
    env.pop('PYTHONHOME',None)
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/'source'
        archive=Path(tmp)/'code.zip'
        subprocess.run(['git','archive','--format=zip','-o',str(archive),'HEAD'],cwd=ROOT,check=True)
        with zipfile.ZipFile(archive) as z:z.extractall(dest)
        assert not (dest/'runtime').exists() and not (dest/'data').exists()
        python=sys.executable
        def run(*cmd):
            subprocess.run([str(python),'-X','utf8=0',*cmd],cwd=dest,env=env,check=True)
        if not args.reuse_python:
            venv.create(Path(tmp)/'env',with_pip=True)
            python=Path(tmp)/'env'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            run('-m','pip','install','--disable-pip-version-check','--only-binary=:all:','--timeout','15','--retries','1','-r','requirements.txt')
            run('-m','pip','check')
        run('make_data.py')
        run('indexer.py')
        run('-c', '''from fastapi.testclient import TestClient
from app import app,engine
from rag import Search
assert isinstance(engine,Search) and len(engine.rows)==5420
client=TestClient(app)
for route in ['/','/dashboard','/api/experiments']:
    assert client.get(route).status_code==200
r=client.post('/ask',json={'question':'备份恢复演练有什么用？'}).json()
assert r['sources'] and r['citation_check']=='extractive-match',r
print('Clean archive: offline sparse API OK',r['sources'][0]['id'])''')
        print('Dependencies:', 'reused' if args.reuse_python else 'fresh virtual environment')


if __name__=='__main__':main()
