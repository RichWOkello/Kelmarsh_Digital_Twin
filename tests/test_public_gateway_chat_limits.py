import asyncio
from scripts.serve_public_demo import PublicGateway

async def request(gateway, path, method='POST', data=b'{}'):
    sent=[]
    async def receive():
        return {'type':'http.request','body':data,'more_body':False}
    async def send(msg):
        sent.append(msg)
    await gateway({'type':'http','path':path,'method':method,'query_string':b''},receive,send)
    return sent[0]['status'], sent[-1]['body'], dict(sent[0]['headers'])

async def ok(scope, receive, send):
    await send({'type':'http.response.start','status':200,'headers':[]})
    await send({'type':'http.response.body','body':b'OK'})

def run(coro): return asyncio.run(coro)

def test_six_consecutive_questions_have_separate_budgets():
    async def check():
        g=PublicGateway(ok,chat=True)
        for _ in range(6):
            assert (await request(g,'/api/engineering/command'))[0]==200
            assert (await request(g,'/api/assistant'))[0]==200
        status,body,headers=await request(g,'/api/assistant')
        assert status==429 and b'Chat request allowance' in body and headers[b'retry-after']==b'10'
        assert (await request(g,'/api/engineering/command'))[0]==200
    run(check())

def test_chat_disabled():
    assert run(request(PublicGateway(ok),'/api/assistant'))[0]==503

def test_upload_blocked():
    assert run(request(PublicGateway(ok,chat=True),'/api/upload'))[0]==404

def test_oversize_blocked():
    assert run(request(PublicGateway(ok,chat=True),'/api/assistant',data=b'x'*65537))[0]==413

def test_fast_questions_have_separate_concurrent_lane():
    async def check():
        entered=asyncio.Event(); release=asyncio.Event()
        count=0
        async def app(scope,receive,send):
            nonlocal count
            if scope['path']=='/api/assistant':
                count+=1
                if count==4: entered.set()
                await release.wait()
            await ok(scope,receive,send)
        g=PublicGateway(app,chat=True)
        tasks=[asyncio.create_task(request(g,'/api/assistant')) for _ in range(4)]
        await entered.wait()
        try:
            status,body,_=await request(g,'/api/assistant')
            assert status==429 and b'Too many assistant requests' in body
            assert (await request(g,'/api/engineering/command'))[0]==200
            assert (await request(g,'/api/status','GET'))[0]==200
        finally:
            release.set(); await asyncio.gather(*tasks)
        assert g.chat_active==g.analysis_active==g.active==0
        assert (await request(g,'/api/assistant'))[0]==200
    run(check())

def test_general_budget_does_not_consume_chat():
    async def check():
        g=PublicGateway(ok,chat=True); g.general.tokens=0; g.general.rate=0
        assert (await request(g,'/api/status','GET'))[0]==429
        assert (await request(g,'/api/engineering/command'))[0]==200
        assert (await request(g,'/api/assistant'))[0]==200
    run(check())

def test_analysis_limit_independent_of_chat():
    async def check():
        g=PublicGateway(ok,chat=True)
        for _ in range(10): assert (await request(g,'/api/engineering/command'))[0]==200
        assert (await request(g,'/api/engineering/command'))[0]==429
        assert (await request(g,'/api/assistant'))[0]==200
    run(check())
