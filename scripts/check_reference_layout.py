"""Check the new clock and assistant interface using artificial browser inputs."""
import os
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1] / 'digital_twin'
html = re.sub(r'<script\b[^>]*>.*?</script>', '', (root/'index.html').read_text(encoding='utf-8'), flags=re.S)
html = re.sub(r'<link rel="stylesheet"[^>]*>', '', html)
html = html.replace('</head>', '<style>' + (root/'visual-v7.css').read_text(encoding='utf-8') + '</style></head>')
source = (root/'main.js').read_text(encoding='utf-8')
# This artificial scene tests the interface only. It does not pretend to render the real farm.
source = source.replace("await import('./scene.js?v=wind-8')", "({createScene:()=>({setSolarTime:date=>({phase:date.getUTCHours()<6?'Night':'Daylight',altitude:-20,azimuth:90}),setRows(){},select(){},view(){},onTourChange(){},tour(){},reset(){}})})")
fixture = '''() => {
window.fetch=async (path,options)=>{
 const url=new URL(path,'http://localhost'); const kind=url.pathname.split('/').pop();
 if(kind==='assistant'){window.lastAssistantRequest=JSON.parse(options.body);return {ok:true,json:async()=>({answer:'Artificial assistant response',sources:['test source'],model:'test model'})};}
 const data={status:{ready:true},geometry:{turbines:Array.from({length:6},(_,i)=>({turbine:i+1,x:i*100,z:i*50,hub_height:78.5}))},frame:{rows:[]},events:[],results:{failures:[]},'event-index':[],series:[]};
 return {ok:true,json:async()=>data[kind]};
};
}'''
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get('KELMARSH_CHROMIUM_PATH'), headless=True,
        args=['--no-sandbox','--disable-dev-shm-usage'])
    for width,height in [(1536,960),(1280,720),(390,844)]:
        page = browser.new_page(viewport={'width':width,'height':height})
        page.on('pageerror', lambda error: print('BROWSER ERROR', error, flush=True))
        page.set_default_timeout(8000)
        page.set_content(html)
        page.evaluate(fixture)
        page.add_script_tag(content=source)
        page.wait_for_function("document.querySelector('#assistantContext').textContent.includes('2023-01-01')")
        assert 'Kelmarsh now' in page.locator('#solarPhase').text_content()
        page.click('#solarMode')
        assert 'Replay lighting' in page.locator('#solarPhase').text_content()
        assert '2023' in page.locator('#farmClock').text_content()
        page.click('#solarMode')
        assert 'Kelmarsh now' in page.locator('#solarPhase').text_content()
        page.click('#evidenceTab')
        assert page.locator('#evidencePanel').is_visible()
        assert page.locator('#signalList').is_hidden()
        page.click('#telemetryTab')
        assert page.locator('#evidencePanel').is_hidden()
        page.click('#inspectorToggle')
        assert page.locator('.workspace .detail').is_hidden()
        page.click('#inspectorToggle')
        assert page.locator('.workspace .detail').is_visible()
        page.click('#assistantLauncher')
        page.fill('#assistantInput','Explain the selected turbine')
        page.click('#assistantSend')
        page.wait_for_function("document.querySelector('#assistantLog').textContent.includes('Artificial assistant response')")
        assert page.evaluate('window.lastAssistantRequest.turbine') == 1
        assert page.evaluate('window.lastAssistantRequest.time').startswith('2023-01-01')
        box = page.locator('#assistantPanel').bounding_box()
        assert box['x']>=0 and box['x']+box['width']<=width+1
        assert box['y']>=0 and box['y']+box['height']<=height+1
        page.click('#assistantClose')
        assert page.locator('#assistantPanel').is_hidden()
        assert page.evaluate('document.documentElement.scrollWidth')<=width+1
        print(f'{width} × {height}: clock switch, inspector tabs, inspector collapse, assistant request and panel bounds passed',flush=True)
        page.close()
    browser.close()
