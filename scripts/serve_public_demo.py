"""Run a restricted, separate Kelmarsh demonstration on Windows or Linux.
No raw data or private review files are copied. Review permitted contents first.
"""
import argparse
import asyncio
import importlib
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT.parent / 'Kelmarsh_Public_Demo'
GET = {'/', '/api/status', '/api/geometry', '/api/aerial-texture', '/api/frame',
       '/api/series', '/api/events', '/api/results', '/api/surface', '/api/event-index',
       '/api/github-profile', '/api/weather', '/api/engineering/fleet',
       '/api/engineering/wake', '/api/engineering/scenario', '/api/engineering/report',
       '/api/engineering/research'}
POST = {'/api/assistant', '/api/engineering/command'}
ANALYSIS = {'/api/surface', '/api/engineering/report', '/api/engineering/command'}
ASSETS = {'.js', '.mjs', '.css', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.ico', '.woff2', '.woff', '.json', '.wasm'}

class Bucket:
    def __init__(self, rate, capacity):
        self.rate, self.capacity = rate, capacity
        self.tokens, self.last = capacity, time.monotonic()
    def take(self):
        now = time.monotonic()
        self.tokens = min(self.capacity, self.tokens + (now - self.last)*self.rate)
        self.last = now
        if self.tokens < 1: return False
        self.tokens -= 1
        return True

class PublicGateway:
    """Single-process, global request budgets; not a production security audit."""
    def __init__(self, app, chat=False):
        self.app, self.chat = app, chat
        self.general = Bucket(30, 60)
        self.chat_budget = Bucket(.3, 6)
        self.analysis_budget = Bucket(.5, 10)
        self.active = self.chat_active = self.analysis_active = 0
    async def reject(self, send, code, message, retry=None):
        import json
        body = json.dumps({'detail':message}).encode()
        headers = [(b'content-type',b'application/json'),(b'cache-control',b'no-store'),(b'x-content-type-options',b'nosniff')]
        if retry is not None:
            headers.append((b'retry-after', str(retry).encode('ascii')))
        await send({'type':'http.response.start','status':code,'headers':headers})
        await send({'type':'http.response.body','body':body})
    async def __call__(self, scope, receive, send):
        if scope['type']=='lifespan': return await self.app(scope,receive,send)
        if scope['type']!='http':
            if scope['type']=='websocket': await send({'type':'websocket.close','code':1008})
            return
        path, method = scope['path'], scope['method']
        asset = path.startswith('/assets/') and Path(path).suffix.lower() in ASSETS and all(p not in ('','.','..') and not p.startswith('.') and '\\' not in p for p in path.split('/')[2:])
        if not ((method in ('GET','HEAD') and (path in GET or asset)) or (method=='POST' and path in POST)):
            return await self.reject(send,404,'Not available in the public demonstration.')
        if path=='/api/assistant' and not self.chat:
            return await self.reject(send,503,'Public assistant is disabled until reviewed and enabled by the owner.')
        if len(scope.get('query_string',b''))>4096: return await self.reject(send,414,'Query too long.')
        # Keep independent budgets for inference and command/analysis requests.
        # The browser makes a command request before each ordinary chat request.
        is_chat = path == '/api/assistant'
        is_analysis = path in ANALYSIS
        if self.active >= 24:
            return await self.reject(send, 429, 'Public server connection limit reached. Retry shortly.', 3)
        if is_chat:
            if self.chat_active >= 4:
                return await self.reject(send, 429, 'Too many assistant requests. Retry shortly.', 5)
            if not self.chat_budget.take():
                return await self.reject(send, 429, 'Chat request allowance reached. Retry in 10 seconds.', 10)
        elif is_analysis:
            if self.analysis_active:
                return await self.reject(send, 429, 'Another engineering command or report is running. Retry shortly.', 5)
            if not self.analysis_budget.take():
                return await self.reject(send, 429, 'Engineering command allowance reached. Retry in 5 seconds.', 5)
        elif self.active >= 22 or not self.general.take():
            return await self.reject(send, 429, 'Dashboard request limit reached. Pause replay or retry shortly.', 2)
        self.active += 1
        self.chat_active += int(is_chat)
        self.analysis_active += int(is_analysis)
        try:
            if method=='POST':
                chunks=[]; total=0
                try:
                    async with asyncio.timeout(10):
                        while True:
                            msg=await receive()
                            if msg['type']=='http.disconnect': return
                            chunk=msg.get('body',b''); total+=len(chunk)
                            if total>65536: return await self.reject(send,413,'Request too large.')
                            chunks.append(chunk)
                            if not msg.get('more_body',False): break
                except TimeoutError: return await self.reject(send,408,'Request timed out.')
                body=b''.join(chunks); consumed=False; original_receive=receive
                async def receive_body():
                    nonlocal consumed
                    if not consumed:
                        consumed=True
                        return {'type':'http.request','body':body,'more_body':False}
                    return await original_receive()
                receive=receive_body
            async def headers(message):
                if message['type']=='http.response.start':
                    message['headers']=list(message.get('headers',[]))+[(b'x-content-type-options',b'nosniff'),(b'referrer-policy',b'no-referrer'),(b'x-frame-options',b'DENY')]
                await send(message)
            await self.app(scope,receive,headers)
        finally:
            self.active -= 1
            self.chat_active -= int(is_chat)
            self.analysis_active -= int(is_analysis)

def copy_file(src,dst):
    if src.is_symlink() or not src.is_file() or not src.resolve().is_relative_to(ROOT):
        raise ValueError(f'Unsafe source: {src}')
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dst)

def prepare():
    from scripts.prepare_public_release import select_files
    if DEST.exists(): raise FileExistsError(f'{DEST} already exists; use --serve or rename the existing demo before rebuilding.')
    release=ROOT/'public/release'
    files=select_files(release)
    # Copy only the known serving release and application code. No reports or private config.
    sources=[ROOT/'app.py']
    for folder,suffixes in [('source',{'.py'}),('digital_twin',ASSETS|{'.html'})]:
        sources.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix.lower() in suffixes and not any(part.startswith('.') or part=='__pycache__' for part in p.relative_to(ROOT).parts))
    try:
        DEST.mkdir()
        for path in sources+files: copy_file(path,DEST/path.relative_to(ROOT))
    except Exception:
        # Keep incomplete directory visible; never delete user files automatically.
        raise
    (DEST/'.prepared').write_text('Prepared isolated public demo. Review before enabling external access.',encoding='utf-8')
    print(f'Prepared: {DEST}\nCopied {len(files)} release files and {len(sources)} application files.')
    print('Review manifest, event descriptions, feature disposition, assets and source for privacy and licensing. No local reports, raw data or review.json copied.')

def refresh_code():
    """Refresh only reviewed chatbot code, without copying release or private files."""
    if not (DEST/'.prepared').is_file() or DEST.is_symlink():
        raise RuntimeError('Prepare the isolated public demo first.')
    # Refuse redirected paths; do not copy or modify release data.
    names=('app.py','source/project_assistant.py','source/fast_answers.py','source/github_profile.py','digital_twin/main.js','digital_twin/index.html')
    for name in names:
        src=ROOT/name; dst=DEST/name
        if not src.is_file() or src.is_symlink() or not src.resolve().is_relative_to(ROOT):
            raise ValueError(f'Unsafe source: {src}')
        if not dst.parent.resolve().is_relative_to(DEST.resolve()) or dst.is_symlink():
            raise ValueError(f'Unsafe destination: {dst}')
    for name in names:
        dst=DEST/name; tmp=dst.with_name(dst.name+'.kelmarsh-update')
        if tmp.exists() or tmp.is_symlink():
            raise ValueError(f'Remove stale temporary file after reviewing it: {tmp}')
        copy_file(ROOT/name,tmp)
        os.replace(tmp,dst)
    print('Public assistant source refreshed; existing historical release unchanged.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--prepare',action='store_true'); group.add_argument('--serve',action='store_true'); group.add_argument('--refresh-code',action='store_true',help='Refresh chatbot code in the existing demo; stop its server first.')
    p.add_argument('--enable-chat',action='store_true',help='Enable the bounded public assistant after reviewing its data and local inference.')
    p.add_argument('--port',type=int,default=8015)
    a=p.parse_args()
    if a.prepare: return prepare()
    if a.refresh_code: return refresh_code()
    if not (DEST/'.prepared').is_file(): raise RuntimeError('Run --prepare first.')
    os.environ['KELMARSH_RELEASE']=str(DEST/'public/release')
    os.environ['KELMARSH_OLLAMA_BASE']='http://127.0.0.1:11434'
    os.environ['KELMARSH_LLAMA_MODEL']='llama3.2:3b'
    os.chdir(DEST); sys.path.insert(0,str(DEST))
    import uvicorn
    app=importlib.import_module('app').app
    print('Public demonstration: uploads and non-allowlisted endpoints disabled; independent chat and engineering limits enabled; model inference bounded separately.')
    uvicorn.run(PublicGateway(app,chat=a.enable_chat),host='127.0.0.1',port=a.port,workers=1,limit_concurrency=32,proxy_headers=False)

if __name__=='__main__': main()
