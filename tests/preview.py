from playwright.sync_api import sync_playwright
from main import API,html,materialize
import json
api=API()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge' if __import__('sys').platform=='win32' else 'chrome',headless=True)
 p=b.new_page(viewport={'width':1180,'height':800})
 p.on('pageerror',lambda e:print(e))
 p.expose_function("arrange",api.arrange)
 p.set_content(html())
 p.evaluate("d=>{window.pywebview={api:{load:()=>d,arrange:window.arrange}};window.dispatchEvent(new Event('pywebviewready'))}",api.load('demo'))
 p.wait_for_selector('.tile')
 p.click('#many')
 assert p.locator('.screen').count()==len(api._state)-1
 p.locator('.screen .grid .tile').first.drag_to(p.locator('.screen .grid .tile').last)
 assert p.evaluate('changed()')==2
 materialize(api._state,p.evaluate('plan'))
 p.click('#compare');assert p.locator('.screen [data-slot]').count()==0
 p.click('#compare')
 p.locator('.screen > button').last.click()
 assert p.evaluate('!multi && page===plan.length-1 && changed()===2')
 p.click('#reset')
 p.screenshot(path='build/preview.png')
 p.select_option('#target','2');p.click('#generate');p.wait_for_function('!!scenePlan')
 assert p.locator('.screen').count()==2
 assert p.locator('.tile.folder').count()>0
 materialize(api._state,p.evaluate("({style:'scenes',...scenePlan})"))
 p.click('#one')
 p.click('#reset');p.locator('.tile').first.click();p.click('#swap');p.click('#next');p.locator('.tile').first.click()
 assert p.evaluate('changed()')==2
 materialize(api._state,p.evaluate('plan'))
 p.click('#compare');assert p.is_disabled('#apply')
 print('UI passed')
 b.close()
