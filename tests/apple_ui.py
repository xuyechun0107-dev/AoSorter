import main
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 p=b.new_page(viewport=dict(width=1010,height=720))
 p.set_default_timeout(4000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_content(main.html())
 ev=p.evaluate
 ev("""demo=>{window.events=[];window.answers=['disabled','cancelled','permission','running','missing','missing','running','failed'];window.pywebview={api:{load:x=>{events.push(x);return demo},window_ready:()=>events.push('ready'),apple_service:x=>{events.push(x);return answers.shift()},release_info:()=>null}};window.dispatchEvent(new Event('pywebviewready'))}""",main.API().load('demo'))
 p.wait_for_selector('#appleAction')
 assert ev('events')==['demo','ready','check']
 assert len(set(ev('''()=>{const old=locale;const messages=localeKeys.map(l=>{locale=l;renderService();return appleMessage.textContent});locale=old;renderService();return messages}''')))==9
 for expected in ['cancelled','permission','running']:
  p.click('#appleAction')
  assert ev('serviceState')==expected
 assert not p.is_visible('#appleStatus')
 ev('prepareService()')
 p.click('#appleAction')
 p.click('#appleRetry')
 assert not p.is_visible('#appleStatus')
 ev('prepareService()')
 p.click('#appleClose')
 assert not p.is_visible('#appleStatus')
 assert ev('events')==['demo','ready','check','enable','check','start','check','store','check','check']
 ev("""async()=>{window.tried=[];window.pywebview.api.apple_service=async x=>{tried.push(x);await new Promise(r=>setTimeout(r,100));return 'cancelled'};await Promise.all([prepareService('start'),prepareService('start')])}""")
 assert ev('tried')==['start'] and ev("serviceState==='cancelled'")
 assert not errors,errors
 print('Apple service UI OK',ev('events'))
 b.close()
