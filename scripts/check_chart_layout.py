from pathlib import Path
import re
import os
from playwright.sync_api import sync_playwright
import plotly
root=Path(__file__).resolve().parents[1] / 'digital_twin'
html=(root/'index.html').read_text()
html=re.sub(r'<script\b[^>]*>.*?</script>', '', html, flags=re.S)
html=re.sub(r'<link rel="stylesheet"[^>]*>', '', html)
html=html.replace('</head>', '<style>'+(root/'visual-v3.css').read_text()+'</style></head>')
plotly_path=Path(plotly.__file__).parent/'package_data/plotly.min.js'
# All values below are artificial software test inputs, not operating measurements.
fixture='''() => {
window.fetch=async path=>{
 const url = new URL(path, 'http://localhost');
 const kind=url.pathname.split('/').pop();
 const t=url.searchParams.get('time') || '2023-01-01T00:00:00Z';
 const data={status:{ready:true},geometry:{turbines:Array.from({length:6},(_,i)=>({turbine:i+1,x:i*100,z:i*50,hub_height:78.5}))},frame:{rows:[]},events:[],results:{failures:[]},'event-index':[],series:Array.from({length:30},(_,i)=>({timestamp:new Date(Date.parse(t)-600000*(29-i)).toISOString(),power:1000+i*10,expected_power:995+i*10,residual_power:5})),surface:{wind_speed:[3,5,7],wind_direction:[0,90,180],power:[[100,300,500],[110,310,510],[120,320,520]],observation:{wind_speed:5,wind_direction:90,power:320},model:'Artificial test model',ambient_temperature:12,pitch:3}};
 return {ok:true,json:async()=>data[kind]};
};
}'''
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get('KELMARSH_CHROMIUM_PATH'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader','--use-angle=swiftshader'])
 for w,h in [(1536,960),(1280,720),(390,844)]:
  page=browser.new_page(viewport={'width':w,'height':h})
  page.set_content(html)
  page.add_script_tag(path=str(plotly_path))
  page.evaluate(fixture)
  # The scene import is intentionally not provided: only chart and event layout is tested.
  page.add_script_tag(content=(root/'main.js').read_text())
  page.wait_for_selector('#historyPlot .main-svg',timeout=15000)
  page.wait_for_function("document.querySelector('#viewport').getAttribute('aria-busy') === 'false'")
  page.click('#surfaceButton')
  page.wait_for_function("document.querySelector('#surfacePlot')._fullLayout?.scene && document.querySelector('#surfaceNote').textContent.includes('Artificial test model')",timeout=15000)
  def bounds():
   return page.evaluate('''() => {
    const cards=[...document.querySelectorAll('.charts > .card')];
    const events=document.querySelector('.eventtools').closest('.card');
    return {width:document.documentElement.scrollWidth, viewport:innerWidth, plots:cards.map(card=>{const frame=card.querySelector('.plot-frame');const plot=card.querySelector('.plot');const status=card.querySelector('.plot-status');const svg=plot.querySelector('.svg-container');const r=frame.getBoundingClientRect(),s=svg.getBoundingClientRect();return {frame:[r.width,r.height,r.bottom],svg:[s.width,s.height,s.bottom],statusHidden:status.hidden,cardBottom:card.getBoundingClientRect().bottom,text:plot.textContent.includes('Not yet measured')};}),eventTop:events.getBoundingClientRect().top};
   }''')
  result=bounds()
  for plot in result['plots']:
   assert plot['statusHidden'] and not plot['text'],result
   assert abs(plot['frame'][0]-plot['svg'][0])<=1.5 and abs(plot['frame'][1]-plot['svg'][1])<=1.5,result
   assert plot['svg'][2]<=plot['cardBottom']+1 and plot['cardBottom']<=result['eventTop'],result
  assert result['width']<=w+1,result
  page.select_option('#target','rotor_speed')
  page.wait_for_function("!document.querySelector('#historyPlotStatus').hidden && document.querySelector('#historyPlot').hidden")
  assert 'No finite' in page.locator('#historyPlotStatus').text_content()
  page.select_option('#target','power')
  page.wait_for_selector('#historyPlot .main-svg')
  assert page.locator('#historyPlotStatus').evaluate('(node)=>node.hidden')
  page.click('#uploadMode')
  assert page.locator('#historyPlot').evaluate('(node)=>node.hidden')
  assert 'replay mode' in page.locator('#historyPlotStatus').text_content()
  page.click('#replayMode')
  page.wait_for_selector('#historyPlot .main-svg')
  assert page.locator('#historyPlotStatus').evaluate('(node)=>node.hidden')
  print(f'{w} × {h}: both actual Plotly graphs contained; status cleared; no-data and upload/replay transitions passed; event card clear')
  page.close()
 browser.close()
